"""Check geometry and the actual time of every post-impact hand-off."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'tools'))
sys.path.insert(0,str(Path(__file__).resolve().parent/'Project/Scripts/scene2'))
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
import spall
import plates
import descent
import roche_orbit as orbit
import aftermath as aft

def check(ch):
    hits=aft.events()
    assert sorted(i for _,i in hits)==sorted(aft.KICKS)
    assert aft.table()==(aft.ROOT/'Returns.hlsl').read_text('ascii')
    pos,basis,texture,ix=aft.streams()
    key=pos.view('<u4')[:,0]&127
    assert not np.any(np.ptp(key[ix],axis=1))
    assert np.isfinite(texture).all()
    data=list(aft.cells())
    assert sorted(set(key))==list(range(len(data)))
    size=0.;match=0.;hand=0.;lights=0
    for t,i in hits:
        k=int(t*20)
        name=plates.tag(i)
        assert ch['H|'+name][k,0]==1. and ch['H|'+name][k+1,0]==0.
        assert abs(ch['P|SwarmT'][k:k+2].astype(float).mean()+383.-t)<.00003
        assert (ch['K|'+name][k:k+2]==ch['K|'+name][k]).all()
        # The last half-tick of flight is still rendered by the parent.
        # Its linearly interpolated pose must agree with the new surface.
        x=ch['T|'+name][k:k+2].astype(float).mean(0)
        earth=ch['V|EarthRel'][k:k+2,:3].astype(float).mean(0)
        c,v,r2,mass=spall.shape(i)
        mesh=Rotation.from_quat(x[3:]).apply(v+c)+x[:3]*.01-earth
        children=aft.split(i)
        cloud=np.vstack([a.cm+a.points for a in children])
        assert abs(sum(a.volume for a in children)-mass)<1.e-8
        error=cKDTree(cloud).query(mesh)[0].max()
        match=max(match,error)
        px=error*1275./np.linalg.norm(mesh+earth,axis=1).min()
        hand=max(hand,px)
        assert px<.025,(i,t,error,px)
        # The rotation to planet space happens only once. Heat, steam and
        # material breakup all refer to the same contact on the sphere.
        normal=orbit.tl.earth_local(spall.strike(i)[1])
        stamps=[ch['V|Imp%d'%j][k:k+2].astype(float).mean(0) for j in range(6)]
        assert sum(np.linalg.norm(m[:3]-normal)<1.e-5 and abs(m[3])<.0001 for m in stamps)==1,(i,t,normal,stamps)
        lights+=1
    minimum=1.e9
    height=1.e9
    for j,cell in enumerate(data):
        size=max(size,np.max(np.abs(pos[key==j]*.01-cell.points)))
        v,up=aft.throw(cell)
        # All these limbs are the outgoing stream, launched at more than
        # escape speed. Falling fine material has its own contact solver.
        assert np.linalg.norm(v)**2>2.*spall.MU/np.linalg.norm(cell.cm)
        samples=np.arange(0,spall.CUT-cell.epoch,.05)
        x,rot=aft.track(cell,samples)
        y=x+np.array([descent.observer(cell.epoch+t) for t in samples])
        radius=np.linalg.norm(cell.points,axis=1).max()
        minimum=min(minimum,np.linalg.norm(y,axis=1).min()-radius)
        above=np.linalg.norm(x,axis=1)-radius-orbit.RE
        near=above<10.
        if near.any():
            q=rot[near].inv().apply(x[near])
            vv=np.einsum('ij,ij->i',cell.points,cell.points)
            rr=np.einsum('ij,ij->i',q,q)
            levels=np.sqrt(rr[:,None]+vv+2.*(q@cell.points.T))-orbit.RE
            height=min(height,levels.min())
            assert levels.min()>-.005,(j,cell.parent,levels.min())
        assert (np.linalg.norm(x[-1])-orbit.RE)>1200.
    assert size<.011 and minimum>1100.,(size,minimum)
    print('Real contact markers',lights,'matching secondary solids',len(data),
          'worst hand-off px',round(hand,6),'mesh drift km',round(size,6),
          'minimum terrain clearance km',round(height,6),'eye clearance km',round(minimum,1))

if __name__=='__main__':
    from Test import read
    check(read(Path(sys.argv[1])))
