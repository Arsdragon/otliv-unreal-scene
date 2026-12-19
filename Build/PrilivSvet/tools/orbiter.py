"""A small crewed lifting body for the close transit.

The profile coordinates are metres. Forward is +X, starboard is +Y. The
plume's old static mesh is now available because ejecta are integrated
inside an analytic spherical proxy. Only rebuild that prop's visible LOD.
"""
from math import pi
from struct import pack,pack_into,unpack_from
import numpy as np
from zen import exports,names

# UV0 stores the finish and a continuous two-dimensional panel chart.
SKIN,TILE,EDGE,GLASS,ALLOY,GRAPHITE,BELL,MARK,STEEL,PORT,STBD,LAMP=range(12)
KEY='SM_Plume.uasset'

def unit(n):
    length=np.linalg.norm(n,axis=-1,keepdims=True)
    assert length.min()>1.e-8
    return n/length

class Yard:
    def __init__(self):
        self.parts=[]
        self.count=0

    def patch(self,xyz,finish,outward=None,reverse=False,span=(1.,1.),basis=None):
        p=np.asarray(xyz,float)
        nr,nc,_=p.shape
        if basis is None:
            tangent=unit(np.gradient(p,axis=0))
            normal=unit(np.cross(np.gradient(p,axis=1),tangent))
        else:
            tangent,normal=basis
        if outward is not None:
            score=np.sum(normal*np.asarray(outward),axis=2).mean()
            assert abs(score)>.01
            reverse=score<0
        ix=np.arange(nr*nc).reshape(nr,nc)[:-1,:-1].reshape(-1,1)
        indices=np.vstack((ix+[0,nc,1],ix+[1,nc,nc+1]))
        if reverse:
            indices=indices[:,[0,2,1]]
            normal=-normal
        frame=np.zeros((nr,nc,8))
        frame[:,:,:3]=tangent
        frame[:,:,4:7]=normal
        frame[:,:,7]=-1. if not reverse else 1.
        uv=np.empty((nr,nc,2))
        uv[:,:,0]=4.+finish+np.linspace(.035,.965,nr)[:,None]*span[0]
        uv[:,:,1]=np.linspace(0.,span[1],nc)
        self.parts.append((p.reshape(-1,3),frame.reshape(-1,8),uv.reshape(-1,2),indices+self.count))
        self.count+=nr*nc

    def sheet(self,points,depth,top,bottom,rim,axis=2):
        # A foil swept from root to tip, closed at the ends and on both edges.
        p=np.array(points,float)
        n=np.zeros(3);n[axis]=1.
        h=np.broadcast_to(np.asarray(depth),len(p))
        above=p+n*h[:,None,None]*.5
        below=p-n*h[:,None,None]*.5
        self.patch(above,top,n)
        self.patch(below,bottom,-n)
        for a in [0,1]:
            for b in [0,-1]:
                edge=np.stack((above.take(b,a),below.take(b,a)))
                self.patch(edge,rim,edge.mean((0,1))-p.mean((0,1)))

    def box(self,xyz,dimensions,mat):
        c=np.array(xyz)
        w=np.array(dimensions)*.5
        p=c+w*np.array([[[-1,-1,0],[-1,1,0]],[[1,-1,0],[1,1,0]]])
        self.sheet(p,dimensions[2],mat,mat,mat)

    def tube(self,sections,finish,y=0.,z=0.,power=1.,sectors=36,lower=None,invert=False,cap=False):
        """Loft elliptical frames (X, horizontal and vertical radii, centre Z).
        The weld at the chart seam shares the same computed normal and tangent.
        """
        a=np.arange(-sectors//2-1,sectors//2+2)*2*pi/sectors
        def signed(x):return np.sign(x)*np.abs(x)**power
        p=[]
        for section in sections:
            x,r=section[:2]
            h=r if len(section)<3 else section[2]
            v=z if len(section)<4 else section[3]+z
            p.append(np.column_stack((np.full_like(a,x),y+r*signed(np.cos(a)),v+h*signed(np.sin(a)))))
        p=np.array(p)
        t=unit(np.gradient(p,axis=0))
        n=unit(np.cross(np.gradient(p,axis=1),t))
        for i,j,mat in ([(1,sectors+2,finish)] if lower is None else
                         [(1,sectors//2+1,lower),(sectors//2+1,sectors+2,finish)]):
            self.patch(p[:,i:j],mat,reverse=invert,basis=(t[:,i:j],n[:,i:j]))
        if cap:
            for i,axis in [(0,(-1,0,0)),(-1,(1,0,0))]:
                rim=p[i,1:-1]
                centre=np.array([rim[0,0],y,(rim[:,2].max()+rim[:,2].min())*.5])
                # Split up the flat end into triangle fans with a single centre.
                length=len(rim)
                chart=np.vstack((centre,rim))
                frame=np.tile(np.r_[0,1,0,0,axis,1.],(length+1,1))
                tex=np.tile([4.+finish+.51,.5],(length+1,1))
                order=np.arange(1,length)
                idx=np.stack((order*0,order+1,order),axis=1)
                if i==0:idx=idx[:,[0,2,1]]
                self.parts.append((chart,frame,tex,idx+self.count))
                self.count+=length+1

    def engine(self,x,y,z,r):
        def tube(sections,mat,**kw):
            self.tube([(x+r*a,r*b) for a,b in sections],mat,y,z,sectors=32,**kw)
        # External shroud, recessed throat and five reinforcement bands.
        tube([(0.,1.),(.16,.995),(.61,.873),(1.23,.664),(1.64,.458),(2.1,.435)],STEEL)
        tube([(0.,.93),(.51,.84),(1.19,.605),(1.62,.39),(1.85,.25)],BELL,invert=True)
        tube([(-.027,.932),(-.024,1.028),(.084,1.028),(.11,.986)],ALLOY)
        for a,b in [(.33,.988),(.51,.937),(.77,.842),(1.11,.743),(1.29,.662)]:
            tube([(a,b),(a+.061,b-.014)],GRAPHITE)
        tube([(1.68,.39),(1.78,.37)],GRAPHITE,cap=True)

def craft():
    m=Yard()
    # Pressurised upper fuselage, carbon belly and blunted entry cap.
    hull=[(-14.53,2.73,2.65,.05),(-13.9,2.93,2.74,.03),(-11.,2.86,2.79,.01),
          (-8.,2.76,2.77,0.),(4.,2.73,2.77,0.),(8.,2.64,2.67,.03),
          (10.4,2.54,2.51,.02),(12.2,2.37,2.15,-.14),(13.8,2.06,1.72,-.38),
          (15.,1.68,1.26,-.51),(16.22,1.15,.91,-.58)]
    m.tube(hull,SKIN,power=.82,lower=TILE,cap=True,sectors=48)
    m.tube([(16.21,1.17,.92,-.58),(16.72,.84,.744,-.58),(17.1,.44,.40,-.55),
            (17.17,.08,.08,-.55)],EDGE,cap=True)
    m.tube([(-15.15,2.57,2.56,.08),(-14.35,2.93,2.79,.05)],GRAPHITE,power=.74,cap=True)
    # Slightly raised flight deck with six recessed panes.
    m.tube([(6.1,2.03,1.06,1.55),(8.9,2.31,1.47,1.85),(11.36,2.19,1.48,1.62),
            (13.7,1.57,.87,.83)],SKIN,power=.71,cap=True)
    # Centre hinge and two payload doors. Narrow strips cast their own silhouettes.
    m.box((-1.69,0.,2.786),(15.32,.154,.078),ALLOY)
    for sign in (-1.,1.):
        s=sign
        def point(x,y,z):return (x,y*s,z)
        def panel(points,mat,n):
            m.patch([[point(*p) for p in row] for row in points],mat,point(*n))
        panel([[(10.95,.05,3.146),(10.88,1.36,3.018),(10.15,2.166,2.625),(8.84,2.41,2.50)],
               [(12.92,.05,2.413),(12.55,1.38,2.236),(11.48,2.259,1.83),(9.,2.453,1.825)]],
               EDGE,(.6,.6,.5))
        panel([[(11.27,.14,3.094),(11.18,1.24,2.994)],[(12.78,.14,2.555),(12.32,1.26,2.402)]],
              GLASS,(.8,.15,.5))
        panel([[(10.99,1.45,2.929),(10.15,2.15,2.61)],[(12.21,1.45,2.31),(11.41,2.228,1.97)]],
              GLASS,(.5,.7,.4))
        panel([[(9.98,2.23,2.61),(9.03,2.422,2.50)],[(11.12,2.35,1.95),(9.12,2.465,1.92)]],
              GLASS,(.1,.9,.2))
        m.box(point(-1.84,2.77,.43),(15.75,.134,.172),STEEL)
        for x in [-9.22,-5.56,-1.70,2.16,5.76]:
            m.box(point(x,2.796,.76),(.071,.104,.58),ALLOY)
        # Double-delta wing with a black leading cuff and separate elevons.
        chord=[(2.02,7.65,-12.99,-1.49),(4.92,-.92,-13.12,-1.65),
               (10.83,-7.34,-13.11,-1.75),(11.76,-8.59,-12.98,-1.65)]
        foil=[[point(x,y,z) for x in (rear,lerp(rear,nose,.53),nose-.36)] for y,nose,rear,z in chord]
        m.sheet(foil,[.924,.61,.275,.141],SKIN,TILE,EDGE)
        m.sheet([[point(x,y,z) for x in (nose-.39,nose)] for y,nose,_,z in chord],
                [.765,.574,.26,.14],EDGE,EDGE,EDGE)
        for y0,y1 in [(3.38,6.72),(6.85,9.23),(9.35,11.68)]:
            m.sheet([[point(-14.14,y,-1.80),point(-13.17,y,-1.755)] for y in (y0,y1)],
                    .22,ALLOY,TILE,EDGE)
        m.box(point(-11.51,11.76,-1.575),(1.45,.122,.119),ALLOY)
        m.box(point(-10.55,11.76,-1.57),(.386,.156,.152),PORT if s<0 else STBD)
        # Raised rear control pods, with individual small nozzles.
        m.tube([(-15.11,.64,.73),(-13.91,1.05,1.18),(-10.73,.93,1.12),
                (-8.42,.66,.76),(-6.43,.09,.11)],SKIN,s*2.56,1.715,cap=True,power=.86)
        m.engine(-16.12,s*2.55,1.91,.56)
        for x in (-14.6,-13.81,-13.3):
            m.box(point(x,3.395,1.88),(.24,.186,.228),EDGE)
        # Thin identification stripes on the wings. No decals or lettering.
        panel([[(-12.4,8.49,-1.496),(-8.4,8.49,-1.49)],
               [(-12.4,8.99,-1.496),(-8.4,8.99,-1.49)]],MARK,(0,0,1))
        m.box(point(6.31,2.636,.764),(.59,.159,.156),LAMP)
    # Rudder, airbrake and graphite leading edge.
    m.sheet([[(x,0.,z) for x in (back,front)] for z,back,front in
             [(2.18,-14.46,-6.22),(3.72,-14.51,-8.01),(9.49,-16.77,-13.98)]],
            [.919,.666,.226],SKIN,SKIN,EDGE,axis=1)
    m.sheet([[(x,0.,z) for x in (front-.04,front+.33)] for z,front in
             [(2.2,-6.21),(3.7,-8.02),(9.47,-13.97)]],
            [.72,.55,.215],EDGE,EDGE,EDGE,axis=1)
    for s in [-1.,1.]:
        m.patch([[(-15.956,.22*s,7.3),(-12.51,.22*s,7.3)],
                 [(-16.26,.19*s,8.02),(-13.21,.19*s,8.02)]],MARK,(0,s,0))
    for y,z in [(0.,1.34),(-1.30,-.93),(1.30,-.93)]:m.engine(-17.73,y,z,1.129)
    p,frame,uv,idx=map(np.vstack,zip(*m.parts))
    assert np.max(idx)<len(p)<65535 and np.isfinite(frame).all()
    assert np.all(np.isfinite(uv))
    a,b,c=p[idx].transpose(1,0,2)
    assert np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1))>1.e-8
    return p,frame,uv,idx

def lerp(a,b,t):return a+(b-a)*t

def mesh(raw):
    p,frame,uv,tri=craft()
    name='SM_Plume'
    begin,entry=next((r[2],r[-1]) for r in exports(raw,names(raw)) if r[1]==name)
    start=begin+266;section=start-118
    assert unpack_from('<6I',raw,section)==(1,0,0,15360,0,8035)
    assert unpack_from('<4I',raw,start)==(12,8036,12,8036)
    # Preserve bounds, vertex factory and collision settings of the visual prop.
    p=p*(100./38.)+[0.,0.,50.]
    assert np.all(np.abs(p-[0,0,50])<[57.,57.,50.])
    n,k=len(p),len(tri)
    t=start+16+8036*12
    tex=t+26+8036*8
    col=tex+8+8036*4
    assert unpack_from('<4I',raw,col+2)==(4,8036,4,8036)
    end=col+26+8036*4+15360*6+4
    assert unpack_from('<I',raw,end+76)[0]==8036*28+15360*6
    out=bytearray(raw[:start])
    pack_into('<III',out,section+12,k,0,n-1)
    out+=pack('<4I',12,n,12,n)+p.astype('<f4').tobytes()
    out+=raw[t:t+6]+pack('<5I',n,0,0,8,n)+np.rint(frame*127.).astype('i1').tobytes()
    out+=pack('<2I',4,n)+uv.astype('<f2').tobytes()
    out+=raw[col:col+2]+pack('<4I',4,n,4,n)+bytes([255])*(4*n)
    out+=pack('<II',0,1)+pack('<I',6*k)+tri.astype('<u2').tobytes()
    out+=raw[end:end+76]+pack('<I',28*n+6*k)+raw[end+80:]
    pack_into('<Q',out,entry+8,len(out)-begin)
    assert len(out)-len(raw)==(k-15360)*6+(n-8036)*28
    print('Orbiter',n,'vertices,',k,'triangles')
    return bytes(out)
