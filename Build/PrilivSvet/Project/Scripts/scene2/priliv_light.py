"""Light, framing and secondary motion for the 690-second scene."""
from math import exp,pi,sin,cos,sqrt
import s2_timeline as tl
import roche_orbit as orbit
from s2_timeline import smooth,keys,quat,add,mul,sub,qrot,dirv,lerp,lerpv,norm

def gate(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))
def bell(t,c,w):
    return exp(-((t-c)/w)**2)

# Aim the chest a little toward the Moon during separation. Both IK and
# eye position use this turn, so the supporting hand still lands on the rail.
def chest(s):
    p,y,r=tl.cam_ypr(s)
    w=tl.turn_w(s)
    a=gate(s,232,262,340,370)
    # At a glancing angle the bar runs along the helmet. Follow the
    # Moon with the neck, keeping the chest level as the head passes
    # over the handrail. Both wrist IK and the eye pivot share this frame.
    tip=max(gate(s,129.,134.6,136.8,142.8),gate(s,141.,160.,173.6,188.7))
    pitch=lerp(p*w,.68+.41*sin(.26*s),tip)
    return y*w-12.5*a,pitch+7.3*a

def frame(s,p,y,r):
    dp,dy=keys(s,[(11,(0,0)),(25,(.5,-8)),(32,(.5,-5)),(46,(0,0)),
        (137,(0,0)),(152,(2,1)),(168,(1,2)),(181,(2,-1)),(202,(3,-2)),(221,(0,0)),
        (236,(5,2)),(256,(4,-1)),(275,(0,0)),(299,(2,-1)),(319,(3,4)),
        (332,(4,-2)),(345,(4,-7)),(369,(1,0)),(380,(0,0)),
        (410,(-2,3)),(440,(-1,5)),(444,(-2,2)),(469,(0,-1)),(482,(-1,1)),
        (496,(2,6)),(505,(1,6)),(516,(0,0))])
    return p+dp,y+dy,r

# Illumination keys. The fourth component is irradiance at the planet.
SUN=[(0,(.94,1,1,1.68)),(94,(.98,.98,1,1.53)),(140,(1,.93,.80,1.69)),
     (165,(1,.80,.52,1.80)),(187,(1,.91,.78,1.6)),(201,(1,.82,.53,1.78)),
     (222,(1,.93,.84,1.82)),(277,(.91,.99,1,1.86)),(318,(.96,.985,1,1.65)),
     (382,(1,.87,.69,1.74)),(423,(1,.81,.58,1.57)),(496,(1,.76,.53,1.46)),
     (540,(1,.84,.68,1.44)),(597,(1,.72,.56,1.29)),(630,(.87,.90,1,1.12)),(669,(1,.66,.42,1.24))]
def grade(sv,t,s):
    def set1(k,v):sv[k]=(v,)
    # Let the amber filter clear the glass when raised.
    sv['T|S_sf_filter']=(0.,-6.,0.)+quat(0,0,-97*smooth(14,25,s))
    # Let the neck ring and the raised filter follow the upward head
    # movement together. Neither the shoulder anchor nor mouse aim moves.
    if 141.<s<189.:
        up=gate(s,141.,160.,173.6,188.7)
        neck=quat(0.,0.,-17.1*up)
        for key in ('T|S_sf_helmet','T|S_sf_filter'):
            part=sv[key]
            sv[key]=qrot(neck,part[:3])+orbit.qmul(neck,part[3:])
    night=gate(t,59,85,113,140)
    eclipse=gate(t,153,166,201,214)
    blue=gate(t,141,162,303,351)
    onset=gate(t,314,374,405,443)
    contact=bell(t,165.3,2.8)+bell(t,201.4,2.2)
    split=bell(t,383.4,1.55)
    hot=bell(t,514.6,2.3)+.64*bell(t,556.5,2.35)+.82*bell(t,603.6,3.2)
    exhaust=smooth(513,547,t)
    incoming=gate(t,649,664,670,673)
    sun=keys(t,SUN)
    sv['V|SunColor']=sun
    set1('P|Corona',(.95+1.75*contact+.52*eclipse)*sv['P|Corona'][0])
    set1('P|RimGlow',sv['P|RimGlow'][0]*(1.95+.9*contact))
    set1('P|Stars',sv['P|Stars'][0]*(2.15+.5*night-.67*eclipse+.26*exhaust))
    set1('P|CityLights',.93+1.18*night+1.2*gate(t,247,271,310,386))
    set1('P|Tide',.82*gate(t,66,100,113,138)+gate(t,231,268,302,347)*(1.09+.14*sin(.2*t)))
    # Sun and Earth lights on the near layer. Cool fill on the gloves and an
    # amber key on the truss keep the planes legible against blue oceans.
    key=sv['L|SunLight'][0]
    sv['L|SunLight']=(key*(.86-.13*night+.39*incoming),1,.88-.14*onset-.32*incoming,.73-.19*onset-.51*incoming)
    ec=lerpv((.21,.54,1),(.99,.32,.09),exhaust)
    ec=lerpv(ec,(.18,.44,1),incoming)
    sv['L|EarthLight']=(.85+.22*night-.47*eclipse+.51*onset+2.8*hot+.39*exhaust+.44*incoming,)+ec
    # Atmospheric bounce, cool against the warm terminator, heats after impact.
    sky=lerpv((.30,.62,1),(.23,.55,1),blue)
    sky=lerpv(sky,(1,.33,.08),exhaust)
    sky=lerpv(sky,(.22,.49,1),incoming)
    bounce=sv['V|EarthShine'][3]*(1.20+.23*blue+.5*onset)+.45*hot
    sv['V|EarthShine']=sky+(bounce,)
    # Slight underexposure to keep the cloud highlights below white.
    bias=sv['X|bias'][0]
    set1('X|bias',bias-.12-.1*night-.14*eclipse-.23*contact+.12*onset+.17*split-.15*exhaust-.44*incoming)
    if t>=381:
        set1('P|GlobalDust',sv['P|GlobalDust'][0]*.79)
    # The blast crosses the oceans before overtaking the night side.
    if t>=514:
        age=t-514
        f,flash,burn,heat=sv['V|ImpactA']
        f=tl.pchip(min(age,155),[(0,0),(5,.144),(17,.342),(40,.626),(69,.905),(91,1.12),(121,1.37),(155,1.62)])
        heat=(4.3+5.8*hot+1.2*sin(.16*t)+.55*sin(.52*t))*smooth(514,524,t)
        sv['V|ImpactA']=(f,flash,burn,heat)
        set1('K|Plume',sv['K|Plume'][0]*(1+.27*bell(t,536,17)+.23*bell(t,567,8)))
    if t<669:
        set1('X|white',(.26*exp(-(t-514)/.262) if 514<=t<518 else 0.))
    ejecta(sv,t)
    drift(sv,s)
    closing(sv,t)
    return sv

# Convert km on the celestials layer to the local frame of the rotating station.
# The six additive sparks have finished their near-field sequence before the hits.
def ember(sv,i,world,r):
    root=sv['T|StationRoot']
    q=root[3:]
    u=add(mul(world,100),sub(sv['T|CAM'][:3],root[:3]))
    n='Spark'+str(i)
    sv['T|'+n]=qrot((-q[0],-q[1],-q[2],q[3]),u)+(0.,0.,0.,1.)
    sv['K|'+n]=(max(r,.0001),)
    sv['H|'+n]=(float(r>.03),)

def ejecta(sv,t):
    import descent
    if t<513.9:return
    # The white core cools, incandescent debris rises and then falls back along
    # ballistic arcs. Later impacts are shown at their own locations.
    for m,(start,d,radius,life) in enumerate([(514,descent.contacts()[0][1],118,12),(556,descent.contacts()[2][1],136,14),
                                             (603,descent.contacts()[1][1],155,12)]):
        dt=t-start
        if not -.1<=dt<=life+.2:continue
        a=norm(tl.cross(d,(0,0,1)));b=tl.cross(d,a)
        p=add(descent.observer(t),mul(d,tl.R_EARTH+8))
        r=radius*(1-exp(-max(0,dt)*4.2))*(.8*exp(-max(0,dt)*.7)+.46*exp(-max(0,dt)*.14))
        ember(sv,0,p,r*(1-smooth(life-3,life,dt)))
        for j in range(1,6):
            theta=2.40*j+.62*m
            direction=add(mul(a,cos(theta)),mul(b,sin(theta)))
            u=tl.clamp((dt-.08*j)/(life*(.62+.062*j)))
            ground=norm(add(d,mul(direction,u*(.14+.06*sin(8.2*j+m)))))
            z=4*u*(1-u)*(180+93*j+48*m)
            at=add(descent.observer(t),mul(ground,tl.R_EARTH+z))
            ember(sv,j,at,(6.7+1.14*j)*gate(u,0,.09,.35,.92)*(.85+.13*sin(3*j+dt)))

def closing(sv,t):
    # Hold black during the camera move. Fade in the curved horizon and stars
    # in a clean, text-free view of the aftermath.
    if t<669.7:return
    w=smooth(669.7,672.7,t)
    dt=t-674
    sv['X|focus']=(w*(1.-smooth(672.7,674.,t)),)
    sv['H|SuitP1']=(0.,)
    sv['T|CAM']=sv['T|CAM'][:3]+quat(lerp(20,32.85-.239*dt,w),lerp(38,-12.78+.46*dt,w),w*(-8.6+.15*dt))
    sv['X|fade']=(1-.978*gate(t,672.75,676.7,684.8,689.55),)
    sv['X|bias']=(-1.18,)
    sv['P|Stars']=(4.1,)
    sv['V|SunColor']=(.42,.58,1.,.8)
    sv['V|EarthShine']=(.25,.35,.8,.05)
    sv['L|EarthLight']=(.03,.08,.16,.27)
    sv['L|SunLight']=(.04,.10,.08,.12)
    sv['V|ImpactA']=(1.48,0.,1.,5.7)

def drift(sv,s):
    # Separate the three floating objects in depth and avoid a simultaneous
    # crossing on the narrow strip between the two discs.
    for i,(dx,dy,dz) in enumerate(((22,11,5),(30,19,-8),(-8,-7,-10))):
        k='T|Loose%d'%i
        u=max(0,s-204-6*i)
        p=sv[k]
        d=add(mul((dx,dy,dz),u*(1-exp(-u/8))),mul(tl.norm(tl.moon_pos(s)),7*u))
        sv[k]=add(p[:3],d)+p[3:]
