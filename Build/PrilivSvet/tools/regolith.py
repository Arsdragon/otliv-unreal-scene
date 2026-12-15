"""Generate a 3D volume of overlapping lobes at a fixed triangle budget.

For SM_Ball in this specific release. The vertex streams are repopulated
with 32 separate translucent surfaces. The dust shader uses normals and
view direction to provide falloff at glancing angles, so the surfaces
have no sharp contours. Other spheres in the level use SM_Planet instead.
"""
from pathlib import Path
from struct import unpack_from
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)

def samples(n):
    i=np.arange(n)+.5
    z=2*i/n-1
    r=np.sqrt(1-z*z)
    return np.column_stack((np.cos(i*2.39996323)*r,np.sin(i*2.39996323)*r,z))

def mesh():
    rng=np.random.default_rng(137578)
    pos=[];nrm=[];faces=[];offset=0
    # Each parcel has a diffuse skirt in X, a core and a radial jet in Z.
    # The outward velocities vary across the jet. All components separate
    # automatically when the group is scaled by the simulation clock.
    for i,m in enumerate([81]*4+[47]*8+[22]*2+[20]*18):
        if i<4:
            c,extent,rot=[
                ((0.,0.,.03),(.64,.45,.37),(.12,.14,-.11)),
                ((-.13,-.02,.16),(.28,.39,.54),(-.08,.11,-.31)),
                ((.17,.09,.30),(.34,.22,.47),(.15,.46,-.07)),
                ((-.24,.01,-.05),(.43,.26,.24),(.2,.07,-.04))][i]
        else:
            # Ridges in a fan. The finer puffs separate along diverging tracks.
            j=(i-4)%7
            along=(i-4)//7
            a=(.27+.17*along)*rng.uniform(.7,1.15)
            c=a*np.array([[-1,.12,-.17],[.21,-.26,.98],[.83,.38,.63],
                          [.93,-.07,-.14],[-.54,.24,.82],[-.17,-.41,.71],
                          [.48,-.15,.28]][j])+rng.normal(0,.055,3)
            c*=min(.78/np.linalg.norm(c),1)
            width=rng.uniform(.21,.31)*(.78**along)
            extent=width*np.array([rng.uniform(.68,1.2),rng.uniform(.59,.87),rng.uniform(1.06,1.63)])
            rot=rng.normal(0,.56,3)
            rot[1]+=np.arctan2(c[0],c[2])
        x=samples(m+2)
        x=Rotation.random(random_state=rng).apply(x)
        f=ConvexHull(x).simplices.copy()
        a,b,d=x[f].transpose(1,0,2)
        flip=((np.cross(b-a,d-a)*a).sum(1)>0)
        f[flip]=f[flip][:,[0,2,1]]
        assert len(f)==2*m
        frame=Rotation.from_rotvec(rot)
        extent=np.asarray(extent)
        r=x*(1+rng.uniform(-.09,.09,(len(x),1)))
        n=unit(x/extent**.24+rng.normal(0,.055,x.shape))
        v=frame.apply(r*extent)+c
        faces.append(f+offset)
        pos.append(v)
        nrm.append(frame.apply(n))
        offset+=len(v)
    v=np.concatenate(pos)
    v*=98/np.linalg.norm(v,axis=1).max()
    n=np.concatenate(nrm)
    f=np.concatenate(faces)
    assert len(v)==1168 and len(f)==2208 and f.max()==len(v)-1
    return v,n,f

def bake_dust(b):
    # Cooked UE 5.8.4 static mesh LOD0.
    count=1223
    assert len(b)==161836
    assert unpack_from('<II',b,0x1aa52-8)==(12,count)
    assert unpack_from('<II',b,0x1e3c0-8)==(8,count)
    assert unpack_from('<II',b,0x23056-8)==(1,13248)
    out=bytearray(b)
    v,n,f=mesh()
    p=np.frombuffer(out,'<f4',3*count,0x1aa52).reshape(-1,3)
    assert np.max(np.abs(np.linalg.norm(p,axis=1)-100))<.01
    t=np.frombuffer(out,'i1',8*count,0x1e3c0).reshape(-1,8)
    ix=np.frombuffer(out,'<u2',6624,0x23056).reshape(-1,3)
    p[:len(v)]=v;p[len(v):]=0.
    t[:len(n),4:7]=np.rint(n*127).astype('i1')
    t[:len(n),:3]=np.rint(unit(np.cross(n,[.02,.1,1.]))*127).astype('i1')
    ix[:]=f
    return bytes(out)
if __name__=='__main__':
    b=Path('assets/SM_Ball.uasset').read_bytes()
    print('regolith',len(bake_dust(b)))
