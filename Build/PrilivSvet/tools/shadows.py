"""Optional atmospheric-approach meshes: rebake 5 x 10,242 samples with Embree 4."""
import sys
from pathlib import Path
import numpy as np
from rebake import trace,ROOT,C
from flystone import surface

def measure(library,assets):
    frame={}
    lib=C.CDLL(str(library.resolve()))
    for i in range(5):
        _,x,n,indices,weld,uv,f=surface((assets/('SM_Boulder%d.uasset'%i)).read_bytes(),i)
        v=trace(lib,x,n,indices,320,28.,.021)
        print(i,np.round(np.percentile(v,[0,20,50,90,100]),3),np.round(x.min(0),3),np.round(x.max(0),3))
        frame[str(i)]=np.rint(v*255).astype('u1')
    np.savez_compressed(ROOT/'shallow.npz',**frame)
if __name__=='__main__':measure(*(Path(arg) for arg in sys.argv[1:]))
