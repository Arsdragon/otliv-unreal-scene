"""Optional collision test of the three main fragments and 33 released chips.
Requires python-fcl. Runs on the shipped tables, with their actual scales."""
from pathlib import Path
import os,sys
os.environ['OPENBLAS_NUM_THREADS']='1'
import fcl
import numpy as np
from scipy.spatial.transform import Rotation
from collections import defaultdict
from Test import here,read,o

def body(vertices,faces):
    bv=fcl.BVHModel()
    bv.beginModel(len(vertices),len(faces))
    bv.addSubModel(vertices,faces)
    bv.endModel()
    return fcl.CollisionObject(bv)

def run(folder):
    data=read(folder)
    from crust import surface
    mesh=surface(o.GEOM)
    v=o.vertices()
    fs=[mesh[name+'_F'][:,[0,2,1]].copy() for name in mesh['names']]
    tags=['Body%d'%i for i in range(3)]+['Chunk%02d'%i for i in range(1,34)]
    bodies=[body(p,f) for p,f in zip(v,fs)]
    base=np.array([np.linalg.norm(p,axis=1).max() for p in v])
    pairs=np.triu_indices(36,1)
    hits=defaultdict(list)
    tested=0
    nearest=np.inf
    lastscale=np.ones(36)
    for idx in range(522*20,669*20+1):
        t=idx/20
        active=np.array([data['H|'+n][idx,0]>0 for n in tags])
        scale=np.array([data['K|'+n][idx,0]*(50./o.RM) if i<3 else 1. for i,n in enumerate(tags)])
        rows=np.array([data['T|'+n][idx] for n in tags],float)
        rot=Rotation.from_quat(rows[:,3:])
        centres=rot.apply(o.COM)*scale[:,None]+rows[:,:3]*.01
        radius=base*scale
        nearest=min(nearest,np.min(np.linalg.norm(centres,axis=1)[active]-radius[active]))
        a,b=pairs
        keep=np.flatnonzero(active[a]&active[b]&(np.linalg.norm(centres[a]-centres[b],axis=1)<=radius[a]+radius[b]))
        if not len(keep):continue
        matrix=rot.as_matrix()
        for i in np.unique(np.r_[a[keep],b[keep]]):
            if abs(scale[i]-lastscale[i])>1.e-6:
                bodies[i]=body(v[i]*scale[i],fs[i])
                lastscale[i]=scale[i]
            bodies[i].setTransform(fcl.Transform(matrix[i],centres[i]))
        for j,k in zip(a[keep],b[keep]):
            tested+=1
            if fcl.collide(bodies[j],bodies[k],fcl.CollisionRequest(num_max_contacts=1),fcl.CollisionResult()):
                hits[(tags[j],tags[k])].append(t)
    last=max((v[-1] for v in hits.values()),default=522)
    print('Narrow-phase mesh pairs',tested,'last contact during release',last,'s')
    print('Minimum bounding-sphere clearance from the observer (km)',round(nearest,1))
    for (a,b),times in sorted(hits.items(),key=lambda item:-item[1][-1])[:8]:
        print(a,b,times[0],times[-1])
    assert last<524 and nearest>500
    print('No interpenetrations found on the sampled paths after separation.')
if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else here/'Project/Content/Scene2/Data')
