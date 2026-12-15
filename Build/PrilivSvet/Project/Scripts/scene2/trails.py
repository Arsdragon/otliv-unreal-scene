"""Fixed-size event pools for the impact and entry material functions.

The game interpolates the four values independently between 20 Hz keys.
Only hand the direction to a new streak after the old one is off. Prepare
each next trajectory before it reaches the incoming age threshold.
"""
from bisect import bisect_right
from math import exp
import s2_timeline as tl
import secondary
from roche_clock import playback

class Trails:
    def __init__(self,events,lead):
        self.lead=lead
        # Alternate between the narrower and wider impact profiles. Several
        # closely spaced physical contacts now arrive as part of one shower.
        order=[3,0,6,5,2,7,4,1] if lead==4. else list(range(8))
        self.slots=[]
        for j in range(8):
            band=events[order.index(j)::8]
            times=[e[0] for e in band]
            normals=[tl.earth_local(tl._hit_dir(a,b)) for t,a,b in band]
            assert all(b-a>lead+(.74 if lead==3 else 1.) for a,b in zip(times,times[1:]))
            self.slots.append((times,normals))
    def write(self,sv,key,s):
        # Changing the age from a large positive number to a negative
        # one used to cross the flash region again at sub-frame times.
        # Move an exhausted slot behind the planet for that transition.
        # The material normalises xyz. Weight the hidden direction so
        # the old spot cannot slide across the visible disk in the blend.
        far=tl.earth_local((8192.,0.,0.))
        for j,(ts,xyz) in enumerate(self.slots):
            i=bisect_right(ts,s+self.lead+.065)-1
            v=xyz[max(0,i)]
            if i<0:
                w=-100.
            else:
                age=s-ts[i]
                w=age
                if self.lead==4.:
                    # Let the short-lived pressure wave lose contrast
                    # while the heated terrain remains visible.
                    hot=max(0.,age-.32)
                    w+=1.91*(hot-1.8*(1.-exp(-hot/1.8)))
                if i+1<len(ts):
                    gap=ts[i+1]-s-self.lead
                    if self.lead==3. and .24<gap<.34:
                        w+=4.0*(1.-tl.smooth(.24,.34,gap))
                    if gap<=.24:
                        v=far
                        if gap<=.147:w=-self.lead-1.
                        elif self.lead==3.:w=4.8
            sv[key+str(j)]=v+(w,)

def schedule():
    # Retain every real forward-facing contact, plus the separated strikes
    # of the early bombardment. A few impacts occur within a second of
    # another. The fine stream already covers those secondary splashes.
    remove=(345,353,366,377,388,400,423,441,446,457,469,478,488,495,504)
    impacts=[e for e in tl.IMPACTS if e[0] not in remove]
    small=secondary.groups(impacts)
    regular=[e for e in impacts if not secondary.key(playback(e[0]))]
    return Trails(regular,4.),Trails(tl.METEORS,3.),small
