"""Dust and material response on the lunar and terrestrial sides of the encounter."""
import json,math
from math import sin,cos,exp,sqrt
from s2_timeline import smooth,keys,quat,lerp,lerpv,add,mul,sub,length,cross,norm
import roche_orbit as o
import s2_timeline as tl
MOTES=json.loads((o.HERE/'roche_dust.json').read_text())
def gauss(t,c,w):
    return exp(-((t-c)/w)**2)
def gate(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))
def aim(t,p,y,r):
    # Degrees around the physical station. Leave room above the far piece.
    if 217<t<372:
        pos=tl.moon_pos(t)
        az,el=tl.azel(pos)
        target=keys(t,[(217,(el,az)),(234,(8,-34)),(247,(6,-15)),(258,(10,-28)),(269,(12,-38)),
                (279,(12,-38)),(290,(11.8,-33)),(303,(12.8,-36.5)),(313,(12,-35)),
                (320,(11.0,-36.5)),(328,(11.9,-36.5)),(340,(12.5,-34)),
                (352,(11.1,-32.5)),(364,(7,-25)),(372,(4,-17))])
        w=gate(t,217,237,363,372)
        p=lerp(p,target[0]+.21*sin(t*.68)+.13*sin(t*.37),w)
        y=lerp(y,target[1]+.36*sin(t*.31),w)
    if t>410:
        dp,dy=keys(t,[(410,(0,0)),(425,(1,0)),(440,(-5,-1)),(446,(-6,-1)),
            (461,(1,3)),(474,(6,3)),(483,(5,3)),(490,(6,0)),(500,(0,0))])
        p+=dp;y+=dy
    return p,y,r

def dust(sv,t):
    import descent
    # Render the instanced field during the hidden warm-up and in flight.
    sv['K|Moon']=(o.RM*.977,)
    sv['H|SwarmHost']=(float(2.1<=t<4.2 or 327.<=t<669.25),)
    for j in range(3):
        sv['K|Body%d'%j]=(o.RM/50.,)
    sv['K|DustHost']=(1.,);sv['H|DustHost']=(1.,)
    sv['T|DustHost']=(0.,0.,0.,0.,0.,0.,1.)
    zero=(0.,0.,0.)
    ident=descent.I
    centre=descent.swarm(t) if 310<t<514 else zero
    def place(i,loc,r,frame=ident):
        name='DustHost_'+str(i)
        sv['H|'+name]=(float(r>.08),)
        sv['T|'+name]=mul(loc,100.)+frame
        sv['K|'+name]=(max(.001,r),)
    for i in range(56):place(i,zero,0.)
    if 310.<t<513.4:
        # Powder is released first. Clouds retain the launch tangent and
        # lose optical depth as the particles separate above the surface.
        for i,(born,pos,vel,size,life,frame) in enumerate(MOTES):
            age=t-born
            if not -.20<age<life+.20:continue
            a=max(age,0.);u=a/life
            loc=add(centre,add(pos,mul(vel,a)))
            rad=size*(1-exp(-a/(5.1+.66*(i%4))))*(1-.22*u)*(1-smooth(.43,1,u))
            rad*=.73*(1.-smooth(458.18,503.33,t))
            q=o.qmul(tuple(frame),quat(.9*a,-.39*a,.34*a))
            place(i,loc,rad,q)
        if 326.0<t<410.:
            # One common volume for the slits, bounded in world space.
            place(46,centre,3270.)
        for i,j in enumerate((3,4,5,7,8)):
            born,pos,vel,size,life,frame=MOTES[j]
            a=t-born-.4
            if -.15<a<25.3:
                loc=add(centre,add(pos,mul(vel,max(a,0.)*1.23)))
                rad=size*.46*gate(a,0.,7.,10.,25.)
                place(51+i,loc,rad,tuple(frame))
    for j in (0,2,1):
        elapsed=t-o.TIMES[j]
        if not -1.32<=elapsed<=39.42:continue
        n=descent.contacts()[j][1]
        e=descent.observer(t)
        # The shader follows the same support point on the planet as the
        # mesh. Hold its proxy still beyond both ends of the visible gate.
        centre=add(e,mul(n,o.RE))
        size=(1.,.89,.76)[j]
        place(46,centre,3370.*size)
        sv['H|DustHost_46']=(float(-1.05<=elapsed<=39.1),)
        if elapsed<.01:break
        # The cold, thin ejecta at the outer margin rise above the hot gas.
        # Most of the dense steam is integrated inside the volume instead.
        u=norm(cross(n,(0.,0.,1.)));v=cross(n,u)
        count=50 if j==0 else 46
        for m in range(0 if j==0 else 27,count):
            i=m if m<46 else m+1
            dt=elapsed-.39-.055*(m%23)-.74*(m%3)
            life=(16.7+4.7*sin(m*2.94)+.1*(m%13))*(1.5 if j==0 else .82)
            if dt<=-.18 or dt>=life+.18:continue
            s=tl.clamp(dt/life)
            angle=m*2.399963+.486*j
            tangent=add(mul(u,cos(angle)),mul(v,sin(angle)))
            launch=1.-(1.-s)**3
            arc=(.23+.11*cos(angle*5)+.064*sin(m*8.13))*launch*size
            normal=norm(add(n,mul(tangent,arc)))
            height=4.*s*(1.-s)*(265.+161.*cos(m*31.1)+216.*(m%4==1))*size
            loc=add(e,mul(normal,o.RE+height))
            rad=(223+134*(1+sin(3.19*m)))*launch*(1-smooth(.4,.99,s))*size
            q=o.z_to(norm(add(mul(normal,.66-s),tangent)))
            place(i,loc,rad,o.qmul(q,quat(0.,m*117.+dt*4.88,0.)))
        break
    import ejecta_dust
    ejecta_dust.fragments(place,t)

def grade(sv,t,s):
    def set1(k,v):sv[k]=(v,)
    o.apply(sv,t,s)
    dust(sv,t)
    # Fault network: propagation, localized maxima, rapid cooling after venting.
    if 288<=t:
        stress=keys(t,[(313,0.),(328,.19),(338,.325),(350,.454),(359,.512),(368,.584),
                       (378,.62),(383,.87),(389,.71),(412,.35),(452,.18),(536,.04),(628,0.)])
        heat=keys(t,[(316,0),(339,2.6),(352,6.7),(365,7.3),(379,11.2),(382.7,18.0),(384,23.7),(387,14.8),
                     (398,5.6),(435,2.9),(515,.52),(630,0.)])
        heat+=2.1*gauss(t,347,2.3)+3.3*gauss(t,366.2,1.7)+3.4*gauss(t,383.2,.7)
        set1('P|CrackWidth',stress)
        set1('P|CrackGlow',heat)
        # Dust veils sunlight over seconds. The shadow remains on the planet.
        dustshade=gate(t,379,397,430,484)
        sun=sv['V|SunColor']
        sv['V|SunColor']=lerpv(sun,(1.,.885,.765,1.23),dustshade)
        set1('P|GlobalDust',sv['P|GlobalDust'][0]+.065*dustshade)
        set1('X|bias',sv['X|bias'][0]-.38*gauss(t,383.7,2.0)+.19*dustshade)
        sky=sv['V|EarthShine']
        sv['V|EarthShine']=lerpv(sky,(.43,.61,.86,.57),gate(t,314,360,422,490))
        sun=sv['L|SunLight']
        sv['L|SunLight']=(sun[0]*(1-.41*dustshade),)+sun[1:]
        flash=gauss(t,383.0,1.3)+.41*gauss(t,384.8,1.2)
        sv['V|SunColor']=lerpv(sv['V|SunColor'],(1.,.805,.57,1.72),min(flash,1)*.49)
        set1('P|Corona',.75+.71*flash+.7*gauss(t,556.7,3)+.8*gauss(t,603.7,3))
    # As each surface is crushed, only its Earth-facing facets and the
    # astronaut's gloves receive the strong reflected light of the flare.
    hot=0.
    for i in range(3):
        age=t-o.TIMES[i]
        if 0.<=age<22.:
            hot+=(1.-exp(-age*5.8))*(exp(-age/2.6)+.46*gauss(age,5.6,4.9))
    # Visor attenuation is a short exposure pull around first contact.
    if 513.05<t<519.:
        age=s-410.
        removal=2.2*exp(-max(0.,age)/1.8) if age>=-.2 else 0.
        exposure=1.94*smooth(513.095,514.252,t)*exp(-max(0.,t-514.252)/1.79)
        set1('X|bias',sv['X|bias'][0]+(removal-exposure)*(1-smooth(517.,519.,t)))
    if hot:
        sky=sv['V|EarthShine']
        sv['V|EarthShine']=lerpv(sky,(1.,.605,.263,2.9),min(.94,hot*.91))
        color=sv['L|EarthLight']
        sv['L|EarthLight']=(color[0]+1.8*hot,)+lerpv(color[1:],(1.,.57,.26),min(hot,.80))
        # White balance recovers in a fraction of a second. A sustained
        # full-frame white fade would hide the dark silhouettes.
        after=min(abs(t-ti) for ti in o.TIMES)
        set1('X|white',max(sv['X|white'][0],.085*exp(-after/.24)))
    if 641.<t<669.7:
        # With the principal masses gone, the local debris sees reflected
        # light from the direction of Earth relative to the observer.
        w=smooth(641.,661.,t)
        sv['V|SunColor']=lerpv(sv['V|SunColor'],(1.,.93,.844,1.51),w)
        sv['V|MoonRel']=lerpv(sv['V|MoonRel'],(15.,-1.,5.,1.),w)
        sv['V|EarthShine']=lerpv(sv['V|EarthShine'],(.32,.62,1.,2.68),w)
    return sv
