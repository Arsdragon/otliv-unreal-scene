"""Radial depth for the final fragment in metres, in an octahedral chart.

The mesh is star-shaped from its pivot. Trace from there through the
closed, displaced triangle set. Store the result in an unused 512x512
area of each material's 2K ORM mask. No new texture bindings or runtime
geometry queries. Do not change the blocks used by the regular UVs.
"""
import numpy as np
from scipy.spatial import cKDTree
from ispc_texcomp import compress_blocks_bc1, RGBASurface
from texture2ddecoder import decode_bc1

SIZE=512
START=1472
R0=9.0
SPAN=11.0

def unit(x):
    return x/np.linalg.norm(x,axis=-1,keepdims=True)

def chart(n):
    j,i=np.indices((n,n))
    x=(i+.5)*(2./n)-1.
    y=(j+.5)*(2./n)-1.
    z=1.-abs(x)-abs(y)
    a=np.sign(x)*np.where(z<0.,1.-abs(y),abs(x))
    b=np.sign(y)*np.where(z<0.,1.-abs(x),abs(y))
    return unit(np.stack((a,b,z),axis=2).reshape(-1,3))

def trace(p,faces,rays):
    a,b,c=p[faces].transpose(1,0,2)
    tree=cKDTree(unit(a+b+c))
    side=np.stack([np.cross(b,c),np.cross(c,a),np.cross(a,b)],axis=1)
    plane=side.sum(axis=1)
    h=np.einsum('ij,ij->i',plane,a)
    assert np.all(h<0.) or np.all(h>0.)
    side*=np.sign(h[0])
    depth=np.zeros(len(rays))
    for n in (8,48,256):
        missing=np.flatnonzero(depth==0.)
        if not len(missing):break
        for start in range(0,len(missing),8192):
            ids=missing[start:start+8192]
            d=rays[ids]
            ix=tree.query(d,k=n)[1]
            s=np.einsum('ijkl,il->ijk',side[ix],d)
            valid=np.min(s,axis=2)>=-1.e-10
            rows=np.flatnonzero(valid.any(axis=1))
            hit=ix[rows,valid[rows].argmax(axis=1)]
            dot=np.einsum('ij,ij->i',plane[hit],d[rows])
            depth[ids[rows]]=h[hit]/dot
    assert depth.min()>R0 and depth.max()<R0+SPAN, (depth.min(),depth.max())
    return depth

def tile(p,uv,f):
    # No triangle's UV bounding box reaches this corner, even including
    # a generous gutter for block filtering at the lowest encoded mip.
    upper=uv.astype('f2').astype('f')[f].max(axis=1)
    assert (upper.min(axis=1)*2048).max()<START-64
    field=trace(p,f,chart(SIZE)).reshape(SIZE,SIZE)
    layers=[]
    for w in (SIZE,SIZE//2,SIZE//4,SIZE//8,SIZE//16):
        value=np.rint((field-R0)*(255./SPAN)).astype('u1')
        pixels=np.repeat(value[:,:,None],4,axis=2)
        pixels[:,:,3]=255
        binary=compress_blocks_bc1(RGBASurface(pixels.tobytes(),w,w))[:w*w//2]
        if w==SIZE:
            rgb=np.frombuffer(decode_bc1(binary,w,w),np.uint8).reshape(w,w,4)[:,:,:3]
            err=abs(R0+SPAN*rgb.mean(axis=2)/255.-field)
            rms=np.sqrt(np.mean(err*err))
            print('Final fragment, radial map (m)',field.min().round(2),
                  field.max().round(2),'BC1 RMS',round(rms,3))
            assert rms<.14 and np.percentile(err,99.9)<.51
        layers.append(binary)
        field=field.reshape(w//2,2,w//2,2).mean(axis=(1,3))
    return layers

def insert(buf,layers):
    out=bytearray(buf)
    offset=0
    for level,block in enumerate(layers):
        width=2048>>level
        x=START>>level
        w=SIZE>>level
        assert (x|w)%4==0 and x+w<width
        assert len(block)==w*w//2
        for j in range(w//4):
            a=offset+((x//4+j)*width+x)*2
            out[a:a+w*2]=block[2*j*w:2*(j+1)*w]
        offset+=width*width//2
    assert len(out)==offset==len(buf)
    return bytes(out)
