"""Second scene for the Windows release 177da28. Run next to s2_timeline.py.
Generate the 690-second Horizon director tables using the v1.0-scene2 models.
The matching cooked map, tagged dust and precision surfaces are built separately.
See BuildSvet.py. NumPy is required at authoring time.
"""
from pathlib import Path
from math import sin, cos, exp, sqrt, log
import sys, random, struct, json
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s2_timeline as tl
import priliv_light as light
import roche_orbit as orbit
import roche_fx as fx
import visor
from s2_timeline import add, sub, mul, norm, quat, qrot, smooth, keys, dirv

from roche_clock import CUT, END, old, playback

def bump(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))
def pulse(t,c,w):
    return exp(-((t-c)/w)**2)
def noise(t):
    return .54*sin(34*t)+.29*sin(46.5*t+1.2)+.17*sin(19*t+.4)

CHAPTERS=[(0,'warmup'),(6,'visor'),(19,'Earth'),(48,'relay'),(74,'antenna'),
 (91,'night_limb'),(106,'warning'),(126,'tether_check'),(138,'turn'),(146,'Moon'),
 (166,'totality'),(187,'earthshine'),(201,'diamond_ring'),(212,'perilune'),
 (229,'tension'),(249,'tide'),(271,'regrip'),(292,'aurora'),(320,'Roche_limit'),
 (347,'second_fault'),(367,'separation'),(383,'breakup'),(400,'swarm'),
 (416,'first_entry'),(439,'second_wave'),(457,'hits'),(471,'wing_loss'),
 (487,'station_break'),(496,'tether_snap'),(506,'stabilize'),(514,'impact'),
 (536,'shock_front'),(556,'second_impact'),(578,'debris_pass'),(603,'third_impact'),
 (624,'ejecta'),(647,'intercept'),(662,'last_words'),(669,'cut'),(677,'horizon'),(690,'end')]

# Keep station motion and the grip solver on the same clock as the head.
base_view=tl.cam_ypr
def view(s):
    p,y,r=base_view(s)
    # The camera follows the wrist, the relay, then the night side of Earth.
    if s<130:
        dp,dy=keys(s,[(12,(-11,-6)),(22,(-1,-2)),(35,(4,3)),(44,(0,0)),
          (55,(-21,20)),(62,(-24,23)),(74,(-22,-29)),(81,(-12,-26)),
          (94,(4,26)),(105,(3,16)),(112,(-7,9)),(121,(-26,7)),(128,(0,0))])
        p+=dp;y+=dy
    elif s<238:
        p+=3.0*bump(s,139,148,176,184)-5*bump(s,196,203,206,213)
        y+=6*bump(s,138,143,148,152)-6*bump(s,184,190,201,209)
    elif s<372:
        dp,dy=keys(s,[(238,(0,0)),(249,(6,14)),(260,(4,19)),(273,(11,-10)),
         (285,(12,-14)),(298,(8,-6)),(308,(8,-12)),(322,(7,-9)),(338,(4,1)),
         (348,(0,12)),(358,(-4,4)),(368,(4,-5)),(372,(0,0))])
        p+=dp;y+=dy
    elif s<=395:
        p-=15*bump(s,372,376,382,387)
        y-=4*bump(s,373,376,382,387)
        # Pitch is relative to a pitching station. Keep the rail and left glove in view.
        p+=6*smooth(391,394,s)
    else:
        # Use the release spline below to damp rotation. Then track the three separate points of impact.
        pitch,yaw,roll=keys(s,[(395,(-34,8,0)),(408,(5,-384,0)),(413,(5,-384,0)),
          (429,(1,-372,2)),(444,(-4,-387,4)),(450,(-3,-386,3)),(461,(-7,-365,0)),
          (470,(4,-366,-2)),(482,(18,-371,-3)),(488,(16,-370,-2)),
          (497,(3,-357,1)),(505,(1,-371,2)),(517,(20,-322,0)),(537,(20,-322,0))])
        k=bump(s,395,398,401,408)
        p=pitch+10*k*sin((s-395)*1.1)+.26*sin(s*.9)
        y=yaw+.21*sin(s*.42)
        r=roll+18*k*sin((s-395)*1.27)
    return visor.frame(s,*fx.aim(s,*light.frame(s,p,y,r)))
tl.cam_ypr=view
tl.body_turn=light.chest
tl.turn_w=visor.turn
tl.slide=visor.slide

# More simultaneous streaks and local impacts, including two returning ejecta showers.
rng=random.Random(176)
tl.IMPACTS=sorted(tl.IMPACTS+[(345,-6,15),(353,12,9),(366,9,-15),(377,18,22),
    (384,-10,-6),(400,20,7),(404,2,19),(417,-24,-25),(423,-14,12),
    (441,14,-18),(452,28,9),(457,23,-10),(469,6,26),(474,-7,20),
    (488,32,12),(492,21,-20),(499,4,-16),(504,-11,6)])
for start,count,az,el in [(412,18,-28,-12),(438,19,-40,-8),(455,17,20,4),
                          (477,20,-8,28),(490,23,16,-10),(505,12,6,2)]:
    for j in range(count):
        tl.METEORS.append((start+.52*j,az+rng.uniform(-13,13),el+rng.uniform(-8,8)))
tl.METEORS.sort()
# Replace the notional strikes with the mesh contact normals. Keep the
# separate shower before the first large mass touches the atmosphere.
import descent
def landings():
    events=[e for e in tl.IMPACTS if e[0]<410.]
    for i in (2,1):
        h=descent.contacts()[i][1]
        events.append((old(orbit.TIMES[i]),)+tl.azel((-h[0],h[1],h[2])))
    for t,h,_ in sorted(descent.minor_hits().values()):
        if t>=668.7 or h[0]>-.49:continue
        events.append((old(t),)+tl.azel((-h[0],h[1],h[2])))
    # Four smaller arrivals between curtains, not part of the 36-piece mesh.
    events.extend([(452.,28.,9.),(468.,-8.,21.),(492.,21.,-20.),(499.,4.,-16.)])
    return sorted(events)
tl.IMPACTS=landings()
import trails
BURNS,ENTRIES,SECONDARY=trails.schedule()
# The camera's first two inspections show test lamps on the relay.
DIAG=[(54.7,(82,49,-31)),(55.3,(82,60,-31)),(56.0,(82,70,-31)),
      (61.2,(82,60,-31)),(61.6,(82,60,-31)),(109.4,(82,49,-31)),(110.0,(82,49,-31))]
STRIKES=[(458.5,(75,-41,-23)),(465.4,(90,35,-22)),(469.55,(95,80,-38)),
         (472.1,(120,105,-55)),(477.5,(120,52,-42)),(484.2,(80,45,-24)),
         (488.7,(69,27,-22)),(493.2,(58,8,-21)),(494.9,(58,26,-24))]
HITS=[(playback(s),p) for s,p in tl.SPARKS]+STRIKES
HITS.sort()
tl.SPARKS=[]
# Time of closest approach, bearing at closest point, distance and width in metres,
# crossing direction (+/-), angular velocity factor. Bodies enter on ballistic paths.
FLIGHTS=[(0,397,-29,23,850,80,1,.53),(1,410,-14,-1,620,48,-1,.76),
 (2,423,-5,9,400,32,1,.56),(3,434,-19,-8,370,42,-1,.88),
 (4,443,-15,3,500,100,1,.42),(0,455,-26,8,620,52,-1,.95),
 (2,463,21,-5,250,17,1,1.25),(3,471,38,-14,100,12,-1,1.7),
 (1,481,28,-9,120,9,1,1.15),(4,490,24,-17,58,5,-1,1.45),
 (2,528,-20,7,400,45,1,.57),(3,545,-18,0,550,57,-1,.54),
 (1,565,-22,-8,280,13,1,.69),(0,578,-6,-4,100,18,-1,.36),
 (2,580,-6,6,90,4,-1,.46),(3,597,-9,14,600,39,1,.62),
 (4,614,-9,10,250,14,-1,.75),(1,625,-3,6,185,17,1,.64),
 (3,627,9,0,110,6,1,.72),(0,639,-7,0,260,16,-1,.9)]
def flybys(sv,t):
    for i in range(5):sv['H|Boulder%d'%i]=(0.,)
    for i,tc,az,el,miss,width,sign,speed in FLIGHTS:
        u=(t-tc)*speed
        # UE interpolates T and K even between a visible and a hidden
        # row. Never blend the fly-by with its retired orbital transform.
        if abs(u)>5.5+.11*speed:continue
        tag='Boulder%d'%i
        forward=dirv(az,el)
        right=dirv(az+90,0)
        tangent=norm(add(mul(right,sign),mul(tl.cross(forward,right),.28*sin(tc))))
        offset=mul(add(forward,mul(tangent,u)),miss*100)
        pos=add(sv['T|CAM'][:3],offset)
        sv['T|'+tag]=pos+quat(15*u+tc,tc*.87+31*u,23*u)
        sv['K|'+tag]=(max(.00001,width*(1-smooth(4,5.5,abs(u)))),)
        sv['H|'+tag]=(float(abs(u)<5.5),)

# The rail is unoriented. Use the actual time of the two turns through
# 90 degrees to let the right glove open, clear the rail and take a new
# grip. Merely selecting the shortest quaternion changes hands in one frame.
su=tl.SU
def regrip(sv,bar,t):
    if 140.25<t<142.95:
        u=(t-140.25)/2.70
        reverse=False
    elif 202.30<t<205.70:
        u=(t-202.30)/3.40
        reverse=True
    else:
        return
    b=su.v_norm(bar)
    a=su.q_between((1.,0.,0.),b)
    z=su.q_between((1.,0.,0.),su.v_mul(b,-1.))
    k=smooth(.16,.84,u)
    if reverse:k=1.-k
    # Choose the path through the neutral position rather than an upside-down palm.
    v=tuple((1-k)*x+k*y for x,y in zip(z,a))
    q=su.v_mul(v,1/sqrt(sum(x*x for x in v)))
    w=tuple(su.P1['sf_hand_grip_R']['loc'])
    g=(w[0],su.RAIL_Y,su.RAIL_Z)
    palm=(.32,.5,1.)
    out=su.v_norm(su.v_sub(palm,su.v_mul(b,su.v_dot(palm,b))))
    clear=su.v_mul(out,.098*bump(u,.02,.32,.66,.98))
    w=su.v_add(su.v_add(g,clear),su.q_rot(q,su.v_sub(w,g)))
    e=tuple(su.P1['sf_forearm_R']['loc'])
    solved=su._arm('R',w,su.v_add(e,(0.,.05,-.05)),q)
    released=.048<u<.952
    for n,(loc,(a,b,c,d)) in solved.items():
        sv['T|S_'+n]=su.to_unreal(loc)+(-b,c,-d,a)
    sv['H|S_sf_hand_free_R']=(float(released),)
    sv['H|S_sf_hand_grip_R']=(float(not released),)
# The left glove's orientation is fixed, so its wrist offset must also be fixed.
base_hold=su._hold
def hold(side,point,along):
    return base_hold(side,point,(1.,0.,0.))
su._hold=hold

def release(sv,t):
    if t<496:return
    if t<497.25:
        w=smooth(496,497.25,t)
        pose,vis=su.pose(None,1.,w,(1,0,0))
        sv.update(su.channels(pose,vis))
        grip=tl.lerpv(su.HOLD_L,su.REEL_OUT,w)
    else:
        # TickTether keeps simulating eight segments after the snap. The
        # direction is sampled at the cut, so a chapter start and a full
        # take have different loose ends. Pull the line through the reel
        # once the glove clears it, then stow the entire tube behind the
        # visor in suit space. Leave the original slack and break intact.
        feed=su.v_sub(su.REEL,su.REEL_OUT)
        grip=su.v_add(su.REEL_OUT,su.v_mul(feed,20.*smooth(497.25,499.5,t)))
    sv['T|TetherGrip']=su.to_unreal(grip)+(0.,0.,0.,1.)

def get(t):
    import horizon
    return horizon.observe(base_frame(t),t)

def base_frame(t):
    if t<6:
        sv=tl.row_state(-4+14.9*t/6)
        sv['X|tether']=(100.,)
        fx.dust(sv,t)
        sv['T|S_sf_helmet']=(0.,0.,0.,0.,0.,0.,1.)
        sv["T|EarthLight"]=(0.,0.,0.)+quat(-21,62,0)
        sv["T|Plume"]=mul(orbit.E,100)+quat(0,0,0)
        return sv
    s=old(t)
    sv=tl.state(s)
    release(sv,t)
    # Open the sight line as the visor rises. This retains the near-field
    # shadows and keeps the helmet rim outside the main action.
    sv['T|S_sf_helmet']=(0.,-4.75*smooth(6.5,18.5,t),0.,0.,0.,0.,1.)
    BURNS.write(sv,'V|Imp',s)
    ENTRIES.write(sv,'V|Met',s)
    def one(k,x):sv[k]=(x,)
    one('X|fade',1-smooth(6,9,t) if t<40 else float(t>=669.22))
    one('X|title',0.)
    bar=tl.rail_in_body(s)
    if bar:regrip(sv,bar,t)
    one('X|focus',visor.focus(t))
    # Cable tension reaches zero at 496. The chest takes a little longer to
    # catch up with the head. Anchor represents torso orientation only.
    if 496<=t<497.6:
        one("X|hold",1.)
        p,y,_=view(s)
        sy=tl.station_ypr(s)
        pace=1-smooth(496,497.6,t)
        one("X|body",(sy[1]-y)*pace)
        one("X|bodyp",(sy[0]-p)*pace)
    visor.recoil(sv,t,s,HITS,view)
    # Station trials, alarm and sparks. The sparks fan outward in three dimensions.
    for i in range(6):one('H|Spark%d'%i,0.)
    for i,(ts,pos) in enumerate(DIAG):
        if -.065<=t-ts<.45:
            j=str(i%6)
            sv['T|Spark'+j]=pos+quat(0,0,0)
            one('K|Spark'+j,.012*(1-smooth(.16,.38,t-ts)))
            one('H|Spark'+j,float(0<=t-ts<.38))
    for hit,(ts,pos) in enumerate(HITS):
        age=t-ts
        # Fade before recycling the six sparks for the next strike.
        life=min(.63,HITS[hit+1][0]-ts-.121) if hit+1<len(HITS) else .63
        tail=1.-smooth(.64*life,life,age)
        if not -.065<=age<.70:continue
        for j in range(6):
            v=(30*cos(ts+j),65*sin(ts*2+j*7),32+18*j)
            q=str(j)
            sv['T|Spark'+q]=add(pos,mul(v,max(0,age) if j else 0))+quat(0,0,0)
            one('K|Spark'+q,max(.00001,tail*(.087 if not j else .016)*exp(-max(age,0)/(.118 if not j else .245))))
            one('H|Spark'+q,float(0<=age<life))
    one('P|Stars',sv['P|Stars'][0]*(1+.5*bump(t,70,88,119,140)+.28*smooth(535,620,t)))
    one('P|CityLights',.42+.45*bump(t,71,88,115,145)+.35*bump(t,245,282,305,356))
    one('P|Tide',.38*bump(t,74,95,112,134)+bump(t,239,273,306,343)*(.85+.15*sin(t*.34)))
    one('P|RimGlow',sv['P|RimGlow'][0]*(1+.45*pulse(t,168,2)+.6*pulse(t,199,1.8)))
    # Earth light is reflected by the unlit face of the Moon.
    es=sv['V|EarthShine']
    sv['V|EarthShine']=es[:3]+(es[3]*(1+.56*bump(t,155,171,191,206)),)
    flybys(sv,t)
    # Short exposure recovery, then separate secondary light pulses and molten fractures.
    sec=pulse(t,556,.74)+pulse(t,603,1.0)
    one('X|white',(.84*exp(-(t-514)/.53) if 514<=t<519 else .19*sec) if t<669 else float(t<669.22))
    if t>=514:
        rf,flash,scorch,glow=sv['V|ImpactA']
        sv['V|ImpactA']=(rf,flash,scorch,glow*(1.21+.23*sin(t*.19)+sec))
        one('K|Plume',sv['K|Plume'][0]*(1+.15*smooth(556,565,t)+.13*smooth(603,610,t)))
        e=sv['L|EarthLight']
        sv['L|EarthLight']=(e[0]+3.7*flash+1.7*sec,)+e[1:]
        one('P|GlobalDust',sv['P|GlobalDust'][0]*.78)
        one('X|bias',sv['X|bias'][0]+.34*smooth(521,548,t)+.36*sec)
    if t>=646.89:
        # A fixed angular velocity about the centre of volume. The near
        # approach goes to a linear 31 m/s in the final two seconds.
        remaining=max(0.,669.-t)
        linear=STOP+3100*remaining
        d=tl.lerp(linear,exp(tl.pchip(min(22,remaining),ROCK)),smooth(1.5,3.8,remaining))
        v=dirv(38+.8*sin(t*.61)*smooth(0,14,remaining),20)
        u=(t-667.95)*tl.math.pi/180.*12.
        spin=mul(AXLE,sin(u))+(cos(u),)
        sv['T|Hero']=add(sv['T|CAM'][:3],mul(v,d))+orbit.qmul(spin,ATTITUDE)
        one('K|Hero',1.)
        one('H|Hero',float(647<=t<669.2))
        one('X|bias',sv['X|bias'][0]+.90*smooth(662,668,t))
        e=sv['V|EarthShine']
        sv['V|EarthShine']=(.96,.47,.26,e[3]+.45*smooth(655,667,t))
    # The readout on the original release helmet goes dark at 536.9 s.
    # Coincide it with a small local strike and a short loss of visor power.
    if 536.22<t<538.14:
        one('X|fade',.205*pulse(t,536.93,.28)+.052*pulse(t,537.43,.19))
    sv=fx.grade(light.grade(sv,t,s),t,s)
    sv=trails.secondary.passby(sv,t,SECONDARY)
    return visor.finish(sv,t,s)
# Leave 1.51 m of radial clearance to the camera at the cut.
AXLE=norm((.46,-.77,.64))
ATTITUDE=quat(146, 200, 57)
STOP=1664.
ROCK=[(u,log(d)) for u,d in [(0,STOP),(.4,STOP+1240),(1,STOP+3100),(2,STOP+6200),
      (4,15700),(7,42000),(12,124000),(20,420000),(22,620000)]]

def sound(out):
    table=json.loads((HERE.parents[2]/'Audio/scene2/layers/layers.json').read_text(encoding='utf-8'))
    rows=['G 0 0.25 0.35 669']
    def sample(c,s):
        x=max(0,min((s-table['grid_from'])/table['grid_step'],len(c)-1))
        return tl.lerp(c[int(x)],c[min(int(x)+1,len(c)-1)],x-int(x))
    def curve(label,c):
        v=[]
        for i in range(END*4+1):
            t=i*.25
            a=sample(c,old(t) if t>=6 else t*2)
            # The astronaut hears vibration through the rail and his suit.
            # At the moment of breaking the score recedes, leaving breath.
            hush=bump(t,381.7,382.85,384.35,391.45)
            if label.startswith('L mus_'):
                a*=1-.91*hush
            if label.startswith('L mus_low '):
                a*=1+.19*bump(t,369,379.2,381,383)+.18*pulse(t,393,5)
            if label.startswith('L struct_groan '):
                a*=1+.32*bump(t,369,377.8,380.7,382.8)-.75*hush
            if label.startswith('L radio_static '):
                a+=.024*bump(t,50,54,56,62)+.04*bump(t,102,106,110,112)
                a*=1-.70*hush
                a+=.293*pulse(t,536.8,.238)+.096*pulse(t,537.4,.115)
            if label=='BG':
                a*=1+.12*bump(t,375,382,384.65,388)
            if label=='BR':
                a=max(a,30.8*bump(t,378,382.4,390,403))
            if label.startswith('L mus_tension '):
                a*=(1+.16*pulse(t,367,5))*(1-.108*bump(t,446,465,489,499))
            if label.startswith(('L struct_groan ','L heater_hum ')):
                a*=1.-.126*bump(t,451,463,485,496)
            if label.startswith('L mus_after '):
                a*=1+.25*pulse(t,556.4,6.7)+.535*pulse(t,604.,8.25)-.095*pulse(t,594.8,3.8)
            if label=='HG':
                a+=.40*bump(t,376,382.75,385.2,393)+.125*bump(t,547,555,557,567)+.165*bump(t,594,602,605,613)
            if label=='HB':
                a=max(a,111*bump(t,374,384,388,395),98*bump(t,540,545,566,570),110*bump(t,586,592,616,620))
            v.append('%.6g'%a)
        rows.append(label+' '+' '.join(v))
    for l in table['loops']:
        n=l['name']
        curve('L %s %g'%(n,table['files'][n]['seconds']),l['gain'])
    shots=[(playback(e['S']),e['file'],e['gain']) for e in table['events']]
    shots.extend((t,'relay_click',.18) for t,_ in DIAG)
    shots.extend((t,'hit_%d'%(i%5),.28+i*.018) for i,(t,_) in enumerate(STRIKES)
                 if all(abs(st-t)>.21 for st,n,g in shots if n.startswith('hit_')))
    shots.extend([(125.4,'tether_taut',.31),(228.7,'creak_2',.47),(347,'creak_0',.42),(365.7,'creak_5',.53),
                  (375.8,'creak_2',.49),(381.05,'creak_4',.55),(395.3,'creak_0',.41),
                  (536.84,'hit_1',.39),(536.95,'relay_click',.29),(537.36,'relay_click',.16),
                  (555.85,'visor_dim',.23),(602.85,'visor_dim',.25),(647.2,'relay_click',.16)])
    for t,n,g in sorted(shots): rows.append('E %.4f %s %.5f'%(t,n,g))
    for line in table['voice']:
        t=playback(line['S'])
        if line['file']=='line_09':t=416.3
        if line['file']=='line_11':t=496.8
        if line['file']=='line_12':t=511.25
        if line['file']=='line_15':t=649
        if line['file']=='line_16':t=662
        rows.append('V %.4f %s %.4f %.3f'%(t,line['file'],line['gain'],line['seconds']))
    rows.append('B 19 29')
    for l,c in [('BR',table['breath']['per_min']),('BG',table['breath']['gain']),
                ('HB',table['heart']['bpm']),('HG',table['heart']['gain'])]:
        curve(l,c)
    (out/'priliv_audio.txt').write_text('\n'.join(rows)+'\n',encoding='ascii',newline='\n')

def channel_order(table):
    # The release propagates SetVisibility through each actor hierarchy and
    # caches the last bit per channel. Always set suit roots first. Without
    # this rule starting at a chapter shows both hand poses simultaneously.
    return sorted(table,key=lambda name:(name.startswith('H|S_sf_'),name))
def export(out):
    out.mkdir(parents=True,exist_ok=True)
    sound(out)
    # Preserve the runtime channel layout.
    init=get(30)
    names=channel_order(init)
    cols=sum(map(len,init.values()))
    rows=END*20+1
    last={}
    with (out/'priliv.bin').open('wb') as f:
        for i in range(rows):
            sv=get(i/20)
            row=[]
            for k in names:
                a=sv[k]
                if k.startswith('T|'):
                    q=a[3:]
                    if k in last and sum(x*y for x,y in zip(last[k],q))<0:q=tuple(-x for x in q)
                    last[k]=q
                    a=a[:3]+q
                row.extend(a)
            f.write(struct.pack('<%df'%cols,*row))
    with (out/'priliv.txt').open('w',encoding='ascii',newline='\n') as f:
        f.write('%d %d 0.05 0\n'%(rows,cols))
        for k in names:f.write('%s %d\n'%(k,len(init[k])))
        for t,n in CHAPTERS:f.write('C|%s %g\n'%(n,t))
    print(rows,cols,len(names),out)
if __name__=='__main__':
    export(Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parents[1]/'Content/Scene2/Data')
