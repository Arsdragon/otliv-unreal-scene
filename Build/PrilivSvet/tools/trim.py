"""Local geometry for the gauge, instrument plates and control legends.

Dimensions in centimetres. All details are in world space, including the
stroke paths. No camera-facing labels. The small marks are unlit only by
occlusion and use the paint, rubber and metal of the actual instruments.
"""
import numpy as np
from regolith import unit

def palette(uv,cls):
    # Use an interior patch on the broadest chart of each material.
    colors={}
    for k in np.unique(cls):
        q=uv[cls==k]
        i,j=(q[:,1:]-q[:,:1]).transpose(1,0,2)
        t=q[np.argmax(abs(i[:,0]*j[:,1]-i[:,1]*j[:,0]))]
        colors[k]=t.mean(0)
    return colors

class Plate:
    def __init__(self,origin,right,up,colors):
        self.org=np.asarray(origin)
        self.axes=np.array([right,up,-np.cross(right,up)],dtype=float)
        self.colors=colors
        self.data=[]
        assert abs(np.linalg.det(self.axes)+1)<1.e-5
    def add(self,p,n,color):
        chart=self.colors[color]
        d=chart+np.array([[-.6,-.21],[.43,-.225],[-.15,.562]])/2048.
        # Chart orientation on manufactured parts is constant.
        self.data.append((self.org+p@self.axes,n@self.axes,np.broadcast_to(d,(*p.shape[:2],2))))
    def face(self,xy,z,mat):
        a=np.array(xy,dtype='f8')
        ids=np.arange(1,len(a)-1)
        f=np.stack([ids*0,ids,ids+1],axis=1)
        cross=np.linalg.det(np.stack([a[ids]-a[0],a[ids+1]-a[0]],axis=1))
        neg=cross<0
        f[neg]=f[neg,::-1]
        f=f[abs(cross)>1.e-9]
        t=np.column_stack([a,np.broadcast_to(z,len(a))])[f]
        self.add(t,np.broadcast_to([0.,0.,1.],t.shape),mat)
    def rect(self,x,y,w,h,z,mat,r=0):
        if r<=0:
            outline=[[-w*.5,-h*.5],[w*.5,-h*.5],[w*.5,h*.5],[-w*.5,h*.5]]
        else:
            arc=np.linspace(0,.5*np.pi,5)
            outline=[]
            for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                th=arc+i*np.pi*.5
                outline.extend(np.column_stack([r*np.cos(th)+u*(w*.5-r),r*np.sin(th)+v*(h*.5-r)]))
        self.face(np.array(outline)+[x,y],z,mat)
    def stroke(self,pts,width,z,mat):
        p=np.array(pts)
        for a,b in zip(p[:-1],p[1:]):
            u=unit(b-a)
            n=np.array([-u[1],u[0]])*width*.5
            d=u*width*.15
            self.face([a-d+n,a-d-n,b+d-n,b+d+n],z,mat)
    def disk(self,x,y,r,z,mat,N=36):
        a=np.arange(N)*2*np.pi/N
        self.face(np.column_stack([x+r*np.cos(a),y+r*np.sin(a)]),z,mat)
    def bezel(self,x,y,layers,col,N=48):
        a=np.arange(N)*2*np.pi/N
        # The profile goes from outer to inner radius, following a lathe.
        for (r1,h1),(r2,h2),k in zip(layers,layers[1:],col):
            c,s=np.cos(a),np.sin(a)
            rings=np.vstack([np.column_stack([x+r*c,y+r*s,h+c*0]) for r,h in [(r1,h1),(r2,h2)]])
            n=unit(np.column_stack([(h2-h1)*c,(h2-h1)*s,c*0+r1-r2]))
            i=np.arange(N);j=np.roll(i,-1)
            f=np.vstack([np.stack([i,j,j+N],1),np.stack([i,j+N,i+N],1)])
            self.add(rings[f],n[f%N],k)
    def result(self):
        return tuple(np.concatenate(v) for v in zip(*self.data))

def manometer(p,n,uv,c):
    # Case and protective ring enclose the dark face of the mechanical
    # backup gauge. A single fixed needle agrees with constant suit pressure.
    m=palette(uv,c)
    dial=Plate([0.,-7.95,-20.],[1,0,0],[0,0,-1],m)
    dial.bezel(0,0,[(2.785,-.438),(2.8,-.047),(2.725,.066),(2.596,.124),
                     (2.34,.124),(2.251,.042)],[21,4,27,4,14],64)
    dial.disk(0,0,2.26,.042,21,64)
    for i in range(31):
        a=(211.-i*8.)*np.pi/180.
        v=np.array([np.cos(a),np.sin(a)])
        major=i%5==0
        dial.stroke([v*(1.55 if major else 1.823),v*2.076],(.134 if major else .069),.052,1 if major else 7)
    dial.stroke([(-.38,-.24),(1.305,1.044)],.152,.088,1)
    dial.disk(0,0,.31,.112,4,20)
    dial.disk(0,0,.157,.128,1,16)
    dial.rect(0,-.856,1.308,.315,.063,14,.052)
    for i in range(3):
        dial.rect(.27*i-.27,-.86,.132,.18,.069,7)
    a,b,d=dial.result()
    return np.concatenate([p,a]),np.concatenate([n,b]),np.concatenate([uv,d])
