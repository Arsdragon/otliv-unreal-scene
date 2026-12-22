"""Cut the three joined masses along rough 3-D fracture surfaces.

All operations use the lunar model's original unit radius and Blender axes.
Faces inherited from the Moon keep their material and continuous atlas.
"""
from functools import lru_cache
import numpy as np
import manifold3d as mf
from crust import surface, unit, faces

# Keep seven early slabs. Bind the smallest chips to the body with which
# they share the largest fracture face and free up actors for the secondary cut.
EJECTED=tuple(range(3,10))
GROUPS=((0,*range(10,20)),(1,*range(20,29)),(2,*range(29,36)))
BOUNDARY=1000000
FIELDS=('V','F','M','N','UV')
def arrays(m,i):
    return tuple(m[m['names'][i]+'_'+field]for field in FIELDS)
def solid(x,f,ids):
    mesh=mf.Mesh64(vert_properties=np.ascontiguousarray(x,np.float64),
                   tri_verts=np.ascontiguousarray(f,np.uint64),
                   face_id=np.ascontiguousarray(ids,np.uint64))
    y=mf.Manifold(mesh)
    assert y.status()==mf.Error.NoError and y.volume()>0.,y.status()
    return y

def gather(m):
    mesh=[arrays(m,i)for i in range(len(m['names']))]
    points,tri,slot,nr,atlas=zip(*mesh)
    x,back=np.unique(np.vstack(points),axis=0,return_inverse=True)
    f=np.vstack([ids[tri[i]] for i,ids in enumerate(np.split(back,np.cumsum(list(map(len,points)))[:-1]))])
    owner=np.repeat(np.arange(len(mesh)),list(map(len,tri)))
    q,inv,count=np.unique(np.sort(f,axis=1),axis=0,return_inverse=True,return_counts=True)
    ix=inv.argsort(kind='stable')
    assert count.max()==2
    i=np.cumsum(count)[count==2]-1
    a,b=ix[i-1],ix[i]
    area=np.linalg.norm(faces(x.astype(float),f[a]),axis=1)
    weights=np.zeros((len(mesh),len(mesh)))
    np.add.at(weights,(owner[a],owner[b]),area)
    weights+=weights.T.copy()
    keep=3+len(EJECTED)
    region=np.arange(len(mesh))
    region[keep:]=-1
    while np.any(region==-1):
        known=np.where(region!=-1)[0]
        unknown=np.where(region==-1)[0]
        link=weights[np.ix_(unknown,known)]
        k,j=np.unravel_index(link.argmax(),link.shape)
        assert link[k,j]>0
        region[unknown[k]]=region[known[j]]
    parent=region[owner]
    assert not np.any(region<0)
    visible=np.ones(len(f),bool)
    shared=parent[a]==parent[b]
    visible[a[shared]]=visible[b[shared]]=False
    slot=np.concatenate(slot);nr=np.vstack(nr);atlas=np.vstack(atlas)
    united=[]
    for i in range(keep):
        take=(parent==i)&visible
        idx,triangles=np.unique(f[take],return_inverse=True)
        united.append((x[idx],triangles.reshape(-1,3),slot[take],nr[take],atlas[take]))
    return united

def cutter(mid,n,seed):
    # A corrugated fault with two scales of relief. The triangulated front
    # and its back wall form a single closed, oriented cutting tool.
    rng=np.random.default_rng(seed)
    u=unit(np.cross(n,np.eye(3)[abs(n).argmin()]))
    v=np.cross(n,u)
    size=53
    extent=2.3
    r=np.linspace(-extent,extent,size)
    x,y=np.meshgrid(r,r)
    z=np.zeros_like(x)
    for freq,amp in [(6.8,.046),(13.,.023),(28.,.012)]:
        a=rng.uniform(0.,2*np.pi)
        z+=np.sin((x*np.cos(a)+y*np.sin(a))*freq+rng.uniform(0.,2*np.pi))*amp
    z+=rng.normal(0.,.013,z.shape)
    p=mid+x[...,None]*u+y[...,None]*v+z[...,None]*n
    h=p.reshape(-1,3)
    top=np.arange(size*size).reshape(size,size)
    a,b,c,d=(t.ravel()for t in (top[:-1,:-1],top[:-1,1:],top[1:,1:],top[1:,:-1]))
    rim=np.r_[top[0,:-1],top[:-1,-1],top[-1,:0:-1],top[:0:-1,0]]
    # Bottom sheets share a common pole. All coordinates of the parent
    # are confined to radius one, outside faces are well beyond the Moon.
    f=np.vstack((np.c_[a,b,c],np.c_[a,c,d],np.c_[np.roll(rim,-1),rim,np.full(len(rim),len(h))]))
    return solid(np.vstack((h,mid-n*24.)),f,np.arange(len(f))+BOUNDARY)

def cut(mass,count,seed):
    if count==1:
        yield mass
        return
    code=np.random.default_rng(seed)
    mesh=mass.to_mesh64()
    points=mesh.vert_properties[:,:3]
    tri=mesh.tri_verts
    a,b,c=points[tri].transpose(1,0,2)
    vol=(np.cross(a,b)*c).sum(1)
    center=((a+b+c)*vol[:,None]).sum(0)/(4*vol.sum())
    # Eigenvectors of the volume integral including the cross terms of
    # each tetrahedron, independent of tessellation density.
    moment=sum((p.T*vol)@p for p in (a,b,c,a+b+c))/(20*vol.sum())-np.outer(center,center)
    values,vectors=np.linalg.eigh(moment)
    axis=vectors[:,-1]
    if axis[abs(axis).argmax()]<0:axis=-axis
    axis=unit(axis+code.normal(0.,.262,3))
    d=points@axis
    left=count//2
    for attempt in range(7):
        mid=center+axis*np.ptp(d)*(.67*(left/count-.5)+code.uniform(-.08,.08))
        tool=cutter(mid,axis,seed+attempt*23)
        l,r=mass.split(tool)
        if l.status()!=mf.Error.NoError or r.status()!=mf.Error.NoError:continue
        if abs(l.volume()/mass.volume()-left/count)>.15:continue
        assert abs(l.volume()+r.volume()-mass.volume())<1.e-8
        yield from cut(l,left,seed*2+1)
        yield from cut(r,count-left,seed*2+2)
        return
    raise RuntimeError(('invalid split',seed,count))

def centroid(x,f):
    a,b,c=x[f].astype(float).transpose(1,0,2)
    w=(np.cross(a,b)*c).sum(1)
    return ((a+b+c)*w[:,None]).sum(0)/w.sum()*.25, w.sum()/6.

def attributes(solid,original):
    # Look up the material through the source face id propagated by each
    # Boolean operation. Interpolate the UVs before quantising to float16.
    out=solid.to_mesh64()
    x=out.vert_properties[:,:3].copy()
    f=np.asarray(out.tri_verts,dtype='i4')
    src=np.array(out.face_id,dtype='i8')
    keep=src<BOUNDARY
    v,g,mat,n,tex=original
    m=np.ones(len(f),'i1')
    m[keep]=mat[src[keep]]
    nr=np.zeros((len(f),3,3))
    uv=np.zeros((len(f),3,2))
    a,b,c=v[g[src[keep]]].astype(float).transpose(1,0,2)
    u=b-a; w=c-a
    area=np.cross(u,w)
    normal=area/np.sum(area**2,axis=1,keepdims=True)
    to=x[f[keep]]-a[:,None]
    h=(np.cross(to,w[:,None])*normal[:,None]).sum(2)
    k=(np.cross(u[:,None],to)*normal[:,None]).sum(2)
    weights=np.stack((1.-h-k,h,k),axis=2)
    assert abs(weights).max()<1.0001,(weights.min(),weights.max())
    nr[keep]=unit(weights@n[src[keep]])
    uv[keep]=weights@tex[src[keep]]
    # Prefer the radial normal at the shell and the original split normals
    # on its interior. Each fracture gets independent, rock-like shading.
    nr[m==0]=unit(x[f[m==0]])
    tri=f[~keep]
    if len(tri):
        flat=faces(x,tri)
        normals=unit(flat)
        base=np.zeros_like(x)
        np.add.at(base,tri.ravel(),np.repeat(flat,3,axis=0))
        nr[~keep]=unit(normals[:,None]*.42+unit(base)[tri]*.58)
        uv[~keep]=x[tri,:2]
    return x.astype('f4'),f,m,nr.astype('f4'),uv.astype('f4')

@lru_cache(2)
def split_surface(source):
    m=surface(source)
    plates=gather(m)
    result={'names':m['names']}
    def assign(i,fields):
        for label,val in zip(FIELDS,fields):
            result[m['names'][i]+'_'+label]=val
    # At a sharp corner two sheets can share a position without sharing
    # a topological edge. Split those indices on the early slabs as well.
    for i in EJECTED:
        x,f,*_=plates[i]
        assign(i,attributes(solid(x,f,np.arange(len(f))),plates[i]))
    for i,group in enumerate(GROUPS):
        x,f,*_=plates[i]
        clay=solid(x,f,np.arange(len(f)))
        for j,cell in zip(group,cut(clay,len(group),[1333,86,74][i]),strict=True):
            body=attributes(cell,plates[i])
            assert np.any(body[2]==0) and np.any(body[2]==1)
            assign(j,body)
    return result

@lru_cache(2)
def solids(source):
    # One common pivot until a family separates, then independent rotation
    # about each shard's own volume centroid. Coordinates in lunar radii.
    m=split_surface(source)
    packed=[]
    for i in range(len(m['names'])):
        x,f,_,_,_=arrays(m,i)
        c,vol=centroid(x,f)
        assert vol>0.
        packed.append((x*[1.,-1.,1.],c*[1.,-1.,1.],vol))
    return packed

def tag(i):
    return 'Body%d'%i if i<3 else 'Chunk%02d'%(i-2)
