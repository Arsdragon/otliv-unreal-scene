"""Read the little-endian UE 5.8 Zen name batch and object export table."""
from struct import unpack_from as u
def names(b):
 count,size=u('<II',b,60)
 p=60+16+count*8
 lengths=u('>'+str(count)+'H',b,p)
 p+=2*count
 out=[]
 for n in lengths:
    assert n<32768
    out.append(b[p:p+n].decode())
    p+=n
 return out
def exports(b,ns):
 h=u('<15I',b)
 start,end=h[8],h[9]
 assert not (end-start)%72
 for i,off in enumerate(range(start,end,72)):
    rel,size,k,no,parent,cls=u('<QQIIQQ',b,off)
    assert 0<=k<len(ns)
    yield i,ns[k]+(('_'+str(no-1)) if no else ''),h[1]+rel,size,parent,cls,off
