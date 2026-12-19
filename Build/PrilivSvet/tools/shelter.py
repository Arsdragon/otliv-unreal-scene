"""Project the prebaked hemisphere visibility into the UE material masks."""
import numpy as np
from scipy.ndimage import distance_transform_edt
from ispc_texcomp import compress_blocks_bc1, RGBASurface
from texture2ddecoder import decode_bc1
from pathlib import Path
from arrival import mesh
import skyline
from suit import rebuild
ROOT=Path(__file__).resolve().parents[1]/'Models'

def project(f,uv,visibility):
    w=2048
    out=np.full((w,w),-1.,np.float32)
    chart=uv.astype(np.float16).astype(np.float32)*w-.5
    for start in range(0,len(f),1256):
        tri=f[start:start+1256]
        pos=chart[tri]
        v=visibility[tri]
        a,b,c=pos.transpose(1,0,2)
        u=b-a;t=c-a
        det=u[:,0]*t[:,1]-u[:,1]*t[:,0]
        lo=np.clip(np.floor(pos.min(1)).astype(int),0,w-1)
        hi=np.clip(np.ceil(pos.max(1)).astype(int),0,w-1)
        width,height=(hi-lo+1).T
        count=width*height
        ids=np.repeat(np.arange(len(tri)),count)
        j=np.arange(len(ids))-np.repeat(np.cumsum(count)-count,count)
        x=lo[ids,0]+j%width[ids]
        y=lo[ids,1]+j//width[ids]
        dx=x-a[ids,0];dy=y-a[ids,1]
        z=det[ids]
        good=abs(z)>1.e-8
        z=np.where(good,z,1.)
        i=(dx*t[ids,1]-dy*t[ids,0])/z
        k=(dy*u[ids,0]-dx*u[ids,1])/z
        inside=np.flatnonzero((i>=-1.e-6)&(k>=-1.e-6)&(i+k<=1.000001)&good)
        v0,v1,v2=v[ids[inside]].T
        out[y[inside],x[inside]]=v0+i[inside]*(v1-v0)+k[inside]*(v2-v0)
    # Maintain continuous illumination at the chart edges when filtering.
    mask=out<0
    assert mask.mean()<.92
    dist,idx=distance_transform_edt(mask,return_indices=True)
    fill=mask&(dist<13.)
    y,x=idx
    out[fill]=out[y[fill],x[fill]]
    out[out<0]=1.
    return np.clip(out,0.,1.)

def bake(buf,v,rock):
    assert len(buf)==2793472
    raw=bytearray()
    for n in (2048,1024,512,256,128):
        nb=n*n//2
        block=buf[len(raw):len(raw)+nb]
        # The UE texture is a linear, packed occlusion/roughness/metallic
        # mask. Reuse the original roughness and metallic classes unchanged.
        decoded=np.frombuffer(decode_bc1(block,n,n),np.uint8).reshape(n,n,4)
        q=np.empty_like(decoded)
        q[:,:,3]=255
        q[:,:,1]=decoded[:,:,1]
        q[:,:,2]=decoded[:,:,0]
        if rock:occlusion=np.clip(.058+.95*v**2.05,0.,1.)
        else:occlusion=np.clip(.235+.775*v**1.48,0.,1.)
        q[:,:,0]=np.rint(occlusion*decoded[:,:,2]).astype(np.uint8)
        raw+=compress_blocks_bc1(RGBASurface(q.tobytes(),n,n))[:nb]
        v=v.reshape(n//2,2,n//2,2).mean((1,3))
    assert len(raw)==len(buf)
    return bytes(raw)

def ambient(assets):
    out={}
    with np.load(ROOT/'light.npz') as z:
        p,t,u,f,n,k=mesh(ROOT/'export/moon_frag_hero')
        assert len(z['hero'])==len(p)
        depth=skyline.tile(p,u,f)
        for letter,tri in zip('AB',(f[:k],f[k:])):
            key='T_MoonFragHero'+letter+'_ORM.ubulk'
            vis=project(tri,u,z['hero'].astype('f')/255.)
            out[key]=skyline.insert(bake((assets/key).read_bytes(),vis,True),depth)
        for code in ('GL','GR','HL','HR','FL','FR'):
            name,p,t,u,f,base=rebuild(code,report=True)
            assert len(p)==len(z[code])
            type_={'G':'Glove','H':'GloveFree','F':'Forearm'}[code[0]]
            key='T_Suit'+type_+code[1]+'_ORM.ubulk'
            # The extra straps sample existing materials. Project the
            # shadow of the straps on the underlying cloth only.
            vis=project(f[:base],u,z[code].astype('f')/255.)
            out[key]=bake((assets/key).read_bytes(),vis,False)
    return out
