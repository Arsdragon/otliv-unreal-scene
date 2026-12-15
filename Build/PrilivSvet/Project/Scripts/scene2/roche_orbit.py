"""Tidal disruption choreography. Kilometres in the celestial layer, seconds on the recording.
The story deliberately compresses the time of the encounter. The boundary conditions
of the three big bodies are art directed, not an astronomical N-body prediction.
"""
import json,math,random
from functools import lru_cache
from pathlib import Path
from math import sin,cos,pi,exp,sqrt
import s2_timeline as tl
from roche_clock import old
from s2_timeline import add,sub,mul,norm,length,dot,cross,clamp,lerp,lerpv,quat,qrot,dirv,azel,smooth,keys,pchip
from s2_timeline import E,R_MOON as RM,R_EARTH as RE,PU
HERE=Path(__file__).resolve().parent
GEOM=HERE.parents[2]/'Models/export/moon_break'
PARTS=json.loads((GEOM/'manifest.json').read_text(encoding='utf8'))['bodies']
from crust import inertia
CENTRES,MASS=inertia(GEOM)
COM=[mul((x,-y,z),RM) for x,y,z in CENTRES]
TIMES=(514.,603.,556.)
DUR=(24.,20.,19.)
AIM=((-21,4),(-11,28),(-45,-22))
AXIS=[tl._hit_dir(*pair) for pair in AIM]
SHATTER=383.
STAGE=126.0
TLENS=403.
tl.XKEYS=tl.XKEYS[:6]+[(235.,1020.),(270.,1835.),(305.,2775.),(320.,3060.),(330.,3185.),(410.,tl.X_HIT),(470.,tl.X_HIT+1200.)]

def qmul(a,b):
    w,x,y,z=tl.SU.q_mul((a[3],)+a[:3],(b[3],)+b[:3])
    return (x,y,z,w)
def orient(s):
    az=azel(tl.moon_pos(s))[0]
    # A single orientation for the intact mesh and all shared break surfaces.
    # The instantaneous rate is retained through unbinding.
    yaw=az+200+s*.35+18.4*smooth(190,303,s)-.38*max(0,s-297)*smooth(297,310,s)
    return quat(8,yaw,-12)
tl.moon_q=orient
tl.Q_BREAK=orient(320.)
P0=tl.moon_pos(320.)
Q0=tl.Q_BREAK
V0=mul(sub(P0,tl.moon_pos(319.99)),100*.715)
RADIAL=norm(sub(E,P0))
SUN=tl.SUN
W0=math.radians((azel(P0)[0]-azel(tl.moon_pos(319.99))[0]-.0003)*100*.715)
BASIS=[qrot(Q0,c) for c in COM]
# Scaled velocity gradient: the near side advances while the far side lags.
# The shear at the boundary is biased along the normals of the wedge-shaped
# main fragments. Subtract the mass-weighted mean of the three impulses.
def drift_vectors():
    v=[]
    for i,c in enumerate(BASIS[:3]):
        g=mul(sub(mul(RADIAL,3*dot(RADIAL,c)),c),.004)
        opening=mul(c,.012)
        v.append(add(add(opening,g),((0,1,0),(0,3,3),(-1,-6,-3))[i]))
    balance=mul(tuple(sum(MASS[i]*v[i][j] for i in range(3)) for j in range(3)),1/sum(MASS[:3]))
    return [sub(d,balance) for d in v]
DRIFT=drift_vectors()
def ramp(t,span):
    # Integral of smoothstep. No position or velocity jumps at ignition.
    x=clamp(t/span)
    return span*x*x*x*(1-.5*x)+max(0,t-span)
def normal_frame(t):
    if t<383:
        s=old(t)
        return tl.moon_pos(s),orient(s)
    dt=t-383
    path=add(P0,add(mul(V0,dt),mul(PU,-.5*dt*dt*.038)))
    return path,qmul(quat(0,math.degrees(W0)*dt,0),Q0)
def opening(t):
    dt=t-383
    # Creep, a propagating release, then a long coast.
    return .090*ramp(dt+9,6)+2.75*ramp(dt+.45,1.8)-2.13*ramp(dt-1.0,5.3)
# As the body rotates, the pivot must follow its actual centre of mass.
SPIN=((9,14,-16),(-23,28,39),(24,-22,-28))
def rotor(i,t):
    u=(t-383)/(TIMES[i]-383)
    f=u*u*(2.25-1.25*u)
    spin=quat(*(v*f for v in SPIN[i]))
    dt=t-383
    return qmul(spin,qmul(quat(0,math.degrees(W0)*(dt-.64*ramp(dt,70)),0),Q0))
def launch(i,t):
    p,q=normal_frame(t)
    return add(add(p,qrot(q,COM[i])),mul(DRIFT[i],opening(t)))
P1=[launch(i,TLENS) for i in range(3)]
V1=[mul(sub(launch(i,TLENS+.002),launch(i,TLENS-.002)),250) for i in range(3)]
def spline(p,v,r,w,dt,duration):
    u=clamp(dt/duration)
    return add(lerpv(p,r,u*u*(3-2*u)),mul(sub(mul(v,1-u),mul(w,u)),duration*u*(1-u)))
def spin_at(i,t):
    if t<=383:return normal_frame(t)[1]
    te=TIMES[i]
    # Retain angular velocity at first contact, then decelerate in the crust.
    return rotor(i,t if t<=te else te+5.6*(1.-exp(-(t-te)/5.6)))

# Calculate first contact with the planet from vertices rather than the pivot.
def vertices():
    import numpy as np
    from crust import surface
    m=surface(GEOM)
    return [m[k+'_V'].astype(float)*[RM,-RM,RM]-COM[i] for i,k in enumerate(m['names'])]
@lru_cache(None)
def contact_data():
    import numpy as np
    verts=vertices()
    hits=[]
    for i,d in enumerate(AXIS):
        q=rotor(i,TIMES[i])
        v=verts[i]@np.array([qrot(q,a) for a in ((1,0,0),(0,1,0),(0,0,1))])
        depth=v@d
        offset=np.sqrt(RE**2+depth**2-(v*v).sum(1))-depth
        k=int(np.argmax(offset))
        c=add(E,mul(d,float(offset[k])))
        point=add(c,tuple(map(float,v[k])))
        hits.append((c,norm(sub(point,E)),float(offset[k])))
    return hits
def position(i,t):
    if t<=TLENS:return launch(i,t)
    te=TIMES[i]
    final,hit,r=contact_data()[i]
    approach=mul(AXIS[i],-(16.,26.,29.)[i])
    if t<te:
        center=spline(P1[i],V1[i],final,approach,t-TLENS,te-TLENS)
        # Trailing lobes separate across the orbital plane before falling.
        u=clamp((t-TLENS)/(te-TLENS))
        arc=sin(u*pi)**2
        return add(center,mul(((0,0,0),(-180,40,230),(-230,-410,-170))[i],arc))
    u=clamp((t-te)/DUR[i])
    # The leading surface enters continuously. Hide only after full immersion.
    dist=r-RE+2800
    return add(final,mul(AXIS[i],-((dist-length(approach)*DUR[i])*smooth(0,1,u)+length(approach)*DUR[i]*u)))

def remaining(i,t):
    # Erosion from the exposed surface towards the point of first contact.
    return 1.-(.52,.61,.58)[i]*smooth(.08,.91,(t-TIMES[i])/DUR[i])
def big(i,t):
    q=spin_at(i,t);c=position(i,t)
    pivot=sub(c,qrot(q,COM[i]))
    if t>TIMES[i]:
        vertex=add(E,mul(contact_data()[i][1],RE))
        pivot=lerpv(vertex,pivot,remaining(i,t))
    return pivot,q

# Small body motion is evaluated at arbitrary time (including a chapter seek).
# The bodies retain the translation and angular velocity of their parent.
def swarm_centre(t):
    dt=t-383
    if dt<0:return normal_frame(t)[0]
    return add(P0,add(mul(V0,dt),mul(RADIAL,dt*dt*(.030+.000087*dt))))
def chip_specs():
    rng=random.Random(10007)
    jitter=lambda:tuple(rng.uniform(-1,1) for _ in range(3))
    parts=[]
    for i in range(3,36):
        p=BASIS[i]
        n=norm(p)
        radius=PARTS[i]['eq_diam_km']*.5
        small=clamp((170-radius)/158)
        sun_side=dot(n,SUN)
        side=dot(n,RADIAL)
        # Chips at the two stress foci peel before the heavy bodies.
        t0=382.1-1.45*small-max(0,small-.50)*rng.uniform(8,35)+rng.uniform(-2.5,2.0)
        g=sub(mul(RADIAL,3*side),n)
        v=mul(add(n,mul(g,.21)),13+small*12)
        v=add(v,mul(jitter(),1.0+3*small))
        axis=norm(add(cross(n,RADIAL),mul(jitter(),.65)))
        speed=(.78*rng.choice((-1,1))*(.45+.8*rng.random())*min(.20,2.45/max(15,radius)))
        # Keep the sunlit shell of the broad Earth-bound flake oblique.
        # Its spin is applied about its own mass centre throughout flight.
        if i==9:speed*=.333
        parts.append((t0,v,axis,speed,radius))
    return parts
CHIPS=chip_specs()
_file=HERE/"roche_velocity.json"
if _file.is_file():
    for j,velocity in enumerate(json.loads(_file.read_text())):
        st,v,axis,speed,r=CHIPS[j];CHIPS[j]=(st,tuple(velocity),axis,speed,r)

def chip_displacement(age,radius):
    return ramp(age,1.45+radius*.007)+.96*(ramp(age,1.5+radius*.003)-ramp(age-2.4,6.))

def chip(i,t,base):
    t0,v,axis,speed,radius=CHIPS[i-3]
    age=max(0.,t-t0)
    f=chip_displacement(age,radius)
    p=base
    q=normal_frame(t)[1] if t<383 else qmul(quat(0,math.degrees(W0)*(t-383),0),Q0)
    c=add(p,add(qrot(q,COM[i]),mul(v,f)))
    turn=speed*ramp(age,13+radius*.048)*.5
    q=qmul(mul(axis,sin(turn))+(cos(turn),),q)
    return sub(c,qrot(q,COM[i])),q,c

# Contact tests on the rotating solid bodies. Keep hit state when seeking
# between chapters. Each fragment can touch down only once.
@lru_cache(None)
def chip_landings():
    import numpy as np
    local=vertices()
    out={}
    for i,pts in enumerate(local[3:],3):
        radius=float(np.max(np.linalg.norm(pts,axis=1)))
        def heights(t):
            origin,q,c=chip(i,t,swarm_centre(t))
            rot=np.array([qrot(q,a) for a in ((1,0,0),(0,1,0),(0,0,1))])
            v=pts@rot+sub(c,E)
            return np.linalg.norm(v,axis=1)-RE,v
        first=None
        for step in range(2*390,2*690):
            t=step*.5
            origin,q,c=chip(i,t,swarm_centre(t))
            if length(sub(c,E))>RE+radius:continue
            height,_=heights(t)
            if first is None and height.min()<=0:
                a=t-.5;b=t
                for iteration in range(15):
                    mid=(a+b)/2
                    if heights(mid)[0].min()>0:a=mid
                    else:b=mid
                h,vec=heights(b)
                first=b
                normal=norm(tuple(map(float,vec[h.argmin()])))
                out[i]=(first,normal,700.)
            if first is not None and height.max()<=-1.:
                out[i]=(first,normal,t+.1)
                break
    return out

# The contact perimeter is rarely centred on the first point to touch the
# atmosphere. Sample the mesh/sphere intersection over time. A soft support
# point in each direction keeps the line stable when the silhouette branches.
RAYS=36
@lru_cache(None)
def profile(j):
    import numpy as np
    from crust import surface
    a=surface(GEOM)
    name=a['names'][j]
    pts=a[name+'_V'].astype(float)*[RM,-RM,RM]
    tris=a[name+'_F']
    ends=np.concatenate((tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]))
    ends=np.unique(np.sort(ends,axis=1),axis=0)
    d=np.array(contact_data()[j][1])
    x=np.array(norm(cross(d,(0,0,1))))
    y=np.cross(d,x)
    from scipy.spatial import ConvexHull
    def trace(z):
        # The contact curve is sampled by chord length. Support functions
        # alone bunch the sources at corners and miss an entire cliff face.
        # Project into the tangent plane, remove repeated vertices at seams.
        points=np.unique(np.stack([z@x,z@y],axis=1),axis=0)
        if len(points)<3:return np.tile(d,(RAYS,1))
        loop=points[ConvexHull(points).vertices]
        loop=np.vstack([loop,loop[0]])
        ds=np.linalg.norm(np.diff(loop,axis=0),axis=1)
        distance=np.r_[0.,np.cumsum(ds)]
        centroid=((loop[1:]+loop[:-1])*ds[:,None]).sum(0)*.5/distance[-1]
        # Pin the first sample at the positive local X intercept. This
        # avoids a one-particle spin each time a new corner is exposed.
        side=loop[:,1]-centroid[1]
        k=np.flatnonzero((side[:-1]<=0)&(side[1:]>0))[0]
        start=distance[k]-side[k]*ds[k]/(side[k+1]-side[k])
        u=(start+np.arange(RAYS)*distance[-1]/RAYS)%distance[-1]
        px,py=[np.interp(u,distance,loop[:,i]) for i in [0,1]]
        depth=np.sqrt(np.maximum(0.,RE*RE-px*px-py*py))
        return (px[:,None]*x+py[:,None]*y+depth[:,None]*d)/RE
    strips=[np.tile(d,(RAYS,1))]
    for dt in np.arange(.25,DUR[j],.25):
        t=TIMES[j]+dt
        p,q=big(j,t)
        mat=np.array([qrot(q,a) for a in ((1,0,0),(0,1,0),(0,0,1))])
        z=(pts@mat)*remaining(j,t)+sub(p,E)
        h=(z*z).sum(1)-RE**2
        pairs=ends[h[ends[:,0]]*h[ends[:,1]]<=0]
        if not len(pairs):break
        lo,hi=pairs.T
        # Solve the quadratic along each edge, including grazing entries.
        delta=z[hi]-z[lo]
        a=(delta*delta).sum(1)
        b=(z[lo]*delta).sum(1)
        blend=(-b+np.where(h[lo]<0,1.,-1.)*np.sqrt(np.maximum(0.,b*b-a*h[lo])))/a
        sample=z[lo]+delta*np.clip(blend[:,None],0,1)
        strips.append(trace(sample))
    hist=np.array(strips)
    for _ in range(5):
        hist[1:-1]=.50*hist[1:-1]+.25*(hist[:-2]+hist[2:])
    hist/=np.linalg.norm(hist,axis=2,keepdims=True)
    return hist.tolist()

def rim(i,age,k):
    a=profile(i)
    u=min(max(age*4,0),len(a)-1)
    n=int(u)
    return norm(lerpv(a[n][k%RAYS],a[min(n+1,len(a)-1)][k%RAYS],u-n))

# Rotating plasma column planted at the *actual* contact vertex.
def front(i,age,k):
    v=rim(i,age,k)
    before=rim(i,age,k-1)
    after=rim(i,age,k+1)
    tangent=cross(sub(after,before),v)
    if length(tangent)<1.e-7:
        x=norm(cross(v,(0,0,1)))
        a=2*pi*k/RAYS
        tangent=add(mul(x,cos(a)),mul(cross(v,x),sin(a)))
    return v,norm(tangent),.5*RE*length(sub(after,before))

def z_to(n):
    v=(-n[1],n[0],0,1+n[2])
    h=sqrt(sum(x*x for x in v))
    return tuple(x/h for x in v)
def apply(sv,t,s):
    contacts=contact_data()
    n0=contacts[0][1]
    sv['T|Plume']=mul(add(E,mul(n0,RE*.995)),100)+z_to(n0)
    sv['V|ImpactDir']=tl.earth_local(n0)+(max(-.5,t-514),)
    # The shadow on the clouds follows the largest mass after detachment.
    # The full set of matching shells is already assembled behind
    # the viewer before the Moon enters the frame. A slightly recessed
    # original sphere carries the corona until the eclipse ends.
    sv['H|Moon']=(float(t<221.),)
    if STAGE-.25<=t<371:
        transform=sv['T|Moon']
        visible=(float(t>=STAGE),)
        for i in range(36):
            name='Body%d'%i if i<3 else 'Chunk%02d'%(i-2)
            sv['T|'+name]=transform
            sv['H|'+name]=visible
    if t>=371:
        for i in range(3):
            offset,q=big(i,t)
            sv['T|Body%d'%i]=mul(offset,100)+q
            sv['H|Body%d'%i]=(float(STAGE<=t<TIMES[i]+DUR[i]),)
        base=swarm_centre(t)
        landings=chip_landings()
        for i in range(3,36):
            offset,q,c=chip(i,t,base)
            name='Chunk%02d'%(i-2)
            sv['T|'+name]=mul(offset,100)+q
            sv['H|'+name]=(float(t>=STAGE and (i not in landings or t<landings[i][2])),)
        mix=smooth(381,424,t)
        centre=lerpv(tl.moon_pos(s),position(0,t),mix)
        centre=lerpv(centre,tl.moon_pos(s),smooth(510,545,t))
        radius=RM*(1-.32*mix)*(1-smooth(488,518,t))
        sv['V|MoonRel']=centre+(max(1.,radius),)
    if t>=230:
        sv['P|SwarmT']=(t-383.,)
        sv['T|SwarmHost']=mul(swarm_centre(t),100)+quat(0,0,0)
