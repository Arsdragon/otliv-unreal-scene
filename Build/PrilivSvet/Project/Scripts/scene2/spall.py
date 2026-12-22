# A single Earth-centred inertial frame for the 36 rigid pieces. Each
# outgoing velocity is in km per story second along RIGHT, UP, DEPTH.
# Roll multipliers and impulses were fitted around the neighbouring cells,
# the early seven slabs and the moving observatory, independently of FOV.
# The gravity clock is compressed like the rest of the encounter.
from functools import lru_cache
from math import sqrt, floor
import numpy as np
from scipy.integrate import solve_ivp
from scipy.spatial.transform import Rotation
import plates
import roche_orbit as orbit
from roche_orbit import RE, RM, TIMES
from s2_timeline import add, sub, mul, norm, qrot, smooth
import descent as d

PARENT={k:i for i,group in enumerate(plates.GROUPS) for k in group}
MU=RE*RE*6.2
CUT=669.225
FRAME=np.array([d.RIGHT,d.UP,d.DEPTH])
THROW={
     0: ((183, 39, -280), (1.2199518, 3.7590242, -3.5868564)),
    10: ((65, 155, -296), (-1.7327409, 1.0048061, -6.0054542)),
    11: ((11, 41, -147), (5.3281374, 7.4935262, -1.5009388)),
    12: ((-252, 53, -190), (3.9630103, 2.3870092, 6.4289289)),
    13: ((-142, 97, -333), (-2.5356881, -7.2515925, -1.7448874)),
    14: ((66, 34, -37), (-2.674984, 0.9688515, 2.689047)),
    15: ((149, 14, -3), (1.4148561, -0.4157129, 3.3173193)),
    16: ((215, 42, 209), (3.0106891, -1.20866, 4.3881806)),
    17: ((-129, 8, -53), (5.3395122, -6.7936038, 0.5076206)),
    18: ((-175, -27, 316), (-0.7412458, -3.8280835, -1.1222459)),
    19: ((14, 9, 69), (2.1139399, 3.5835435, 1.0416757)),
     2: ((38, 146, -271), (3.6608471, 1.163204, 1.987785)),
    29: ((-46, 292, -115), (8.0099374, 3.6293868, 2.8018018)),
    30: ((103, -45, -64), (4.8372343, 1.9009611, 3.0638232)),
    31: ((121, 67, -39), (-4.4956768, -10.0298506, -4.2866565)),
    32: ((126, -56, 58), (4.1002918, 6.892827, -7.7105797)),
    33: ((116, -84, 312), (-4.3680921, -3.8455834, -0.8517751)),
    34: ((70, 287, 93), (6.5889912, 6.9614139, -3.1566374)),
    35: ((46, 106, 316), (-4.0532277, 0.2805633, -3.7439675)),
     1: ((163, 396, -94), (5.9873547, -5.7744274, -4.7508676)),
    20: ((25, 287, -262), (-0.2716734, 6.5053892, -1.8473311)),
    21: ((-16, 323, 46), (-4.1979335, -0.1109492, -7.8252541)),
    22: ((69, 296, 289), (-3.1722484, 2.857988, 6.2419352)),
    23: ((-65, 189, 241), (3.3838452, -2.5552093, -5.6587993)),
    24: ((-105, -53, -99), (-4.0846324, 4.8441308, 4.5404575)),
    25: ((-130, 139, -265), (-1.8838085, -4.5424119, -7.4543487)),
    26: ((-124, -34, 21), (-0.2101793, -2.0356044, 5.7568987)),
    27: ((-95, -25, 84), (1.0136473, -6.1604595, -3.1281221)),
    28: ((-168, -60, 286), (0.2656355, 1.2747665, 3.3090452)),
}

@lru_cache(None)
def shape(index):
    x,c,mass=plates.solids(orbit.GEOM)[index]
    cloud=(x-c)*RM
    return tuple(map(float,c*RM)),cloud,np.sum(cloud**2,axis=1),mass

@lru_cache(32)
def carrier(i,t):
    p,q=d.major(i,t)
    return sub(p,d.observer(t)),q

@lru_cache(None)
def plan(index):
    """Transit time of the pressure front from the actual point of impact."""
    i=PARENT[index]
    p,q=carrier(i,TIMES[i])
    center,cloud,rr,mass=shape(index)
    normal=d.contacts()[i][1]
    delta=sub(add(p,qrot(q,center)),mul(normal,RE))
    edge=cloud@d.matrix(q)+delta
    path=sqrt(float(np.min(np.sum(edge**2,axis=1))))
    delay=(4.51,.32,.29)[i]+path/(1205. if i==0 else 1275.)+np.random.default_rng(6257+index).uniform(.04,.28)
    return delay, TIMES[i]+delay

def opening(index,t):
    """Absolute centre and rotation before a shard detaches."""
    p,q=carrier(PARENT[index],t) if index in PARENT else d.minor(index,t)
    if index not in PARENT:
        p=sub(p,d.observer(t))
    return np.array(add(p,qrot(q,shape(index)[0]))),Rotation.from_quat(q)

def orbit_arc(position,velocity):
    def gravity(t,y):
        x=y[:3]
        return *y[3:],*(-MU*x/(x@x)**1.5)
    def buried(t,y):
        return y[:3]@y[:3]-(RE-40.)**2
    buried.terminal=True
    # End the trial arc when even the centre is below ground. The contact
    # solver truncates it at the leading edge, well before this guard.
    result=solve_ivp(gravity,(0.,178.),np.r_[position,velocity],dense_output=True,
                     events=buried,method='DOP853',rtol=1.e-10,atol=1.e-8,max_step=2.)
    assert result.success
    return result.sol

@lru_cache(None)
def trajectory(index):
    if index not in PARENT:
        return lambda t: opening(index,t)
    start=plan(index)[1]
    c,q=opening(index,start)
    left,ql=opening(index,start-.01)
    right,qr=opening(index,start+.01)
    drift=(right-left)*50.
    turn=(qr*ql.inv()).as_rotvec()*50.
    duration=1.18 if PARENT[index]==0 else .83
    impulse,spin=THROW[index]
    v=np.array(impulse)@FRAME
    spin=np.radians(spin)
    # The tip of the long leading plate must first clear the edge of
    # the thin slab crossing it. Keep the asymptotic angular phase.
    onset=1.66 if index==13 else 1.16
    position=c+.5*duration*(v+drift)
    arc=orbit_arc(position,v)
    def motion(t):
        a=t-start
        if a<=0.:
            return opening(index,t)
        if a<duration:
            center=c+drift*a+(v-drift)*orbit.ramp(a,duration)
        else:
            center=arc(a-duration)[:3]
        rot=Rotation.from_rotvec(turn*a+spin*orbit.ramp(a-onset,2.*(3.035-onset)))*q
        return center,rot
    return motion

def nearest(index,cm,q):
    """Closest point on a *triangle*, including an edge or its interior.

    Bring Earth to the local frame. First bound the search by the nearest
    vertex, then improve that upper bound on all incident and nearby faces.
    """
    v=shape(index)[1]+q.inv().apply(cm)
    f=plates.arrays(plates.split_surface(orbit.GEOM),index)[1]
    best=v[np.argmin(np.einsum('ij,ij->i',v,v))]
    tri=v[f]
    bound=np.maximum(0.,np.maximum(tri.min(1),-tri.max(1)))
    subset=tri[np.einsum('ij,ij->i',bound,bound)<best@best]
    if len(subset):
        a,b,c=subset.transpose(1,0,2)
        def dot(x,y):
            return np.einsum('ij,ij->i',x,y)
        def edge(u,w):
            r=w-u
            return u+r*np.clip(-dot(r,u)/np.maximum(1.e-28,dot(r,r)),0.,1.)[:,None]
        n=np.cross(b-a,c-a)
        nn=dot(n,n)
        inside=(nn>1.e-18)&(dot(n,np.cross(a,b))>=0)&(dot(n,np.cross(b,c))>=0)&(dot(n,np.cross(c,a))>=0)
        feet=n[inside]*(dot(n,a)[inside]/nn[inside])[:,None]
        points=np.vstack((best,edge(a,b),edge(b,c),edge(c,a),feet))
        best=points[dot(points,points).argmin()]
    return np.linalg.norm(best)-RE,norm(tuple(q.apply(best)))

@lru_cache(None)
def strike(index):
    """A geometric return or None for a piece that leaves this encounter."""
    motion=trajectory(index)
    if index not in PARENT:
        if index not in d.minor_hits():return None
        t=d.minor_hits()[index][0]
        lo,hi=t-.3,t+.1
    else:
        start=plan(index)[1]
        center,cloud,r2,mass=shape(index)
        radius=sqrt(r2.max())
        # Bracket descent with a cheap vertex pass. Full-mesh checks on
        # the exported poses also cover shallow grazing and the launch.
        for t in np.arange(start+.25,CUT,.125):
            cm,q=motion(t)
            if np.linalg.norm(cm)-radius>RE+1.:continue
            eye=q.inv().apply(cm)
            u=r2+2.*(cloud@eye)+eye@eye
            if u.min()<=RE**2:
                lo,hi=t-.30,t
                break
        else:
            x,q=motion(CUT)
            v=100.*(motion(CUT+.005)[0]-motion(CUT-.005)[0])
            assert x@v>0. and v@v>2.*MU/np.linalg.norm(x),(index,'expected escape')
            return None
    assert nearest(index,*motion(lo))[0]>0 and nearest(index,*motion(hi))[0]<=0,index
    for step in range(25):
        mid=(lo+hi)*.5
        if nearest(index,*motion(mid))[0]>0:lo=mid
        else:hi=mid
    altitude,normal=nearest(index,*motion(hi))
    # UE switches the visibility channel halfway between the 20 Hz
    # samples. Match the child mesh to this exact tick with a maximum
    # 25 ms smooth adjustment over the preceding three seconds.
    tick=(floor(hi*20.)+.5)/20.
    return tick,normal,hi

def pose(index,t):
    hit=strike(index)
    if hit:
        tick,normal,physical=hit
        t=min(t,tick+.026)+(physical-tick)*smooth(tick-3.,tick,t)
    cm,q=trajectory(index)(t)
    return tuple(cm),tuple(q.as_quat())

def write(sv,t):
    # Never animate size. Each actor is the *same solid* from the closed
    # Moon through its entire flight. Only a contact can switch it to the
    # second set of matching fracture surfaces before the white cut.
    for index in range(36):sv['K|'+plates.tag(index)]=(RM/50.,)
    if t<371.:return
    earth=d.observer(t)
    for index in range(36):
        key=plates.tag(index)
        if index in PARENT and t<=plan(index)[1]:
            pivot,q=d.major(PARENT[index],t)
            visible=True
        elif index not in PARENT and t<511.:
            pivot,q=d.minor(index,t)
            visible=True
        else:
            hit=strike(index)
            cm,q=pose(index,t)
            pivot=add(earth,sub(cm,qrot(q,shape(index)[0])))
            visible=hit is None or t<hit[0]
        sv['T|'+key]=mul(pivot,100.)+q
        sv['H|'+key]=(float(visible and t<CUT),)
