"""Compile-time installation of the scene's SM5 pixel shaders.

The renderer has no runtime file hook. The scene owns a UE 5.8 shader
library whose shader map identities and resource bindings are fixed at cook
time. Only rebuild explicitly identified groups. Preserve adjacency, all
binding data, vertex shaders, non-target passes and logical shader IDs.
"""
import base64,ctypes as ct,hashlib,json,os,struct,zlib
from pathlib import Path
from struct import pack_into,unpack_from

ROOT=Path(__file__).resolve().parents[1]/'Shaders'
HEADER='SceneMaterials.hdr'
# logical shader, unique local map, 64-bit shader key, group chunk, original BLAKE3
SHADERS={
 'Basalt':(466, 64, '1c8af56ca8b8e974', '6ce845843849d43c00000009', 'a47c4d2448bbe2c8106a4af03d9d63f1cca680ac'),
 'Ejecta':(744, 17, '8ed6cdb31c509ab9', 'eb0abf15fb6317a100000009', 'e16877e12e75f3b63550ef23c610f0886ad3d8b2'),
 'Mantle':(786, 97, 'aaa393c9b05e57c4', 'fe55157ea8883c9900000009', '1902b9f700a6f33acfffaa7133a587e6e2618f54'),
 'Impact':(50, 126, 'cfb4186f17bfd80c', '55dfeb2c17aa0ddd00000009', 'ace44facc4f3b8752d1a0fc317ec11c032d4f34b'),
 'Ocean':(1015, 96, '6817d7aac019c9f9', '25cd23372ee6f9e000000009', '9023dd326e429a62f67fc74f0f8a6105f5c1eb90'),
 'Lunar':(499, 29, '256d4df8bfbbba7d', '4e79eae09f563a3100000009', '55edf7c4148526106106814be7f70230f6de5192'),
 'Limb':(17,113,'9e1f018b33181804','b02387a693c4c05100000009','fc2e108eb898876f22f31e33abe8f66495ad8890'),
}
# The three passes that draw M_FragD share one source, one clock and a
# single group with Ejecta. The last field is the TUMBLE_PASS define.
VERTEX={
 'Tumble':(144, '62fb35ac36250b22', 0),
 'TumbleDepth':(788, '0b3039471d8a83c4', 1),
 'TumbleMotion':(7, '19eaf03961908601', 2),
}
INPUTS={HEADER:('f65a6cec2d9d706c00000008','4886004b433addb28dd1acb06fb8582f50ea1758')}
INPUTS.update({'ScenePS_'+name+'.group':v[-2:] for name,v in SHADERS.items()})

def validate(data,vertex=False):
    assert data[:4]==b'DXBC' and unpack_from('<I',data,24)[0]==len(data)
    chunks={}
    for i in range(unpack_from('<I',data,28)[0]):
        ix=unpack_from('<I',data,32+4*i)[0]
        size=unpack_from('<I',data,ix+4)[0]
        assert ix+8+size<=len(data)
        chunks[data[ix:ix+4]]=data[ix+8:ix+8+size]
    assert unpack_from('<I',chunks[b'SHEX'])[0]==(0x10050 if vertex else 0x50)
    assert b'ISGN' in chunks and b'OSGN' in chunks
    return chunks

def sha(data):
    return hashlib.sha256(data).hexdigest()

def source(name):
    if name in VERTEX:
        # As with fxc /D, the definition is applied before the file.
        define=('#define TUMBLE_PASS %d\n'%VERTEX[name][2]).encode('ascii')
        main=(ROOT/'Tumble.hlsl').read_bytes()
        table=(ROOT/'Returns.hlsl').read_bytes()
        return (define+main.replace(b'#include "Returns.hlsl"',table)).replace(b'\r\n',b'\n')
    return (ROOT/(name+'.hlsl')).read_bytes().replace(b'\r\n',b'\n')

def store(name,binary):
    """Import a fresh fxc output after editing a material. No SDK needed for normal builds."""
    assert name in SHADERS or name in VERTEX
    validate(binary,name in VERTEX)
    info={'source_sha256':sha(source(name)),'dxbc_sha256':sha(binary),
          'dxbc_zlib':base64.b64encode(zlib.compress(binary,9)).decode('ascii')}
    (ROOT/(name+'.json')).write_text(json.dumps(info,indent=1)+'\n',encoding='ascii',newline='\n')

def read(name):
    blob=json.loads((ROOT/(name+'.json')).read_text(encoding='ascii'))
    assert blob['source_sha256']==sha(source(name)), 'Recompile '+name+'.hlsl before packaging'
    binary=zlib.decompress(base64.b64decode(blob['dxbc_zlib'],validate=True))
    assert blob['dxbc_sha256']==sha(binary)
    validate(binary,name in VERTEX)
    return binary

def uncompress(raw,size):
    if len(raw)==size:return raw
    assert raw[0]==0x8c and len(raw)<size<4*1024*1024
    lib=os.environ.get('PRILIV_OODLE') or ('oo2core_9_win64.dll' if os.name=='nt' else 'liboo2corelinux64.so.9')
    decoder=ct.CDLL(lib).OodleLZ_Decompress
    Ptr,I,S=ct.c_void_p,ct.c_int,ct.c_ssize_t
    decoder.argtypes=[Ptr,S,Ptr,S,I,I,I,Ptr,S,Ptr,Ptr,Ptr,S,I]
    decoder.restype=S
    temp=ct.create_string_buffer(size+128)
    n=decoder(raw,len(raw),temp,size,1,0,0,None,0,None,None,None,0,3)
    assert n==size
    return temp.raw[:size]

def install(assets):
    buf=bytearray((assets/HEADER).read_bytes())
    assert unpack_from('<I',buf)[0]==1
    at=4
    def array(fmt):
        nonlocal at
        n=unpack_from('<I',buf,at)[0]
        start=at+4
        at=start+n*struct.calcsize('<'+fmt)
        return start,list(struct.iter_unpack('<'+fmt,buf[start:at]))
    _,mat_hash=array('8s')
    _,code_hash=array('8s')
    _,gids=array('12s')
    _,maps=array('II')
    table,entries=array('Q')
    lookup,groups=array('IIII')
    _,indices=array('I')
    assert at==len(buf) and (len(mat_hash),len(code_hash),len(gids))==(144,1038,217)
    def info(i):
        val=entries[i][0]
        return val&15,(val>>4)&0x3fffffff,val>>34
    done=set()
    output={}
    for name,(target,mat,signature,cid,_) in SHADERS.items():
        key='ScenePS_'+name+'.group'
        stage,g,off=info(target)
        assert stage==3 and code_hash[target][0].hex()==signature
        assert [m for m,(a,n) in enumerate(maps) if (target,) in indices[a:a+n]]==[mat]
        assert gids[g][0].hex()==cid and g not in done
        programs={target:name}
        if name=='Ejecta':
            for label,(index,digest,_) in VERTEX.items():
                assert info(index)[:2]==(0,g) and code_hash[index][0].hex()==digest
                assert [m for m,(a,n) in enumerate(maps) if (index,) in indices[a:a+n]]==[mat]
                programs[index]=label
        done.add(g)
        a,n,size,z=groups[g]
        packed=(assets/key).read_bytes()
        assert len(packed)==z
        data=uncompress(packed,size)
        order=sorted((info(i)[2],i) for (i,) in indices[a:a+n])
        assert (off,target) in order and order[0][0]==0
        order.append((size,-1))
        out=bytearray()
        for (start,i),(end,_) in zip(order,order[1:]):
            assert end>start and info(i)[1]==g
            part=data[start:end]
            if i in programs:
                label=programs.pop(i)
                vertex=label in VERTEX
                p=part.index(b'DXBC')
                q=p+unpack_from('<I',part,p+24)[0]
                old=validate(part[p:q],vertex)
                code=read(label)
                new=validate(code,vertex)
                # All inter-stage semantic names, indices and register layouts
                # must agree. The compiler may change the masks of read lanes.
                for which in (b'ISGN',b'OSGN'):
                    def layout(ch):
                        block=ch[which]
                        count=unpack_from('<I',block)[0]
                        for j in range(count):
                            string,*desc,lanes=unpack_from('<6I',block,8+24*j)
                            yield block[string:].split(b'\0',1)[0],desc,lanes&255
                    assert list(layout(old))==list(layout(new)),(label,which,list(layout(old)),list(layout(new)))
                part=part[:p]+code+part[q:]
            pack_into('<Q',buf,table+8*i,(len(out)<<34)|(entries[i][0]&0x3ffffffff))
            out+=part
        pack_into('<II',buf,lookup+16*g+8,len(out),len(out))
        assert not programs
        output[key]=bytes(out)
    output[HEADER]=bytes(buf)
    return output
if __name__=='__main__':
    import sys
    store(sys.argv[1],Path(sys.argv[2]).read_bytes())
