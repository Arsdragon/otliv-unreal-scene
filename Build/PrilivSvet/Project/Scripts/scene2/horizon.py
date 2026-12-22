"""One angular frame for Earth, atmosphere and the free observer."""
from math import sin,asin,degrees,exp
from s2_timeline import dirv,mul,quat,smooth,lerpv,lerp,add,sub
import roche_orbit as orbit
import descent as d
from descent import qmul
import visor

EARTH_Q=qmul(quat(15,0,0),quat(0,30,0))
IDENTITY=(0.,0.,0.,1.)
# Seconds, then offset above the tangent, azimuth along the limb and bank.
# A rotation about the line of sight is independent of both aim and FOV.
LOOK=[
 (497.,(14.,-1.,-8.)),(504.,(14.,0.,-9.)),(510.,(15.,0.,-14.)),
 (514.,(15.5,-.52,-19.4)),(518.,(16.3,.14,-23.8)),
 (522.,(16.25,.9,-26.8)),(526.,(17.65,.2,-15.7)),
 (531.,(15.9,.6,10.7)),(536.75,(12.3,4.2,36.5)),
 (542.,(8.7,11.8,59.9)),(549.,(1.38,24.7,90.0)),
 (556.,(-3.05,31.9,111.)),(563.,(-7.72,31.7,107.3)),
 (568.,(-9.,27.3,83.4)),(575.,(-5.2,8.6,47.5)),
 (581.,(-1.,-9.4,19.)),(590.,(1.6,-22.3,-8.)),
 (596.,(1.56,-26.7,-25.)),(603.,(-.5,-31.5,-52.)),
 (611.,(-5.04,-27.5,-66.)),(618.,(-12.4,-17.1,-47.7)),
 (624.,(-17.,-8.,-28.)),(633.,(-21.,3.,7.)),(646.,(-19.,5.,8.))]
def camera(t):
    h,y,bank=visor.curve(t,LOOK)
    a=degrees(asin(d.RE/d.observer(t)[0]))
    parent=qmul(d.R,quat(a,0.,0.))
    # Small, damped vibration through the suit. Do not filter the user's look.
    p,r,b=(0.,0.,0.)
    for ts,m in ((514.,.8),(556.,.57),(603.,.73)):
        u=t-ts
        if 0<u<4.5:
            v=m*exp(-u*1.35)*smooth(0.,.18,u)
            p+=v*.48*sin(9.3*u)
            r+=v*.18*sin(13.6*u)
            b+=v*.36*sin(7.39*u)
    return qmul(parent,quat(h+p+.132*sin(t*.92),y+r+.18*sin(t*.51),bank+b))

def encounter(sv,t):
    # Soft exposure pull from the release to the first grazing angle.
    # Temperature is a property of the local material, not a colour filter.
    if t<450.:return
    amount=smooth(450.,503.,t)*(1.-smooth(625.,647.,t))
    def assign(key,target):
        if isinstance(target,tuple):
            sv[key]=lerpv(sv[key],target,amount)
        else:sv[key]=(lerp(sv[key][0],target,amount),)
    # Crossing the vapour shadow reveals the second plate in reflected
    # blue light. Allow the eye to recover before the third bright contact.
    shade=smooth(535.,553.,t)*(1.-smooth(564.,588.,t))
    assign('V|SunColor',lerpv((1.,.96,.89,1.68),(.68,.804,.964,.54),shade))
    assign('V|EarthShine',lerpv((.49,.64,.87,.246),(.29,.54,.76,.15),shade))
    assign('P|CrackWidth',.53-.21*smooth(524.,544.,t))
    assign('P|CrackGlow',(.53+10.47*smooth(484.,513.2,t))*(1.-.93*smooth(522.,537.,t)))
    assign('P|GlobalDust',.21*smooth(538.,625.,t))
    assign('X|bias',.05-1.17*shade)
    assign('X|white',.08*sv['X|white'][0])
    if 514.<=t<669.7:
        front,flash,burn,heat=sv['V|ImpactA']
        sv['V|ImpactA']=(front*(.7+.24*smooth(548.,665.,t)),flash*.21,burn*.54,heat*.4)

# Relative free-flight vector in metres in a fixed frame at first contact.
# It stays independent of both the camera spline and real-time look input.
TRANSIT=(88.,-53.,-29.)
VELOCITY=(4.65,2.4,-5.6)
def shuttle(sv,t):
    dt=t-520.
    # At the close fly-by the spacecraft is travelling away below the
    # observer. Its nose is above the velocity vector as the vehicle rolls.
    basis=camera(520.)
    center=d.qrot(basis,add(TRANSIT,mul(VELOCITY,dt)))
    q=qmul(basis,quat(3.,13.,-15.7+1.34*dt))
    # The static mesh inherited the vertical (0..100) cm bounds. Compensate
    # for the pivot below its centre, including the axial bank.
    pivot=sub(mul(center,100.),d.qrot(q,(0.,0.,1900.)))
    sv['T|Plume']=pivot+q
    sv['K|Plume']=(38.,)
    sv['H|Plume']=(float(t<669.23),)

def relaxed(sv,t):
    # The arms settle as angular velocity falls after the release. Swing the
    # entire chain around each shoulder. This retains the padded joint overlaps,
    # wrist registration and bone lengths even at a direct chapter start.
    if t<501. or t>=669.2:return
    for side,delay in (('L',0.),('R',1.24)):
        rest=smooth(501.57+delay,508.37+delay,t)
        brace=smooth(641.+delay,653.6+delay,t)
        response=1.84*exp(-((t-516.23-delay*.5)/1.86)**2)
        pitch=(17.5+.7*sin(.97*t+delay)+response)*rest*(1.-brace)
        pitch-=brace*(2.2+1.26*sin(t*.41+delay)+5.1*smooth(665.4+delay,668.8,t))
        turn=quat(0.,0.,pitch)
        base=sv['T|S_sf_uparm_'+side][:3]
        for joint in ('uparm','forearm','hand_free','hand_grip'):
            k='T|S_sf_'+joint+'_'+side
            p=sv[k]
            sv[k]=add(base,d.qrot(turn,sub(p[:3],base)))+qmul(turn,p[3:])

def sunrise(sv,t,pos):
    # Compressed orbital sweep. A common rotation carries stars, Sun,
    # specular reflection and the near-field shadows. The lunar pass
    # starts after the reference frame has settled on the eclipse line.
    dusk=smooth(8.,92.,t)
    dawn=smooth(100.,145.,t)
    az=lerp(-107.+24.*dusk,-128.,dawn)
    el=lerp(28.-12.*dusk,24.,dawn)
    L=dirv(az,el)
    disc=quat(el,az,0.)
    celestial=qmul(disc,d.inv(quat(24.,-128.,0.)))
    sv['T|DustHost_58']=mul(L,6000000.)+IDENTITY
    sv['T|DustHost_59']=mul(L,6100000.)+IDENTITY
    sv['T|DustHost_60']=(0.,0.,0.)+celestial
    sv['T|SunLight']=(0.,0.,0.)+quat(-el,180.+az,0.)
    sv['V|SunDir']=L+(0.,)
    # Rotate the ground, not the terminator. Both return to the impact
    # coordinate system well before the first meteors enter the atmosphere.
    longitude=77.*(1.-smooth(-12.,232.,t))
    earth=qmul(EARTH_Q,quat(0.,longitude,0.))
    sv['T|DustHost_56']=pos+earth
    sv['T|DustHost_57']=pos+IDENTITY

def observe(sv,t):
    d.evolve(sv,t)
    encounter(sv,t)
    shuttle(sv,t)
    relaxed(sv,t)
    e=sv['V|EarthRel'][:3]
    pos=mul(e,100.)
    sunrise(sv,t,pos)
    if t>=471.:
        # After it breaks loose, the spinning panel misses the sight line.
        p=sv['T|WingR']
        v=orbit.ramp(t-471.,4.0)
        sv['T|WingR']=add(p[:3],mul((-31.,115.,-186.),v))+p[3:]
    if 497.3<t<645.:
        p=sv['T|CAM']
        weight=smooth(497.3,510.94,t)*(1.-smooth(625.,645.,t))
        sv['T|CAM']=p[:3]+d.slerp(p[3:],camera(t),weight)
    return sv
