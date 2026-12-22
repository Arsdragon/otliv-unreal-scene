"""Optional mesh and ground contacts on the exported 20 Hz tracks. Needs python-fcl."""
from pathlib import Path
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import fcl
import numpy as np
from scipy.spatial.transform import Rotation
from Test import here,read,o
import plates,spall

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
    one FCL tree suffices even as an exposed rock loses mass.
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
    print('Separated meshes OK')

if __name__=='__main__':
    check(read(Path(sys.argv[1]) if len(sys.argv)>1 else here/'Project/Content/Scene2/Data'))
