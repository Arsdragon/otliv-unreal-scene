"""Continuous deformation of the shared lunar fracture in model coordinates.

Keep each direction on the outer sphere. Inside, roughen the exposed rock
in three dimensions. The source has coincident vertices across UV charts
and separate bodies. Evaluate a single position for every shared vertex.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates

def unit(v):
    return v/np.maximum(1e-11,np.linalg.norm(v,axis=-1,keepdims=True))
def faces(p,f):
    a,b,c=p[f].transpose(1,0,2)
    return np.cross(b-a,c-a)
def bend(p,tri,shell):
    rng=np.random.default_rng(220817)
    def scalar(x):
        return map_coordinates(rng.uniform(-1,1,(24,24,24)),x.T+11.6,order=3,mode='grid-wrap')
    def noise(x):
        return np.stack([scalar(x) for j in range(3)],axis=1)
    q=p@np.array([[.658,.718,.215],[-.741,.628,.202],[.01,-.276,.96]])
    low=noise(q*5.8)
    base=q+.024*low
    dv=.032*low+.016*noise(base*16)+.0064*noise(base*37)+.0028*noise(q*72.)
    # Give the rock inside a slightly coarser cleavage, with occasional
    # narrow steps. Suppress any longitude changes close to a pole.
    r=np.linalg.norm(p,axis=1)
    n=unit(p)
    dv-=n*np.sum(n*dv,axis=1,keepdims=True)*np.clip(1-4*(1.-r),0,1)[:,None]
    dv*=np.minimum(1.,np.maximum(0.,(.997-abs(p[:,2]))*18.))[:,None]
    # A sharp shift on a skinny triangle can reverse it. A shared local
    # relaxation enforces orientation and limits the maximum stretch.
    reference=faces(p,tri)
    norm=np.linalg.norm(reference,axis=1)
    assert np.min(norm)>0.
    on=tri[shell]
    surface=np.unique(on)
    nref=reference/norm[:,None]
    moved=p+dv*.85
    moved[surface]=unit(moved[surface])
    active=np.arange(len(tri))
    # Area projections on just the failed triangles. The next pass also
    # checks every neighbour of the updated points, including the reverse
    # faces on other pieces. Boundary vertices stay on the unit sphere.
    for step in range(90):
        f=tri[active]
        updated=faces(moved,f)
        base=norm[active]
        size=np.linalg.norm(updated,axis=1)
        along=(updated*nref[active]).sum(1)
        bad=(along<.25*base)|(along<.55*size)|(size>3.1*base)
        bad|=shell[active]&((updated*moved[f[:,0]]).sum(1)<.87*size)
        if not np.any(bad):break
        ind=active[bad];i=tri[ind]
        u=moved[i]
        n=unit(updated[bad])
        over=size[bad]>3.1*norm[ind]
        cos_limit=np.where(shell[ind],.93,.68)
        target=np.maximum(.36*norm[ind],cos_limit*size[bad])
        delta=np.where(over,2.67*norm[ind]-size[bad],target-along[bad])
        axis=np.where(over[:,None],n,np.where(shell[ind,None],unit(u.mean(1)),nref[ind]))
        adjust=shell[ind]&~over
        delta[adjust]=target[adjust]-(axis[adjust]*updated[bad][adjust]).sum(1)
        grad=np.cross(np.roll(u,-1,axis=1)-np.roll(u,1,axis=1),axis[:,None])
        move=grad*(delta/np.maximum((grad**2).sum((1,2)),1e-16))[:,None,None]
        ids,k,counts=np.unique(i.ravel(),return_inverse=True,return_counts=True)
        d=np.zeros((len(ids),3))
        np.add.at(d,k,move.reshape(-1,3))
        moved[ids]+=.86*d/counts[:,None]
        touched=np.zeros(len(p),bool);touched[ids]=True
        ring=surface[touched[surface]]
        moved[ring]=unit(moved[ring])
        active=np.flatnonzero(touched[tri].any(1))
    updated=faces(moved,tri)
    along=(updated*nref).sum(1)
    size=np.linalg.norm(updated,axis=1)
    assert np.all(along>.21*norm) and np.all(along>.50*size),(step,int(bad.sum()),(along/norm).min(),(along/size).min())
    assert np.all((updated[shell]*moved[on[:,0]]).sum(1)>.82*size[shell])
    return moved

@lru_cache(maxsize=2)
def surface(source):
    with np.load(Path(source)/'moon_break.npz',allow_pickle=False) as z:
        m={k:z[k] for k in z.files}
    names=m['names']
    # Two shell triangles in the source fourteenth chip have their winding
    # reversed. Orient the shell outwards before constraining its area.
    repaired=0
    for k in names:
        f=m[k+'_F'];v=m[k+'_V']
        flipped=(m[k+'_M']==0)&((faces(v,f)*v[f[:,0]]).sum(1)<0)
        for a in ('F','UV','N'):
            m[k+'_'+a][flipped]=m[k+'_'+a][flipped][:,::-1]
        repaired+=int(flipped.sum())
    assert repaired==2
    items=[m[k+'_V'] for k in names]
    p,back=np.unique(np.vstack(items),axis=0,return_inverse=True)
    pieces=np.split(back,np.cumsum([len(i) for i in items])[:-1])
    tri=np.vstack([inds[m[k+'_F']] for inds,k in zip(pieces,names)])
    shell=np.concatenate([m[k+'_M']==0 for k in names])
    pos=bend(p.astype(float),tri,shell).astype('f4')
    for k,ids in zip(names,pieces):
        verts=pos[ids]
        m[k+'_V']=verts
        f,mat,n,uv=[m[k+'_'+a] for a in ('F','M','N','UV')]
        front=mat==0
        a=verts[f[front]]
        n[front]=unit(a)
        u=.5+np.arctan2(a[:,:,1],a[:,:,0])/(2*np.pi)
        v=.5+np.arcsin(np.clip(a[:,:,2],-1,1))/np.pi
        # Respect the UV chart on each side of longitude +/- pi.
        u=np.where(np.abs(a[:,:,2])>.9999995,uv[front,:,0],u)
        uv[front,:,0]=u+np.rint(uv[front,:,0]-u)
        uv[front,:,1]=v
        assert np.ptp(uv[front,:,0],axis=1).max()<.4
        # Recompute normals per original smoothing group so long planes
        # become irregular walls lit by the same Sun as the outer shell.
        back_faces=f[~front]
        orig=n[~front].reshape(-1,3).astype(float)
        keys,group=np.unique(np.column_stack([back_faces.ravel(),orig]),axis=0,return_inverse=True)
        fn=faces(verts.astype(float),back_faces)
        weighted=unit(fn)*np.sqrt(np.linalg.norm(fn,axis=1))[:,None]
        accum=np.zeros((len(keys),3))
        np.add.at(accum,group,np.repeat(weighted,3,axis=0))
        direction=unit(.81*unit(accum)[group]+.19*orig)
        n[~front]=direction.reshape(-1,3,3)
    return m

def inertia(source):
    m=surface(source)
    mass=[];com=[]
    for k in m['names']:
        a,b,c=m[k+'_V'][m[k+'_F']].astype(float).transpose(1,0,2)
        w=(np.cross(a,b)*c).sum(1)
        mass.append(w.sum()/6.)
        com.append(tuple(map(float,((a+b+c)*w[:,None]).sum(0)/w.sum()*.25)))
    assert 4.17<sum(mass)<4.21 and min(mass)>0
    return com,[float(100*v/sum(mass)) for v in mass]
