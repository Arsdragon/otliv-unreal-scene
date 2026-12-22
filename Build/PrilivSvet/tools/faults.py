"""Procedural BC1 data for the three stress channels sampled by M_Moon.

Use the real shared rock edges as the primary fault set. Only use the
author's surface mask for subsidiary cracks off the cut, not for the
width of a through fracture. All distances wrap at longitude +/-180.
"""
from pathlib import Path
from struct import unpack_from
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from ispc_texcomp import compress_blocks_bc1, RGBASurface
W,H=4096,2048

def edges(m):
    lines=[];bodies=[]
    for i,k in enumerate(m['names']):
        v,f,slot=(m[k+'_'+c] for c in ('V','F','M'))
        t=f[slot==0]
        e=np.sort(np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),1)
        unique,n=np.unique(e,axis=0,return_counts=True)
        a=v[unique[n==1]]
        lines.append(a)
        bodies.extend([i]*len(a))
    from scipy.spatial import cKDTree
    lines=np.concatenate(lines)
    dist,idx=cKDTree(lines.mean(1)).query(lines.mean(1),k=2)
    assert dist[:,1].max()<1e-5
    i,j=idx.T
    joint=np.sort(np.array([np.array(bodies)[i],np.array(bodies)[j]]).T,1)
    keep=i<j
    return lines[keep].astype(float),joint[keep]

def project(a):
    width=np.linalg.norm(a[:,0]-a[:,1],axis=1)
    n=np.maximum(2,np.ceil(width*W/np.pi*1.5).astype(int))
    ids=np.arange(len(a)).repeat(n)
    u=((np.arange(sum(n))-np.repeat(np.cumsum(n)-n,n))+.5)/np.repeat(n,n)
    points=a[ids,0]+u[:,None]*(a[ids,1]-a[ids,0])
    points/=np.linalg.norm(points,axis=1,keepdims=True)
    x=(W*(np.arctan2(points[:,1],points[:,0])/(2*np.pi)+.5)).astype(int)%W
    y=np.clip((H*(.5-np.arcsin(points[:,2])/np.pi)).astype(int),0,H-1)
    return ids,x,y

def sample_seams(m):
    a,pair=edges(m)
    ids,x,y=project(a)
    layers=np.zeros((H,W),np.uint8)
    np.maximum.at(layers,(y,x),np.where(pair[ids,1]<3,2,1))
    return layers
def secondary(root,old):
    # Trace the physical lip of each new cut. A long edge on one piece
    # can face several smaller ones, so project both sides independently.
    import plates
    model=plates.split_surface(root)
    lines=[]
    for group in plates.GROUPS:
        for index in group:
            v,f,m,*_=plates.arrays(model,index)
            surface=f[m==0]
            e=np.stack([surface,np.roll(surface,-1,axis=1)],-1).reshape(-1,2)
            edge,k=np.unique(np.sort(e,axis=1),axis=0,return_counts=True)
            lines.append(v[edge[k==1]])
    _,x,y=project(np.concatenate(lines).astype(float))
    cuts=np.zeros_like(old,dtype=bool)
    cuts[y,x]=True
    cuts&=old>1.55
    assert np.count_nonzero(cuts)>9000
    return wrapdist(cuts)
def wrapdist(mask):
    a=np.concatenate([mask[:,-140:],mask,mask[:,:140]],1)
    return nd.distance_transform_edt(~a)[:,140:-140].astype('f')
def noise(rng,n):
    # Periodic value noise, the two horizontal edges coincide in longitude.
    a=rng.uniform(-1,1,size=(H//n,W//n)).astype('f')
    a=np.pad(a,((2,2),(2,2)),mode='wrap')
    z=nd.zoom(a,n,order=3,grid_mode=True,mode='grid-wrap')
    return z[2*n:-2*n,2*n:-2*n].copy()
def make_faults(root):
    rng=np.random.default_rng(70997)
    from crust import surface
    m=surface(root)
    seams=sample_seams(m)
    primary=wrapdist(seams==2)
    broken=wrapdist(seams==1)
    branch=np.asarray(Image.open(root/'T_MoonBreak_CrackMask.png').convert('L'))>8
    fine=wrapdist(branch & (np.minimum(primary,broken)>3.4))
    # Geodesic propagation from pressure concentrations on the leading
    # and trailing sides. Polar compression prevents long solid black caps.
    lon=((np.arange(W,dtype='f')+.5)/W-.5)*(2*np.pi)
    lat=(.5-(np.arange(H,dtype='f')+.5)/H)*np.pi
    cl=np.cos(lat)[:,None]
    z=np.sin(lat)[:,None]
    x=cl*np.cos(lon)[None,:]
    y=cl*np.sin(lon)[None,:]
    def wave(a,b,c):
        return np.arccos(np.clip(a*x+b*y+c*z,-1,1))
    order=np.minimum(wave(.9686,.2059,.1392)*.55, .065+wave(-.9707,.2287,.0736)*.61)
    del x,y,z
    broad=noise(rng,64)
    medium=noise(rng,16)
    grit=noise(rng,4)
    salt=rng.uniform(-1.,1.,(H,W)).astype('f')
    # Real cuts stay centred on the physical seam. Narrow side branches
    # show intermittently as crushed soil and dark fissures, never hot cores.
    mvar=np.clip(1+.33*broad+.24*medium+.16*grit+.09*salt,.45,1.58)
    order=np.clip(order+.13*broad+.11*medium+.07*grit+.021*salt,.03,1)
    d=np.minimum(primary/17,broken/11+.022)
    first=order**1.8*.16+.05*np.maximum(0,medium)
    r=np.clip((np.maximum(d-.045,0)*(.94+.06*cl))/mvar+first,0,1)
    g=np.clip((fine-.68)/5.8/mvar+.24+.29*order,0,1)
    cuts=np.minimum(primary,broken)
    g=np.minimum(g,np.clip(cuts/8/mvar,0,1))
    # The low half of green retains the fine pre-impact cracks. Only
    # the high half describes the second generation and can be lit by
    # the three contact waves. Leave a gap for BC1 quantisation.
    after=secondary(root,cuts)
    margin=after/(14.*np.clip(.8*mvar+.23,.64,1.52))
    g=np.where(margin<1.,1.-.466*margin,.455*g)
    b=np.clip(.87*order+.14*np.maximum(0,medium)+.075*grit+.11*(broken<primary),0,1)
    return np.stack([r,g,b],axis=-1)
def bake(data,root):
    a=make_faults(root)
    out=bytearray(data)
    pos=0x357
    for i in range(13):
        h,w=a.shape[:2]
        tw,th=max(4,w),max(4,h)
        rgba=np.zeros((th,tw,4),np.uint8)
        rgba[:,:,:3]=np.tile(np.clip(a*255+.5,0,255).astype(np.uint8),(th//h,tw//w,1))
        rgba[:,:,3]=255
        enc=compress_blocks_bc1(RGBASurface(rgba.tobytes(),tw,th))
        size=tw*th//2
        assert len(enc)>=size and unpack_from('<III',data,pos+size)==(w,h,1)
        out[pos:pos+size]=enc[:size]
        pos+=size+16
        if w>1:
            f=a.reshape(max(1,h//2),min(2,h),max(1,w//2),min(2,w),3)
            a=f.mean(axis=(1,3))
            # Preserve a sub-pixel gap if a mip straddles a boundary.
            if i<6:
                lo=f.min(axis=(1,3))
                hi=f[:,:,:,:,1].max(axis=(1,3))
                a[:,:,0]+=.23*(lo[:,:,0]-a[:,:,0])
                a[:,:,1]+=.29*(np.where(hi>.52,hi,lo[:,:,1])-a[:,:,1])
    assert len(data)==len(out)
    return out
if __name__=='__main__':
    Path('assets/faults.asset').write_bytes(bake(Path('assets/T_CrackMoon.uasset').read_bytes(),Path('stage/Models/export/moon_break')))
