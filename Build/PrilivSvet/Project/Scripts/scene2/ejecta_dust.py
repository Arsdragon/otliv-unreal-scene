"""Dust ejected above the contact points of the two early slabs.

Retain world coordinates relative to the rotating Earth for each shot.
The five hosts are idle after the pre-impact vents have dissipated.
"""
import math
import descent
import spall
import roche_orbit as orbit
from s2_timeline import quat,smooth,sub,cross,norm,mul,add,dot,length

def fragments(place,t):
    if t<514. or t>551.:return
    for index in (4,6):
        start,normal,_=spall.strike(index)
        age=t-start
        if not -.14<age<8.6:continue
        # Spread preferentially downrange of the actual incoming velocity.
        p0=sub(descent.minor(index,start-.15)[0],descent.observer(start-.15))
        p1=sub(descent.minor(index,start)[0],descent.observer(start))
        vel=sub(p1,p0)
        x=norm(sub(vel,mul(normal,dot(vel,normal))))
        y=cross(normal,x)
        for j in range(5):
            elapsed=age-.083*j
            if elapsed<-.14:continue
            span=4.9+.64*j
            u=max(0.,min(1.,elapsed/span))
            a=j*2.399963+index*.41
            along=norm(add(mul(x,.49+math.cos(a)),mul(y,math.sin(a))))
            tangent=mul(along,(.032+.009*j)*(1.-(1.-u)**3))
            up=norm(add(normal,tangent))
            height=(130.+56.*math.cos(a))*4.*u*(1.-u)
            p=add(descent.observer(t),mul(up,orbit.RE+height))
            q=orbit.z_to(norm(add(along,mul(up,.97-1.57*u))))
            q=orbit.qmul(q,quat(0.,j*133.26+elapsed*8.1,0.))
            size=(245.+j*23.)*(1.-math.exp(-10.6*u))*(1.-smooth(.26,1.,u))
            place(51+j,p,size,q)
