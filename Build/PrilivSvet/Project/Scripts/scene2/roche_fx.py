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
    # Render the instanced field during the hidden shader warm-up and in flight.
    sv['K|Moon']=(o.RM*.977,)
    sv['H|SwarmHost']=(float(2.1<=t<4.2 or 327.<=t<669.25),)
    for j in range(3):
        sv['K|Body%d'%j]=(o.RM/50.*o.remaining(j,t),)
    sv['K|DustHost']=(1.,);sv['H|DustHost']=(1.,)
    sv['T|DustHost']=(0.,0.,0.,0.,0.,0.,1.)
    centre=o.swarm_centre(t) if 310<t<514 else (0.,0.,0.)
    hits=o.contact_data()
    zero=(0.,0.,0.)
    identity=quat(0,0,0)
    def add_fan(i,loc,rad,frame):
        name='DustHost_'+str(i)
        sv['H|'+name]=(float(rad>.08),)
        sv['T|'+name]=mul(loc,100)+frame
        sv['K|'+name]=(max(rad,.001),)
    # During each of the three impacts the older, now dispersed fans
    # can be used again as outward-moving ejecta curtains.
    impact=None
    for j in (0,2,1):
        dt=t-o.TIMES[j]
        if -.5<=dt<36:
            d=hits[j][1]
            ax=norm(cross(d,(0,0,1)));ay=cross(d,ax)
            impact=(dt,d,ax,ay,j)
    for i,(born,pos,vel,size,life,frame) in enumerate(MOTES):
        loc=zero;q=identity;rad=0.;age=t-born
        if -.20<age<life+.20:
            a=max(age,0.);u=a/life
            loc=add(centre,add(pos,mul(vel,a)))
            rad=size*(1-exp(-a/(5.1+.66*(i%4))))*(1-.22*u)*(1-smooth(.43,1,u))
            rad*=1.-smooth(508.18,513.33,t)
            q=o.qmul(tuple(frame),quat(.9*a,-.39*a,.34*a))
        if impact:
            dt,d,ax,ay,j=impact
            a=max(0.,dt-.081*(i%10))
            life=24+6.2*sin(i*.7)+.3*(i%11)
            u=min(1.,a/life)
            phi=i*2.39996+j*.65
            tang=add(mul(ax,cos(phi)),mul(ay,sin(phi)))
            direction=norm(add(d,mul(tang,(.18+.14*cos(i))*(1-exp(-a/8)))))
            h=(340+245*sin(i*.38)+72*(i%5))*u*4*(1-u)
            loc=add(o.E,mul(direction,o.RE+h))
            rad=(212+124*(i%3==0)+130*(1+sin(i*36)))*(1-exp(-a/2.3))*(1-smooth(.49,1,u))
            q=o.z_to(norm(add(mul(direction,.77-u),mul(tang,1.06))))
            if i<o.RAYS:
                # A moving turbulent curtain hugs the actual intersection line
                # between the plate and the globe. It lingers briefly after entry.
                end=(len(o.profile(j))-1)*.25
                a=max(0.,dt-.09*(i%3))
                contact,tang,pitch=o.front(j,a,i)
                onset=1.-exp(-1.61*a)
                wake=max(0.,a-end)
                # Material displaced along the surface stays lower than the
                # outer plume. Longer exposed arcs eject a broader curtain.
                size=463.+101.*sin(i*15.17)+112.*sin(i*1.529)+1.74*min(334.,pitch)
                lift=(54.+31*sin(i*19+.5*a)+.17*pitch)*onset+34.*wake
                spill=(59+54*(i%3)+.48*pitch)*onset+58.*wake
                loc=add(o.E,add(mul(contact,o.RE+lift),mul(tang,spill)))
                rad=size*onset*(1.-smooth(end-.6,end+7.15,a))
                q=o.z_to(norm(add(mul(contact,.68),mul(tang,1.0))))
                q=o.qmul(q,quat(0,i*117.+6.*a+3.*sin(a*.9+i),0))
            else:
                # Fast, shallow rays of steam outside the compressed rim.
                # A tenth of a second of delay spreads the individual bursts.
                r=i-o.RAYS
                a=max(0.,dt-.083*r)
                life=(len(o.profile(j))-1)*.25
                u=(r*5+j*2)%o.RAYS
                contact,tang,pitch=o.front(j,a*.94,u)
                speed=1-exp(-a/(2.45+.53*cos(i)))
                length_=speed*(700.+150*sin(i*7.53)+1.36*pitch)
                lift=speed*(96+113*(.5+.5*cos(i*2.3)))+max(0.,a-life)*44.
                origin=norm(add(contact,mul(tang,length_/o.RE)))
                loc=add(o.E,mul(origin,o.RE+lift))
                rad=(944.+229*sin(i*2.25)+pitch*.84)*speed*(1-smooth(life+.16,life+9.,a))
                q=o.qmul(o.z_to(norm(add(tang,mul(contact,.41)))),quat(0,16*a+117*i,0))
        add_fan(i,loc,rad,q)
    # Multiple independently developing jets at the impact site. The external
    # shell of each fountain fades at the top with the original plume material.
    for i in range(5):
        loc=zero;q=identity;rad=0.
        if impact:
            dt,d,ax,ay,k=impact
            age=max(0.,dt-.39*i)
            phi=i*2.39996+.8*k
            tang=add(mul(ax,cos(phi)),mul(ay,sin(phi)))
            origin=norm(add(d,mul(tang,.014*i*(1-exp(-age/3.)))))
            loc=add(o.E,mul(origin,o.RE-15.))
            lean=.14+.29*i+.59*(1-exp(-age/7.))
            q=o.z_to(norm(add(d,mul(tang,lean))))
            rad=(3530-248*i+370*sin(phi))*(1-exp(-age/(6.5+.1*i)))*(1-smooth(15.+.62*i,31.+i*.72,age))
            if i>=2:
                # Anchor the shorter lateral jets to the moving edge rather
                # than letting them rise through the centre of solid rock.
                n=((5,13,29),(3,9,15),(17,8,3))[k][i-2]
                age=max(0.,dt-.146*(i-2))
                life=(len(o.profile(k))-1)*.25
                base,tangent,span=o.front(k,age,n)
                drift=1-exp(-age*1.17)
                foot=norm(add(base,mul(tangent,(127.+span*.83)*drift/o.RE)))
                loc=add(o.E,mul(foot,o.RE-63.))
                lean=1.82+.37*sin(.35*age+17.63*i)+.59*exp(-age*.26)
                q=o.z_to(norm(add(foot,mul(tangent,lean))))
                rad=(2110.+223*sin(12.7*i+k)+1.33*span)*(1-exp(-age*.48))*(1-smooth(life-.94,life+7.38,age))
        add_fan(46+i,loc,rad,q)
    # A few brief luminous grains at the advancing fracture tip, then
    # at the base of the ejecta cone. Each is occluded by actual geometry.
    for i,j in enumerate((3,4,5,7,8)):
        born,pos,vel,size,life,frame=MOTES[j]
        a=t-born
        loc=zero;rad=0.
        if -.15<a<10.:
            loc=add(centre,add(pos,mul(vel,max(a,0.)*.64)))
            rad=(696,822,676,431,618)[i]*gate(a,0,.27,.31,7)*(.81*exp(-a*.88)+.33*exp(-a*.18))
        if impact:
            dt,d,ax,ay,k=impact
            age=max(0.,dt-.14*i)
            phi=i*2.39996+k
            tang=add(mul(ax,cos(phi)),mul(ay,sin(phi)))
            direction=norm(add(d,mul(tang,(i>0)*(.19+.067*cos(i))*(1-exp(-age/4.6)))))
            h=(40+92*i)*max(0.,4*(age/12)*(1-age/12))
            loc=add(o.E,mul(direction,o.RE+h))
            rad=(1745 if not i else 1380)*(1-exp(-age*3.4))*(.86*exp(-age*.31)+.41*exp(-age*.05))*(1-smooth(8,14,age))
            if i:
                life=(len(o.profile(k))-1)/4.
                # A few shifting hot cores at the back of the vapour curtain.
                contact,tangent,width=o.front(k,age,i*9-6)
                h=(73+34*sin(7.23*i+age))*(1-exp(-age*.83))
                loc=add(o.E,add(mul(contact,o.RE+h),mul(tangent,(85.+width*.6)*(1.-exp(-age*1.23)))))
                rad=(580+140*sin(i*4.7+age*1.4)+.83*width)*gate(age,0,1.05,life-2.2,life+.84)
                rad*=.76+.19*sin(1.41*age+4.93*i)+.12*cos(2.21*age+8.31*i)
        add_fan(51+i,loc,rad,identity)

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
