"""Recover the two vertex sets used by arrival.py from the original glTF.
Only needed to verify surface.npz or to re-import an identical original.
"""
import hashlib,json,struct,sys
from pathlib import Path
import numpy as np
def extract(path,dest):
    b=path.read_bytes()
    assert b[:4]==b'glTF' and struct.unpack_from('<I',b,4)[0]==2
    blob=b'blob '+str(len(b)).encode()+b'\0'+b
    assert hashlib.sha1(blob).hexdigest()=='a0907363d2a1556594d865a0dfd0bfda8c6a9e11'
    size=struct.unpack_from('<I',b,12)[0]
    d=json.loads(b[20:20+size])
    def array(i):
        accessor=d['accessors'][i]
        v=d['bufferViews'][accessor['bufferView']]
        dtype={5126:'<f4',5123:'<u2'}[accessor['componentType']]
        r=np.frombuffer(b,dtype,count=v['byteLength']//np.dtype(dtype).itemsize,offset=28+size+v.get('byteOffset',0))
        return r.reshape(accessor['count'],-1)
    result={}
    for i in range(2):
        for off,key in enumerate(('P','N','UV','F')):
            src=array(i*4+off)
            result[key+str(i)]=src.reshape(-1,3) if key=='F' else src
    if dest.exists():
        with np.load(dest) as z:
            for k,v in result.items():np.testing.assert_array_equal(z[k],v)
        print('Vertex and UV sets verified')
    else:
        dest.parent.mkdir(exist_ok=True,parents=True)
        np.savez_compressed(dest,**result)
if __name__=='__main__':
    extract(Path(sys.argv[1]),Path(__file__).resolve().parents[1]/'Models/export/moon_frag_hero/surface.npz')
