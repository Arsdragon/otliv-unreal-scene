"""Find separating initial impulses for the 33 mutually interlocked shards.
Constraints are sampled along actual rotating surfaces. The three big orbits
are fixed, the smaller pieces share the correction in inverse mass ratio.
Generation helper, not needed by the running game.
"""
import numpy as np,sys,json
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation as Rot
from pathlib import Path
import fcl
from collections import defaultdict
def balance(o,path):
    verts=o.vertices()
    from crust import surface
    m=surface(o.GEOM)
    bodies=[]
    hull=[]
    for i,name in enumerate(m['names']):
        model=fcl.BVHModel()
        f=m[name+'_F'][:,[0,2,1]].copy()
        model.beginModel(len(verts[i]),len(f))
        model.addSubModel(verts[i],f);model.endModel()
        bodies.append(fcl.CollisionObject(model))
        v=verts[i]
        hull.append(v[ConvexHull(v).vertices])
    samples=240
    # Golden-angle directions for quick separating planes.
    i=np.arange(samples)+.5
    z=i*2/samples-1
    d=np.stack([np.cos(i*2.39996)*np.sqrt(1-z*z),np.sin(i*2.39996)*np.sqrt(1-z*z),z],1)
    v0=np.array([(0.,0.,0.)]*3+[p[1] for p in o.CHIPS])
    impulses=np.zeros_like(v0)
    mobility=1/np.maximum(o.MASS,.004)
    mobility[:3]=0.
    radii=[np.max(np.linalg.norm(x,axis=1)) for x in verts]
    frames={}
    pairs=[(j,k) for k in range(3,36) for j in range(k)]
    pair_j,pair_k=np.array(pairs).T
    bbox_r=np.array(radii)
    span2=(bbox_r[pair_j]+bbox_r[pair_k])**2
    for t in [*np.arange(389,413,.5),*np.arange(413,467,1.),*np.arange(467,670,3.)]:
        weights=np.zeros(36);centres=[];rotations=[]
        for j in range(36):
            if j<3:
                q=o.spin_at(j,t);p=o.position(j,t)
            else:
                x,q,p=o.chip(j,t,o.swarm_centre(t))
                start,_,_,_,r=o.CHIPS[j-3]
                weights[j]=o.chip_displacement(max(0,t-start),r)
            rotations.append(Rot.from_quat(q).as_matrix())
            centres.append(p)
        frames[t]=(weights,np.array(centres),rotations)
    def test():
        bad=defaultdict(list)
        for t,(w,cen,rot) in frames.items():
            c=cen+w[:,None]*impulses
            for j,B in enumerate(bodies):
                B.setTransform(fcl.Transform(rot[j],c[j]))
            valid=np.where(((c[pair_j]-c[pair_k])**2).sum(1)<span2)[0]
            for idx in valid:
                j,k=pairs[idx]
                if j<3 and t>=o.TIMES[j]+o.DUR[j]:continue
                if fcl.collide(bodies[j],bodies[k],fcl.CollisionRequest(num_max_contacts=1),fcl.CollisionResult()):
                    bad[(j,k)].append(t)
        return bad
    for step in range(68):
        bad=test()
        print(step,len(bad),'worst',sorted(bad,key=lambda a:bad[a][-1])[-5:], 'contacts',sum(map(len,bad.values())),flush=True)
        if not bad:break
        for (j,k),events in sorted(bad.items(),key=lambda pair:-pair[1][-1]):
            t=events[0] if events[0]>=395 else events[min(len(events)-1,2)]
            w,cen,rot=frames[t]
            c=cen+w[:,None]*impulses
            delta=c[k]-c[j];n=delta/np.linalg.norm(delta)
            dirs=np.vstack((d[d@n>.14],n))
            gap=(hull[j]@rot[j].T@dirs.T).max(0)-(hull[k]@rot[k].T@dirs.T).min(0) - dirs@delta
            best=np.argmin(gap)
            normal=dirs[best]
            overlap=gap[best]
            if overlap<0:continue
            stepmax=1.9 if t>=395 else .95
            adapt=max(0.,min(stepmax,(overlap+4)/max(w[k],w[j])))
            impulses[k]+=normal*adapt*(mobility[k]/(mobility[j]+mobility[k]))
            impulses[j]-=normal*adapt*(mobility[j]/(mobility[j]+mobility[k]))
        length=np.linalg.norm(impulses,axis=1)
        impulses*=np.minimum(1.,34./np.maximum(length,1e-8))[:,None]
    print('peak km/s',np.max(np.linalg.norm(v0+impulses,axis=1)), 'adjustment',np.max(np.linalg.norm(impulses,axis=1)), 'unresolved',test())
    result=(v0+impulses)[3:]
    path.write_text(json.dumps(result.round(7).tolist(),indent=1)+'\n')
if __name__=='__main__':
    import priliv_cut as c,roche_orbit as o
    # Pass a fresh output path to refine the installed trajectories.
    # Without it regenerate the first pass from the analytic velocities.
    if len(sys.argv)==1:o.CHIPS=o.chip_specs()
    balance(o,Path(sys.argv[1]) if len(sys.argv)>1 else o.HERE/'roche_velocity.json')
