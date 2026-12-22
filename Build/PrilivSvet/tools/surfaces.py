"""Rebuild the DirectX 11 static mesh render sections from the author's NPZ.

Keep the actor, package, mobility and pivots in v1.0-scene2. Rebuild the
non-Nanite LOD, the two visual sections and the corresponding render bounds.
The timeline computes contacts with the new visual mesh offline.
"""
from struct import pack_into as put,unpack_from as get,pack
from pathlib import Path
import json
import numpy as np
from zen import names,exports
from regolith import unit

def restore(archive,stem,b):
    ns=names(b)
    _,_,bo,total,_,_,export=next(r for r in exports(b,ns) if r[1]==stem)
    assert bo+total==len(b) and ns[get('<I',b,bo+15)[0]]=='moon_surf'
    a=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    # A matching 12-byte position stride and item count in the stream header.
    ids=np.flatnonzero((a[:-12]==12)&(a[4:-8]>5)&(a[4:-8]<150000)&(a[8:-4]==12)&(a[12:]==a[4:-8]))
    assert len(ids)==1
    begin=int(ids[0]);oldn=int(a[begin+4]);section=begin-158
    assert section>bo and a[section]==2 and a[section+4]==0 and a[section+44]==1
    u=begin+16+oldn*12
    uv=u+26+8*oldn
    indices=uv+8+4*oldn
    size=int(a[indices+18])
    end=indices+22+size
    assert (a[u+6],a[u+18],a[u+22],a[uv],a[uv+4])==(oldn,8,oldn,4,oldn)
    assert b[indices:indices+18]==bytes.fromhex('050000000000000000000000000001000000')
    assert int(a[end+88])==size+24*oldn
    # FBX / NPZ: Blender axes, positive latitude V. The game looks along X,
    # positive Y to the right. Reflect Y, invert V. UE expects clockwise winding.
    points,faces,mtls,normals,uvs=(archive[stem+'_'+k] for k in ('V','F','M','N','UV'))
    src_count=len(faces)
    out=bytearray(b[:begin])
    P=[];T=[];U=[];I=[];n=0
    for k in range(2):
        mask=mtls==k
        f=faces[mask].reshape(-1)
        vectors=normals[mask].reshape(-1,3)
        tex=uvs[mask].reshape(-1,2)
        keys=np.column_stack((f,vectors,tex))
        _,keep,inv=np.unique(keys,axis=0,return_index=True,return_inverse=True)
        ix=inv.ravel().reshape(-1,3)+n
        pos=points[f[keep]]*np.array([5000.,-5000.,5000.])
        nr=unit(vectors[keep]*[1.,-1.,1.])
        tex=tex[keep].copy();tex[:,1]=1.-tex[:,1]
        # Analytic longitude tangent at the surface, projected onto
        # the tangent plane to preserve the source's normal map.
        if k==0:
            lng=(tex[:,0]-.5)*2*np.pi
            tangent=np.column_stack((-np.sin(lng),-np.cos(lng),np.zeros_like(lng)))
        else:
            tangent=np.cross(nr,(.001,.013,1.0))
        tangent=unit(tangent-(tangent*nr).sum(1,keepdims=True)*nr)
        tangent4=np.ones((len(pos),8))
        tangent4[:,:3]=tangent;tangent4[:,4:7]=nr
        if k==1:tangent4[:,7]=-1.
        assert np.isfinite(tangent4).all() and np.isfinite(tex).all()
        # Validate triangulation orientation even on the handedness change.
        e0,e1,e2=pos[ix-n].transpose(1,0,2)
        h=(np.cross(e1-e0,e2-e0)*nr[ix[:,0]-n]).sum(1)
        assert np.mean(h<0)>.84,(stem,k,np.mean(h<0))
        put('<4I',out,section+8+40*k,len(I[0])//2 if k else 0,len(ix),n,n+len(pos)-1)
        n+=len(pos)
        assert n<65535 and ix.max()<n
        P.append(pos.astype('<f4').tobytes())
        T.append(np.rint(tangent4*127.).astype('i1').tobytes())
        U.append(tex.astype('<f2').tobytes())
        I.append(ix.astype('<u2').tobytes())
    out+=pack('<4I',12,n,12,n)+b''.join(P)
    out+=b[u:u+6]+pack('<5I',n,0,0,8,n)+b''.join(T)
    out+=pack('<2I',4,n)+b''.join(U)
    out+=b[indices:indices+18]+pack('<I',src_count*6)+b''.join(I)
    out+=b[end:end+88]+pack('<I',24*n+src_count*6)+b[end+92:]
    put('<Q',out,export+8,len(out)-bo)
    # Replace the original small-chip visual bounds. Each new fracture
    # occupies a different part of the lunar volume and can now tumble.
    p=points.astype(float)*[5000.,-5000.,5000.]
    lo,hi=p.min(0)-.3,p.max(0)+.3
    mid,span=(hi+lo)*.5,(hi-lo)*.5
    for off in (begin-258,begin-74,len(out)-211):
        radius=get('<d',out,off+48)[0]
        assert 1.<radius<12000.,(stem,off,radius)
        put('<7d',out,off,*mid,*span,np.linalg.norm(span))
    assert len(out)-len(b)==24*(n-oldn)+src_count*6-size
    return bytes(out),size//6,src_count

def all_meshes(folder,source):
    from plates import split_surface
    m=split_surface(source)
    data={}
    original=0;after=0
    for name in m['names'].tolist():
        p=name+'.uasset'
        data[p],a,b=restore(m,name,(folder/p).read_bytes())
        original+=a;after+=b
    print('Mesh sections:',len(data),'triangles before:',original,'after:',after)
    return data
if __name__=='__main__':
    all_meshes(Path('assets'),Path('stage/Models/export/moon_break'))
