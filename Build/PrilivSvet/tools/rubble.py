"""Offline ballistic solution for the eight-float UE instance stream.

Store the radial direction separately from the quantised spin basis. The two convex
support sets in support.json are from the full rock mesh and the reduced
128-triangle mesh, in metres. The Earth-relative curve, spin seed, launch
epoch and support contact agree with the SM5 pass in Tumble.hlsl.
"""
from pathlib import Path
from functools import lru_cache
import json
import numpy as np
import descent as d
from aftermath import drop,unit,DRIFT

HULL=[np.array(x) for x in json.loads(Path(__file__).with_name('support.json').read_text())]
LAST=669.225-383.
NEVER=1.e6
DETAIL=570
STEP=.25

@lru_cache(None)
def frames():
    hosts=[];earth=[]
    for i in range(320*20,671*20+1):
        t=i/20.
        hosts.append(d.swarm(t))
        earth.append(d.observer(t))
    return np.asarray(hosts)-earth,np.asarray(earth)

def offsets(t):
    k=(np.asarray(t)+63.)*20.
    j=np.floor(k).astype(int)
    x=(k-j)[...,None]
    return tuple(y[j]+x*(y[j+1]-y[j]) for y in frames())

def random_roll(normals,rng):
    u=unit(np.cross(normals,np.eye(3)[abs(normals).argmin(1)]))
    v=np.cross(normals,u)
    a=rng.uniform(-np.pi,np.pi,(len(u),1))
    x=u*np.cos(a)+v*np.sin(a)
    return np.stack((x,np.cross(normals,x),normals),axis=1)

def spin(velocity,delay,radius):
    # Hash the exact float32 material inputs as in rotation().
    state=delay.astype('<f4').view('<u4')*np.uint32(0x9e3779b9)
    state+=velocity[:,0].astype('<f4').view('<u4')*np.uint32(0x7f4a7c15)
    state^=state>>16
    state*=np.uint32(0x7feb352d)
    state^=state>>15
    coord=np.stack((state,state>>9,state>>18),axis=1)&511
    return unit(coord-255.5),(.117+.0202*(state>>27))/np.sqrt(1.+radius*.047)

def trajectory(t,c,v,launch,normal,rebound=False):
    age=(np.asarray(t)-launch)[:,None]
    elapsed=np.maximum(0.,age) if rebound else np.maximum(0.,(np.asarray(t)-np.maximum(launch,131.))[:,None])
    return c+v*age+offsets(t)[0]-normal*drop(elapsed)

def receding(point,v,gravity,age):
    """Sufficient condition for a clear outgoing trajectory after the cut.

    For t >= 0 from the final visible position P, the analytic motion is
        X(t) = P + W*t + (Q/H)*G*t/(H+t).
    Multiply dot(X,X') by (H+t)^3. If every coefficient is positive
    the stone is already outbound, keeps moving away and never turns.
    """
    h=48.+age
    q=148.8*48.**2
    w=v-DRIFT-148.8*gravity
    def dot(a,b):
        return np.einsum('ij,ij->i',a,b)
    pw=dot(point,w)
    pg=dot(point,gravity)
    wg=dot(w,gravity)
    ww=dot(w,w)
    c0=pw+q*pg/(h*h)
    c1=3.*h*h*pw+h**3*ww+2.*q*h*wg+q*pg+q*q*dot(gravity,gravity)/h
    c2=3.*h*pw+3.*h*h*ww+3.*q*wg
    c3=pw+3.*h*ww+(q/h)*wg
    return (c0>0.)&(c1>0.)&(c2>0.)&(c3>0.)&(ww>.01)

def field(ref):
    # Gravity at the start of a sub-arc, before the altitude taper in
    # drop(). The high spray should not feel full surface acceleration.
    frac=d.RE/np.maximum(d.RE,np.linalg.norm(ref,axis=1))
    return (unit(ref)*frac[:,None]**2).astype('<f4').astype(float)

def choose(c,v,radius,launch,begin,first):
    """Select initial velocities once, before LOD or collision queries.
    Where a return would miss the end of the shot, prefer a shorter
    arc or a clear fly-out. Never retime or steer an airborne piece.
    """
    floor=offsets(begin)[0]
    finish=offsets(LAST)[0]
    a=LAST-begin
    home=c+floor
    x0=c+finish
    count=0
    active=np.arange(len(v))
    # Stable per-group variations avoid synchronising impacts to a cue.
    random=np.random.default_rng(7223 if first else 1437)
    duration=random.uniform(.56,.94,len(v))
    test=begin+duration*a
    bias=unit(random.normal(size=v.shape))
    upward=unit(home+(begin-launch)[:,None]*v)
    for step in range(40):
        ref=home[active]+(begin[active]-launch[active])[:,None]*v[active]
        g=field(ref)
        dst=x0[active]+(LAST-launch[active])[:,None]*v[active]-g*drop(a[active])[:,None]
        depth=np.linalg.norm(dst,axis=1)-d.RE
        clearance=1.25*radius[active]+.25
        free=(depth>clearance)&receding(dst,v[active],g,a[active])
        safe=free|(depth<-clearance)
        if safe.all():break
        active=active[~safe]
        if step==0:
            count=len(active)
            original=v.copy()
        i=active
        # Sample both the short, low arc and the outward cone. The
        # former works well for late low-energy ejecta close to Earth.
        axis=upward[i]
        tangent=unit(np.cross(axis,bias[i]))
        if step==0:
            t=test[i]
            dest=c[i]+offsets(t)[0]+(t-launch[i])[:,None]*v[i]-g[~safe]*drop(t-begin[i])[:,None]
            shift=unit(dest)*(d.RE-1.33*radius[i]-12.)[:,None]-dest
            dv=shift/(t-launch[i])[:,None]
            projection=np.sum(dv*axis,axis=1)
            # Do not launch late pieces down into their source surface.
            allowed=((original[i]-DRIFT)*axis).sum(1)+projection>7.
            aim=(np.linalg.norm(dv,axis=1)<66.)&allowed
            v[i]=original[i]+np.where(aim[:,None],dv,axis*8.5)
        else:
            phase=(step%4)*np.pi*.5
            move=axis*(.47+.53*np.cos(phase))+tangent*(.84*np.sin(phase))
            boost=7.+(step//4)**1.7*6.2
            v[i]=original[i]+boost*move
        v[i]=v[i].astype('<f4')
    else:raise AssertionError(('late debris',len(active)))
    print('Retuned initial throws',count,'of',len(v))
    return field(home+(begin-launch)[:,None]*v)

def emit(centres,speeds,dims,delays,rng,first):
    c=np.array(centres,dtype=float)
    v=np.array(speeds,dtype='<f4').astype(float)
    dims=np.array(dims,dtype=float)
    launch=np.array(delays,dtype='<f4').astype(float)
    n=len(c)
    begin=np.maximum(launch,131.) if first else launch
    ref=c+v*(begin-launch)[:,None]+offsets(begin)[0]
    z=unit(ref)
    # A release at the surface starts clear of the rock's full swept
    # sphere. This matters for the low spray close to a ground plume.
    clearance=d.RE+1.25*dims.max(1)+.6-np.linalg.norm(ref,axis=1)
    c+=z*np.where((launch>=131.)|(not first),np.maximum(0.,clearance),0.)[:,None]
    z=choose(c,v,dims.max(1),launch,begin,first)
    axes=random_roll(unit(z),rng)
    # Estimate angular sizes ONCE at authoring time. No runtime LOD swap,
    # scale track, erosion or dissolve is ever applied to a moving stone.
    near=np.full(n,1.e9)
    for t in np.arange(np.floor(launch.min()),LAST+STEP,STEP):
        x=trajectory(t,c,v,launch,z,not first)
        lens=x+offsets(t)[1]
        near=np.where(t>=launch,np.minimum(near,np.einsum('ij,ij->i',lens,lens)),near)
    near=np.sqrt(near)
    cap=np.where(np.arange(n)<6000,.019,.041) if first else .013
    factor=np.minimum(1.,near*cap/dims.max(1))
    dims*=factor[:,None]
    radius=dims.max(1)
    priority=np.argsort(-radius/near,kind='stable')
    detail=np.zeros(n,bool)
    if first:detail[priority[:DETAIL]]=True
    basis=axes*dims[:,:,None]
    axis,speed=spin(v,launch,radius)

    def altitude(indices,t,contact=False):
        x=trajectory(t,c[indices],v[indices],launch[indices],z[indices],not first)
        angle=(speed[indices]*(launch[indices]-t))[:,None]
        ax=axis[indices]
        # Local support query in the inverse spin frame.
        co=np.cos(angle)
        local=co*x+np.sin(angle)*np.cross(ax,x)+(1.-co)*ax*np.sum(ax*x,1)[:,None]
        line=np.einsum('ij,ikj->ik',local,basis[indices])
        base=np.einsum('ij,ij->i',x,x)
        if contact:leading=np.empty_like(x)
        for high,hull in ((True,HULL[0]),(False,HULL[1])):
            pick=np.flatnonzero(detail[indices]==high)
            if not len(pick):continue
            h=2.*(line[pick]@hull.T)+(dims[indices[pick]]**2)@(hull*hull).T
            best=h.argmin(1)
            base[pick]+=h[np.arange(len(pick)),best]
            if contact:
                leading[pick]=np.einsum('ij,ijk->ik',hull[best],basis[indices[pick]])
        if contact:
            # Forward Rodrigues rotation of the same support vertex, at
            # the exact instant the contact becomes visible in the VS.
            rim=co*leading-np.sin(angle)*np.cross(ax,leading)
            rim+=(1.-co)*ax*np.sum(ax*leading,axis=1)[:,None]
            site=x+rim
            assert np.max(np.abs(np.linalg.norm(site,axis=1)-d.RE))<.02
            return site
        return np.sqrt(base)-d.RE

    # Find a bracket on the curved Earth. Only the narrow altitude band
    # needs a rotating-mesh test. The time step is not a visible lifetime.
    hit=np.full(n,NEVER)
    active=np.arange(n)
    for t in np.arange(np.floor(launch.min()),LAST+STEP,STEP):
        if not len(active):break
        t=min(t,LAST)
        vpos=trajectory(t,c[active],v[active],launch[active],z[active],not first)
        r2=np.einsum('ij,ij->i',vpos,vpos)
        close=active[(t>=launch[active])&(r2<(d.RE+1.25*radius[active])**2)]
        if not len(close):continue
        struck=close[altitude(close,t)<=0.]
        if len(struck):
            hit[struck]=t
            active=active[hit[active]>LAST+1.]
    who=np.flatnonzero(hit<NEVER)
    lo=np.maximum(launch[who],hit[who]-STEP)
    hi=hit[who]
    assert np.all(altitude(who,lo)>-.002)
    for _ in range(19):
        mid=.5*(lo+hi)
        above=altitude(who,mid)>0.
        lo=np.where(above,mid,lo)
        hi=np.where(above,hi,mid)
    hit[who]=lo
    life=np.where(hit<NEVER,hit-launch,NEVER).astype('<f4')
    assert np.all(life>0.) and np.isfinite(basis).all() and np.min(radius)>0.
    end=launch[who]+life[who]
    error=np.max(np.abs(altitude(who,end))) if len(who) else 0.
    assert error<.02,error
    print('Rubble',n,'impacts',len(who),'in flight',n-len(who),
          'max surface error km',round(error,5),'nearest km',round(near.min(),1))
    mats=np.zeros((n,4,4),dtype='<f8')
    mats[:,3,:3]=c*100.
    mats[:,3,3]=1.
    mats[:,:3,:3]=basis
    # Two float4s per stone. Keep the gravity vector independent of
    # the compressed GPUScene scale and of a reflected local Z axis.
    params=np.column_stack((v,life,launch,z if first else 2.*z)).astype('<f4')
    bounce=[]
    if first:
        # Resolve the most legible small impacts into a fan of independent
        # secondary stones. The fan starts at the real point on the sphere.
        x=trajectory(end,c[who],v[who],launch[who],z[who])
        surface=altitude(who,end,True)
        site=unit(surface)
        angular=radius[who]/np.linalg.norm(surface+offsets(end)[1],axis=1)
        # Reserve more chips for the most legible contacts. A new fan
        # is born at the leading vertex, with a component of the incident
        # tangent including the velocity of the rotating rim.
        host=offsets(end)[0]
        drift=(offsets(end+.001)[0]-offsets(end-.001)[0])*500.
        elapsed=np.maximum(0.,end-np.maximum(131.,launch[who]))
        down=148.8*(1.-1./(1.+elapsed/48.)**2)
        omega=axis[who]*speed[who,None]
        incoming=v[who]+drift+np.cross(omega,surface-x)-down[:,None]*z[who]
        for j in np.argsort(-angular,kind='stable'):
            if angular[j]<.00465:break
            if end[j]>LAST-.15:continue
            i=who[j]
            normal=site[j]
            forward=incoming[j]
            side=unit(forward-normal*(forward@normal))
            cross=np.cross(normal,side)
            count=7 if angular[j]>.010 else (5 if angular[j]>.007 else 3)
            for part in range(count):
                phi=part*2.399963+rng.uniform(-.39,.39)
                a=side*(np.cos(phi)+.54)+cross*np.sin(phi)
                motion=normal*rng.uniform(21.,116.)+a*rng.uniform(28.,141.)
                r=radius[i]*rng.uniform(.10,.41)
                point=normal*(d.RE+1.36*r+1.5)-host[j]
                bounce.append((point,motion-drift[j],r*np.array([1.,.74,.56]),end[j]))
        print('Impact fans',int(((angular>=.00465)&(end<=LAST-.15)).sum()),
              'children',len(bounce),'maximum contact offset km',round(np.linalg.norm(surface-x,axis=1).max(),3))
    return mats[priority],params[priority],bounce

def solve(centres,speeds,dims,delays,rng):
    m,p,more=emit(centres,speeds,dims,delays,rng,True)
    if more:
        a,b,_=emit(*zip(*more),rng,False)
        m=np.vstack((m,a))
        p=np.vstack((p,b))
    return m,p
