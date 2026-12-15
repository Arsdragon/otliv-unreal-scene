"""Shared retiming for camera, dynamics and score. No hooks or mutable state."""
import s2_timeline as tl

# Physical reference times in the original trajectory and playback seconds.
CUT = [(12,6),(25,19),(50,48),(105,106),(130,138),(137,146),(152,166),
       (180,201),(215,249),(238,282),(270,320),(320,383),(342,416),
       (370,457),(380,471),(395,496),(410,514),(444,556),(482,603),
       (515,647),(537,669),(558,690)]
END=690
def old(t):
    if t<=6: return 12+(t-6)
    if t>=647: return t-132
    return tl.pchip(t,[(b,a) for a,b in CUT])
def playback(s):
    if s<=12:return s-6
    a,b=6.,690.
    for _ in range(34):
        m=(a+b)/2
        if old(m)<s:a=m
        else:b=m
    return round((a+b)*.5,4)
