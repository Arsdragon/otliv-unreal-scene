import vents
import rail_mesh
import orbiter
from materials import install
from arrival import arrival
from ground import fields
from shelter import ambient
from optical import tune
from suit import hands
from relay import panel
from flystone import near
from pebbles import debris
from partition import pack
from tag import tag_dust
from spray import field,write_field
from faults import bake
from regolith import bake_dust
from surfaces import all_meshes
from struct import pack as fp
import json,sys
from pathlib import Path
import roche_orbit as o
def make(assets,base,publish,recalculate=True):
    read=lambda n:(assets/n).read_bytes()
    data=tag_dust(read('L_Priliv.umap'))
    motes,mats,params=field()
    vents.check(motes)
    data=write_field(data,mats,params)
    (o.HERE/'roche_dust.json').write_text(json.dumps(motes,indent=1)+'\n')
    mask=bake(read('T_CrackMoon.uasset'),o.GEOM) if recalculate else read('faults.asset')
    m=read('M_DustCloud.uasset')
    assert m.count(fp('<f',.065))==m.count(fp('<3f',.62,.50,.33))==2
    m=m.replace(fp('<f',.065),fp('<f',.036)).replace(fp('<3f',.62,.50,.33),fp('<3f',.46,.472,.485))
    pack(base,publish,{**install(assets),**all_meshes(assets,o.GEOM),**debris(assets),
        'frag_hero.uasset':arrival(read('frag_hero.uasset'),o.GEOM.parent/'moon_frag_hero'),
        **fields(assets),**hands(assets),**panel(assets),**near(assets),**ambient(assets),**tune(assets,data),
        rail_mesh.KEY:rail_mesh.rebuild(read(rail_mesh.KEY)),
        orbiter.KEY:orbiter.mesh(read(orbiter.KEY)),
        'SM_Ball.uasset':bake_dust(read('SM_Ball.uasset')),'M_DustCloud.uasset':m,'T_CrackMoon.uasset':mask})
if __name__=='__main__':
    make(*(Path(p) for p in sys.argv[1:4]),'--reuse' not in sys.argv[4:])
