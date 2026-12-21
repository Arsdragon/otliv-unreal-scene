"""Mayak EVA rail. Station axes and arc length in cm. No frame history.

The worker moves to the bend, shuffles both hands along it and slides back
to the relay. Use the same curve for the visible tube and the two IK targets.
The grip frames are evaluated *after* the small scripted head impulses.
"""
from math import sin,cos,pi,degrees
from functools import lru_cache
import s2_suit as suit
from s2_timeline import quat, qrot, add, sub, mul, smooth, pchip, lerp, length
from roche_orbit import qmul
from descent import inv,unit4

RADIUS=56.
BEND=33.
END_BEND=BEND+pi*RADIUS
END_CAP=END_BEND+19.
HEIGHT=-23.5
MOUNT=quat(0.,-90.,0.)
SNAP=496.
# Travel keyed in the scene clock. Leading with the left shoulder buys room
# for the turn. Pause the hands at the eclipse and at the closest approach.
ROUTE=((0.,0.),(130.5,0.),(134.,28.),(137.,59.),(140.,94.),
       (144.,147.),(147.,174.),(149.6,181.),(154.,177.),
       (163.,169.),(170.,166.),(180.,152.),(190.,137.),(202.,122.),
       (213.,119.),(218.,119.),(228.,114.),(249.,101.),(259.,93.),
       (269.,74.),(273.,60.),(277.,35.),(282.,0.),(285.,0.))
def guide(s):
    """Centre, unit outward normal, yaw. The right end is at s = -55.5."""
    if s<=BEND:
        return (RADIUS,-s,HEIGHT),(1.,0.,0.),0.
    if s>=END_BEND:
        return (-RADIUS,s-END_BEND-BEND,HEIGHT),(-1.,0.,0.),-180.
    a=(s-BEND)/RADIUS
    n=(cos(a),-sin(a),0.)
    return (n[0]*RADIUS,n[1]*RADIUS-BEND,HEIGHT),n,-degrees(a)

def travel(t):
    return pchip(t,ROUTE) if 130.5<t<282. else 0.

def grips(s):
    # Alternate pressure on the palms. At each transfer the leading hand
    # is stationary against the metal while the other one slides. The smooth
    # reversal avoids an open/closed mesh swap in the middle of the turn.
    offset=3.52*sin(.216*s)*smooth(0.,12.,s)
    return s+25.37+offset,s-25.37-offset

def origin(t,s):
    u=smooth(131.,142.,t)*(1.-smooth(269.,282.,t))
    if not u and not s:return (0.,0.,0.)
    a,n,_=guide(s)
    # Keep the helmet inside the bend. Slight motion towards the inside elbow
    # gives the body weight without changing what the viewer is looking at.
    dist=RADIUS-u*(1.4+.92*sin(.216*s))
    return sub(a,mul(n,dist))[:2]+(u*(2.9+.75*sin(.146*s)),)

def view_origin(sv,t):
    station=sv['T|StationRoot']
    return add(station[:3],qrot(station[3:],origin(t,travel(t))))

def body_frame(sv):
    # The executable uses Cq * inverse(head), not a difference of Euler
    # angles. This matters while the station starts pitching and rolling.
    cam=sv['T|CAM']
    head=quat(-sv['X|bodyp'][0],-sv['X|body'][0],0.)
    return qmul(qmul(cam[3:],inv(head)),MOUNT)

def grip(side,s,eye,relative):
    bar,_,yaw=guide(s)
    local=qrot(relative,sub(bar,eye))
    contact=mul((local[0],-local[1],local[2]),.01)
    # The original glove has an eccentric bore. Align the bore first,
    # then solve shoulder -> elbow -> wrist with the cuff in place.
    dx,dy,dz,w=unit4(qmul(relative,qmul(quat(0.,yaw,0.),MOUNT)))
    delta=(w,-dx,dy,-dz)
    base=suit.P1['sf_hand_grip_'+side]['loc']
    palm=(base[0],suit.RAIL_Y,suit.RAIL_Z)
    wrist=add(contact,suit.q_rot(delta,sub(base,palm)))
    shoulder=suit.P1['sf_uparm_'+side]['loc']
    span=length(sub(wrist,shoulder))
    if not .10<span<suit.UA+suit.FA-.005:
        raise ValueError(('handrail outside reach',side,s,span))
    pole=add(suit.P1['sf_forearm_'+side]['loc'],(0.,.05,-.05))
    return suit._arm(side,wrist,pole,delta)

def attached(sv,t):
    station=sv['T|StationRoot']
    local=inv(station[3:])
    eye=qrot(local,sub(sv['T|CAM'][:3],station[:3]))
    sleeve=body_frame(sv)
    relative=unit4(qmul(inv(sleeve),station[3:]))
    s=travel(t)
    a,b=grips(s)
    arms=grip('L',a,eye,relative)
    arms.update(grip('R',b,eye,relative))
    # Run the safety line directly from the reel to a clip that follows the
    # trailing hand along the rail. It is never a substitute for a handhold.
    pos,_,yaw=guide(b-21.13)
    lift=4.*smooth(0.,9.,s)
    hook=add(pos,(0.,0.,-7.5+lift))
    sv['T|CaraPivot']=hook+quat(0.,yaw,0.)
    start=add(eye,qrot(inv(relative),suit.to_unreal(suit.REEL_OUT)))
    taut=max(smooth(179.,196.,t)*(1.-smooth(248.,271.,t)),smooth(487.,495.,t))
    sv['X|tether']=(length(sub(start,hook))*lerp(1.34,1.02,taut)+lerp(14.,2.,taut),)
    return arms

def write(sv,arms,open_hands):
    for name,(pos,(w,x,y,z)) in arms.items():
        sv['T|S_'+name]=suit.to_unreal(pos)+unit4((-x,y,-z,w))
    for side in 'LR':
        sv['H|S_sf_hand_grip_'+side]=(float(not open_hands),)
        sv['H|S_sf_hand_free_'+side]=(float(open_hands),)

@lru_cache(1)
def departure():
    # Compute the last hold from its own row, including the final shock.
    # This makes a direct start halfway through release match normal play.
    import priliv_cut
    return priliv_cut.base_frame(SNAP)

def apply(sv,t):
    if t<6. or t>=497.25:return
    sv['T|TetherGrip']=suit.to_unreal(suit.REEL_OUT)+(0.,0.,0.,1.)
    if t<SNAP:
        write(sv,attached(sv,t),False)
        return
    source=sv if t==SNAP else departure()
    arms=attached(source.copy(),SNAP)
    u=smooth(SNAP,497.25,t)
    for side in 'LR':
        name='sf_hand_free_'+side
        base=arms[name]
        pose=suit.P3[name]
        wrist=add(base[0],mul(sub(pose['loc'],base[0]),u))
        # Lift the fingertips clear before the elbows draw in.
        arc=sin(pi*u)
        wrist=add(wrist,(0.,.039*arc,.079*arc))
        pole0=arms['sf_forearm_'+side][0]
        pole=add(pole0,mul(sub(suit.P3['sf_forearm_'+side]['loc'],pole0),u))
        q=suit.q_slerp(base[1],pose['quat'],u)
        w,x,y,z=suit.P1['sf_hand_grip_'+side]['quat']
        solved=suit._arm(side,wrist,pole,suit.q_mul(q,(w,-x,-y,-z)))
        # Bring back the authored forearm twist about the elbow-wrist axis.
        # The free pose has a turned cuff absent from a shortest-arc IK.
        for bone in ('sf_uparm_'+side,'sf_forearm_'+side):
            loc,orient=solved[bone]
            target=suit.P3[bone]['quat']
            tip='sf_forearm_'+side if 'uparm' in bone else name
            ray=sub(solved[tip][0],loc)
            ref=sub(suit.P3[tip]['loc'],suit.P3[bone]['loc'])
            match=suit.q_mul(suit.q_between(ref,ray),target)
            solved[bone]=(loc,suit.q_slerp(orient,match,u))
        arms.update(solved)
    write(sv,arms,t>=496.05)
