"""Angular-size LODs and the secondary fracture bank in the DX11 path.
Weld matching positions for reduction and separate the UV charts again
after the edge collapses. The largest field keeps its original mesh.
"""
from struct import pack_into,pack
from scipy.spatial import cKDTree
from zen import exports,names
import numpy as np
import fast_simplification as qem

def compact(b,stem,target):
    bo,entry=next((r[2],r[-1]) for r in exports(b,names(b)) if r[1]==stem)
    a=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    ids=np.flatnonzero((a[:-12]==12)&(a[4:-8]>5)&(a[4:-8]<150000)&(a[8:-4]==12)&(a[12:]==a[4:-8]))
    assert len(ids)==1
    start=int(ids[0]);cnt=int(a[start+4]);section=start-118
    assert (a[section],a[section+8],a[section+12],a[section+20])==(1,0,1599,cnt-1)
    t=start+16+cnt*12
    uv=t+26+8*cnt
    ix=uv+8+4*cnt
    end=ix+22+1599*6
    assert a[ix+18]==1599*6 and a[end+76]==cnt*24+1599*6
    p=np.frombuffer(b,'<f4',3*cnt,start+16).reshape(-1,3)
    tan=np.frombuffer(b,'i1',8*cnt,t+26).reshape(-1,8)
    tex=np.frombuffer(b,'<f2',2*cnt,uv+8).reshape(-1,2)
    src=np.frombuffer(b,'<u2',1599*3,ix+22).reshape(-1,3)
    labels=np.arange(cnt)
    for i,j in sorted(cKDTree(p).query_pairs(.015)):
        labels[labels==labels[j]]=labels[i]
    unique,weld=np.unique(labels,return_inverse=True)
    pts=p[unique]
    faces=weld[src].astype('i4')
    assert len(np.unique(faces))==len(pts)
    _,_,history=qem.simplify(pts,faces,target_count=target,agg=7.,return_collapses=True)
    new,tri,back=qem.replay_simplification(pts,faces,history)
    live=back[faces]
    good=(live!=np.roll(live,1,axis=1)).all(axis=1)
    assert good.sum()==len(tri) and np.isfinite(new).all()
    # Preserve the authored normal basis and atlas coordinates on surviving faces.
    remap,inds=np.unique(src[good],return_inverse=True)
    pos=new[back[weld[remap]]]
    n=len(remap);k=len(tri)
    assert np.max(np.linalg.norm(pos,axis=1))<160
    out=bytearray(b[:start])
    pack_into('<III',out,section+12,k,0,n-1)
    out+=pack('<4I',12,n,12,n)+pos.astype('<f4').tobytes()
    out+=b[t:t+6]+pack('<5I',n,0,0,8,n)+tan[remap].tobytes()
    out+=pack('<2I',4,n)+tex[remap].tobytes()
    out+=b[ix:ix+18]+pack('<I',6*k)+inds.astype('<u2').tobytes()
    out+=b[end:end+76]+pack('<I',n*24+6*k)+b[end+80:]
    pack_into('<Q',out,entry+8,len(out)-bo)
    assert len(out)-len(b)==(k-1599)*6+(n-cnt)*24
    print(stem,'LOD:',cnt,'->',n,'vertices, 1599 ->',k,'triangles')
    return bytes(out)

def debris(assets):
    import aftermath
    result={aftermath.KEY:aftermath.bank((assets/aftermath.KEY).read_bytes())}
    for j,target in ((2,128),):
        stem='SM_FragHuge'+str(j)
        key=stem+'.uasset'
        result[key]=compact((assets/key).read_bytes(),stem,target)
    return result
if __name__=='__main__':
    from pathlib import Path
    debris(Path('assets'))
