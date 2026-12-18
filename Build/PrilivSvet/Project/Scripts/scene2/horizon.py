"""Observer position in the planetary frame. All geometric units are km."""
from math import sin,cos,radians,sqrt
from s2_timeline import mul,quat
import roche_orbit as orbit

# The same composed local basis used in s2_timeline.earth_local().
EARTH_Q=orbit.qmul(quat(15,0,0),quat(0,30,0))
IDENTITY=(0.,0.,0.,1.)

def observe(sv,t):
    planet=sv['V|EarthRel'][:3]
    pos=mul(planet,100.)
    sv['T|DustHost_56']=pos+EARTH_Q
    sv['T|DustHost_57']=pos+IDENTITY
    return sv
