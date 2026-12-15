"""Check angular speed, front-surface clearance and menu markers."""
import os,sys,re
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from Test import here, read
sys.path.insert(0,str(here/'tools'))
from arrival import mesh

def radial(p,f,axis):
    # Project the crossing of a ray from the pivot towards the observer.
    a,b,c=p[f].transpose(1,0,2)
    n1,n2,n3=[np.cross(i,j)@axis for i,j in ((a,b),(b,c),(c,a))]
    valid=(n1*n2>=0)&(n2*n3>=0)&(n3*n1>=0)
    normal=np.cross((b-a)[valid],(c-a)[valid])
    return np.max((a[valid]*normal).sum(1)/(normal@axis))

def check(folder):
    rows=read(folder)
    p,_,_,f,_,_=mesh(here/'Models/export/moon_frag_hero')
    # Coincident positions seal both the material seam and the sharp creases.
    uniq,idx=np.unique(p,axis=0,return_inverse=True)
    triangles=idx[f]
    edges=np.stack([triangles,np.roll(triangles,1,axis=1)],-1).reshape(-1,2)
    links,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert np.all(counts==2) and len(uniq)-len(links)+len(f)==2
    portion=slice(647*20,669*20+1)
    hero=rows['T|Hero'][portion].astype(float)
    camera=rows['T|CAM'][portion].astype(float)
    rot=Rotation.from_quat(hero[:,3:])
    view=(camera[:,:3]-hero[:,:3])*.01
    speed=np.degrees((rot[1:]*rot[:-1].inv()).magnitude())*20
    assert np.max(abs(speed-24))<.002
    target=rot.inv().apply(view)
    dist=np.linalg.norm(target,axis=1)
    assert np.all(np.diff(dist)<-.001)
    radius=np.linalg.norm(uniq,axis=1).max()
    clearance=dist-radius
    for j in np.flatnonzero(dist<radius+2):
        clearance[j]=dist[j]-radial(uniq,triangles,target[j]/dist[j])
    print('Final rock',len(uniq),'distinct positions,',len(f),'triangles')
    print('Spin in degrees/s',round(speed.min(),3),'to',round(speed.max(),3))
    print('Nearest radial clearance before the white cut',round(float(clearance.min()),2),'m')
    assert .4<clearance.min()<2.25
    cue=(here/'Launcher/Chapters.h').read_text(encoding='utf-8')
    markers=re.findall(r'\{L"(\d+)",L"(\d\d):(\d\d)"',cue)
    assert len(markers)==18
    starts=[int(t) for t,_,_ in markers]
    assert starts==sorted(set(starts)) and starts[0]==0
    lines=[(float(s[1]),float(s[4])) for s in (x.split() for x in (folder/'priliv_audio.txt').read_text().splitlines()) if s[0]=='V']
    for t,m,s in markers:
        assert int(t)==int(m)*60+int(s)
        for a,b in lines:
            assert not(a-1.<int(t)<a+b+.25),(t,a,b)
    print('18 chapter starts verified, no cut through a suit line')
if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else here/'Project/Content/Scene2/Data')
