"""Planet stress, ejecta and exposed rock: numerical inputs to the stock shaders.

The first field is spherical so the largest impact can cross the prime
texture seam, just 7.7 degrees away. Widths taper as the faults run out.
The second is doubly periodic for the triplanar rock lookup and the polar
coordinate system used by the ejecta curtain.
"""
import numpy as np
from struct import pack,unpack_from
from ispc_texcomp import compress_blocks_bc1, RGBASurface
from scipy.ndimage import map_coordinates,gaussian_filter1d
from scipy.spatial import cKDTree
from regolith import unit
import roche_orbit as orbit
from s2_timeline import earth_local

def stress():
    rng=np.random.default_rng(314159)
    paths=[]
    def fork(p,q,thickness,pale,children=0,rough=.145):
        # A recursively broken geodesic with a correlated change of grade.
        # Endpoints are shared between primary and secondary branches.
        knots=np.stack([p,q])
        count=0
        while count<12:
            a,b=knots[:-1],knots[1:]
            dist=np.linalg.norm(b-a,axis=1)
            if dist.max()<.0021:break
            perp=unit(np.cross(a,b))
            mid=unit(a+b)
            factor=rng.normal(0.,rough,len(a))
            factor*=.66+.34*np.exp(-count*.28)
            along=rng.uniform(-.15,.15,len(a))
            pos=unit(mid+perp*(dist*factor)[:,None]+(b-a)*along[:,None])
            knots=np.vstack([np.stack([a,pos],axis=1).reshape(-1,3),q])
            count+=1
        k=len(knots);t=np.linspace(0,1,k)
        glow=gaussian_filter1d(rng.normal(size=k),max(1,k*.067))
        glow=glow/(glow.std()+1e-4)
        dry=rng.uniform(.28,1.3)
        pale=np.clip(pale+.0135*glow+.015*rng.normal(size=k)*.4+.056*t**2*dry,.002,.127)
        w=thickness*(1.-.77*t**1.66)*np.clip(1.+.15*glow,.52,1.44)
        paths.append(np.column_stack([knots,w,pale]))
        for j in range(children):
            i=rng.integers(int(k*.2),int(k*.79))
            x=knots[i]
            forward=unit(knots[min(k-1,i+max(2,k//12))]-knots[max(0,i-k//12)])
            normal=unit(np.cross(x,forward))
            advance=rng.uniform(.11,.41)*np.linalg.norm(q-p)
            direction=forward*advance+normal*rng.choice([-1.,1.])*rng.uniform(.43,1.35)*advance
            fork(x,unit(x+direction),w[i]*.63,pale[i]*.65+.015,int(children>2),.184)
    for idx,t,degree,reach in [(0,16,7,1.108),(2,10,4,.54),(1,11,4,.59)]:
        center=np.asarray(earth_local(orbit.contact_data()[idx][1]))
        a=unit(np.cross(center,[0,0,1]));b=unit(np.cross(center,a))
        def ray(phi,alpha):
            tangent=np.cos(phi)*a+np.sin(phi)*b
            return unit(np.cos(alpha)*center+np.sin(alpha)*tangent)
        for j in range(t):
            phi=(j+rng.uniform(-.48,.48))*2*np.pi/t
            r=reach*rng.uniform(.26,1.09)
            if j%3==0:r*=.62
            s=rng.uniform(.065,.207)
            if j%4==1:s=rng.uniform(.18,.48)*reach;r+=s*.46
            fork(ray(phi+rng.uniform(-.12,.12),s),ray(phi,r),rng.uniform(.63,1.34),
                 rng.uniform(.017,.046),rng.integers(2,degree),.151)
        # Only broken sectors of the compressive front are hot.
        for j in range(18 if idx==0 else 8):
            phi=rng.uniform(0.,2.*np.pi)
            r=rng.uniform(.13,.74)*reach
            fork(ray(phi,r),ray(phi+rng.uniform(.12,.73),r*rng.uniform(.84,1.19)),
                 rng.uniform(.64,1.19),rng.uniform(.026,.054),rng.integers(0,2),.129)
    q=np.vstack(paths)
    kd=cKDTree(q[:,:3])
    W=2048;H=W//2
    lon=((np.arange(W)+.5)/W-.5)*2*np.pi
    lat=(.5-(np.arange(H)+.5)/H)*np.pi
    field=np.empty((H,W),dtype='f')
    # Up to three close samples contribute where cracks intersect. Distance
    # in Cartesian space is continuous at the equirectangular seam.
    for i in range(0,H,32):
        l=lat[i:i+32,None]
        directions=np.stack([np.cos(l)*np.cos(lon),-np.cos(l)*np.sin(lon),np.sin(l)*np.ones(W)],-1)
        dist,id_=kd.query(directions,k=3,distance_upper_bound=.033)
        value=q[np.minimum(id_,len(q)-1)]
        f=.036*np.maximum(0,dist*H/np.pi-.29)/np.maximum(.3,value[:,:,:,3])+value[:,:,:,4]
        field[i:i+32]=np.minimum(.197,f.min(-1))
    # The cold and hot channels follow the same gradient. They therefore
    # fit in one block endpoint pair without red/green compression speckle.
    return np.stack([field,.061+1.63*field,.62*field],axis=-1)

def strata():
    n=1024
    y,x=np.mgrid[:n,:n].astype(np.float32)
    rng=np.random.default_rng(982392)
    def field(w,h,dx=0.,dy=0.):
        data=rng.normal(0.,1.,(h,w)).astype('f')
        return map_coordinates(data,[(y+dy)*(h/n),(x+dx)*(w/n)],mode='grid-wrap',order=3)
    a=field(6,6)*43+field(18,16)*8
    b=field(6,8)*39+field(17,19)*9
    layer=field(6,7,a,b)*.86+field(18,22,a,b)*.42+field(43,64,a,b)*.16+field(91,106)*.065
    rough=field(9,13,a,b)*.54+field(38,55)*.39+field(99,111)*.31+field(238,277)*.18
    grit=field(36,62)*.52+field(160,218)*.61+field(561,510)*.41
    # Broader diffuse hot pockets, very little of the hard isocontour that
    # the original shader makes at R=0.5. Keep the fine channel independent.
    red=.391+.117*layer+.043*rough+.019*grit+.11*np.clip(layer-1.0,0,1.)
    green=.511+.172*rough+.034*layer+.043*grit
    blue=.468+.172*grit+.091*rough
    return np.clip(np.stack([red,green,blue],axis=-1),0,1).astype('f')

def encode(b,field,preserve):
    h,w=field.shape[:2]
    i=b.find(pack('<III',w,h,1),w*h//2)-w*h//2
    assert i in (0x337,0x30f)
    raw=bytearray(b)
    level=0
    while True:
        h,w=field.shape[:2]
        tw,th=max(4,w),max(4,h)
        n=tw*th//2
        assert unpack_from('<III',b,i+n)==(w,h,1)
        rgba=np.empty((th,tw,4),dtype=np.uint8)
        rgba[:,:,:3]=np.tile(np.clip(255*field+.5,0,255).astype(np.uint8),(th//h,tw//w,1))
        rgba[:,:,3]=255
        bc1=compress_blocks_bc1(RGBASurface(rgba.tobytes(),tw,th))
        assert len(bc1)>=n
        raw[i:i+n]=bc1[:n]
        i+=n+16
        if w==1:break
        q=field.reshape(max(1,h//2),min(2,h),w//2,2,3)
        field=q.mean((1,3))
        if preserve and level<4:field+=.226*(q.min((1,3))-field)
        level+=1
    assert len(raw)==len(b)
    return bytes(raw)
def fields(assets):
    return {k:encode((assets/k).read_bytes(),fn(),preserve) for k,fn,preserve in [
        ('T_CrackEarth.uasset',stress,True),('T_Noise.uasset',strata,False)]}
