"""A supplemental data partition for the public v1.0-scene2 Windows container.
The IDs, format, sizes and hashes below are specific to this release. Retain
the first .ucas. The second partition is all uncompressed, 16-byte aligned.
"""
from pathlib import Path
from struct import pack_into,unpack_from
import json,os
from blake3 import blake3
DATA={
 'SM_Plume.uasset':('f3447d0cb55bd2de00000001','13c47ca215f1688d63b2b27d03c7b9e91f235ab6'),
 'frag_hero.uasset':('b67a52dccef6e38200000001','5bd5d323d8249569e0eac433877db77e7e9e34d4'),
 'SM_FragHuge1.uasset':('b73cebc8f21a6e5c00000001','71bba15f7deeba372fd239bfa197bb2da8c21c44'),
 'SM_FragHuge2.uasset':('1f38f0801829702200000001','bf35c979b1c0f53ecea6003b5e9074c7590ed4fb'),
 'SM_Ball.uasset':('b3f3f7692808df2600000001','c1fd5e4da165813ddec111658d6a2cb7cc42a2b2'),
 'L_Priliv.umap':('6e31897c2fd341b700000001','7b661018ede37d5821e774feaec67b3464a82d00'),
 'T_CrackMoon.uasset':('9fe0566dbb7bf53500000001','df6d188d313e4769b6271d1855dd7e510c9bbf1c'),
 'M_DustCloud.uasset':('64f80449bb2fe7d300000001','ef9cc220e07f99768db39f37135b79a669cb3a84'),
}
DATA.update(json.loads(Path(__file__).with_name('mesh_ids.json').read_text(encoding='utf-8')))
DATA.update(json.loads(Path(__file__).with_name('more_ids.json').read_text(encoding='utf-8')))
from materials import INPUTS
DATA.update(INPUTS)

def offset(t,i):
    return int.from_bytes(t[i:i+5],'big')
def pack(basedir,outdir,replace):
    basedir=Path(basedir);outdir=Path(outdir)
    outdir.mkdir(parents=True,exist_ok=True)
    base=basedir/'Scenes-Windows.utoc'
    cas=basedir/'Scenes-Windows.ucas'
    t=bytearray(base.read_bytes())
    assert t[:16]==b'-==--==--==--==-' and t[16]==8
    hs,n,bc,stride,met,metlen,bs,di,part=unpack_from('<9I',t,20)
    assert (n,bc,hs,stride,bs,part)==(2378,19628,144,12,65536,1)
    psize=512*1024*1024
    assert cas.stat().st_size==430572368<psize
    pack_into('<I',t,52,2)
    pack_into('<Q',t,88,psize)
    seeds=unpack_from('<I',t,84)[0]
    a=hs+n*22+4*seeds
    m=a+bc*stride+met*metlen+di
    assert len(t)==m+24*n
    s=bytearray()
    # Append virtual, uncompressed blocks for the extended LOD sections.
    # Never write over a neighbouring asset in the original partition.
    more=sum((len(buf)+bs-1)//bs for key,buf in replace.items() if key.startswith(("ScenePS_","SM_Plume","moon_","SM_FragHuge","L_Priliv","frag_hero","sf_","rb_")))
    at=a+bc*stride
    t[at:at]=bytes(more*stride)
    m+=more*stride
    pack_into('<I',t,28,bc+more)
    new_block=bc
    for name,b in sorted(replace.items()):
        assert name in DATA
        cid,oldhash=DATA[name]
        i=next(i for i in range(n) if t[hs+i*12:hs+i*12+12]==bytes.fromhex(cid))
        pos=hs+12*n+i*10
        begin,oldsize=offset(t,pos),offset(t,pos+5)
        assert not begin%bs
        if name.startswith(("ScenePS_","SM_Plume","moon_","SM_FragHuge","L_Priliv","frag_hero","sf_","rb_")):
            begin=new_block*bs
            new_block+=(len(b)+bs-1)//bs
            t[pos:pos+5]=begin.to_bytes(5,'big')
        else:
            assert (oldsize-1)//bs==(len(b)-1)//bs
        md=m+24*i
        assert t[md:md+20].hex()==oldhash
        t[md:md+20]=blake3(b).digest(length=20)
        t[md+20]&=0xfe
        t[pos+5:pos+10]=len(b).to_bytes(5,'big')
        for j in range(0,len(b),bs):
            blk=b[j:j+bs]
            p=a+((begin+j)//bs)*stride
            t[p:p+5]=(psize+len(s)).to_bytes(5,'little')
            t[p+5:p+12]=len(blk).to_bytes(3,'little')*2+b'\0'
            s.extend(blk)
            s.extend(bytes((-len(blk))%16))
        print(name,len(b),t[md:md+20].hex())
    assert len(s)<psize and new_block==bc+more
    for filename,buf in [('Scenes-Windows_s1.ucas',s),('Scenes-Windows.utoc',t)]:
        path=outdir/filename
        assert path.resolve()!=base.resolve()
        tmp=path.with_suffix('.new')
        tmp.write_bytes(buf)
        os.replace(tmp,path)
