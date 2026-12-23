"""Optional mesh and ground contacts on the exported 20 Hz tracks. Needs python-fcl."""
from pathlib import Path
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import fcl
import numpy as np
from scipy.spatial.transform import Rotation
from Test import here,read,o
sys.path.insert(0,str(here/'tools'))
import plates,spall,aftermath as aft

def body(vertices,faces):
    bv=fcl.BVHModel()
    bv.beginModel(len(vertices),len(faces))
    bv.addSubModel(vertices,faces)
    bv.endModel()
    return fcl.CollisionObject(bv)

class Fragment:
    def __init__(self,i,data):
        self.group=spall.PARENT.get(i,i)
        self.born=o.TIMES[self.group]+spall.plan(i)[0] if i in spall.PARENT else 383.
        name=plates.tag(i)
        self.live=data['H|'+name][:,0]>0
        self.scale=data['K|'+name][:,0].astype(float)*50./o.RM
        xyz=data['T|'+name].astype(float)
        rot=Rotation.from_quat(xyz[:,3:])
        cen,self.points,r2,mass=spall.shape(i)
        self.tri=plates.arrays(plates.split_surface(o.GEOM),i)[1][:,[0,2,1]].copy()
        self.pose=rot.as_matrix()
        self.cm=rot.apply(cen)*self.scale[:,None]+xyz[:,:3]*.01
        self.radius=np.sqrt(r2.max())*self.scale
        self.size=self.obj=None
        self.idx=-1
    def mesh(self,j):
        if self.idx!=j:
            if self.size!=self.scale[j]:
                self.obj=body(self.points*self.scale[j],self.tri)
                self.size=self.scale[j]
            self.obj.setTransform(fcl.Transform(self.pose[j],self.cm[j]))
            self.idx=j
        return self.obj

def ground(data, i):
    """Sphere vs moving triangles at six samples per story row.

    A low vertex can miss a contact that falls partway across an edge or
    face. Transform the Earth centre to the unscaled local frame, so that
    one FCL tree suffices through the entire flight of each rock.
    """
    name=plates.tag(i)
    live=data['H|'+name][:,0]
    # PrilivStory::Apply switches H at the middle of the interval. Other
    # channels are linear, followed by quaternion normalization for T.
    j=np.arange(371*20*6,(len(live)-1)*6)
    j=j[live[(j+3)//6]>0.]
    assert len(j)>0,name
    row=j//6
    alpha=((j%6)/6.).astype(np.float32)[:,None]
    def blend(key):
        x=data[key]
        return (x[row]+alpha*(x[row+1]-x[row])).astype(float)
    pose=blend('T|'+name)
    earth=blend('V|EarthRel')[:,:3]
    scale=blend('K|'+name)[:,0]*50.
    assert np.all(scale>0.),name
    inv=Rotation.from_quat(pose[:,3:]).inv()
    point=inv.apply(earth-pose[:,:3]*.01)/scale[:,None]
    vertices,centre,_=plates.solids(o.GEOM)[i]
    radius=np.linalg.norm(vertices-centre,axis=1).max()
    lower=(np.linalg.norm(point-centre,axis=1)-radius)*scale-o.RE
    near=np.flatnonzero(lower<1.)
    if not len(near):return len(j),0,0.,0.
    faces=plates.arrays(plates.split_surface(o.GEOM),i)[1][:,[0,2,1]].copy()
    model=body(vertices,faces)
    probe=fcl.CollisionObject(fcl.Sphere(.0001))
    request=fcl.DistanceRequest()
    deepest=screen=0.
    for t in near:
        probe.setTranslation(point[t])
        d=fcl.distance(model,probe,request,fcl.DistanceResult())
        assert d>0.,(name,j[t]/120.)
        altitude=(d+.0001)*scale[t]-o.RE
        if altitude>=0.:continue
        # Allow a tiny tolerance at the tangent plane of the curved ground.
        # Bound the projected error for the closest framing at 1920x1080.
        distance=np.linalg.norm(earth[t])-o.RE
        assert distance>0.
        px=-altitude*960./np.tan(np.deg2rad(37.))/distance
        assert altitude>-.01 and px<.01,('below surface',name,j[t]/120.,altitude,px)
        deepest=min(deepest,altitude)
        screen=max(screen,px)
    return len(j),len(near),deepest,screen

def check_ground(data):
    results=[ground(data,i)for i in range(36)]
    poses,tests,km,pixels=zip(*results)
    print('Surface at 120 Hz, poses',sum(poses),'triangle queries',sum(tests),
          'min km',round(min(km),6),'maximum near-surface error in pixels',round(max(pixels),6))

def check_returns(data,parents):
    """Trace the pooled second fracture, from the first visible frame.

    The two streams use different reference frames. Reconstruct the
    vertex shader's pose against the exported SwarmHost and test the
    actual low-bit positions used by every depth and colour pass.
    """
    p,_,_,idx=aft.streams()
    tag=p.view('<u4')[:,0]&127
    times=data['P|SwarmT'][:,0].astype(float)
    observer=data['T|SwarmHost'][:,:3].astype(float)*.01
    active=data['H|SwarmHost'][:,0]>0.
    earth=data['V|EarthRel'][:,:3].astype(float)
    taken=[]
    tested=0
    ground_checks=0
    minimum=np.inf
    closest=np.inf
    probe=fcl.CollisionObject(fcl.Sphere(.0001))
    request=fcl.DistanceRequest()
    collide=fcl.CollisionRequest(num_max_contacts=1)
    def overlap(a,q,v,b,r,w):
        a.setTransform(fcl.Transform(q,v))
        b.setTransform(fcl.Transform(r,w))
        return fcl.collide(a,b,collide,fcl.CollisionResult())
    for key,part in enumerate(aft.cells()):
        ids=np.flatnonzero(tag==key)
        v=p[ids].astype(float)*.01
        faces=idx[tag[idx[:,0]]==key][:,[0,2,1]].astype(int)-ids.min()
        radius=np.linalg.norm(v,axis=1).max()
        model=body(v,faces)
        # The constants are rounded to five decimals for fxc.
        h,m,d,r=np.round(aft.uniforms(part),5).astype(np.float32).astype(float)
        age=times-h[3]
        show=(age>=-.00012)&active
        rows=np.flatnonzero(show)
        assert abs(rows[0]/20.-part.epoch-.025)<.0001
        age=np.maximum(0.,age)
        angle=d[3]*(age-3.8*(1.-np.exp(-age/3.8)))
        pose=Rotation.from_rotvec(np.outer(angle,r[:3])).as_matrix()
        cm=observer+h[:3]+np.outer(age,m[:3])-np.outer(aft.drop(age),d[:3])
        closest=min(closest,np.linalg.norm(cm[show],axis=1).min()-radius)
        # At 120 Hz include the switch itself, which is between two
        # time samples in the actor data. Test full triangular surfaces.
        hh=np.arange(round(part.epoch*120.),round(spall.CUT*120.))
        lo=hh//6
        u=(hh%6)[:,None]/6.
        a=(hh-round(part.epoch*120.))/120.
        host=observer-earth
        x=host[lo]+(host[lo+1]-host[lo])*u+h[:3]+np.outer(a,m[:3])-np.outer(aft.drop(a),d[:3])
        near=np.linalg.norm(x,axis=1)<o.RE+radius+1.
        if near.any():
            spin=d[3]*(a[near]-3.8*(1.-np.exp(-a[near]/3.8)))
            site=Rotation.from_rotvec(np.outer(spin,r[:3])).inv().apply(-x[near])
            for t,pt in zip(hh[near],site):
                probe.setTranslation(pt)
                height=fcl.distance(model,probe,request,fcl.DistanceResult())+.0001-o.RE
                ground_checks+=1
                minimum=min(minimum,height)
                assert height>-.012,('secondary below surface',key,part.parent,t/120.,height)
        # The parent ends exactly when its children take over. Test
        # against all other primary slabs and all previous children.
        for i,other in enumerate(parents):
            j=rows[other.live[rows]]
            delta=cm[j]-other.cm[j]
            near=j[np.einsum('ij,ij->i',delta,delta)<(radius+other.radius[j])**2]
            for a0 in near:
                model.setTransform(fcl.Transform(pose[a0],cm[a0]))
                tested+=1
                assert not fcl.collide(other.mesh(a0),model,collide,fcl.CollisionResult()),(
                    'parent vs secondary',i,key,part.parent,a0/20.)
        for number,(target,other,rad,loc,spin) in enumerate(taken):
            assert target.epoch<=part.epoch
            delta=cm[rows]-loc[rows]
            near=rows[np.einsum('ij,ij->i',delta,delta)<(radius+rad)**2]
            for j in near:
                tested+=1
                assert not overlap(model,pose[j],cm[j],other,spin[j],loc[j]),(
                    'secondary overlap',key,part.parent,number,target.parent,j/20.)
        taken.append((part,model,radius,cm,pose))
    assert minimum>-.012 and closest>1100.
    print('Secondary solids',len(taken),'pair tests',tested,'120 Hz terrain tests',ground_checks,
          'minimum surface km',round(minimum,6),'observer clearance km',round(closest,1))

def check(data):
    check_ground(data)
    cells=[Fragment(i,data)for i in range(36)]
    a,b=np.triu_indices(len(cells),1)
    group=np.array([c.group for c in cells])
    free=np.array([c.born for c in cells])
    # Contact across a freshly cleaved surface is expected while the
    # impulse is applied. Other pairs must be free after the first break.
    ready=np.where(group[a]==group[b],np.maximum(free[a],free[b])+1.9,390.)
    tested=0
    nearest=np.inf
    for j in range(390*20,round(669.2*20)+1):
        cm=np.array([c.cm[j] for c in cells])
        r=np.array([c.radius[j] for c in cells])
        live=np.array([c.live[j] for c in cells])
        if not live.any():continue
        nearest=min(nearest,(np.linalg.norm(cm[live],axis=1)-r[live]).min())
        candidates=live[a]&live[b]&(j/20>=ready)
        possible=np.linalg.norm(cm[a]-cm[b],axis=1)<=r[a]+r[b]
        keep=np.flatnonzero(candidates&possible)
        for first,second in zip(a[keep],b[keep]):
            tested+=1
            count=fcl.collide(cells[first].mesh(j),cells[second].mesh(j),
                     fcl.CollisionRequest(num_max_contacts=1),fcl.CollisionResult())
            assert not count,('overlap after breakup',int(first),int(second),j/20)
    print('Narrow-phase pairs checked after release',tested)
    print('Minimum bounding-sphere clearance from the observer in km',round(nearest,1))
    assert nearest>500
    check_returns(data,cells)
    print('Separated meshes OK')

if __name__=='__main__':
    check(read(Path(sys.argv[1]) if len(sys.argv)>1 else here/'Project/Content/Scene2/Data'))
