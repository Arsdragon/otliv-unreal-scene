"""Modify the release's scalar material controls and the two halo volumes."""
from struct import pack,unpack_from
from zen import names,exports

def single(src,old,new,n=1):
    assert len(old)==len(new) and src.count(old)==n,(old,src.count(old),n)
    return src.replace(old,new)

def tune(assets,level):
    # The limb fades analytically with altitude. Give that function enough
    # geometry to reach sub-visible luminance before the outer polygon edge.
    for a,b in [(1.12,1.332),(6371.*1.02,6371.*1.045)]:
        level=single(level,pack('<3d',a,a,a),pack('<3d',b,b,b))
    row=next(r for r in exports(level,names(level)) if r[1]=='PostProcessVolume_0')
    i,z=row[2:4]
    part=single(level[i:i+z],pack('<f',.55),pack('<f',.395))
    level=level[:i]+part+level[i+z:]
    out={'L_Priliv.umap':level}
    for stem in ['M_Moon','M_MoonOuter','M_FragD']:
        k=stem+'.uasset'
        m=(assets/k).read_bytes()
        if stem=='M_FragD':
            m=single(m,pack('<f',42.7),pack('<f',33.1),2)
            m=single(m,pack('<f',1.),pack('<f',1.38),2)
        else:m=single(m,pack('<f',1.5),pack('<f',1.06),2)
        out[k]=m
    return out
