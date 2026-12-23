"""Re-read the shipped instanced rock field and test it against the timeline.

The two LOD slots are assigned once in the level, not switched at runtime.
Use the actual float32 release times, durations, velocities, directions and
the 20 Hz SwarmHost to independently reconstruct the Tumble vertex motion.
"""
from pathlib import Path
from struct import unpack_from
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from Test import read
from VerifyPartition import DATA,Toc
from zen import exports,names
import rubble as r
from aftermath import drop

def level(paks):
    toc=Toc(paks/'Scenes-Windows.utoc')
    start,size,digest=toc.chunks[DATA['L_Priliv.umap'][0]]
    output=bytearray()
    with (paks/'Scenes-Windows_s1.ucas').open('rb') as payload:
        for i in range(start//toc.bs,(start+size+toc.bs-1)//toc.bs):
            b=toc.block(i)
            offset=int.from_bytes(b[:5],'little')-toc.psize
            length=int.from_bytes(b[5:8],'little')
            assert offset>=0 and b[11]==0
            payload.seek(offset)
            output+=payload.read(length)
    from blake3 import blake3
    assert len(output)==size and blake3(output).digest(length=20).hex()==digest
    return output

def unpack(data):
    blocks={}
    for _,name,at,n,*_ in exports(data,names(data)):
        if not name.startswith('InstancedStaticMesh'):continue
        obj=memoryview(data)[at:at+n]
        ref=unpack_from('<i',obj,219)[0]
        assert unpack_from('<I',obj,16)[0]==8
        stride,count=unpack_from('<II',obj,0x10d)
        assert stride==128 and count>=1
        offset=0x115+stride*count
        assert unpack_from('<II',obj,offset)==(4,count*8)
        assert len(obj)==offset+12+count*32
        m=np.frombuffer(obj,'<f8',count*16,0x115).reshape(count,4,4)
        p=np.frombuffer(obj,'<f4',count*8,offset+8).reshape(count,8)
        blocks[ref]=(m,p)
    assert set(blocks)=={-189,-190,-191}
    assert len(blocks[-189][0])==r.DETAIL
    bank,params=blocks[-190]
    assert bank.shape==(1,4,4) and (bank[0]==np.eye(4)).all()
    assert params[0,3]==-1.
    return tuple(np.vstack((x,y)) for x,y in zip(blocks[-189],blocks[-191]))

def check(ch,m,p):
    assert len(m)==len(p) and np.isfinite(m).all() and np.isfinite(p).all()
    assert (p[:,3]>0.).all()
    vel=p[:,:3].astype(float)
    start=p[:,4].astype(float)
    end=start+p[:,3]
    cutoff=r.LAST
    warm=np.linalg.norm(p[:,5:].astype(float),axis=1)
    assert warm.min()>0. and np.all((warm<=1.00001)|((warm>1.9)&(warm<=2.00001)))
    airborne=warm<1.5
    floor=np.where(airborne,np.maximum(start,131.),start)
    n=p[:,5:].astype(float)*np.where(airborne,1.,.5)[:,None]
    c=m[:,3,:3]*.01
    mat=m[:,:3,:3]
    radii=np.linalg.norm(mat,axis=2)
    assert np.min(radii)>0.
    radius=radii.max(axis=1)
    axis,speed=r.spin(vel,start,radius)
    hit=end<=cutoff+.00005
    assert np.all(p[~hit,3]==r.NEVER)
    assert 0<start.min()+383. and start.max()<cutoff
    # A real splash must originate in a single primary collision.
    parents=np.sort(end[hit&airborne])
    child=start[~airborne]
    ix=np.searchsorted(parents,child)
    near=np.minimum(abs(parents[ix.clip(max=len(parents)-1)]-child),abs(parents[(ix-1).clip(min=0)]-child))
    assert near.max()<.00003
    clock=ch['P|SwarmT'][:,0]
    run=slice(327*20,669*20+5)
    assert np.max(abs(clock[run]+383.-np.arange(len(clock))[run]/20.))<.00006
    assert (ch['H|SwarmHost'][run,0]==1.).all()
    offset=ch['T|SwarmHost'][:,:3].astype(float)*.01-ch['V|EarthRel'][:,:3].astype(float)
    def centres(rows,t):
        k=(t+383.)*20.
        i=np.floor(k).astype(int)
        host=offset[i]+np.asarray(k-i)[...,None]*(offset[i+1]-offset[i])
        lost=drop(np.maximum(0.,t-floor[rows]))
        return host+c[rows]+vel[rows]*(t-start[rows])[:,None]-n[rows]*lost[:,None]
    def altitude(rows,t):
        # Independent inverse rotation via scipy, evaluated on the actual
        # convex support sets of both LODs. The spin is seeded by the
        # stored inputs, independent of culling and instance enumeration.
        x=centres(rows,t)
        undo=Rotation.from_rotvec(axis[rows]*((start[rows]-t)*speed[rows])[:,None])
        normal=undo.apply(x)
        h2=np.einsum('ij,ij->i',x,x)
        towards=np.einsum('ikj,ij->ik',mat[rows],normal)
        for kind,hull in enumerate(r.HULL):
            pick=np.flatnonzero((rows>=r.DETAIL)==kind)
            for k in range(0,len(pick),2048):
                q=pick[k:k+2048]
                h2[q]+=(2.*(towards[q]@hull.T)+(radii[rows[q]]**2)@(hull*hull).T).min(1)
        return np.sqrt(h2)-r.d.RE
    struck=np.flatnonzero(hit)
    h=altitude(struck,end[struck])
    print('Terminal support error km',round(abs(h).max(),6),'impacts',len(struck),
          'splash sites',len(np.unique(child)),'rebounds',len(child),flush=True)
    assert abs(h).max()<.02
    # Screen for skipped grazing contacts in every quarter second.
    # Bound the approach by the maximum speed of the rock plus the
    # displacement of the host in that interval. Test the narrow band
    # every 1/120 second up to the exact hand-off.
    step=.25
    bound=np.linalg.norm(vel,axis=1)+149.
    margin=1.25*radius+step*bound+1.
    tested=0
    lowest=1.e9
    worst=None
    for a in np.arange(np.floor(start.min()),cutoff,step):
        b=min(a+step,cutoff)
        ids=np.flatnonzero((start<b)&(end>a))
        if not len(ids):continue
        u=np.maximum(a,start[ids])
        x=centres(ids,u)
        s0=int((a+383.)*20.)
        travel=np.linalg.norm(np.diff(offset[s0:s0+6],axis=0),axis=1).sum()
        keep=np.einsum('ij,ij->i',x,x)<(r.d.RE+margin[ids]+travel)**2
        ids=ids[keep]
        if not len(ids):continue
        grid=np.maximum(a,start[ids,None])+np.arange(30)/120.
        which,k=np.where((grid<b)&(grid<end[ids,None]))
        if not len(k):continue
        rows=ids[which]
        times=grid[which,k]
        heights=altitude(rows,times)
        tested+=len(rows)
        j=heights.argmin()
        if heights[j]<lowest:
            lowest=heights[j]
            worst=(int(rows[j]),float(times[j]+383.),float(end[rows[j]]+383.))
    free=np.flatnonzero(~hit)
    here=centres(free,cutoff)
    stepv=here-centres(free,cutoff-.01)
    incoming=np.einsum('ij,ij->i',here,stepv)<0.
    print('Small stones',len(m),'120 Hz terrain checks',tested,'minimum km',round(lowest,6),
          'outward',int((~incoming).sum()),'inbound at cut',int(incoming.sum()),flush=True)
    assert not incoming.any()
    assert r.receding(here,vel[free],n[free],cutoff-floor[free]).all()
    assert (np.linalg.norm(here,axis=1)>r.d.RE+1.25*radius[free]).all()
    assert lowest>-.02,(lowest,worst)

if __name__=='__main__':
    check(read(Path(sys.argv[1])),*unpack(level(Path(sys.argv[2]))))
