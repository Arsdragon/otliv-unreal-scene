"""Eye direction, exposure and near-field motion for capture, 20 Hz interpolation.

All angles are given before the player's look modifier. Use one frame for both
the glove solver and the camera until release. Do not filter the player input.
"""
from math import exp, sin, cos, pi
from functools import lru_cache
import s2_timeline as tl
from s2_timeline import smooth,lerp,lerpv,keys,quat
from roche_clock import old

def curve(t,k):
    if t<k[0][0]:return k[0][1]
    if t>k[-1][0]:return k[-1][1]
    return tuple(tl.pchip(t,[(a,b[i]) for a,b in k]) for i in range(len(k[0][1])))
def bump(t,a,b,c,d):return smooth(a,b,t)*(1-smooth(c,d,t))
def pulse(t,center,width):return exp(-((t-center)/width)**2)
def mix(a,b,w):return lerpv(a,b,w) if isinstance(a,tuple) else lerp(a,b,w)
def soft(s):return (1-cos(pi*min(1,max(0,s))))*.5

# These angles are in the physical clock used by the game. The first turn
# follows the moving rail right through the re-grip. Avoid wrapping the yaw
# at the moment of free flight: let the foreground rail recede in the shot.
RELEASE=[
 (386.,(-9.,35.,0.)),(388.,(-8.2,31.,0.)),(390.,(-11.2,24.,0.)),
 (392.7,(-26.8,13.7,0.)),(395.,(-30.1,9.2,0.)),
 (395.95,(-29.,6.8,3.2)),(397.38,(-23.6,-2.3,9.7)),
 (399.16,(-15.8,-11.5,11.9)),(401.2,(-6.2,-17.8,6.1)),
 (403.95,(.8,-20.1,-1.8)),(405.75,(2.8,-21.5,-2.6)),
 (408.65,(3.95,-19.4,-.7)),(410.3,(3.15,-18.9,.26)),
 (413.1,(3.36,-18.65,.15)),(420.,(2.7,-14.9,1.2))]
def frame(s,p,y,r):
    # Deliberate look at the three relay bays before following the
    # damage along the truss. Keep a margin at the hard 40 degree stop.
    if 44.<s<70.:
        w=bump(s,44.1,57.4,61.1,69.9)
        y+=10.45*w
        p+=1.144*w
    if 123.1<s<141.5:
        u=smooth(125.2,140.1,s)
        angle=lerp(-.28,-155.3,u)
        el=lerp(.42,12.9,smooth(125.,140.9,s))-.82*sin(u*pi)
        w=bump(s,123.1,127.35,137.6,141.5)
        p=lerp(p,el+.23*sin(.76*s),w)
        y=lerp(y,angle+.2*sin(.41*s),w)
    if 150.<s<216.:
        # The helmet lamp no longer rises into the middle of the eclipse.
        p+=1.32*bump(s,150,158,192,216)
    if 236.<s<372.:
        # Give the lunar crescent a margin and protect the Earth at right.
        w=bump(s,252.,275.,348.,372.)
        y+=3.28*w+.89*w*sin((s-287.)*.049)
        p+=.48*w-.48*w*sin((s-318.)*.071)
    if s>=386.0:
        if s>395.:y+=360.
        w=bump(s,386.,390.,413.4,420.)
        if w:
            a,b,c=curve(s,RELEASE)
            a+=.135*sin(.93*s)+.08*sin(.37*s)
            b+=.12*sin(.53*s)
            p,y,r=lerpv((p,y,r),(a,b,c),w)
    if 422<s<467:
        # Keep the right edge of the shock front on screen.
        y+=4.5*bump(s,422,437,448,467)
    if 448.<s<483.:
        # Give the approaching northern slab some headroom before the
        # third strike. Keep the preceding impact and station in frame.
        p+=5.07*bump(s,451.,466.,469.8,482.)
    return p,y,r

def turn(s):
    return smooth(124.8,127.92,s)*(1-smooth(232.,238.,s))
def slide(s):
    return keys(s,[(125.6,0.),(132.65,-60.),(232.,-60.),(238.,0.)])

def shock(t,ts):
    # A critically damped component and two smaller underdamped modes. Every
    # kick starts at rest. Keep all motion below the 10 Hz table bandwidth.
    u=t-ts
    if u<0 or u>=2.45:return 0.,0.,0.
    lead=smooth(0.,.113,u)*(1-smooth(1.4,2.45,u))
    k=lead*exp(-3.4*u)
    return (k*(sin(11.4*u)+.17*sin(21.12*u)),
            k*(.68*sin(8.2*u+.48)-.09*sin(16.3*u)),k*.36*sin(9.7*u))

def recoil(sv,t,s,events,view):
    pitch=yaw=bank=0.
    hits=[(st,.23+.065*sin(8.5*st),(-1 if pos[1]<0 else 1)) for st,pos in events if 0<t-st<2.45]
    hits.extend(((229.,.107,-1.),(496.,.555,1.),(536.83,.165,-1.)))
    for st,amount,sign in hits:
        if not 0<t-st<2.45:continue
        a,b,c=shock(st+(t-st)*(.77 if st==496. else .9),st)
        pitch+=amount*a;yaw+=sign*amount*b;bank+=sign*amount*c
    if abs(pitch)+abs(yaw)<1.e-7:return
    p,y,r=view(s)
    # No roll about the gripping point until the rail has let go.
    sv['T|CAM']=sv['T|CAM'][:3]+quat(p+pitch,y+yaw,r+bank*smooth(496,497.7,t))
    for key,d in [('X|bodyp',pitch),('X|body',yaw)]:
        sv[key]=(sv[key][0]-d*(1-smooth(496,497.6,t)),)

def focus(t):
    # The executable applies its own smoothstep. A linear ramp here avoids a
    # two-stage ease with a fast middle and no dead time near either end.
    w=0.
    for c,lead,tail in ((136.45,3.1,.9),(166,2.9,.92),(231,2.7,.76),
                (321,2.45,.83),(383,2.91,.9),(464,2.64,.71),(495.,2.45,2.98),
                (512,3.62,.83),(555,3.6,.8),(602,3.6,.8),(649,3.55,.94),(668.55,3.1,.9)):
        w=max(w,min(1.,(t-c+lead)/lead,(c+tail-t)/min(.76,tail)))
    return max(0.,w)

# Shadowless bounce on the front of the truss. The sun keeps its actual
# direction and is the only light that casts shadows on nearby surfaces.
BOUNCE=[
 (0,(-21,62,.68)),(60,(-17,58,.75)),(94,(-24,57,.78)),
 (128,(-20,58,.76)),(149,(-19,165,.73)),(162,(-18,180,.62)),
 (173,(-12,193,.32)),(196,(-14,209,.34)),(213,(-11,183,.69)),
 (242,(-11,131,.87)),(281,(-18,76,.79)),(337,(-16,69,.76)),
 (389,(-18,74,.82)),(453,(-11,70,.94)),(476,(-18,48,1.02)),
 (492,(-19,57,.94)),(501,(-10,160,.85)),(514,(-4,184,1.08)),
 (546,(9,171,.92)),(587,(10,167,.86)),(610,(5,182,.89)),
 (636,(12,178,.82)),(659,(22,166,.60)),(669,(18,165,.69))]
def finish(sv,t,s):
    def one(k,x):sv[k]=(x,)
    ep,yaw,level=curve(t,BOUNCE)
    sv['T|EarthLight']=(0.,0.,0.)+quat(ep,yaw,0)
    if t>=669.07:
        # Starting a capture after release also sets the child visibility
        # flags. Keep them clear even without a preceding parent transition.
        for side in ('L','R'):
            for pose in ('grip','free'):
                sv['H|S_sf_hand_'+pose+'_'+side]=(0.,)
    if t>=669.77:return sv
    # Separate solar occultation from the slower adaptation of the eye.
    # This prevents an exposure pop when the sun's limb leaves the visor.
    ecl=1.-tl.eclipse(s)
    adapt=bump(t,165.64,168.3,198.64,201.42)
    night=bump(t,66,87,110,141)
    reflect=bump(t,140,165,303,368)
    split=bump(t,345,382,432,495)
    after=smooth(514,553,t)
    hot=0.
    for j,hit in enumerate([514,556,603]):
        dt=t-hit
        if 0<dt<25:
            hot+=(1-exp(-dt*3.2))*(exp(-dt/2.8)+.30*pulse(dt,5.1,3.82))
    incoming=smooth(638,662,t)
    bias=sv['X|bias'][0]-1.5*ecl+1.09*adapt
    bias+=.056-.046*night-.05*split+.098*after-.298*incoming
    if t>514:bias+=.15*(1-smooth(514.,514.77,t))
    if t<514:one('P|GlobalDust',sv['P|GlobalDust'][0]*(1.-.22*smooth(496.,514.,t)))
    # Sun and earthlight retain separate colour temperatures. Space is
    # deliberately quiet when the camera is pointed toward a bright object.
    # Ejecta cool rapidly in vacuum. Keep the first incandescent moments
    # in the exposed deep fault and let the broken faces fall into shadow.
    one('P|CrackGlow',sv['P|CrackGlow'][0]*(.86-.53*smooth(385,414,t)-.16*smooth(418,488,t)))
    sun=sv['V|SunColor']
    sun=lerpv(sun,(1.,.939,.85,1.32),.35*split)
    sun=lerpv(sun,(1.,.867,.746,1.26),.29*after)
    sv['V|SunColor']=lerpv(sun,(1.,.929,.833,1.852),incoming)
    one('P|RimGlow',ecl*(2.15+1.46*pulse(t,165.92,1.44)+1.8*pulse(t,201.1,1.18)))
    one('P|Corona',sv['P|Corona'][0]*(.89-.12*adapt))
    one('P|Stars',sv['P|Stars'][0]*(.65+.12*night+.067*reflect-.14*after))
    sky=sv['V|EarthShine']
    sky=lerpv(sky,(.51,.726,1.,.635),bump(t,303,357,433,480)*.72)
    sky=lerpv(sky,(.47,.708,.97,.147),.35*adapt)
    sky=lerpv(sky,(.26,.516,1.,3.26),incoming)
    sv['V|EarthShine']=sky
    sunkey=sv['L|SunLight']
    sv['L|SunLight']=(sunkey[0]*(.80+.11*split),1.,.928-.124*split-.2*incoming,.843-.18*split-.395*incoming)
    bounce=lerpv((.43,.677,1),(.295,.533,.918),reflect)
    bounce=lerpv(bounce,(1.,.411,.16),after)
    bounce=lerpv(bounce,(.324,.57,.86),incoming)
    bounce=lerpv(bounce,(1.,.621,.33),min(1,hot))
    sv['L|EarthLight']=(level+2.68*hot,)+bounce
    one('X|bias',bias)
    # Impact bloom comes from the point of impact. Limit full-screen fades.
    if 513.90<=t<519:
        one('X|white',.094*smooth(513.91,514.063,t)*exp(-max(0.,t-514.063)/.221))
    elif 519<=t<668.75:
        one('X|white',.038*max(exp(-abs(t-tc)/.248) for tc in (556,603)))
    if t>=514:
        f,flash,burn,heat=sv['V|ImpactA']
        sv['V|ImpactA']=(f,flash*.78,burn,heat*(.344-.115*smooth(559,652,t)))
    if t>=668.75:
        # Release the last glint over half a second while the background
        # darkens behind it. The camera moves under black before the last shot.
        one('X|fade',0. if t<669.75 else 1.)
        one('X|white',.97*bump(t,668.84,669.015,669.052,669.69))
        one('X|bias',lerp(bias,-14.,smooth(668.98,669.15,t)))
        if t>=669.07:
            one('H|Hero',0.);one('H|SuitP1',0.)
    return sv
