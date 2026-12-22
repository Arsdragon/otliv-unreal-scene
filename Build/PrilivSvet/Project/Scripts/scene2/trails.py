"""Fixed-size event pools for the impact and entry material functions.

The game interpolates the four values independently between 20 Hz keys.
Only hand the direction to a new streak after the old one is off. Prepare
each next trajectory before it reaches the incoming age threshold.
"""
from bisect import bisect_right
from math import exp
import s2_timeline as tl
import secondary

class Trails:
    def __init__(self,events,lead):
        self.lead=lead
        # Alternate between the narrower and wider impact profiles. Several
        # closely spaced physical contacts now arrive as part of one shower.
        order=[3,0,2,5,4,1] if lead==4. else list(range(8))
        self.slots=[]
        for j in range(len(order)):
            band=events[order.index(j)::len(order)]
            if lead==4.:
                # Keep the early glancing strikes on the shader channels
                # used for reflected light. Reuse only after cooling.
                band=[e for e in band if e[0]<410.]
                later=[e for e in events if e[0]>=410.]
                slots=(5,0,2,3,4,1,5,0,2,3,4,1,5,0,2)
                band.extend(e for role,e in zip(slots,later,strict=True) if j==role)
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
    # The curtain carries its own smaller streaks. Each surface strike
    # after the first main blast has an independent physical direction.
    remove=(345,353,366,377,388,400)
    impacts=[e for e in tl.IMPACTS if e[0] not in remove]
    return Trails(impacts,4.),Trails(tl.METEORS,3.),secondary.groups()
