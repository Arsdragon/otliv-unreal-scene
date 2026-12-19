"""Grazing encounter in the observer's frame, with the planetary centre free
to move. All distances in km. Evaluate at any story time without a previous
frame, including reverse scrubbing and chapter starts.
"""
from functools import lru_cache
from math import acos, asin, cos, degrees, exp, pi, radians, sin, sqrt
import roche_orbit as body
from roche_orbit import RE,RM,COM,TIMES,qmul
from s2_timeline import add,sub,mul,dot,cross,length,norm,qrot,quat,lerpv,lerp,pchip,smooth,clamp

I=(0.,0.,0.,1.)
X,Y,Z=(1.,0.,0.),(0.,1.,0.),(0.,0.,1.)
DUR=(39.,23.,22.)
HIT=TIMES[0]
D=8080.
AZ=43.
BETA=degrees(asin(RE/D))+1.65
R=quat(0,0,-AZ)
UP=qrot(R,(-sin(radians(BETA)),0.,cos(radians(BETA))))
RIGHT=qrot(R,Y)
DEPTH=cross(UP,RIGHT)
GROUND=mul(UP,RE)
GRAZE=add(mul(X,D),mul(UP,RE+RM))
ELEV=degrees(asin(dot(qrot(R,Z),norm(GRAZE))))
def inv(q):return mul(q,-1.)+(q[3],)
def unit4(q):
    d=sqrt(sum(j*j for j in q))
    return tuple(j/d for j in q)
def slerp(a,b,u):
    c=sum(i*j for i,j in zip(a,b))
    if c<0:b=tuple(-x for x in b);c=-c
    if c>.99995:return unit4(lerpv(a,b,u))
    theta=acos(min(1.,c))
    return tuple((sin(theta*(1.-u))*x+sin(u*theta)*y)/sin(theta) for x,y in zip(a,b))

def axis(v,degrees):
    angle=radians(degrees)*.5
    return mul(norm(v),sin(angle))+(cos(angle),)

def curve(t,keys):
    return keys[-1][1] if t>=keys[-1][0] else pchip(t,keys)

# Present the near side. The main cut plane lies across the impact normal,
# so the three rigid masses enter the atmosphere one after another.
FACE=qmul(quat(0,180,0),inv(quat(-4.,-3.,0.)))
Q=qmul(qmul(R,quat(ELEV,0,286.)),FACE)
LOCK=387.42

@lru_cache(4)
def observer(t):
    return (curve(t,((370.,12370.),(387.,12370.),(423.,12080.),(450.,11260.),
        (476.,9940.),(495.,8950.),(506.,8390.),(514.,D),(524.,7835.),
        (532.,7760.),(539.,7890.),(556.,8520.),(580.,9530.),
        (603.,9310.),(612.,9920.),(626.,11690.),(647.,12370.),(690.,12370.))),0.,0.)

@lru_cache(8)
def base_time(t):
    # The brittle fines move first. The mantle does not separate until
    # the shock has travelled through the entire leading hemisphere.
    if t<=371:return t
    if t<514:return curve(t,((371.,371.),(378.,372.),(394.,373.5),(450.,374.),(514.,374.5)))
    return 374.5+1.84*body.ramp(t-514.,3.5)

def opening(t):
    # Close the acceleration curve continuously before switching to
    # the independent upper-slab trajectories.
    v=base_time(t)
    return v-body.ramp(v-LOCK+1.,2.)

@lru_cache(8)
def reference(t):
    if t>=HIT:return Q
    a=body.normal_frame(min(t,404.))[1]
    return slerp(a,Q,curve(t,((383.,0.),(400.,.018),(425.,.115),(443.,.302),
       (476.,.76),(493.,.946),(509.,.998),(514.,1.))))

def matrix(q):
    import numpy as np
    return np.array([qrot(q,e) for e in (X,Y,Z)])

def support(i,q,offset):
    """Radial altitude that makes the minimum distance of the actual
    triangular mesh's vertices to the sphere equal to its radius.
    Offset is the mass centre before the radial translation.
    """
    import numpy as np
    w=body.vertices()[i]@matrix(q)+offset
    depth=w@UP
    roots=RE**2+depth**2-np.einsum('ij,ij->i',w,w)
    shift=np.sqrt(np.maximum(0,roots))-depth
    shift[roots<0]=-np.inf
    j=shift.argmax()
    point=w[j]+shift[j]*np.asarray(UP)
    return float(shift[j]),norm(tuple(map(float,point)))

def loosen(i,local,pose):
    start,frame=body.normal_frame(local)
    change=qmul(pose,inv(frame))
    pivot,q=body.big(i,local)
    qt=qmul(change,q)
    return qrot(change,sub(pivot,start)),qt

@lru_cache(None)
def origin():
    centres=[]
    for i in range(3):
        p,q=loosen(i,LOCK,Q)
        centres.append((add(p,qrot(q,COM[i])),q))
    p,q=loosen(0,opening(HIT),Q)
    radial,foot=support(0,q,add(p,qrot(q,COM[0])))
    return radial,foot,centres

@lru_cache(8)
def nominal(t):
    if t<383:return body.normal_frame(t)[0]
    radial=origin()[0]
    if t<HIT:
        d=curve(t,((383.,9613.),(388.,9539.),(405.,9304.),(428.,9156.),
                   (457.,9004.),(482.,8807.),(498.,8609.),(506.,8396.),
                   (511.,radial+111.),(514.,radial)))
        beta=curve(t,((383.,69.95),(405.,68.2),(431.,65.25),(460.,60.66),
                  (483.,56.21),(501.,53.90),(514.,BETA),(520.,BETA)))
        phi=curve(t,((383.,71.7),(412.,72.5),(437.,67.4),(466.,56.),
                     (495.,46.2),(514.,AZ),(520.,AZ)))
        n=qrot(quat(0,0,-phi),(-sin(radians(beta)),0.,cos(radians(beta))))
        now=add(observer(t),mul(n,d))
        if t<403:
            return lerpv(body.normal_frame(t)[0],now,smooth(383,403,t))
        return now
    return add(observer(t),mul(UP,radial-37.*(t-HIT)))

def extra_turn(i,t):
    duration=TIMES[i]-HIT
    age=t-HIT
    if i==0:return I
    dt=age if age<=duration else duration+5.5*(1.-exp((duration-age)/5.5))
    # No instantaneous angular impulse at the moment of first contact.
    angle=(body.ramp(dt-11.,15.)/(duration-18.5))
    return axis((Y,add(UP,mul(DEPTH,-1.8)),add(UP,mul(DEPTH,1.3)))[i],(0.,31.,-21.)[i]*angle)

# The upper pieces are thrown in opposite directions along the horizon.
def lateral(i,t):
    if i==0:return (0.,0.,0.)
    age=t-HIT
    life=TIMES[i]-HIT
    dt=age if age<=life else life+6.*(1.-exp((life-age)/6.))
    v=body.ramp(dt-9.,14.)/(life-16.)
    return mul(add(mul(RIGHT,(0.,-2530.,2180.)[i]),mul(DEPTH,(0.,355.,120.)[i])),v)

@lru_cache(None)
def contacts():
    r,foot,initial=origin()
    values=[(r,foot,0.)]
    for i in [1,2]:
        c,q=initial[i]
        shift=add(c,lateral(i,TIMES[i]))
        a=qmul(extra_turn(i,TIMES[i]),q)
        d,n=support(i,a,shift)
        values.append((d,n,r-d))
    return values

def sink(i,t):
    # Impact takes place at zero altitude. After penetration the core is
    # entirely buried before the mesh is culled. Its size stays constant.
    start=TIMES[i]
    dt=t-start
    u=dt/DUR[i]
    speed=(37.,41.,75.)[i]
    return speed*dt+(3430.-speed*DUR[i])*smooth((.28,.09,.10)[i],1.,u)

def fall(i,t):
    if i==0:return sink(i,t)
    end=TIMES[i]
    travel=contacts()[i][2]
    if t>end:return travel+sink(i,t)
    dt=t-HIT
    if dt<9.:return dt*37.
    duration=end-HIT-9.
    # The radial braking of each upper slab and its final free fall.
    return body.spline((9.*37.,0,0),(37.,0,0),(travel,0,0),
                 ((0.,41.,75.)[i],0,0),dt-9.,duration)[0]

def major(i,t):
    if t<HIT:
        p,q=loosen(i,opening(t),reference(t))
        return add(nominal(t),p),q
    t=min(t,TIMES[i]+DUR[i])
    r,_,initial=origin()
    pos,q=initial[i]
    if t<HIT+12.:
        pivot,q=loosen(i,opening(t),Q)
        pos=add(pivot,qrot(q,COM[i]))
    qc=qmul(extra_turn(i,t),q)
    c=add(add(observer(t),pos),add(mul(UP,r-fall(i,t)),lateral(i,t)))
    return sub(c,qrot(qc,COM[i])),qc

@lru_cache(8)
def change_of_frame(t):
    return qmul(reference(t),inv(body.normal_frame(min(395.,base_time(t)))[1]))

@lru_cache(8)
def swarm(t):
    if t<HIT:return nominal(t)
    dt=t-HIT
    # Keep a linear shared reference in orbital space during the falling
    # curtains. Their launch velocities are measured relative to it.
    return add(observer(t),mul(UP,origin()[0]-37.*dt))

def minor(i,t):
    phase=base_time(t)
    pos,rot,_=body.chip(i,phase,(0.,0.,0.))
    q=change_of_frame(t)
    u=max(0.,t-525.)
    if i==8:
        pos=add(pos,mul(norm(body.BASIS[8]),10.6*body.ramp(phase-383.,4.)))
    pos=qrot(q,pos)
    if i==5:
        pos=add(pos,mul((19.,-24.,-6.),body.ramp(t-525.,5.)))
    return add(swarm(t),sub(pos,mul(UP,.182*u*u))),qmul(q,rot)

@lru_cache(None)
def minor_hits():
    """Solve the first ground interception and the last visible sample once.
    Keep the shard in flight when it only grazes the atmosphere."""
    import numpy as np
    out={}
    for i in range(3,36):
        vertices=body.vertices()[i]+COM[i]
        def eval_at(t):
            p,q=minor(i,t)
            points=vertices@matrix(q)+sub(p,observer(t))
            return np.linalg.norm(points,axis=1)-RE,points
        first=None
        for step in range(2*510,2*670):
            t=step*.5
            h,p=eval_at(t)
            if first is None and h.min()<=0.:
                a,b=t-.5,t
                for _ in range(23):
                    mid=(a+b)*.5
                    if eval_at(mid)[0].min()>0:a=mid
                    else:b=mid
                hit,w=eval_at(b)
                first=(b,norm(tuple(map(float,w[hit.argmin()]))))
                out[i]=first+(700.,)
            if first is not None and h.max()<-1.:
                out[i]=first+(t+.1,)
                break
    return out

def evolve(sv,t):
    e=observer(t)
    sv['V|EarthRel']=e+(RE,)
    sv['V|ImpactDir']=body.tl.earth_local(contacts()[0][1])+(max(-1.,t-HIT),)
    # These two vectors carry the normals of the later strikes to the
    # surface, atmospheric and ejecta shaders. Ages outside the active pool.
    for i,slot in [(2,6),(1,7)]:
        sv['V|Imp'+str(slot)]=body.tl.earth_local(contacts()[i][1])+(-100.,)
    if t<371.:return
    contacts_small=minor_hits()
    for i in range(3):
        key='Body%d'%i
        pos,q=major(i,t)
        sv['T|'+key]=mul(pos,100.)+q
        sv['K|'+key]=(RM/50.,)
        sv['H|'+key]=(float(t<TIMES[i]+DUR[i]),)
    for i in range(3,36):
        key='Chunk%02d'%(i-2)
        pos,q=minor(i,t)
        sv['T|'+key]=mul(pos,100.)+q
        end=contacts_small[i][2] if i in contacts_small else 700.
        sv['H|'+key]=(float(t<min(end,669.23)),)
    sv['T|SwarmHost']=mul(swarm(t),100)+I
    center=nominal(t)
    radius=RM
    if t>=514.:
        # Keep the occultation over the leading mass. Its projected shadow
        # recedes with the surviving cross section as it falls below the limb.
        center=major(0,t)[0]
        radius=RM*(1.-.999*smooth(528.,548.,t))
        for i,a,b,c in [(2,540.,549.,571.),(1,570.,581.,622.)]:
            if t<=a:continue
            v,q=major(i,t)
            main=add(v,qrot(q,COM[i]))
            center=lerpv(center,main,smooth(a,b,t))
            radius+=(.57 if i==2 else .65)*RM*smooth(a,b,t)*(1.-smooth(TIMES[i]+.7,c,t))
    sv['V|MoonRel']=center+(radius,)
