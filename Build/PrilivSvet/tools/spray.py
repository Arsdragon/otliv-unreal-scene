"""Assign the existing three instanced rock fields to real release sites on the Moon."""
from pathlib import Path
from struct import pack as pk,unpack_from,pack_into
import numpy as np, json
from faults import edges
from zen import names,exports
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
import roche_orbit as o
import descent
import splinters
from s2_timeline import norm, qrot,sub,dot,cross,add,mul,length

def field():
    rng=np.random.default_rng(124893)
    from crust import surface
    m=surface(o.GEOM)
    segments,pairs=edges(m)
    xyz=segments.mean(1)*[1,-1,1]
    xyz/=np.linalg.norm(xyz,axis=1,keepdims=True)
    oriented=Rotation.from_quat(o.Q0).apply(xyz)
    cam=-np.array(norm(o.P0))
    seen=oriented@cam
    # Sample distant centres from the same shared boundaries that generate the fault field.
    score=np.linalg.norm(segments[:,1]-segments[:,0],axis=1)
    main=pairs[:,1]<3
    rngs=np.arange(len(segments))
    chosen=[]
    for j in range(25):
        filt=(seen>.52) if j<9 else (abs(seen-.35)<.36) if j<17 else (seen<.12) if j<22 else (oriented@o.RADIAL>.05)
        w=np.where(filt,score*(1+2.4*main),0.)
        if chosen:
            nearest=cKDTree(xyz[chosen]).query(xyz)[0]
            w*=np.clip(nearest/.38,0,1)**3
        chosen.append(rng.choice(rngs,p=w/w.sum()))
    bursts=[]
    ticks=[346.8,365.1,377.4,382.4,383.2,384.3,383.5,386.2,389.3,
           330.1,356.3,370.3,380.1,382.9,384.5,385.7,389.7,
           344.4,374.2,383.0,385.2,391.0,382.45,383.45,386.4]
    for j,idx in enumerate(chosen):
        t=ticks[j]
        p,q=o.normal_frame(t)
        n=np.array(qrot(q,tuple(xyz[idx])))
        seam=norm(qrot(q,tuple((segments[idx,1]-segments[idx,0])*[1,-1,1])))
        across=norm(cross(n,seam))
        energetic=(t>=376.)
        # Launch mostly normal to the local surface, with an axial tidal bias.
        e=5.0+5*rng.random() if not energetic else 14.+16*rng.random()
        v=n*e+np.array(seam)*rng.uniform(-6,6)+np.array(across)*rng.uniform(-5,5)
        v+=np.cross((0.,0.,o.W0),n*o.RM)+np.array(o.RADIAL)*(n@o.RADIAL)*e*.56
        bursts.append((t,n,np.array(seam),np.array(across),v))
    w=np.array([.28 if b[0]<376 else 1.0 for b in bursts]); w/=w.sum()
    # Dust parcels travel more slowly than the hard ejecta.
    motes=[]
    for i in range(56):
        j=i%25
        t,n,tan,side,v=bursts[j]
        if i>=50:
            j=(3,4,5,12,13,14)[i-50]
            t,n,tan,side,v=bursts[j]
        dt=rng.uniform(0,.48) if i<25 else rng.uniform(.7,3.7)
        a=n*(o.RM-24)+tan*rng.uniform(-66,66)+side*rng.uniform(-24,24)
        vel=v*rng.uniform(.40,1.05)+tan*rng.uniform(-5,5)
        rad=rng.uniform(270,525) if t>=376 else rng.uniform(110,215)
        if i>=50:rad*=1.48
        lifetime=rng.uniform(61.,119.) if t>=376 else rng.uniform(22.,45.)
        motes.append([round(t+dt,4),a.round(6).tolist(),vel.round(6).tolist(),round(rad,2),round(lifetime,2)])
    # The first axis lies along the seam and the third points away from the surface.
    fans=[]
    for i in range(46):
        j=i if i<25 else (2,3,4,5,6,7,8,12,14,16,20,24,3,4,6,8,13,14,5,16,24)[i-25]
        t,n,tan,side,v=bursts[j]
        tan=np.cross(side,n)
        frame=Rotation.from_matrix(np.column_stack((tan,side,n))).as_quat()
        pos=(n*(o.RM-15)).round(6)
        _,_,speed,radius,duration=motes[i if i<25 else i+2]
        if i<25:
            vel=np.array(speed)*1.15
            radius*=1.21
        else:
            dt=(1.1+.32*(i%7)) if i<37 else 7.3+1.36*(i-37)
            t+=dt
            vel=v*(.90+.63*np.sin(i*1.1))+9.4*tan*np.cos(i)+side*5.3
            pos+=tan*np.sin(i)*140.-n*43.
            radius*=1.58 if i>=37 else 1.15
            frame=(Rotation.from_quat(frame)*Rotation.from_euler('xyz',[.17*i,.16*np.cos(i),.56*i])).as_quat()
        fans.append([round(t,3),pos.round(6).tolist(),vel.round(6).tolist(),round(radius,3),round(duration,3),frame.round(9).tolist()])
    centres=[];speeds=[];dims=[];delays=[]
    total=splinters.BASE
    for i in range(total):
        if i<1850:
            j=rng.choice(25,p=w)
            t,n,tan,side,v=bursts[j]
            d=rng.exponential(1.7 if t<376 else 1.85)
            spread=rng.normal(0,.065 if t<376 else .10)
            axis=norm(n+tan*spread+side*rng.normal(0,.022))
            pos=mul(axis,o.RM-rng.uniform(4,23))
            speed=(v*rng.uniform(.52,1.47)+tan*rng.normal(0,6.8)+side*rng.normal(0,2.9))
            if i%7==0:speed+=np.array(o.RADIAL)*rng.uniform(5,33)
            diam=min(79.,5.9/(rng.random()**.91+.051))
            if t>=376:speed*=1.16+.30*(i%5==0)
        elif i<2310:
            # The deep rubble is first visible in the opening between the three lobes.
            d=rng.uniform(-.3,8.0)
            t=382.8
            r=rng.integers(0,3)
            e=(r+1)%3
            start=oriented[rng.choice(np.flatnonzero(main))]
            pos=start*rng.uniform(190,1600)
            speed=(np.array(o.DRIFT[r])+o.DRIFT[e])*.5 + start*rng.uniform(4,21)+rng.normal(0,3.4,3)
            diam=min(152.,9.2/(rng.random()**1.24+.051))
        elif i<2598:
            # Fan crossing toward Earth, in the foreground of the blue limb.
            t=374.5
            d=rng.uniform(0,19)
            axis=norm(np.array(o.RADIAL)+rng.normal(0,.53,3))
            pos=mul(axis,rng.uniform(1450,1734))
            speed=np.array(o.RADIAL)*rng.uniform(32,72)+np.array(axis)*rng.uniform(5,15)+rng.normal(0,7,3)
            diam=min(98,5.9/(rng.random()**.8+.05))
        elif i<6000:
            # Fine ejecta from the lip of the opening. The particles are
            # collimated by the fault and separate into spear-shaped sprays.
            j=(3,4,5,6,7,8,12,13,14,16,24,3,4,6,13,14,5,20)[i%18]
            t,n,tan,side,v=bursts[j]
            d=rng.exponential(1.6)+rng.uniform(-.19,.54)
            angle=rng.normal(0,.068)
            axis=norm(n+tan*angle+side*rng.normal(0,.016))
            pos=mul(axis,o.RM-rng.uniform(3.,22.))
            thrust=18.+rng.gamma(1.65,14.)
            tangent=11.*np.sin(3.68*j)+thrust*(angle*2.+rng.normal(0,.145))
            speed=v*.55+n*thrust+tan*tangent+side*rng.normal(0,3.6)
            speed+=np.array(o.RADIAL)*(n@o.RADIAL)*thrust*.31
            diam=min(18.,2.05/(rng.random()**.87+.085))
        else:
            # Three curved ejecta curtains erupt from the actual contact points.
            # Express the ejection velocities relative to the moving swarm parent.
            j=(0,2,1)[i%3]
            t=o.TIMES[j]
            d=.14+rng.gamma(1.32,1.73)
            normal=np.array(descent.contacts()[j][1])
            xaxis=norm(cross(normal,(0,0,1)))
            yaxis=cross(normal,xaxis)
            phi=(i%19)*2.4+rng.normal(0,.057)
            side=np.cos(phi)*np.array(xaxis)+np.sin(phi)*np.array(yaxis)
            # Source point just above the rolling ground.
            origin=norm(normal+side*rng.uniform(0,.04))
            def relative(when):
                return np.array(descent.swarm(when))-descent.observer(when)
            pos=np.array(origin)*(o.RE+3)-relative(t+d)
            v0=relative(t+d+.5)-relative(t+d-.5)
            e=rng.uniform(14.,84.)/(1+d*.125)
            speed=normal*e*(1.+.5*np.sin(phi*3))+side*e*rng.uniform(.45,1.82)-v0
            diam=min(37.,4.8/(rng.random()**.88+.085))
        # The authoring units give a rock about 2 visual km long at scale 1.
        dims.append([diam*rng.uniform(.82,1.24),diam*rng.uniform(.62,1.),diam*rng.uniform(.45,.89)])
        centres.append(pos);speeds.append(speed);delays.append(t+d-383.)
    for point,velocity,dim,launched in splinters.paths():
        centres.append(point);speeds.append(velocity)
        dims.append(dim);delays.append(launched)
    total=len(centres)
    assert total==splinters.BASE+splinters.count()
    cen=np.array(centres);v=np.array(speeds)
    delays=np.array(delays)
    life=np.full(total,1.e6)
    extent=np.array(dims)
    near=np.full(total,1.e10)
    last=np.full(total,100.)
    for second in np.arange(-55.,307.,.5):
        active=(delays<=second)&(life>1.e5)
        x=cen+v*(second-delays)[:,None]+descent.swarm(second+383.)
        ds=np.sqrt(np.sum(x*x,axis=1))
        near=np.where(active,np.minimum(near,ds),near)
        x-=np.array(descent.observer(second+383.))
        # Keep the trailing edge visible as each stone passes through the surface.
        h=np.sqrt((x*x).sum(1))-o.RE+.43*extent[:,0]
        strike=active&(h<0.)
        blend=last[strike]/np.maximum(.001,last[strike]-h[strike])
        life[strike]=np.maximum(.05,second-delays[strike]-.5+.5*np.clip(blend,0.,1.))
        last=np.maximum(0.,h)
    # No accidental intersections with the visor. Assign the original
    # full-detail mesh to the largest angular silhouettes in the entire take.
    cap=np.where(np.arange(total)<splinters.BASE,.019,.042)
    extent=np.minimum(extent,(near*cap)[:,None])
    assert np.isfinite(extent).all() and np.min(extent)>0.
    print(splinters.count(),'secondary splinters, nearest centre in km',
          round(float(near[splinters.BASE:].min()),1))
    angle=extent[:,0]/near
    order=np.argsort(-angle,kind='stable')
    mats=np.zeros((total,4,4),dtype='<f8')
    mats[:,3,:3]=cen*100
    mats[:,3,3]=1
    mats[:,:3,:3]=Rotation.random(total,random_state=rng).as_matrix()*extent[:,:,None]
    params=np.column_stack((v,life,delays)).astype('<f4')
    print(total,'particles,',sum(life<1.e5),'surface interceptions. Nearest, km',np.round(near.min(),1))
    print('Angular diameter caps at 1920 px',np.round(angle[order[[0,360,2040]]]*1920,2))
    return fans,mats[order],params[order]

def write_field(b,mats,params):
    assert len(mats)==len(params)==splinters.BASE+splinters.count()
    start=unpack_from('<I',b,4)[0]
    out=bytearray(b[:start])
    # The three mesh slots in L_Priliv are Huge0, Huge1 and Huge2.
    groups={-189:slice(None,360),-190:slice(360,2040),-191:slice(2040,None)}
    for i,n,o,s,parent,cls,entry in sorted(exports(b,names(b)),key=lambda r:r[2]):
        part=b[o:o+s]
        if n.startswith('InstancedStaticMesh'):
            assert s==128457 and unpack_from('<II',part,0x10d)==(128,866)
            assert unpack_from('<II',part,0x1b215)==(4,4330)
            ref=unpack_from('<i',part,219)[0]
            sel=groups.pop(ref)
            count=len(mats[sel])
            part=part[:0x111]+pk('<I',count)+mats[sel].tobytes()+pk('<II',4,count*5)+params[sel].tobytes()+part[-4:]
            assert len(part)==s+(count-866)*148
        pack_into('<QQ',out,entry,len(out)-start,len(part))
        out.extend(part)
    assert not groups
    return out
