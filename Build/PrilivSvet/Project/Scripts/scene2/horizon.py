"""One angular frame for Earth, atmosphere and the free observer."""
from math import sin,cos,radians,sqrt,asin,degrees,exp
from s2_timeline import mul,quat,smooth,lerpv,lerp,add,sub,norm
import roche_orbit as orbit
import descent as d
from descent import qmul,curve
import visor

EARTH_Q=qmul(quat(15,0,0),quat(0,30,0))
IDENTITY=(0.,0.,0.,1.)
# Seconds, then offset above the tangent, azimuth along the limb and bank.
# A rotation about the line of sight is independent of both aim and FOV.
LOOK=[
 (497.,(14.,-1.,-8.)),(504.,(14.,0.,-9.)),(510.,(15.,0.,-14.)),
 (514.,(14.4,-.52,-19.4)),(518.,(13.5,.14,-23.8)),
 (522.,(12.3,.9,-26.8)),(526.,(11.85,.2,-15.7)),
 (531.,(9.45,.6,8.8)),(536.75,(7.6,4.2,27.2)),
 (542.,(5.6,11.8,39.9)),(549.,(.72,22.4,57.0)),
 (556.,(-3.8,26.8,62.)),(563.,(-6.7,27.1,54.8)),
 (568.,(-8.,22.4,38.)),(575.,(-7.1,4.,12.)),
 (581.,(-2.,-8.8,-4.)),(590.,(1.6,-17.3,-16.)),
 (596.,(1.05,-21.,-23.5)),(603.,(-2.99,-22.,-31.)),
 (611.,(-5.9,-18.8,-29.)),(618.,(-10.,-12.,-16.)),
 (624.,(-17.,-6.,-8.)),(633.,(-21.,3.,7.)),(646.,(-19.,5.,8.))]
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
    assign('V|SunColor',(1.,.96,.89,1.68))
    assign('V|EarthShine',(.49,.64,.87,.246))
    assign('P|CrackWidth',.53-.21*smooth(524.,544.,t))
    assign('P|CrackGlow',(.53+10.47*smooth(484.,513.2,t))*(1.-.93*smooth(522.,537.,t)))
    assign('P|GlobalDust',.21*smooth(538.,625.,t))
    assign('X|bias',.05)
    assign('X|white',.08*sv['X|white'][0])
    if 514.<=t<669.7:
        front,flash,burn,heat=sv['V|ImpactA']
        sv['V|ImpactA']=(front*(.7+.24*smooth(548.,665.,t)),flash*.21,burn*.54,heat*.4)

def observe(sv,t):
    d.evolve(sv,t)
    encounter(sv,t)
    e=sv['V|EarthRel'][:3]
    pos=mul(e,100.)
    sv['T|DustHost_56']=pos+EARTH_Q
    sv['T|DustHost_57']=pos+IDENTITY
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
