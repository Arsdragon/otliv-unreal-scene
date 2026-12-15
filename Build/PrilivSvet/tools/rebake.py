"""Recompute diffuse hemisphere visibility. Optional: prebaked samples included."""
import numpy as np
import ctypes as C
from pathlib import Path
from arrival import mesh
from suit import rebuild
import sys
ROOT=Path(__file__).resolve().parents[1]/'Models'

def trace(lib,pos,nor,indices,count,reach,epsilon):
    stream=[np.ascontiguousarray(arr,dtype=dt) for arr,dt in zip([pos,nor,indices],['f4','f4','i4'])]
    out=np.zeros(len(pos),'f4')
    fn=lib.visibility
    fn.restype=C.c_int
    fn.argtypes=[C.c_void_p]*3+[C.c_int]*3+[C.c_float]*2+[C.c_void_p]
    assert 0<=indices.min() and indices.max()<len(pos)
    status=fn(*(v.ctypes.data for v in stream),len(pos),len(indices),count,reach,epsilon,out.ctypes.data)
    assert status==0 and (out>=0).all() and (out<=1).all()
    return out
def run(path):
    library=C.CDLL(str(path.resolve()))
    lookup={}
    p,t,u,f,n,k=mesh(ROOT/'export/moon_frag_hero')
    # Reuse identical points across texture seams, preserving hard edges.
    vt,back=np.unique(np.round(np.hstack([p,t[:,4:7]]),6),axis=0,return_inverse=True)
    result=trace(library,vt[:,:3],vt[:,3:6],back[f],384,18.,.021)[back]
    print('hero',len(result),np.percentile(result,[1,15,50,90]),flush=True)
    lookup['hero']=np.rint(255*result).astype('u1')
    for code in ('GL','GR','HL','HR','FL','FR'):
        name,p,t,u,f,base=rebuild(code,report=True)
        vt,back=np.unique(np.hstack([p,t[:,4:7]]),axis=0,return_inverse=True)
        result=trace(library,vt[:,:3],vt[:,3:6],back[f],192,7.,.008)[back]
        lookup[code]=np.rint(255*result).astype('u1')
        print(name,len(p),len(vt),base,np.percentile(result,[1,15,50,90]),flush=True)
    np.savez_compressed(ROOT/'light.npz',**lookup)
if __name__=='__main__':
    run(Path(sys.argv[1]))
