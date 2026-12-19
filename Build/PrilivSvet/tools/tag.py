"""Build the dust, glow and ejecta groups with unique control tags.
The 56 StaticMeshActors and their materials already belong to the public map.
"""
from struct import pack,unpack_from,pack_into
import math
from zen import names,exports
def tag_dust(umap):
    ns=names(umap)
    records=list(exports(umap,ns))
    start=unpack_from('<I',umap,4)[0]
    out=bytearray(umap[:start])
    tag=ns.index('DustHost')
    d={}
    for i,n,o,size,parent,cls,idx in records:
        part=umap[o:o+size]
        if n.startswith('StaticMeshActor') and size==63 and part[24:28]==b'Dust':
            assert part[:4]==bytes.fromhex('00023c03') and part[30]==0
            j=int(part[28:30])
            assert 0<=j<56 and i not in d
            d[i]=j
    assert len(d)==56
    # Free FName suffixes make the daylight boundary, stellar sphere,
    # disk, glow and atmosphere follow the same moving reference frame.
    shells = {b'Earth\0':56, b'Atmosphere\0':57,
              b'SunDisc\0':58, b'SunGlow\0':59, b'Sky\0':60}
    orbital={}
    for i,n,o,size,parent,cls,idx in records:
        if n.startswith('StaticMeshActor') and umap[o:o+4]==bytes.fromhex('00023c03'):
            for label,k in shells.items():
                if umap[o+24:o+24+len(label)]==label: orbital[i]=k
    assert sorted(orbital.values())==list(range(56,61))
    comp={d[p]:i for i,n,_,size,p,_,_ in records if p in d and n.startswith('StaticMeshComponent')}
    assert len(comp)==56
    extra=0
    spheres=0
    ferries=0
    for i,n,o,size,parent,cls,idx in sorted(records,key=lambda r:r[2]):
        part=bytearray(umap[o:o+size])
        if i in d or i in orbital:
            j=d[i] if i in d else orbital[i]
            part=bytes.fromhex('00023c020303')+part[4:12]+pack('<III',1,tag,j+1)+part[12:]
            extra+=1
        if parent in d and n.startswith('StaticMeshComponent'):
            j=d[parent]
            assert size==136 and unpack_from('<iii',part,16)==(-183,1,-37)
            assert unpack_from('<i',part,39)[0]==623
            if j==46:
                # The impact shader integrates a single volume per ray.
                # A spherical proxy bounds the volume above the front.
                pack_into('<iii',part,16,-192,1,-49)
            elif j>=51:
                # One smooth core plus four clusters of tiny specular glints.
                pack_into('<iii',part,16,-192 if j==51 else -183,1,-53)
        elif n.startswith('StaticMeshComponent'):
            if size==112 and unpack_from('<iii',part,16)==(-193,1,-49):
                # Render the transit with a dedicated chart of the opaque
                # M_MoonOuter pass. The volume itself now uses DustHost_46.
                pack_into('<i',part,24,-45)
                ferries+=1
            # Both original spheres have exactly the same radius of 1 m.
            # Keep the sky, Sun and helmet sparks spherical, including the corona.
            off=part.find(pack('<ii',-183,1))
            if off>=0:
                assert unpack_from('<i',part,off+8)[0] in (-53,-52,-51,-50)
                pack_into('<i',part,off,-192)
                spheres+=1
        pack_into('<QQ',out,idx,len(out)-start,len(part))
        out.extend(part)
    assert ferries==1 and spheres==9 and extra==61 and len(out)==len(umap)+14*extra
    return out
