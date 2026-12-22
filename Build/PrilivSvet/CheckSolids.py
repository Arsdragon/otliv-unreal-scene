"""Optional mesh contacts on the exported 20 Hz tracks. Needs python-fcl."""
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

def check(data):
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
