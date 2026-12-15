"""Read the split IoStore back from disk. Validate all outgoing payloads.
The original partition is covered by SHA256 in BuildSvet. This also checks
that every untouched chunk still points to the same compressed blocks.
"""
from pathlib import Path
from struct import unpack_from
import sys,os
from blake3 import blake3
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools'))
from partition import DATA

class Toc:
    def __init__(self,p):
        b=self.b=p.read_bytes()
        assert b[:16]==b'-==--==--==--==-' and b[16]==8
        hs,n,bc,stride,met,mlen,bs,di,part=unpack_from('<9I',b,20)
        self.parts=part
        self.psize=unpack_from('<Q',b,88)[0]
        assert n==2378 and stride==12 and hs==144 and bs==65536
        self.bs=bs
        pos=hs+n*12
        self.start=pos+n*10+4*unpack_from('<I',b,84)[0]
        self.blocks=bc
        meta=self.start+bc*stride+met*mlen+di
        assert meta+24*n==len(b)
        self.chunks={}
        for i in range(n):
            cid=b[hs+i*12:hs+(i+1)*12].hex()
            off=pos+10*i
            start=int.from_bytes(b[off:off+5],'big')
            size=int.from_bytes(b[off+5:off+10],'big')
            digest=b[meta+i*24:meta+i*24+20].hex()
            self.chunks[cid]=(start,size,digest)
        assert len(self.chunks)==n
    def block(self,i):
        assert 0<=i<self.blocks
        off=self.start+12*i
        return self.b[off:off+12]
def verify(original,out):
    old=Toc(original/'Scenes-Windows.utoc')
    tt=Toc(out/'Scenes-Windows.utoc')
    assert old.parts==1 and tt.parts==2 and tt.psize==512*1024*1024
    data=(out/'Scenes-Windows_s1.ucas').read_bytes()
    assert tt.chunks.keys()==old.chunks.keys()
    names={cid:name for name,(cid,h) in DATA.items()}
    assert len(names)==len(DATA)
    checked=0;untouched=0
    spans=[]
    for cid,(start,size,want) in tt.chunks.items():
        blocks=range(start//tt.bs,(start+size+tt.bs-1)//tt.bs)
        if cid not in names:
            assert old.chunks[cid]==(start,size,want)
            assert all(old.block(i)==tt.block(i) for i in blocks)
            untouched+=1
            continue
        assert start%tt.bs==0 and size>0
        body=bytearray()
        for j in blocks:
            b=tt.block(j)
            pos=int.from_bytes(b[:5],'little')-tt.psize
            n=int.from_bytes(b[5:8],'little')
            assert n==int.from_bytes(b[8:11],'little') and b[11]==0
            assert pos>=0 and pos%16==0 and pos+n<=len(data)
            assert n==min(tt.bs,size-len(body))
            body+=data[pos:pos+n]
            spans.append((pos,(pos+n+15)&~15))
        assert len(body)==size and blake3(body).digest(length=20).hex()==want,names[cid]
        checked+=1
    spans.sort()
    assert spans[0][0]==0 and spans[-1][1]==len(data)
    assert all(a[1]==b[0] for a,b in zip(spans,spans[1:]))
    assert checked==len(DATA) and checked+untouched==2378
    print('Verified',checked,'updated chunks with BLAKE3 and',untouched,'original records')
if __name__=='__main__':
    verify(*(Path(s) for s in sys.argv[1:3]))
