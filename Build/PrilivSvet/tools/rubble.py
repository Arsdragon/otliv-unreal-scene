"""Offline ballistic solution for the five-float UE instance stream.

Use local +Z to store the radial direction before spin. The two convex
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

def trajectory(t,c,v,launch,normal):
    age=(np.asarray(t)-launch)[:,None]
    elapsed=np.clip((np.asarray(t)-np.maximum(launch,131.))[:,None],0.,None)
    return c+v*age+offsets(t)[0]-normal*drop(elapsed)

def emit(centres,speeds,dims,delays,rng,first):
    c=np.array(centres,dtype=float)
    v=np.array(speeds,dtype='<f4').astype(float)
    dims=np.array(dims,dtype=float)
    launch=np.array(delays,dtype='<f4').astype(float)
    n=len(c)
    begin=np.maximum(launch,131.)
    ref=c+v*(begin-launch)[:,None]+offsets(begin)[0]
    z=unit(ref)
    # A release at the surface starts clear of the rock's full swept
    # sphere. This matters for the low spray close to a ground plume.
    clearance=d.RE+1.25*dims.max(1)+.6-np.linalg.norm(ref,axis=1)
    c+=z*np.where(launch>=131.,np.maximum(0.,clearance),0.)[:,None]
    axes=random_roll(z,rng)
    # Estimate angular sizes ONCE at authoring time. No runtime LOD swap,
    # scale track, erosion or dissolve is ever applied to a moving stone.
    near=np.full(n,1.e9)
    for t in np.arange(np.floor(launch.min()),LAST+STEP,STEP):
        x=trajectory(t,c,v,launch,z)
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

    def altitude(indices,t):
        x=trajectory(t,c[indices],v[indices],launch[indices],z[indices])
        angle=(speed[indices]*(launch[indices]-t))[:,None]
        ax=axis[indices]
        # Local support query in the inverse spin frame.
        co=np.cos(angle)
        local=co*x+np.sin(angle)*np.cross(ax,x)+(1.-co)*ax*np.sum(ax*x,1)[:,None]
        line=np.einsum('ij,ikj->ik',local,basis[indices])
        base=np.einsum('ij,ij->i',x,x)
        for high,hull in ((True,HULL[0]),(False,HULL[1])):
            pick=np.flatnonzero(detail[indices]==high)
            if not len(pick):continue
            h=2.*(line[pick]@hull.T)+(dims[indices[pick]]**2)@(hull*hull).T
            base[pick]+=np.min(h,axis=1)
        return np.sqrt(base)-d.RE

    # Find a bracket on the curved Earth. Only the narrow altitude band
    # needs a rotating-mesh test. The time step is not a visible lifetime.
    hit=np.full(n,NEVER)
    active=np.arange(n)
    for t in np.arange(np.floor(launch.min()),LAST+STEP,STEP):
        if not len(active):break
        vpos=trajectory(t,c[active],v[active],launch[active],z[active])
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
    params=np.column_stack((v,life,launch)).astype('<f4')
    bounce=[]
    if first:
        # Resolve the most legible small impacts into a fan of independent
        # secondary stones. The fan starts at the real point on the sphere.
        x=trajectory(end,c[who],v[who],launch[who],z[who])
        site=unit(x)
        angular=radius[who]/np.linalg.norm(x+offsets(end)[1],axis=1)
        slots=np.argsort(-angular,kind='stable')[:240]
        for j in slots:
            if angular[j]<.001 or end[j]>LAST-.2:continue
            i=who[j]
            normal=site[j]
            host=offsets(end[j])[0]
            forward=v[i]-DRIFT
            side=unit(forward-normal*(forward@normal))
            cross=np.cross(normal,side)
            for part in range(7):
                phi=part*2.399963+rng.uniform(-.39,.39)
                a=side*(np.cos(phi)+.54)+cross*np.sin(phi)
                speed=DRIFT+normal*rng.uniform(20.,117.)+a*rng.uniform(28.,141.)
                r=radius[i]*rng.uniform(.10,.41)
                point=normal*(d.RE+1.36*r+2.0)-host
                bounce.append((point,speed,r*np.array([1.,.74,.56]),end[j]))
    return mats[priority],params[priority],bounce

def solve(centres,speeds,dims,delays,rng):
    m,p,more=emit(centres,speeds,dims,delays,rng,True)
    if more:
        a,b,_=emit(*zip(*more),rng,False)
        m=np.vstack((m,a))
        p=np.vstack((p,b))
    return m,p
