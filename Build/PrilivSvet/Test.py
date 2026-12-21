"""Validate the production table, local timing, geometry and sound schedule.
Uses the shipped files, never requires an installed editor or a GPU.
"""
import sys, os, math
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'Project/Scripts/scene2'))
import priliv_cut as cut
import roche_orbit as o
import descent
from s2_timeline import length,sub,dot

def read(root):
    lines=(root/'priliv.txt').read_text(encoding='ascii').splitlines()
    rows,width,dt,begin=map(float,lines[0].split())
    assert (rows,width,dt,begin)==(13801,1278,.05,0)
    assert (rows-1)*dt+begin==690
    raw=np.fromfile(root/'priliv.bin','<f4').reshape(int(rows),int(width))
    assert np.isfinite(raw).all()
    k=0;ch={};phases=[]
    for ln in lines[1:]:
        name,num=ln.split()
        if name.startswith('C|'):
            phases.append((float(num),name[2:]))
            continue
        n=int(num)
        v=raw[:,k:k+n];k+=n
        assert name not in ch and not phases
        ch[name]=v
        if name.startswith('T|'):
            assert n==7 and abs(np.linalg.norm(v[:,3:],axis=1)-1).max()<1.e-5,name
            assert np.sum(v[1:,3:]*v[:-1,3:],axis=1).min()>=-1.e-5
        if name.startswith('H|'):assert np.isin(v,[0,1]).all()
        if name.startswith('K|'):assert v.min()>=0
    assert k==width and len(ch)==375
    center=ch['V|EarthRel'][:,:3]
    for key in ('T|DustHost_56','T|DustHost_57'):
        assert np.allclose(ch[key][:,:3],100.*center,atol=.18,rtol=1.e-6)
    sun=ch['V|SunDir'][:,:3]
    for tag,radius in [(58,6000000.),(59,6100000.)]:
        axis=ch['T|DustHost_'+str(tag)][:,:3]/radius
        assert np.allclose(axis,sun,atol=2.e-7)
    L=Rotation.from_quat(ch['T|SunLight'][:,3:]).apply([-1.,0.,0.])
    sky=Rotation.from_quat(ch['T|DustHost_60'][:,3:]).apply(cut.tl.SUN)
    assert np.allclose(L,sun,atol=2.e-7)
    assert np.allclose(sky,sun,atol=2.e-7)
    assert np.allclose(sun[145*20:],cut.tl.SUN,atol=2.e-7)
    assert phases==cut.CHAPTERS
    assert np.diff([p[0] for p in phases]).max()<30.
    assert all(any(i<=t<i+60 for t,_ in phases) for i in range(0,690,60))
    print('Timing',int(rows),'rows at',1/dt,'Hz,',int(width),'columns,',len(ch),'channels,',len(phases),'cues')
    return ch

def check_visor(ch):
    """Distance from the eye to the entire rail axis, independent of mouse aim.
    Check both ends and midpoints of the 20 Hz transform interpolation."""
    take=slice(6*20,496*20)
    eye=ch['T|CAM'][take,:3].astype(float)
    station=ch['T|StationRoot'][take].astype(float)
    grip=np.array(cut.tl.GRIP_R)
    def distance(v,base):
        local=Rotation.from_quat(base[:,3:]).inv().apply(v-base[:,:3])
        return np.linalg.norm((local-grip)[:,[0,2]],axis=1)
    d=distance(eye,station)
    between=distance((eye[1:]+eye[:-1])*.5,(station[1:]+station[:-1])*.5)
    closest=min(d.min(),between.min())
    print('Eye to rail axis (cm)',round(float(closest),2))
    assert closest>22.,(closest,6+d.argmin()/20)
    # The head can turn up 35 degrees from the chest. Leave enough room
    # to look above the Moon even at the peak of the eclipse.
    p=ch['X|bodyp'][130*20:218*20]
    assert p.min()>-27. and p.max()<50.

def check_tether(ch):
    """Bound every possible loose end, including a start after the snap."""
    snap,release,stowed=(round(t*20) for t in (496.,497.25,499.5))
    cable=ch['X|tether'][:,0]
    grip=ch['T|TetherGrip'][:,:3].astype(float)
    assert cable[snap-6:snap].min()>1. and np.all(cable[snap:]==0.)
    assert np.allclose(grip[6*20:snap+1],cut.su.to_unreal(cut.su.REEL_OUT))
    assert np.allclose(grip[release],cut.su.to_unreal(cut.su.REEL_OUT))
    assert np.linalg.norm(np.diff(grip[snap:stowed+1],axis=0),axis=1).max()<6.1
    assert np.all(np.diff(grip[release:stowed+1,1])<=0.)
    assert np.all(ch['X|hold'][stowed:]==0.)
    # PrilivStory.cpp limits a frame to 250 ms. TickTether remembers the
    # last length > 1 cm, or 85 cm when starting directly in free flight.
    # The extra key covers a skipped sub-centimetre interpolated value.
    length_cm=max(85.,float(cable[snap-6:snap].max()))
    span=.82*length_cm
    # LayTube: endpoint distance + worst sag + wobble + tube/cap margin.
    # This bound covers all rotations of the free end and all 8 segments.
    radius=span+math.sqrt(.375*span*(length_cm-span))+6.+2.
    # SuitP1 has -90 degrees of yaw. Its local +Y is the forward axis
    # of the free-flight view. The bound also holds between linear keys.
    margin=-grip[stowed:,1].max()-radius
    assert margin>30.,('loose tether in view',margin)
    assert grip[stowed:,2].max()+radius < -20.
    print('Stowed tether behind eye plane, minimum clearance (cm)',round(float(margin),2))

def controls(ch):
    from TestGrip import check as check_grip
    check_grip(ch)
    check_visor(ch)
    check_tether(ch)
    def value(label,t):return ch[label][round(t*20),0]
    assert all(value('X|fade',t)==1. for t in (0,2,4,5.95,670,690))
    for label,t,x in [('H|Moon',221,0),('X|hold',497.6,0),('X|tether',496,0),
        ('H|Body0',514,1),('H|Body2',556,1),('H|Body1',603,1),
        ('H|Body0',553,0),('H|Body2',578,0),('H|Body1',626,0),
        ('H|Hero',668,1),('X|title',680,0),('H|SuitP1',681,0)]:
        assert value(label,t)==x,(label,t,value(label,t))
    assert np.all(ch['X|title']==0.), 'Every row must leave the native title hidden'
    assert ch['H|SuitP1'][int(669.1*20):].max()==0
    assert value('X|fade',681)<.1 and value('P|CrackGlow',382)>10.
    assert .16<value('X|fade',536.9)<.24
    assert .94<value('X|white',669)<.99
    assert value('X|white',669.7)==0. and value('X|fade',669.75)==1.
    assert ch['X|white'][9*20:668*20].max()<=.14
    assert abs(np.diff(ch['X|white'][9*20:668*20,0])).max()<.05
    assert abs(np.diff(ch['X|bias'][9*20:668*20,0])).max()<.15
    for i in range(5):
        actor='Boulder%d'%i
        change=np.flatnonzero(np.diff(ch['H|'+actor][130:,0]))+130
        for j in change:
            k=ch['K|'+actor][j:j+2,0]
            assert k.min()<.0001 and k.max()<.53,(actor,j/20,k)
    assert list(ch)==cut.channel_order(ch)
    assert list(ch).index('H|SuitP1')<list(ch).index('H|S_sf_hand_grip_R')
    for name,lead in [('V|Imp',4),('V|Met',3)]:
        for j in range(8):
            k=ch[name+str(j)][121:,:]
            switched=np.flatnonzero(np.linalg.norm(np.diff(k[:,:3],axis=0),axis=1)>1.e-5)
            if len(switched):
                norm=np.linalg.norm(k[:,:3],axis=1)
                for a in switched:
                    before,after=k[a,3],k[a+1,3]
                    if norm[a+1]>10:
                        assert before>.4 and after>3.
                    else:
                        assert before<-lead and after<-lead
                # Every interpolation that crosses the onset backwards
                # must have the invisible direction at both endpoints.
                reverse=np.flatnonzero((k[:-1,3]>=0)&(k[1:,3]<0))
                assert (norm[reverse]>10).all() and (norm[reverse+1]>10).all()
                far=np.array(cut.tl.earth_local((1.,0,0)))
                assert (k[reverse,:3]@far>8000).all()
    print('Hand layer order and hidden track handoffs OK')
    assert np.diff(ch['V|ImpactA'][514*20:669*20,0]).min()>=0
    for label in ('X|fade','X|title','X|white','X|focus'):
        assert ch[label].min()>=0 and ch[label].max()<=1.000001
    for side in ('L','R'):
        shown=ch['H|S_sf_hand_free_'+side]+ch['H|S_sf_hand_grip_'+side]
        assert np.all(shown[:13382]==1) and np.all(shown[13382:]==0)
    for j in range(1,34):
        k='T|Chunk%02d'%j
        assert np.linalg.norm(ch[k][405*20,3:]-ch[k][383*20,3:])>.01
    for j in range(56):
        name='DustHost_'+str(j)
        assert ch['H|'+name][120:].max()==1
        assert (ch['K|'+name]>0).all()
    f=ch['X|focus'][9*20:668*20,0]
    print('User control without camera correction',round(float(np.mean(f==0))*100,2),'%')
    assert np.mean(f==0)>.91
    v=ch['T|CAM'][120:669*20,:]
    q=Rotation.from_quat(v[:,3:])
    rate=np.degrees((q[1:]*q[:-1].inv()).magnitude())*20
    print('Peak camera speed',round(rate.max(),2),'degrees/s at',round(6+rate.argmax()/20,2))
    print('Maximum angle per 50 ms sample',round(float(rate.max())/20,2))
    assert rate.max()<18.
    for name in ('X|body','X|bodyp'):
        assert abs(np.diff(ch[name][130:13380,0])).max()<3
    for side in ('L','R'):
        for bone in ('forearm','uparm','hand_free','hand_grip'):
            key='T|S_sf_'+bone+'_'+side
            joint=ch[key][130:13380]
            change=np.linalg.norm(np.diff(joint[:,:3],axis=0),axis=1)
            angle=np.degrees(4*np.arcsin(.5*np.linalg.norm(np.diff(joint[:,3:],axis=0),axis=1)))
            assert change.max()<3.5,(key,change.max())
            assert angle.max()<10,(key,angle.max())
    for key in ('X|body','X|bodyp','P|GlobalDust','X|bias'):
        x=ch[key][120:669*20,0]
        print(key,round(float(x.min()),2),round(float(x.max()),2))
    for t in (514,556,603):
        assert value('K|DustHost_46',t+.6)>2000 and value('H|DustHost_46',t+.6)==1
        i=descent.TIMES.index(t)
        impact=np.asarray(descent.contacts()[i][1])*o.RE
        frame=round(20*t)
        origin=ch['T|DustHost_46'][frame,:3]*.01-ch['V|EarthRel'][frame,:3]
        assert np.linalg.norm(origin-impact)<.003
        assert value('K|Spark0',t+.6)>50 and value('H|Spark0',t+.6)==1
        assert value('X|white',t+1.5)<.01
    # Confirm the direct access path gives the same data as normal play.
    for t in (0,1.25,7.5,36,114,126,175,270,334.4,373.15,383.2,392,420,494,511,514.75,523.9,567.5,608.7,668.1,681,690):
        current=cut.get(t)
        assert current.keys()==ch.keys()
        for k,a in current.items():
            v=ch[k][round(t*20)]
            if k.startswith('T|') and np.dot(v[3:],a[3:])<0:a=a[:3]+tuple(-x for x in a[3:])
            assert np.allclose(v,a,rtol=3e-6,atol=1.e-5),(k,t,a,v)

def geometry(ch):
    from crust import surface
    model=surface(o.GEOM)
    count=sum(len(model[n+'_F']) for n in model['names'])
    assert len(model['names'])==36 and count==165072
    momentum=sum(np.array(o.DRIFT[i])*o.MASS[i] for i in range(3))
    assert np.linalg.norm(momentum)<1.e-6
    print('Common mesh',count,'triangles in 36 bodies. Net separation impulse',np.round(momentum,7))
    def height(i,t):
        name='Body%d'%i if i<3 else 'Chunk%02d'%(i-2)
        x=ch['T|'+name][round(t*20)].astype(float)
        scale=ch['K|'+name][round(t*20),0]*50. if i<3 else o.RM
        v=verts[i]
        points=Rotation.from_quat(x[3:]).apply(v*scale)+x[:3]*.01
        return np.linalg.norm(points-ch['V|EarthRel'][round(t*20),:3],axis=1)-o.RE
    verts=[model[n+'_V'].astype(float)*[1,-1,1] for n in model['names']]
    for i,t in enumerate(o.TIMES):
        assert abs(height(i,t).min())<.025
        assert height(i,t-.05).min()>.15 and height(i,t+.05).min()<-.15
        # A tumbling edge can touch and rebound several seconds before
        # the nominal impact. Test every sample on the approach, plus the
        # complete penetration path up to the last visible row.
        start=514*20
        for j in range(start,round(t*20)):
            assert height(i,j/20).min()>0.,('early contact',i,j/20)
        for j in range(round(t*20)+1,round((t+descent.DUR[i])*20)):
            assert height(i,j/20).min()<0.,('rebound',i,j/20)
        assert height(i,t+descent.DUR[i]-.05).max()<0
        print('Contact',i,'at',t,'s, clearance (km)',np.round([height(i,t+k).min() for k in (-.05,0,.05)],4))
        assert ch['K|Body%d'%i][round(t*20)+10,0]>.99*o.RM/50.
    for i,(start,normal,end) in descent.minor_hits().items():
        name='H|Chunk%02d'%(i-2)
        assert height(i,math.floor(start*20)/20).min()>-.02
        assert height(i,math.ceil(start*20)/20).min()<.02
        if end<=690:
            assert height(i,end-.05).max()<0
            assert not ch[name][round(end*20):].any()
    print('Surface tests passed for all three bodies and',len(descent.minor_hits()),'smaller contacts')

def transit(ch):
    # This mesh is expressed in metres in the foreground. Track its profile
    # origin, not the old lower pivot of the proxy, through the entire shot.
    import horizon
    frame=ch['T|Plume'].astype(float)
    rot=Rotation.from_quat(frame[:,3:])
    scale=ch['K|Plume'][:,0]
    assert np.all(scale==38.)
    centers=frame[:,:3]*.01+rot.apply([0.,0.,19.])
    speed=np.linalg.norm(np.diff(centers,axis=0),axis=1)*20
    assert np.max(abs(speed-np.linalg.norm(horizon.VELOCITY)))<.012
    nearest=np.linalg.norm(centers,axis=1).min()
    assert 77.<nearest<120.
    segment=slice(518*20,523*20)
    cam=Rotation.from_quat(ch['T|CAM'][segment,3:])
    local=cam.inv().apply(centers[segment])
    assert np.all(local[:,0]>0) and np.all(local[:,1]<-20) and np.all(local[:,2]<-11)
    assert np.all(ch['H|Plume'][segment]==1)
    # Lowering the arms must not change joint lengths.
    for side in ('L','R'):
        a,b,c=(ch['T|S_sf_'+part+'_'+side][500*20:669*20,:3] for part in ('uparm','forearm','hand_free'))
        for vec in (a-b,b-c):
            assert np.ptp(np.linalg.norm(vec,axis=1))<.0002
    print('Orbiter: closest approach of centre',round(nearest,2),'m, continuous transit')

def sound(root):
    rows=[s.split() for s in (root/'priliv_audio.txt').read_text(encoding='utf-8').splitlines()]
    voice=[s for s in rows if s[0]=='V']
    events=[s for s in rows if s[0]=='E']
    loops=[s for s in rows if s[0]=='L']
    assert len(loops)==12 and len(voice)==16 and len(events)==81
    assert all(float(a[1])+float(a[4])+.3<float(b[1]) for a,b in zip(voice,voice[1:]))
    assert all(float(a[1])<=float(b[1]) for a,b in zip(events,events[1:]))
    assert all(0<=float(a[1])<=669 for a in events+voice)
    for s in rows:
        if s[0] not in ('L','HB','HG','BG','BR'):continue
        a=np.array(s[3 if s[0]=='L' else 1:],float)
        assert len(a)==2761 and np.isfinite(a).all() and a.min()>=0
    print('Audio schedule',len(loops),'loops,',len(events),'effects,',len(voice),'voice cues')

def run(root):
    assert __debug__, 'Run without -O'
    data=read(root)
    controls(data)
    geometry(data)
    transit(data)
    sound(root)
    print('Horizon timeline OK')

if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else here/'Project/Content/Scene2/Data')
