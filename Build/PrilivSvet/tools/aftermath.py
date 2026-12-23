"""Closed secondary fracture cells at individual terrain contacts.

The original level has only 36 independently keyed rigid actors. A single
mesh in the existing instanced field holds the *actual* children cut from
their geometry. At contact it takes the exact pose of each returning slab.
After that its pieces rotate about their own volume centres. Curved debris
paths use the same epoch as the 20 Hz actor table, including chapter jumps.
"""
from functools import lru_cache
from pathlib import Path
from struct import pack_into,pack,unpack_from
from typing import NamedTuple
import numpy as np
from scipy.spatial.transform import Rotation
if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Project/Scripts/scene2'))
import descent
import plates
import spall
import roche_orbit as orbit
from zen import names,exports

KEY='SM_FragHuge1.uasset'
ROOT=Path(__file__).resolve().parents[1]/'Shaders'
DRIFT=37.*np.array(descent.UP)

def unit(x):
    return x/np.maximum(1.e-20,np.linalg.norm(x,axis=-1,keepdims=True))

def drop(a):
    # Integrated vertical drop for the fast secondary ejecta. Start at
    # g=6.2 on the ground, taper acceleration during the outward flight.
    return 3.1*a*a/(1.+a/48.)

def parts(body,count,rng):
    if count==1:
        yield body
        return
    mesh=body.to_mesh64()
    x=mesh.vert_properties[:,:3]
    f=mesh.tri_verts
    a,b,c=x[f].transpose(1,0,2)
    w=(np.cross(a,b)*c).sum(1)
    mid=((a+b+c)*w[:,None]).sum(0)/(4*w.sum())
    moment=sum((p.T*w)@p for p in (a,b,c,a+b+c))/(20*w.sum())-np.outer(mid,mid)
    axis=np.linalg.eigh(moment)[1][:,-1]
    if axis[abs(axis).argmax()]<0.:axis=-axis
    left=count//2
    for attempt in range(10):
        n=unit(axis+rng.normal(0.,.31,3))
        offset=n@mid+np.ptp(x@n)*(.66*(.5-left/count)+rng.uniform(-.07,.07))
        first,last=body.split_by_plane(tuple(n),float(offset))
        if abs(first.volume()/body.volume()-left/count)>.135:continue
        assert abs(first.volume()+last.volume()-body.volume())<1.e-8
        yield from parts(first,left,rng)
        yield from parts(last,count-left,rng)
        return
    raise RuntimeError('Degenerate secondary cutting plane')

class Cell(NamedTuple):
    parent: int
    epoch: float
    cm: np.ndarray
    points: np.ndarray
    triangles: np.ndarray
    volume: float
    spin: np.ndarray

@lru_cache(None)
def split(index):
    t,normal,physical=spall.strike(index)
    cm,q=spall.pose(index,t)
    v,f=plates.arrays(plates.split_surface(orbit.GEOM),index)[:2]
    body=plates.solid(v,f,np.arange(len(f)))
    # A proper volume integral, not a mean of surface vertices: denser
    # craters on the exposed side should not displace the pivot.
    center=spall.shape(index)[0]
    transform=Rotation.from_quat(q).as_matrix().T
    rng=np.random.default_rng(157848+index)
    result=[]
    for i,s in enumerate(parts(body,5+index%4,rng)):
        sub=s.to_mesh64()
        x=sub.vert_properties[:,:3]
        f=np.array(sub.tri_verts,dtype=np.int32)
        c,mass=plates.centroid(x,f)
        world=(c*[1.,-1.,1.]*orbit.RM-center)@transform+cm
        pts=((x-c)*[1.,-1.,1.]*orbit.RM)@transform
        spin=unit(rng.normal(0.,1.,3))*rng.uniform(.088,.27)
        result.append(Cell(index,t,world,pts,f,mass,spin))
    assert abs(sum(r.volume for r in result)-body.volume())<1.e-9
    return result

def events():
    return sorted((spall.strike(i)[0],i) for i in range(36) if spall.strike(i))

def cells():
    for t,index in events():
        yield from split(index)

# Rebound velocity of each group and the expansion rate of its fracture.
KICKS={
     4: ((277, 242, 127), 0.900),
     6: ((-183, 295, 18), 1.016),
    11: ((-43, -118, -365), 0.405),
    14: ((231, 142, -432), 0.320),
    15: ((417, 175, -51), 0.233),
    17: ((-347, 182, -110), 0.478),
    19: ((-259, 279, 166), 0.445),
    24: ((-313, 100, -199), 0.474),
    26: ((-399, 69, 22), 0.649),
    27: ((-308, 1, 214), 0.514),
    30: ((319, 141, -169), 0.405),
    31: ((410, 67, 47), 0.577),
    32: ((404, -3, 130), 0.528),
}

def throw(cell):
    hit=spall.strike(cell.parent)
    cm=np.asarray(spall.pose(cell.parent,cell.epoch)[0])
    normal=unit(unit(cm)*.62+np.asarray(hit[1])*.38)
    impulse,spread=KICKS[cell.parent]
    velocity=np.asarray(impulse)@spall.FRAME+(cell.cm-cm)*spread
    return velocity,normal

def track(cell,ages):
    v,n=throw(cell)
    a=np.asarray(ages)
    x=cell.cm+np.outer(a,v)-np.outer(drop(a),n)
    turn=a-3.8*(1.-np.exp(-a/3.8))
    r=Rotation.from_rotvec(np.outer(turn,cell.spin))
    return x,r

def uniforms(cell):
    # The instance moves with SwarmHost. Compensate its radial descent
    # before writing the constants shared by the three rendering passes.
    v,n=throw(cell)
    source=np.array(descent.swarm(cell.epoch))-descent.observer(cell.epoch)
    return ((*(cell.cm-source),cell.epoch-383.),(*(v+DRIFT),0.),
            (*n,np.linalg.norm(cell.spin)),(*unit(cell.spin),0.))

def table():
    batch=list(cells())
    assert len(batch)<128 and {k for t,k in events()}==KICKS.keys()
    rows=['// Generated by tools/aftermath.py. Positions in km, time in seconds.',
          'static const float4 Returns[%d] = {'%(4*len(batch))]
    for index,c in enumerate(batch):
        for values in uniforms(c):
            rows.append('    float4('+','.join('%.5f'%k for k in values)+'),')
    rows[-1]=rows[-1][:-1]
    return '\n'.join(rows+['};',''])

def streams():
    positions=[];bases=[];uvs=[];triangles=[]
    first=0
    for i,cell in enumerate(cells()):
        # A 7-bit material key in the low mantissa of the local x
        # coordinate survives both the depth and colour vertex factories.
        # Quantisation is under 11 metres on a 1000-km rock. Local +Y is
        # reflected once, so triangle order is already clockwise for UE.
        p=(cell.points*100.).astype('<f4')
        code=p.view('<u4')
        code[:,0]=(code[:,0]&0xffffff80)|i
        assert np.max(abs(p*.01-cell.points))<.011
        f=cell.triangles
        a,b,c=cell.points[f].transpose(1,0,2)
        area=np.cross(c-a,b-a)
        normals=np.zeros_like(cell.points)
        np.add.at(normals,f.ravel(),np.repeat(unit(area)*np.sqrt(np.linalg.norm(area,axis=1))[:,None],3,axis=0))
        small=np.linalg.norm(normals,axis=1)<.0000001
        normals[small]=cell.points[small]
        normals=unit(normals)
        pole=unit(np.array((.46,1.93,.23)))
        tangents=unit(np.cross(normals,pole))
        axes=np.ones((len(p),8))
        axes[:,:3]=tangents;axes[:,4:7]=normals
        axes[:,7]=-1.
        # Transport the initial height and distance to the contact with
        # the material. Only the rim touching the ground receives the
        # flash. The centre and the upper faces stay cold.
        hit=np.asarray(spall.strike(cell.parent)[1])*orbit.RE
        xyz=cell.cm+cell.points
        tex=np.stack((np.linalg.norm(xyz,axis=1)-orbit.RE,
                      np.linalg.norm(xyz-hit,axis=1)),axis=1)
        positions.append(p)
        bases.append(np.rint(axes*127.).astype('i1'))
        uvs.append(tex.astype('<f2'))
        triangles.append(f+first)
        first+=len(p)
    assert first<65536,first
    return np.vstack(positions),np.vstack(bases),np.vstack(uvs),np.vstack(triangles).astype('<u2')

def bank(b):
    """Rebuild the middle ISM slot as one pooled 3-D fracture mesh."""
    stem=KEY.split('.')[0]
    bo,entry=next((r[2],r[-1]) for r in exports(b,names(b)) if r[1]==stem)
    a=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    ids=np.flatnonzero((a[:-12]==12)&(a[4:-8]>5)&(a[4:-8]<150000)&(a[8:-4]==12)&(a[12:]==a[4:-8]))
    assert len(ids)==1
    start=int(ids[0]);cnt=int(a[start+4]);section=start-118
    assert (a[section],a[section+8],a[section+12],a[section+20])==(1,0,1599,cnt-1)
    t=start+16+cnt*12
    uv=t+26+8*cnt
    ix=uv+8+4*cnt
    end=ix+22+1599*6
    assert a[ix+18]==1599*6 and a[end+76]==cnt*24+1599*6
    p,basis,tex,f=streams()
    n,k=len(p),len(f)
    out=bytearray(b[:start])
    pack_into('<III',out,section+12,k,0,n-1)
    out+=pack('<4I',12,n,12,n)+p.tobytes()
    out+=b[t:t+6]+pack('<5I',n,0,0,8,n)+basis.tobytes()
    out+=pack('<2I',4,n)+tex.tobytes()
    out+=b[ix:ix+18]+pack('<I',6*k)+f.tobytes()
    out+=b[end:end+76]+pack('<I',n*24+6*k)+b[end+80:]
    pack_into('<Q',out,entry+8,len(out)-bo)
    assert len(out)-len(b)==(k-1599)*6+(n-cnt)*24
    # WPO moves these cells far past the initial tiny bounds. Keep the
    # whole swept locus inside the frustum-culling proxy on a free look.
    reach=0.
    for cell in cells():
        t=np.arange(0.,spall.CUT-cell.epoch+1.,.5)
        cm,_=track(cell,t)
        host=np.array([np.subtract(descent.swarm(cell.epoch+age),descent.observer(cell.epoch+age)) for age in t])
        reach=max(reach,np.linalg.norm(cm-host,axis=1).max()+np.linalg.norm(cell.points,axis=1).max())
    bound=100.*(reach+100.)
    for off in (start-218,start-74,len(out)-171):
        assert 100.<unpack_from('<d',out,off+48)[0]<130.
        pack_into('<7d',out,off,0.,0.,0.,bound,bound,bound,bound)
    assert table()==(ROOT/'Returns.hlsl').read_text('ascii'),'Regenerate return table and Tumble shaders'
    print('Secondary cuts',len(events()),'cells',len(list(cells())),'vertices',n,'faces',k)
    return bytes(out)

if __name__=='__main__':
    (ROOT/'Returns.hlsl').write_text(table(),encoding='ascii',newline='\n')
