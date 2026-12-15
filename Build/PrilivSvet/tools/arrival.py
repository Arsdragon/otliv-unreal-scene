"""A detailed DX11 surface for the last rock seen through the visor.

The two UV sets come from the glTF mesh in the public source release.
Scale is metres in the sculpt and centimetres in the UE vertex stream.
Every displacement is radial about a point inside the closed, star-shaped
mesh. This preserves the embedding and makes the shared UV boundaries
coincident even under fine displacement.
"""
from struct import pack_into,pack
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from zen import names,exports
from regolith import unit

def data(source):
    with np.load(source/'surface.npz') as z:
        points=np.concatenate((z['P0'],z['P1'])).astype(np.float64)
        uv=np.concatenate((z['UV0'],z['UV1'])).astype(np.float64)
        faces=np.concatenate((z['F0'],z['F1']+len(z['P0']))).astype('i4')
        assert len(points)==41904 and len(faces)==81920
        return points,uv,faces,len(z['P0']),len(z['F0'])

def relief(p):
    # Eroded layers on the exposed wall with narrower, angular chisel marks.
    rng=np.random.default_rng(1845119)
    def noise(q):
        src=rng.uniform(-1,1,(38,38,38))
        return map_coordinates(src,q.T+12.,order=3,mode='grid-wrap',prefilter=True)
    # The largest planes have flat, sheared edges and different aspect
    # ratios. Measure noise in near-uniform directions to prevent a star of
    # ridges radiating from the corners in the source parametrisation.
    u=unit(p)
    sph=u*17.
    z=(.65*sph+.35*p)@np.array([[-.807,.30,.508],[.02,.875,-.485],[.59,.384,.71]])
    bed=z*np.array([1.04,.82,1.47])
    warp=np.column_stack([noise(z/6.1),noise(z/7.0),noise(z/6.6)])
    q=bed+warp*1.13
    # Spatially correlated noise keeps ledges continuous across texture charts.
    height=1.21*noise(z/8.9)+.57*noise(q/4.1)+.31*noise(q/1.98)+.143*noise(q/.94)
    height+=.095*noise(bed/.49)+.04*noise(z/.32)
    # Two ledge scales in the stratified layer on the fresh fracture.
    layer=bed[:,2]*.72+warp[:,0]*.38+abs(warp[:,2])*.16
    height+=.1*(np.floor(layer)+.5-layer)+.067*(np.floor(2.73*layer)+.5-2.73*layer)
    cut=cKDTree(rng.uniform(-29.,29.,(700,3)))
    dist,_=cut.query(q+.19*warp,k=2)
    gap=dist[:,1]-dist[:,0]
    height-=.53*np.exp(-2.6*gap)+.12*np.exp(-.85*gap)
    height+=.21*(.45-abs(noise(q/2.02)))
    # Eroded scallops on the sunlit face. Keep their rims much lower than the ridges.
    for j in range(39):
        center=z[rng.integers(len(z))]
        r=rng.uniform(1.0,4.25)
        x=np.linalg.norm(z-center,axis=1)/r
        height+=r*(.046*np.exp(-((x-.96)/.15)**2)-.247*np.maximum(0.,1.-x*x)**2)
    # The source was sliced on three nearly orthogonal planes. Recede
    # the long corners, cleave along the bedding and keep the two charts
    # welded. The angular surface is unchanged, so every ray crosses once.
    u=unit(p)
    radius=np.linalg.norm(p,axis=1)
    ell=1./np.linalg.norm(u/[19.7,13.3,16.7],axis=1)
    rngh=np.random.default_rng(72)
    planes=unit(rngh.normal(size=(22,3)))
    radii=rngh.uniform(.74,1.19,(1,len(planes)))
    extent=np.max((unit(u/[1.,.72,.876])@planes.T)/radii,axis=1)
    facet=ell/np.maximum(.846,extent)
    macro=.88*noise(q/11.7)+.74*(.37-abs(noise(q/6.97)))
    amount=.446*radius+.172*ell+.382*facet
    amount+=macro+.874*height
    amount-=.37*np.exp(-1.41*gap)
    # Break the largest planes with offset spalls. A chipped rim catches
    # direct sunlight above a shallow, broken depression.
    for j in range(12):
        hit=rng.integers(len(z))
        r=rng.uniform(1.8,6.47)
        delta=z-z[hit]
        delta[:,1]=.86*delta[:,1]+.177*delta[:,0]
        x=np.linalg.norm(delta,axis=1)/r
        w=1+.094*noise(q/2.6) if j<8 else 1.
        x=x*w
        amount+=r*(.052*np.exp(-((x-1.02)/.15)**2)-(.178+.046*(j%3))*np.maximum(0.,1.-x*x)**1.4)
    assert amount.min()>4.
    return u*amount[:,None]

def mesh(source):
    p,tex,f,n,k=data(source)
    unique,weld=np.unique(p,axis=0,return_inverse=True)
    assert len(unique)==40962
    pos=relief(unique)
    # Centre of volume from the signed tetrahedra. It is the pivot for spin.
    a,b,c=pos[weld[f]].transpose(1,0,2)
    face=np.cross(b-a,c-a)
    vol=np.einsum('ij,ij->i',face,a)
    assert vol.min()>0.
    center=((a+b+c)*vol[:,None]).sum(0)/vol.sum()*.25
    pos-=center
    # Match the original conservative bounds at every orientation.
    pos*=19.25/np.max(np.abs(pos))
    # Accumulate a welded normal across the material boundary, but keep
    # the tangent separate on each chart to respect the baked normal maps.
    N=np.zeros_like(pos)
    fn=unit(face)*np.sqrt(np.linalg.norm(face,axis=1))[:,None]
    for j in range(3):
        np.add.at(N,weld[f[:,j]],fn)
    nor=unit(N)[weld]
    e=tex[f[:,1]]-tex[f[:,0]]
    g=tex[f[:,2]]-tex[f[:,0]]
    det=e[:,0]*g[:,1]-e[:,1]*g[:,0]
    assert np.min(abs(det))>1.e-10
    du=unit(((b-a)*g[:,1:2]-(c-a)*e[:,1:2])*np.sign(det)[:,None])
    dv=unit(((c-a)*e[:,0:1]-(b-a)*g[:,0:1])*np.sign(det)[:,None])
    T=np.zeros_like(nor);B=np.zeros_like(nor)
    for j in range(3):
        np.add.at(T,f[:,j],du)
        np.add.at(B,f[:,j],dv)
    # Separate the normals on either side of a sharp ridge. Two normal
    # islands at most per vertex so that the 16-bit index buffer stays valid.
    inds=f.ravel()
    normal=unit(fn).repeat(3,axis=0)
    angle=np.einsum('ij,ij->i',normal,nor[inds])
    first=np.lexsort((angle,inds))
    best=first[np.r_[True,np.diff(inds[first])>0]]
    assert len(best)==len(p)
    separate=angle[best]<np.cos(np.radians(29))
    if separate.sum()>21000:
        separate[:]=False
        separate[np.argsort(angle[best],kind='stable')[:21000]]=True
    d1=normal[best]-nor
    side=(np.einsum('ij,ij->i',normal-nor[inds],d1[inds])>.0)&separate[inds]
    labels=inds*2+side.astype('i4')
    live,remap=np.unique(labels,return_inverse=True)
    idx=live//2
    n=int(np.sum(idx<n))
    islands=np.zeros((len(idx),3))
    np.add.at(islands,remap,fn.repeat(3,axis=0))
    nor=unit(np.where(separate[idx,None],.86*unit(islands)+.14*nor[idx],nor[idx]))
    weld=weld[idx]
    T=T[idx];B=B[idx];tex=tex[idx]
    f=remap.reshape(-1,3)
    T=unit(T-nor*np.sum(T*nor,axis=1,keepdims=True))
    # glTF to the UE left-handed coordinate frame.
    xyz=pos[weld][:,[0,2,1]]
    tg=np.ones((len(xyz),8))
    tg[:,:3]=T[:,[0,2,1]]
    tg[:,4:7]=nor[:,[0,2,1]]
    tg[:,7]=np.where((np.cross(nor,T)*B).sum(1)>0.,-1.,1.)
    assert np.linalg.norm(T,axis=1).min()>.999 and np.isfinite(tg).all()
    return xyz,tg,tex,f,n,k

def arrival(b,source):
    _,_,bo,total,_,_,entry=next(r for r in exports(b,names(b)) if r[1]=='frag_hero')
    assert bo+total==len(b)
    a=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    ids=np.flatnonzero((a[:-12]==12)&(a[4:-8]==1500)&(a[8:-4]==12)&(a[12:]==1500))
    assert len(ids)==1
    start=int(ids[0]);section=start-158
    assert a[section]==2 and a[section+12]==1207 and a[section+52]==1427
    u=start+16+1500*12;ix=u+26+8*1500+8+4*1500
    count=int(a[ix+18]);end=ix+22+count
    assert count==2634*6 and a[end+88]==1500*24+count
    p,t,uv,f,n,k=mesh(source)
    assert f[:k].max()<n and f[k:].min()>=n and f.max()<len(p)<65535
    out=bytearray(b[:start])
    pack_into('<4I',out,section+8,0,k,0,n-1)
    pack_into('<4I',out,section+48,k*3,len(f)-k,n,len(p)-1)
    N=len(p)
    out+=pack('<4I',12,N,12,N)+(p*100.).astype('<f4').tobytes()
    out+=b[u:u+6]+pack('<5I',N,0,0,8,N)+np.rint(t*127.).astype('i1').tobytes()
    out+=pack('<2I',4,N)+uv.astype('<f2').tobytes()
    out+=b[ix:ix+18]+pack('<I',len(f)*6)+f.astype('<u2').tobytes()
    out+=b[end:end+88]+pack('<I',24*N+len(f)*6)+b[end+92:]
    pack_into('<Q',out,entry+8,len(out)-bo)
    assert len(out)==len(b)+(N-1500)*24+(len(f)-2634)*6
    print('Arrival',N,'vertices,',len(f),'triangles, spans in m',np.round(np.ptp(p,axis=0),2))
    return bytes(out)
