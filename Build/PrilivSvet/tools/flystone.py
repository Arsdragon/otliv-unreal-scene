"""Five near-field ejecta meshes. Reuse the welded release charts.

The source rocks are star-shaped and are normalised to one metre for
Boulder0..4. Work in the cooked centimetre coordinates. Do not replace
material references, surface seams, index buffers, or the actor pivots.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from regolith import unit
from zen import names,exports
from struct import unpack_from

def rock(points,triangles,index):
    rng=np.random.default_rng(4736117+index*10457)
    u=unit(points)
    radius=np.linalg.norm(points,axis=1)
    scales=np.ptp(points,axis=0)*.49
    oblique=u/scales
    flat=unit(oblique)
    ell=1./np.linalg.norm(oblique,axis=1)
    # Cleave at different angles for each piece; weight the broad strikes
    # toward one side so a chip cannot have four parallel cut edges.
    strike=Rotation.random(random_state=rng)
    planes=unit(rng.normal(size=(23+index,3)))
    distance=rng.uniform(.677,1.18,len(planes))
    limit=np.maximum(.684,np.max(flat@planes.T/distance,axis=1))
    width=ell/limit
    radius=(.252*radius+.252*ell+.496*width)
    q=strike.apply(u*radius[:,None]/37.)
    def grain(size):
        data=rng.uniform(-1.,1.,(28,28,28))
        return map_coordinates(data,q.T*size+13.,mode='grid-wrap',order=3)
    warp=np.stack([grain(1.71),grain(2.4),grain(1.92)],axis=1)
    mass=q+.134*warp
    ridge=mass*(np.array([.97,.776,1.872])+rng.uniform(-.17,.23,3))
    field=cKDTree(rng.uniform(-2.,2.,(767,3)))
    v=field.query(ridge,k=2)[0]
    gap=v[:,1]-v[:,0]
    radius+=4.54*grain(1.72)+2.11*grain(3.58)
    radius+=2.20*(.413-abs(grain(5.23)))+.615*grain(12.)+.264*grain(20.)
    radius-=2.726*np.exp(-30.*gap)+1.049*np.exp(-7.3*gap)
    # Asymmetric spalls in the broken face and shallow pits in the outer
    # skin. Work radially so even a sharp depression is still watertight.
    for i in range(25):
        ix=rng.integers(len(q))
        reach=rng.uniform(.097,.41)
        d=mass-mass[ix]
        d[:,1]*=rng.uniform(.76,1.52)
        d[:,0]+=d[:,2]*rng.uniform(-.3,.35)
        x=np.linalg.norm(d,axis=1)/reach
        radius+=reach*(1.23*np.exp(-((x-1.)/.18)**2)-9.86*np.maximum(0.,1.-x*x)**1.67)
    assert radius.min()>8.2
    pos=u*radius[:,None]
    a,b,c=pos[triangles].transpose(1,0,2)
    cross=-np.cross(b-a,c-a)
    signed=(cross*a).sum(1)
    assert signed.min()>0
    pivot=((a+b+c)*signed[:,None]).sum(0)/(4*signed.sum())
    pos-=pivot
    # Stay inside the original component bounds. A small change of axis
    # scale keeps the authored proportions and the diameter in centimetres.
    ratio=np.minimum(points.min(0)/pos.min(0),points.max(0)/pos.max(0))
    pos*=ratio*.993
    return pos

def surface(b,i):
    name='SM_Boulder%d'%i
    _,_,bo,total,_,_,entry=next(r for r in exports(b,names(b)) if r[1]==name)
    assert bo+total==len(b)
    j=bo+266
    stride,count,s,n=unpack_from('<4I',b,j)
    assert n==count and s==stride==12 and n in (10716,10722,10724,10737)
    u=j+16+n*12;v=u+26+n*8;ix=v+8+n*4
    assert unpack_from('<I',b,ix+18)[0]==20480*6
    assert unpack_from('<II',b,u+18)==(8,n)
    source=np.frombuffer(b,'<f4',n*3,j+16).reshape(-1,3).astype('f8')
    uv=np.frombuffer(b,'<f2',n*2,v+8).reshape(-1,2).astype('f8')
    f=np.frombuffer(b,'<u2',20480*3,ix+22).reshape(-1,3).astype('i4')
    p,weld=np.unique(source,axis=0,return_inverse=True)
    assert len(p)==10242
    ids=weld[f]
    edges=np.sort(np.stack((ids,np.roll(ids,1,1)),axis=-1).reshape(-1,2),axis=1)
    assert (np.unique(edges,axis=0,return_counts=True)[1]==2).all()
    x=rock(p,ids,i)
    a,c,d=x[ids].transpose(1,0,2);ab=c-a;ac=d-a
    fn=-np.cross(ab,ac)
    area=np.linalg.norm(fn,axis=1)
    assert np.min(area)>1.e-8
    w=np.sqrt(area)[:,None]
    normal=unit(fn)*w
    N=np.zeros_like(x)
    for k in range(3):np.add.at(N,ids[:,k],normal)
    N=unit(N)
    # Derive tangent frames from the actual texture charts of each piece.
    e=uv[f[:,1]]-uv[f[:,0]];g=uv[f[:,2]]-uv[f[:,0]]
    det=e[:,0]*g[:,1]-g[:,0]*e[:,1]
    assert np.all(abs(det)>1.e-12)
    sign=np.sign(det)[:,None]
    du=unit(ab*g[:,1:]-ac*e[:,1:])*sign*w
    dv=unit(ac*e[:,:1]-ab*g[:,:1])*sign*w
    nr=N[weld];T=np.zeros_like(nr);B=np.zeros_like(nr)
    for k in range(3):
        np.add.at(T,f[:,k],du);np.add.at(B,f[:,k],dv)
    T=unit(T-nr*(T*nr).sum(1,keepdims=True))
    assert np.linalg.norm(T,axis=1).min()>.999
    tangents=np.zeros((n,8))
    tangents[:,:3]=T;tangents[:,4:7]=nr
    tangents[:,7]=np.where((np.cross(nr,T)*B).sum(1)<0,-1,1)
    out=bytearray(b)
    out[j+16:u]=x[weld].astype('<f4').tobytes()
    out[u+26:v]=np.rint(127.*tangents).astype('i1').tobytes()
    assert len(out)==len(b)
    return bytes(out),x,N,ids,weld,uv,f

def near(assets):
    from shelter import project,bake,ROOT
    out={};faces=[];points=[];samples=[];offset=0
    with np.load(ROOT/'shallow.npz') as table:
        for i in range(5):
            name='SM_Boulder%d.uasset'%i
            out[name],x,n,ids,weld,uv,f=surface((assets/name).read_bytes(),i)
            samples.append(table[str(i)][weld].astype('f')/255.)
            points.append(uv)
            faces.append(f+offset)
            offset+=len(uv)
    field=project(np.vstack(faces),np.vstack(points),np.concatenate(samples))
    k='T_MoonFragRock_ORM.ubulk'
    out[k]=bake((assets/k).read_bytes(),field,True)
    return out
