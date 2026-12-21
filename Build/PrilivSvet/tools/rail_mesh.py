"""Continuous 34 mm service handrail on the existing rb_rails draw.

The yoke, latch ring and the smaller service handle keep their authored UVs.
Replace only the straight gold extrusion and its outboard cap. The extension
is swept in station cm and converted to Mayak's tilted import basis last.
"""
from struct import pack_into,unpack_from
import numpy as np
from handrail import guide,BEND,END_BEND,END_CAP
from relay import decorate
from zen import names,exports

KEY='rb_rails.uasset'
# Columns are the three Mayak axes after the station's initial 45° bank.
Q=np.array([[0.,2**-.5,-2**-.5],[-1.,0.,0.],[0.,2**-.5,2**-.5]])
BASE=np.array([483.05,91.5,-471.48])

def extrusion():
    # Reuse the two long brass charts of the source atlas, keeping readable
    # marks on the straight run. The cap and thin ferrules use the steel chart.
    n=32
    angle=np.arange(n+1)*(np.pi*2/n)
    blocks=[]
    def section(s,r):
        v,radial,_=guide(s)
        norm=np.cos(angle[:,None])*radial+np.sin(angle[:,None])*[0.,0.,1.]
        return np.array(v)+norm*r,norm
    def skin(a,b,uv_a,uv_b):
        for steps in (np.array([0,1,2]),np.array([2,1,3])):
            def quads(x,y):
                return np.stack([x[:-1],y[:-1],x[1:],y[1:]],axis=1)[:,steps]
            tri,nr,chart=quads(a[0],b[0]),quads(a[1],b[1]),quads(uv_a,uv_b)
            valid=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>1.e-7
            blocks.append((tri[valid],nr[valid],chart[valid]))
    def metal(v):
        return np.column_stack((.144+.005*np.cos(angle),np.full(n+1,v)))
    def collars(center,profile):
        for (s,r),(t,h) in zip(profile,profile[1:]):
            x,y=section(s+center,r),section(t+center,h)
            # Bevel normals from the profile derivative, including cap disks.
            def bevel(a,z):
                nx,ny,_=guide(z)[1]
                return a[0],(a[1]*(t-s)-np.array([ny,-nx,0.])*(h-r))/np.hypot(t-s,h-r)
            skin(bevel(x,s+center),bevel(y,t+center),metal(.702),metal(.708))
    path=np.r_[np.linspace(-55.5,BEND,43)[:-1],
               np.linspace(BEND,END_BEND,153)[:-1],np.linspace(END_BEND,END_CAP,10)]
    for u,v in zip(path,path[1:]):
        # A full turn is four narrow charts. Avoid wrapped derivatives across
        # their boundaries. Use a new chart at the halfway point of the bend.
        a=section(u,1.7)
        b=section(v,1.7)
        for j in range(4):
            sub=slice(j*n//4,(j+1)*n//4+1)
            def cut(part):return part[0][sub],part[1][sub]
            x=np.linspace(.0032+j*.01975,.0190+j*.01975,n//4+1)
            def tex(s):
                y=.005+.989*(s+55.5)/(END_CAP+55.5)*2.
                if (u+v)/2>(END_CAP-55.5)/2:y=2.-y
                if j%2:y=1.-y
                return np.column_stack([x,np.full_like(x,np.clip(y,.004,.995))])
            skin(cut(a),cut(b),tex(u),tex(v))
    # Flush guide marks can be passed through a closed glove. Leave the
    # machined end-stop beyond the maximum reach of the leading hand.
    for m in (BEND,BEND+43.,BEND+98.,BEND+156.):
        collars(m,[(-.52,1.695),(-.47,1.726),(.47,1.726),(.52,1.695)])
    collars(END_CAP,[(-6.35,1.68),(-6.06,2.17),(-4.22,2.17),(-4.14,1.94),(-3.89,1.94),
                     (-3.75,2.17),(-.35,2.17),(.24,1.82),(.24,1.24),(.39,1.04),(.39,0.)])
    pos,nrm,uv=map(np.concatenate,zip(*blocks))
    pos=(pos-BASE)@Q
    nrm=nrm@Q
    # Clockwise indices for the engine's front face.
    a,b,c=pos.transpose(1,0,2)
    flip=np.sum(np.cross(b-a,c-a)*nrm.mean(1),axis=1)>0.
    for vals in (pos,nrm,uv):vals[flip]=vals[flip,::-1]
    return pos,nrm,uv

def rebuild(buf):
    assert len(buf)==44724
    j=24720
    size=651
    assert unpack_from('<4I',buf,j)==(12,size,12,size)
    pos=np.frombuffer(buf,'<f4',size*3,j+16).reshape(-1,3)
    i=j+16+size*24+26+8
    length=unpack_from('<I',buf,i+18)[0]
    assert length==438*6
    faces=np.frombuffer(buf,'<u2',length//2,i+22).reshape(-1,3)
    x=pos[faces,0]
    keep=(x.max(1)<160.)&~(abs(x-36.)<.02).all(1)
    trimmed=faces[keep]
    tail=i+22+length
    _,_,offset,_,_,_,entry=next(e for e in exports(buf,names(buf)) if e[1]=='rb_rails')
    data=bytearray(buf[:i+22])+trimmed.tobytes()+buf[tail:]
    pack_into('<I',data,j-118+12,len(trimmed))
    pack_into('<I',data,i+18,trimmed.nbytes)
    pack_into('<I',data,i+22+trimmed.nbytes+76,24*size+trimmed.nbytes)
    pack_into('<Q',data,entry+8,len(data)-offset)
    parts=extrusion()
    # Update the imported, extended and LOD bounds, so aiming towards the
    # back of the station cannot cull a handle in the foreground.
    all_points=np.concatenate((pos,parts[0].reshape(-1,3)))
    lo=all_points.min(0)-1.
    hi=all_points.max(0)+1.
    mid,span=(lo+hi)*.5,(hi-lo)*.5
    for at in (24502,24646,len(data)-171):
        assert abs(unpack_from('<d',data,at)[0]-72.)<1.
        pack_into('<7d',data,at,*mid,*span,np.linalg.norm(span))
    return decorate(data,KEY,parts,0)
