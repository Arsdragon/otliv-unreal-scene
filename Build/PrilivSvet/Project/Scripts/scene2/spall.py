"""Rigid shards released by the three impacts in the Earth frame.

Here and in descent the clock is compressed for the scene. Actors retain
their pre-cut shell coordinates. Spin is about the volume centroid, never
about the old lunar pivot. Positions do not depend on the previous frame.
"""
from functools import lru_cache
from math import sin, cos, sqrt
import numpy as np
import plates
import roche_orbit as orbit
from roche_orbit import RE, RM, TIMES, qmul, ramp
from s2_timeline import add, sub, mul, length, dot, cross, norm, qrot, smooth
import descent as d

PARENT={index:i for i,bodies in enumerate(plates.GROUPS) for index in bodies}
@lru_cache(None)
def shape(index):
    x,c,mass=plates.solids(orbit.GEOM)[index]
    cloud=(x-c)*RM
    return tuple(map(float,c*RM)),cloud,np.sum(cloud**2,axis=1),mass

@lru_cache(None)
def plan(index):
    """Wave arrival, rotational axis, impulse, life of the solid centre."""
    i=PARENT[index]
    start=TIMES[i]
    p,q=d.major(i,start)
    center,cloud,rr,mass=shape(index)
    normal=d.contacts()[i][1]
    source=mul(normal,RE)
    at=sub(p,d.observer(start))
    cm=add(at,qrot(q,center))
    delta=sub(cm,source)
    edge=cloud@d.matrix(q)+delta
    path=sqrt(float(np.min(np.sum(edge**2,axis=1))))
    rnd=np.random.default_rng(6257+index)
    # A wave starts at the exact contact and traverses the leading shell.
    # The first impact reads slowly through the transit of the orbiter.
    delay=(4.51,.32,.29)[i]+path/(1205. if i==0 else 1275.)+rnd.uniform(.04,.28)
    outward=norm(cm)
    rel=qrot(q,sub(center,orbit.COM[i]))
    along=dot(rel,normal)
    lateral=sub(rel,mul(normal,along))
    tangent=mul(lateral,(.216 if i==0 else .236)*rnd.uniform(.96,1.08))
    tangent=add(tangent,mul(cross(normal,lateral),rnd.uniform(-.033,.033)))
    radial=(3. if i==0 else 119.)+(.081 if i==0 else .143)*along+rnd.uniform(-14.,14.)
    vel=add(tangent,mul(outward,max(10. if i==0 else 31.,radial)))
    if index==19:
        vel=add(mul(d.DEPTH,56.),mul(d.UP,27.))
    axis=norm(add(norm(cross(normal,norm(lateral))),tuple(rnd.uniform(-1.,1.,3))))
    size=(mass/.135)**(1./3.)
    rate=float(rnd.uniform(4.5,10.5)/size)*(-1 if index%3==1 else 1)
    fade=(15. if i==0 else 12.)*size*rnd.uniform(.93,1.21)
    return delay,vel,axis,rate,fade

@lru_cache(16)
def carrier(i,t):
    p,q=d.major(i,t)
    return sub(p,d.observer(t)),q

def floor(index,cm,q,scale):
    """Minimum shift toward space that keeps every vertex above the sea.
    The planar approximation at the contact is inadequate on kilometre
    scales. Solve against the curved ground in the shard's own frame."""
    center,v,r2,mass=shape(index)
    radius=length(cm)
    world=mul(cm,1./radius)
    if radius>RE+sqrt(float(r2.max()))*scale+1.:return cm
    axial=v@qrot(d.inv(q),world)*scale
    distance=(radius+axial*2.)*radius+r2*scale**2
    if distance.min()>=RE**2:return cm
    close=distance<RE**2
    z=axial[close]
    bound=np.sqrt(np.maximum(0.,RE**2-r2[close]*scale**2+z*z))-z
    return mul(world,float(bound.max()))

def eject(index,t):
    i=PARENT[index]
    delay,vel,axis,rate,fade=plan(index)
    dt=t-TIMES[i]
    center=shape(index)[0]
    p,q=carrier(i,t)
    age=max(0.,dt-delay)
    if age>=fade+.11:
        return (0.,0.,0.),d.I,0.
    # The leading edge opens first. Fragments start with the angular
    # velocity of the parent. Gravity bends the ejecta back toward Earth.
    cm=add(p,qrot(q,center))
    u=ramp(age,1.18 if i==0 else .83)
    spin=d.axis(axis,rate*ramp(age-.74,2.31))
    cm=add(cm,sub(mul(vel,u),mul(norm(cm),1.84*u*u)))
    q=qmul(spin,q)
    # Secondary breakup feeds physical stones in the instanced field.
    scale=(1.-.16*smooth(0.,2.35,age))*(1.-smooth(.31,1.,age/fade))
    cm=floor(index,cm,q,scale)
    return cm,q,scale

def secondary(index,t,hit):
    # Smaller early slabs retain their own release and flight, but break
    # up in the atmosphere when their first edge reaches the ground.
    start,normal,_=hit
    dt=t-start
    p,q=d.minor(index,start)
    c=shape(index)[0]
    cm=add(sub(p,d.observer(start)),qrot(q,c))
    vel=mul(norm(cross(normal,(sin(index),cos(index),.16))),59.)
    u=ramp(dt,.51)
    cm=add(cm,mul(add(vel,mul(normal,42.)),u))
    q=qmul(d.axis(norm(vel),u*32.),q)
    scale=(1.-smooth(0.,3.4,dt))**1.32
    return floor(index,cm,q,scale),q,scale

def write(sv,t):
    for i in range(3,36):sv['K|'+plates.tag(i)]=(RM/50.,)
    if t<371.:return
    earth=d.observer(t)
    for i,group in enumerate(plates.GROUPS):
        p,q=d.major(i,t)
        for index in group:
            if t<=TIMES[i]:
                key=plates.tag(index)
                sv['T|'+key]=mul(p,100.)+q
                sv['K|'+key]=(RM/50.,)
                sv['H|'+key]=(1.,)
            else:
                place(sv,index,earth,*eject(index,t))
    hits=d.minor_hits()
    for index in plates.EJECTED:
        if index in hits and t>hits[index][0]:
            place(sv,index,earth,*secondary(index,t,hits[index]))
        else:
            p,q=d.minor(index,t)
            key=plates.tag(index)
            sv['T|'+key]=mul(p,100.)+q
            sv['H|'+key]=(float(t<669.23),)

def place(sv,index,earth,cm,q,scale):
    key=plates.tag(index)
    pivot=add(earth,sub(cm,qrot(q,mul(shape(index)[0],scale))))
    sv['T|'+key]=mul(pivot,100.)+q
    sv['K|'+key]=(max(.00001,RM/50.*scale),)
    sv['H|'+key]=(float(scale>.000026),)
