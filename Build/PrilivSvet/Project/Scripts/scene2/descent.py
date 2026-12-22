"""Grazing encounter in the observer's frame, with the planetary centre free
to move. All distances in km. Evaluate at any story time without a previous
frame, including reverse scrubbing and chapter starts.
"""
from functools import lru_cache
from math import acos, asin, cos, degrees, exp, pi, radians, sin, sqrt
import roche_orbit as body
import plates
from roche_orbit import RE,RM,COM,TIMES,qmul
from s2_timeline import add,sub,mul,dot,cross,length,norm,qrot,quat,lerpv,lerp,pchip,smooth,clamp

I=(0.,0.,0.,1.)
X,Y,Z=(1.,0.,0.),(0.,1.,0.),(0.,0.,1.)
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
LOCK=397.75

@lru_cache(4)
def observer(t):
    return (curve(t,((370.,12370.),(387.,12370.),(423.,12080.),(450.,11260.),
        (476.,9940.),(495.,8950.),(506.,8390.),(514.,D),(517.,8040.),
        (525.,8360.),(535.,8680.),(544.,8710.),(556.,8520.),(580.,9530.),
        (603.,9310.),(612.,9920.),(626.,11690.),(647.,12370.),(690.,12370.))),0.,0.)

@lru_cache(8)
def base_time(t):
    # A fast first rupture lifts the outer plates. They drift with the
    # lunar frame until the leading mass meets the limb of the planet.
    if t<=371:return t
    if t<514:return curve(t,((371.,371.),(377.,376.8),(382.8,381.65),
        (386.,384.46),(392.,385.56),(411.,385.96),(445.,386.27),
        (490.,386.56),(507.,386.69),(514.,386.7)))
    return 386.7+1.75*body.ramp(t-514.,3.5)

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
    group=plates.GROUPS[i]
    w=np.vstack([plates.solids(body.GEOM)[k][0] for k in group])*RM-COM[i]
    w=w@matrix(q)+offset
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
    return axis((Y,add(UP,mul(DEPTH,-1.8)),add(UP,mul(DEPTH,1.3)))[i],(0.,31.,-17.)[i]*angle)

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

def fall(i,t):
    # The whole body stops descending at first contact. Compression is
    # resolved by the individual rigid pieces, never a hidden burial.
    if i==0:return 0.
    end=TIMES[i]
    travel=contacts()[i][2]
    if t>=end:return travel
    dt=t-HIT
    if dt<7.:return 0.
    duration=end-HIT-7.
    return body.spline((0.,0.,0.),(0.,0.,0.),(travel,0,0),
                 ((0.,41.,75.)[i],0,0),dt-7.,duration)[0]

@lru_cache(32)
def major(i,t):
    if t<HIT:
        p,q=loosen(i,opening(t),reference(t))
        return add(nominal(t),p),q
    r,_,initial=origin()
    if i==0:
        # Hold the shared base at the contact altitude while the pressure
        # front crosses the slab. Each cell carries its own impulse.
        pivot,q=loosen(i,opening(HIT),Q)
        return add(observer(t),add(pivot,mul(UP,r))),q
    pos,q=initial[i]
    if t<HIT+12.:
        pivot,q=loosen(i,opening(t),Q)
        pos=add(pivot,qrot(q,COM[i]))
    qc=qmul(extra_turn(i,t),q)
    # The upper slabs lift from the shock before falling on either side.
    lift=(960. if i==2 else 860.)*smooth(516.1,527.,t)*(1.-smooth(528.,TIMES[i]-3.,t))
    c=add(add(observer(t),pos),add(mul(UP,r+lift-fall(i,t)),lateral(i,t)))
    return sub(c,qrot(qc,COM[i])),qc

@lru_cache(8)
def swarm(t):
    if t<HIT:return nominal(t)
    dt=t-HIT
    # Keep a linear shared reference in orbital space during the falling
    # curtains. Their launch velocities are measured relative to it.
    return add(observer(t),mul(UP,origin()[0]-37.*dt))

def minor(i,t):
    phase=base_time(t)
    if i in plates.EJECTED:
        phase=curve(t,((371.,371.),(381.,381.),(385.,385.),(391.,389.84),
            (404.,392.8),(430.,393.8),(500.,394.34),(514.,394.4))) if t<514. else phase+7.7
    elif t>514.:
        # The fine material arrives later than the seven broad slabs.
        phase=374.5+1.84*body.ramp(t-514.,3.5)
    pos,rot,_=body.chip(i,phase,(0.,0.,0.))
    q=qmul(reference(t),inv(body.normal_frame(min(395.,phase))[1]))
    u=max(0.,t-525.)
    if i==8:
        pos=add(pos,mul(norm(body.BASIS[8]),12.6*body.ramp(phase-383.,4.)))
    if i in (4,8):
        # Throw the lip clear of a pair of overhanging fracture walls.
        bias={4:(.15,-.70,-.5),8:(.12,-.85,-.19)}[i]
        pos=add(pos,mul(bias,155.*smooth(382.,391.,t)))
    if i in (7,9):
        # Split the two adjoining plates on opposite sides of the vent.
        speed=29. if i==9 else 22.
        pos=add(pos,mul(norm(body.BASIS[i]),speed*body.ramp(phase-383.,3.)))
    pos=qrot(q,pos)
    if i==5:
        pos=add(pos,mul((19.,-24.,-6.),body.ramp(t-525.,5.)))
    if i in (3,5,8):
        pos=add(pos,mul(RIGHT,{3:58.,5:-32.,8:-28.}[i]*body.ramp(t-524.,4.)))
    if i==6:
        impulse=body.ramp(t-513.5,4.)-body.ramp(t-522.,4.)
        pos=add(pos,mul(DEPTH,104.*impulse))
    if i==9:
        impulse=body.ramp(t-514.,3.)-body.ramp(t-528.,4.)
        pos=add(pos,mul(UP,74.*impulse))
    return add(swarm(t),sub(pos,mul(UP,.182*u*u))),qmul(q,rot)

@lru_cache(None)
def minor_hits():
    """Solve the first ground interception and the last visible sample once.
    Keep the shard in flight when it only grazes the atmosphere."""
    import numpy as np
    out={}
    old=body.vertices()
    for i in range(3,36):
        # The small secondary splashes keep their original bearings.
        # The seven visible early slabs use their actual welded surfaces.
        vertices=(plates.solids(body.GEOM)[i][0]*RM if i in plates.EJECTED else old[i]+COM[i])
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
    sv['V|ImpactDir']=body.tl.earth_local(contacts()[0][1])+(t-HIT,)
    # These two vectors carry the normals of the later strikes to the
    # surface, atmospheric and ejecta shaders. Ages outside the active pool.
    for i,slot in [(2,6),(1,7)]:
        sv['V|Imp'+str(slot)]=body.tl.earth_local(contacts()[i][1])+(-100.,)
    if 315.<t<428.:
        # The two deferred impact directions are free during breakup.
        # Send the instantaneous lunar frame to the vent shader. Both
        # event ages remain inactive until terrestrial entry.
        q=reference(t)
        for a,axis0 in ((6,X),(7,Y)):
            sv['V|Imp'+str(a)]=qrot(q,axis0)+(-100.,)
    import spall
    spall.write(sv,t)
    if t<371.:return
    sv['T|SwarmHost']=mul(swarm(t),100)+I
    center=nominal(t)
    radius=RM
    if t>=514.:
        # Keep the occultation over the leading mass. Its projected shadow
        # recedes with the solid cross section as it fragments.
        center=major(0,t)[0]
        radius=RM*(1.-.999*smooth(519.,532.,t))
        for i,a,b,c in [(2,531.,549.,568.),(1,568.,581.,617.)]:
            if t<=a:continue
            v,q=major(i,t)
            main=add(v,qrot(q,COM[i]))
            center=lerpv(center,main,smooth(a,b,t))
            radius+=(.57 if i==2 else .65)*RM*smooth(a,b,t)*(1.-smooth(TIMES[i]+.7,c,t))
    sv['V|MoonRel']=center+(radius,)
