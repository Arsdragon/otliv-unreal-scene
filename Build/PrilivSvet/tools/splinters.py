"""Secondary rubble emitted from exposed three-dimensional fracture faces.

Scene distances are kilometres. Rigid motion at the release point includes
rotation and translation, with an additional pressure impulse through each
local fracture normal. The swarm shader consumes positions measured from its
own moving origin. There is no hidden emitter at the old centre of the Moon.
"""
import numpy as np
import descent as d
import plates,spall
import roche_orbit as orbit
from s2_timeline import norm

# (earliest age, latest age, stones in this shower, characteristic radius).
# The big initial blast is followed by delayed collapse along the thin lips.
SHEETS=((.007,.026,14,4.1),(.032,.088,13,5.4),(.091,.143,15,4.8),
        (.148,.221,11,7.1),(.23,.34,9,9.2),(.35,.429,11,11.2),
        (.435,.55,13,10.9),(.56,.67,12,9.5),(.68,.756,8,7.5),
        (.764,.835,7,5.3))
BASE=7800

def emit(i,model):
    big=i in spall.PARENT
    hit=spall.strike(i)
    if big:
        first=spall.plan(i)[1]
        # Short-lived spall emission from a rigid surface. A returning
        # surface stops emitting just before it hands over to its cells.
        life=min(13.,hit[0]-first-.4) if hit else 13.
    else:
        life=3.4
        first=hit[0]
    seed=np.random.default_rng(410731+i)
    center,points,_,volume=spall.shape(i)
    factor=(volume/.135)**(1./3.)
    x,f,m,_,_=plates.arrays(model,i)
    # Invert the winding along with Blender Y. Triangles in the hot
    # interior get priority. A little cold crust spalls off as well.
    a,b,c=points[f].transpose(1,0,2)
    normal=np.cross(c-a,b-a)
    weights=np.linalg.norm(normal,axis=1)
    valid=weights>1.e-5
    normal/=np.maximum(1.e-9,weights[:,None])
    weights=weights*valid*(.145+.855*m)
    faces=seed.choice(len(f),size=len(SHEETS),p=weights/weights.sum())
    for j,(begin,end,count,rock) in enumerate(SHEETS):
        k=faces[j]
        age=life*seed.uniform(begin,end)
        start=first+age
        # Each spray has a coherent central trajectory and a spread about it.
        lip=seed.dirichlet([1.4]*3)@points[f[k]]
        if big:
            cm,q=spall.pose(i,start)
            left,ql=spall.pose(i,start-.01)
            right,qr=spall.pose(i,start+.01)
            speed=(np.array(right)-left)*50.+lip@(d.matrix(qr)-d.matrix(ql))*50.
        else:
            # A detached lip has already struck. Eject from the contact
            # normal and keep the source pinned to the moving surface.
            cm=np.array(hit[1])*d.RE
            q=spall.pose(i,first)[1]
            speed=np.array(hit[1])*48.
        frame=d.matrix(q)
        axis=normal[k]@frame
        offset=lip@frame if big else lip@frame*.15
        origin=np.array(d.swarm(start))-d.observer(start)
        parent_speed=np.array(d.UP)*37.
        thrust=seed.uniform(46.,143.) if big else seed.uniform(61.,149.)
        plume=axis*.67+np.array(norm(offset))*.33
        if np.dot(plume,plume)<.045:plume=axis
        if not big:count=(count+1)//2
        for n in range(count):
            size=min(55.,rock*seed.uniform(.74,1.25)/(seed.random()**1.12+.13))*factor
            if 3<=j<=7 and n==0 and big:size=seed.uniform(42.,84.)*factor
            if big:
                size=min(size,132.*factor)
            else:
                # Long, thin slabs shatter in a few seconds. Retain broad
                # pieces of the original lip among the fine spall. Their
                # radii follow the volume of the source.
                large=n==0 and j in (1,2,3,4,5,6)
                if large:size=seed.uniform(94.,166.)*factor
                else:size*=1.33
                size=min(size,234.*factor)
            # Start just under the emitting face, with the innermost
            # portion advected forward while the last stones emerge.
            along=seed.uniform(-.22,.29)
            spread=seed.normal(0.,.16 if n%3 else .33,3)
            outgoing=plume*(1.+along)+spread
            speed0=speed+outgoing*thrust*seed.uniform(.62,1.44)
            if not big and large:
                up=np.array(norm(cm))
                side=np.array(norm(np.cross(up,[.11,.76,.41])))
                phi=2.399963*j+i
                tangent=side*np.cos(phi)+np.cross(up,side)*np.sin(phi)
                speed0+=tangent*seed.uniform(78.,144.)
                speed0+=up*(seed.uniform(69.,121.)-min(0.,float(speed0@up)))
            dt=seed.uniform(0.,min(.18,life*.036))
            point=np.array(cm)+offset+speed*dt
            point+=seed.normal(0.,31.,3)-axis*(size*1.38+seed.uniform(4.,14.))
            if np.linalg.norm(point)<d.RE+size:
                up=np.array(norm(point))
                point=up*(d.RE+size)
                speed0= speed0+up*(seed.uniform(33.,82.)-min(0.,speed0@up))
            # Older, larger stones keep their momentum. The finest spall
            # is carried farther by the jet local to its source triangle.
            pos=point-origin+parent_speed*dt
            velocity=speed0+parent_speed
            dims=size*seed.uniform([.88,.53,.37],[1.19,1.02,.86])
            yield pos,velocity,dims,start+dt-383.

def paths():
    mesh=plates.split_surface(orbit.GEOM)
    for i in range(36):
        if i in spall.PARENT or i in d.minor_hits():
            yield from emit(i,mesh)
    yield from impact_rocks()

def impact_rocks():
    # Oblique, expanding curtains centred on the leading triangle. These
    # much smaller rocks separate from the same place as the new cuts.
    for i in sorted(spall.PARENT):
        hit=spall.strike(i)
        if hit is None:continue
        seed=np.random.default_rng(440731+i)
        epoch,normal,_=hit
        n=np.asarray(normal)
        c=np.array(spall.pose(i,epoch)[0])
        velocity=(c-spall.pose(i,epoch-.1)[0])*10.
        x=np.array(norm(velocity-n*(velocity@n)))
        y=np.cross(n,x)
        for j in range(85):
            a=2.399963*j+seed.normal(0.,.102)
            along=x*(np.cos(a)+.27)+y*np.sin(a)
            dist=seed.uniform(8.,96.)
            dt=.0011*dist+seed.exponential(.22)
            at=epoch+dt
            source=np.array(d.swarm(at))-d.observer(at)
            r=seed.uniform(4.,19.)*(2.17 if (j%10)==0 else 1.)
            point=n*(d.RE+1.28*r+2.)+along*dist
            v=along*seed.uniform(52.,215.)+n*seed.uniform(23.,195.)
            dims=r*seed.uniform([.84,.50,.38],[1.,.94,.72])
            yield point-source,v+np.array(d.UP)*37.,dims,at-383.

def count():
    return (sum(s[2]for s in SHEETS)*len(spall.PARENT)+
            85*sum(spall.strike(k) is not None for k in spall.PARENT)+
            sum((s[2]+1)//2 for s in SHEETS)*len(set(plates.EJECTED)&d.minor_hits().keys()))
