"""Give the translucent fissure shader the launch frames used by spray.field."""
from pathlib import Path
import sys, json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Project/Scripts/scene2'))
import roche_orbit as o
from s2_timeline import qrot,norm,mul

# Selected fissures by increasing launch time. Vary strength with confinement.
SITES=((9,.45),(0,.49),(10,.48),(1,.62),(11,.53),(2,.66),(12,.74),
       (3,.83),(22,.86),(13,.95),(4,1.14),(6,.92),(5,1.24),(14,1.09),
       (20,.91),(15,.86),(7,.88),(8,.84),(16,1.02))
BEGIN='// Vent profiles from tools/vents.py'
END='// End vent profiles'
def profile(motes):
    # The instability rotates with the parent body. Store the two local
    # axes of each slit plus launch time and strength in a constant table.
    sources=[];axes=[]
    def literal(v,w):return ' float4('+','.join('%.7f'%x for x in (*v,w))+')'
    for j,scale in SITES:
        start,pos,speed,r,life,frame=motes[j]
        q=o.normal_frame(start)[1]
        inv=mul(q,-1.)+(q[3],)
        n=norm(qrot(inv,pos))
        t=norm(qrot(inv,qrot(frame,(1.,0.,0.))))
        assert abs(sum(x*y for x,y in zip(n,t)))<1.e-6
        sources.append(literal(n,start))
        axes.append(literal(t,scale))
    lines=[BEGIN,'static const int ventCount = %d;'%len(SITES),
           'static const float4 origins[ventCount] = {',',\n'.join(sources),'};',
           'static const float4 strikes[ventCount] = {',',\n'.join(axes),'};',END]
    return '\n'.join(lines)
SHADERS=('Impact','Lunar')
def check(motes):
    expected=profile(motes)
    for name in SHADERS:
        code=(ROOT/'Shaders'/(name+'.hlsl')).read_text(encoding='utf8')
        assert expected in code, 'Refresh the vent profiles and compile '+name+'.hlsl'
if __name__=='__main__':
    motes=json.loads((o.HERE/'roche_dust.json').read_text())
    for name in SHADERS:
        shader=ROOT/'Shaders'/(name+'.hlsl')
        text=shader.read_text(encoding='utf8')
        text=text[:text.index(BEGIN)]+profile(motes)+text[text.index(END)+len(END):]
        shader.write_text(text,encoding='utf8',newline='\n')
