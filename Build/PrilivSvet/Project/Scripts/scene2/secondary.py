"""Secondary impacts on the dark hemisphere, between the major debris flows."""
from math import sin,cos,exp,pi
from s2_timeline import mul,add,norm,cross,smooth,quat
import roche_orbit as o
from descent import observer
from priliv_light import ember

def groups():
    import spall
    # Use idle plume actors in the three quiet gaps. Each arc is pinned
    # to the same contact as the derived fragment trajectories and light.
    chosen=[]
    for i,index in enumerate((30,32,26,24,31,27)):
        t,normal,_=spall.strike(index)
        chosen.append((t,normal,i%2,(.73,.94,.99,.83,.64,.72)[i]))
    return chosen

def passby(sv,t,events):
    if t<570. or t>668.5:return sv
    # Only take over cooled jets and spent dust sources from the previous
    # primary. Leave a dark key on both sides of every assignment.
    def place(i,x,q,size):
        k='DustHost_'+str(i)
        assert sv['H|'+k]==(0.,)
        sv['T|'+k]=mul(x,100.)+q
        sv['H|'+k]=(float(size>.08),)
        sv['K|'+k]=(max(.001,size),)
    for stamp,d,i,scale in events:
        elapsed=t-stamp
        if elapsed<-.15 or elapsed>17.2:continue
        m=i+1
        a=max(0.,elapsed)
        ax=norm(cross(d,(0,0,1)));ay=cross(d,ax)
        # A short incandescent contact, peaking just after the first touch.
        # Sizes are in the local kilometre scale of the sky sphere.
        if elapsed<=7.5:
            assert sv['H|Spark'+str(m)]==(0.,)
            rad=(148.+68*scale)*scale*(1-exp(-a*11.1))*(.90*exp(-a*1.26)+.14*exp(-a*.15))
            ember(sv,m,add(observer(t),mul(d,o.RE+10)),rad*(1-smooth(4.,7.3,a)))
        # A plume built on the normal of the terrain. The underlying
        # atmosphere is swept sideways by the tangential impact velocity.
        start=stamp+.12
        elapsed=t-start
        if not -.14<=elapsed<11.22:continue
        a=max(0.,elapsed)
        angle=stamp*1.74
        h=(1.-exp(-.88*a))*(1.-smooth(5.6,10.86,a))
        along=add(mul(ax,cos(angle)),mul(ay,sin(angle)))
        origin=add(observer(t),mul(d,o.RE-19.))
        q=o.z_to(norm(add(d,mul(along,.34+a*.031))))
        place(48+i,origin,q,1177.*scale*h)
        # Several portions of the ejecta sheet carry on ballistically
        # over the curved surface before cooling.
        for j in range(8):
            u=min(1.,a/(6.3+.35*j))
            phi=angle+j*2.39996
            tangent=add(mul(ax,cos(phi)),mul(ay,sin(phi)))
            alpha=scale*.07*(1+.45*sin(7.9*j+stamp))*(1.-exp(-4.*u))
            normal=norm(add(d,mul(tangent,alpha)))
            height=(52+64*scale+23*sin(j*8.926))*4*u*(1.-u)
            pos=add(observer(t),mul(normal,o.RE+height))
            q=o.qmul(o.z_to(norm(add(tangent,mul(normal,.6)))),quat(0,91*j+18*a,0))
            size=(306.+141*scale+57*cos(j*8.1))*scale*(1-exp(-u*12.))*(1.-smooth(.27,1.,u))
            place(i*9+j,pos,q,size)
    return sv
