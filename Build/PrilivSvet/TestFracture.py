"""Contact, shell continuity and separation in the actual 20 Hz motion table."""
import numpy as np
from scipy.spatial.transform import Rotation
import plates
import spall
import descent as d
import roche_orbit as orbit
from crust import surface

def shell():
    raw=surface(orbit.GEOM)
    cut=plates.split_surface(orbit.GEOM)
    assert len(cut['names'])==36
    assert sorted([m for g in plates.GROUPS for m in g]+list(plates.EJECTED))==list(range(36))
    total=area=vol=previous=0.
    def outer(v,f,m):
        a,b,c=v[f[m==0]].astype(float).transpose(1,0,2)
        return np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()*.5
    for i in range(36):
        v,f,m,n,uv=plates.arrays(cut,i)
        assert np.isfinite(v).all() and np.isfinite(n).all() and np.isfinite(uv).all()
        assert {0,1}==set(np.unique(m))
        e=np.stack((f,np.roll(f,-1,axis=1)),-1).reshape(-1,2)
        edges,counts=np.unique(np.sort(e,axis=1),axis=0,return_counts=True)
        assert (counts==2).all(),('open fracture',i)
        assert np.sum(e[:,0]>e[:,1])==len(edges)
        total+=len(f)
        a,b,c=plates.arrays(raw,i)[:3]
        previous+=plates.centroid(a,b)[1]
        vol+=plates.centroid(v,f)[1]
        area+=outer(a,b,c)-outer(v,f,m)
    assert abs(vol-previous)<1.e-6 and abs(area)<1.e-5,(vol-previous,area)
    print('Watertight mesh sections',36,'triangles',int(total),'volume error',round(abs(vol-previous),10))

def tracks(ch,index):
    key=plates.tag(index)
    part=ch['T|'+key].astype(float)
    run=np.flatnonzero(ch['H|'+key][371*20:,0])+371*20
    assert len(run) and np.all(np.diff(run)==1)
    pose=part[run]
    rot=Rotation.from_quat(pose[:,3:])
    size=50.*ch['K|'+key][run,0].astype(float)
    v,c,m=plates.solids(orbit.GEOM)[index]
    center=pose[:,:3]*.01+rot.apply(c)*size[:,None]
    earth=ch['V|EarthRel'][run,:3]
    rel=center-earth
    radius=size*np.linalg.norm(v-c,axis=1).max()
    # Evaluate vertices only for bodies close enough to the planet.
    # A sphere around the actual centre of mass bounds the rest.
    lower=np.linalg.norm(rel,axis=1)-radius-orbit.RE
    test=np.flatnonzero(lower<100.)
    p=rot.inv().apply(pose[:,:3]*.01-earth)
    r2=(v*v).sum(1)
    for a in range(0,len(test),128):
        j=test[a:a+128]
        s=size[j,None]
        r=p[j]
        d2=(r@v.T)*(2*s)+s*s*r2+(r*r).sum(1)[:,None]
        lower[j]=np.sqrt(d2.min(1))-orbit.RE
    at=lower.argmin()
    assert lower[at]>-.003,('submerged',key,run[at]/20,lower[at])
    assert np.linalg.norm(np.diff(rel,axis=0),axis=1).max()<32.,('teleport',key)
    # Every plate keeps its authored dimensions up to the contact
    # midpoint. No easing, vanishing or re-use of a visible rigid body.
    assert np.all(abs(size-orbit.RM)<.0002),('resized',key)
    impact=spall.strike(index)
    end=impact[0] if impact else spall.CUT
    assert abs((run[-1]+.5)/20.-end)<1.e-5,(key,run[-1],end)
    if impact:
        c,q=spall.pose(index,end)
        alt,n=spall.nearest(index,np.asarray(c),Rotation.from_quat(q))
        assert abs(alt)<.001 and np.linalg.norm(np.subtract(n,impact[1]))<.00001
        assert lower[-1]<14.,('vanished above Earth',index,lower[-1])
    return run,lower,rel,rot,size

def check(ch):
    shell()
    small_contacts(ch)
    # The translucent slit pass and its light on solid rock use the same
    # launch times and a rotating frame. The old white flare mesh is gone.
    time=np.arange(0,len(ch['V|ImpactDir']))*.05
    assert np.max(abs(ch['V|ImpactDir'][:,3]-(time-d.HIT)))<.00004
    mask=(time>=327.)&(time<=409.)
    a=ch['V|Imp6'][mask,:3]
    b=ch['V|Imp7'][mask,:3]
    assert np.max(abs((a*b).sum(1)))<.000001
    assert np.min(np.linalg.norm(np.cross(a,b),axis=1))>.999999
    assert np.all(ch['H|DustHost_46'][mask]==1.)
    assert np.all(ch['K|DustHost_46'][mask]==3270.)
    assert np.allclose(ch['T|DustHost_46'][mask,:3]*.01,ch['V|MoonRel'][mask,:3],atol=.003)
    for i in range(51,56):
        k=ch['K|DustHost_'+str(i)][mask,0]
        assert 40.<np.max(k)<480. and np.max(abs(np.diff(k)))<6.
    clearance=[]
    for group,ids in enumerate(plates.GROUPS):
        t=orbit.TIMES[group]
        k=round(t*20)
        base=plates.tag(ids[0])
        approach=[]
        original=[]
        separated=[]
        for i in ids:
            name=plates.tag(i)
            for op in ('T|','H|','K|'):
                # No tiny light leaks along the future fracture planes.
                first=126*20
                a=ch[op+base][first:k+1]
                b=ch[op+name][first:k+1]
                if op=='T|':
                    assert np.min(abs(np.sum(a[:,3:]*b[:,3:],axis=1)))>.999999
                    a,b=a[:,:3],b[:,:3]
                assert np.array_equal(a,b),(op,name,t)
            run,lower,centers,rot,size=tracks(ch,i)
            j=k-run[0]
            assert lower[:j].min()>0.,('early contact',name)
            approach.append(lower[j-1:j+2])
            tm=t+spall.plan(i)[0]+3.
            n=round(tm*20)-run[0]
            assert size[n]>.5*orbit.RM
            spin=np.degrees((rot[n]*rot[j].inv()).magnitude())
            assert spin>1.,('no independent tumble',name,spin)
            clearance.append(lower.min())
            original.append(centers[j])
            separated.append(centers[round((t+(9. if group==0 else 6.))*20)-run[0]])
        before,hit,after=np.min(approach,axis=0)
        assert before>.15 and abs(hit)<.003 and after>-.003,(group,before,hit,after)
        a,b=np.triu_indices(len(ids),1)
        def spans(x):return np.linalg.norm(np.asarray(x)[a]-np.asarray(x)[b],axis=1)
        spread=np.median(spans(separated)-spans(original))
        assert spread>125.,('no dispersal',group,spread)
        print('Touchdown',int(t),'s,',len(ids),'pieces, first contact km',round(hit,5),
              'median increase of separation km',round(spread,1))
    for i in plates.EJECTED:
        run,lower,*_=tracks(ch,i)
        if spall.strike(i):
            stamp=spall.strike(i)[0]
            assert abs((run[-1]+.5)/20-stamp)<.00001 and lower.min()<2.5
        clearance.append(lower.min())
    print('Minimum visible vertex altitude in km, all 36 bodies',round(min(clearance),6))

def small_contacts(ch):
    # Terrain, small fragments, dust and the reflected light must use
    # exactly the same contact clocks even when jumping across chapters.
    assert {i for i in plates.EJECTED if spall.strike(i)}=={4,6}
    for index,slot in ((4,5),(6,0)):
        when,normal,_=spall.strike(index)
        mid=int(when*20)
        key='V|Imp'+str(slot)
        local=orbit.tl.earth_local(normal)
        live=ch[key][mid-5:mid+66]
        assert np.max(abs(live[:,:3]-local))<.0001,(index,'plume normal')
        assert abs(float(ch[key][mid:mid+2,3].mean()))<.00001
        assert np.min(np.diff(live[:,3]))>.02
        assert np.min(np.diff(live[:,3]))<.06
        for j in range(51,56):
            name='DustHost_'+str(j)
            size=ch['K|'+name][mid-4:mid+172,0]
            assert size[0]<.01 and size[-1]<.01 and 177.<max(size)<415.
            win=slice(mid+10,mid+63)
            assert np.all(ch['H|'+name][win]==1.)
            relative=ch['T|'+name][win,:3]*.01-ch['V|EarthRel'][win,:3]
            alt=np.linalg.norm(relative,axis=1)-d.RE
            assert alt.min()>0. and alt.max()<205.
            assert np.linalg.norm(relative-np.asarray(normal)*d.RE,axis=1).max()<495.
        print('Oblique impact',index,'at',round(when,3),'s, all five ejecta streams verified')
