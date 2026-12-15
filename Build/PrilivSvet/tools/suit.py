"""First-person suit for the non-Nanite path.

Work in local centimetres. Build the fasteners and protective strips on
the actual cloth envelope of each pose. Keep the separate light section
from the level artist and sample the matching parts of each glove's atlas.
"""
from struct import pack_into,pack
from pathlib import Path
import numpy as np
from zen import names,exports
from regolith import unit

PARTS=Path(__file__).resolve().parents[1]/'Models'/'export'/'suit_fp'
def drape(p,n,cloth,forearm,side):
    # Subdivide the cloth before layering a few shallow compression folds.
    # Only change points under the fabric. Stitch the displacement through
    # UV seams by evaluating solely in local space.
    def curve(x):
        u,y,z=x.transpose(2,0,1)
        z=z*side
        if forearm:
            a=np.arctan2(u,y)
            r=np.sqrt(u*u+y*y)
            wave=z+np.sin(a*3+.38*z)+.4*np.cos(a*5-.6*z)
            h=.128*np.sin(2.07*wave)+.035*np.sin(4.68*wave+.26*z)+.055*np.cos(7*a-.42*z)
            h*=np.minimum(np.clip((z+19)/3.,0,1),np.clip(-(z+4)/4.,0,1))
            return .63*h*np.clip((r-4)/2,0,1)
        mask=np.clip((-u-2.65)*1.7,0,1)*np.clip((y-4)*.75,0,1)*np.clip((19.8-y)*.7,0,1)
        v=y+.29*z+.47*np.sin(.82*z+.13*y)+.21*np.cos(y+.92*z)
        h=.098*np.sin(2.69*v)+.042*np.cos(4.1*v+.2*z)
        h*=.28+.72*np.exp(-((y-7.24)/3.65)**2)
        h+=.043*np.cos(2.44*z-.36*np.sin(1.18*y))
        return h*mask
    q=p[cloth]
    if forearm:
        ax=np.array([1,1,0])*q
        h=unit(ax)
    else:h=np.array([-1.,0,0])
    direction=curve(q)
    grad=np.stack([(curve(q+.01*v)-curve(q-.01*v))*50 for v in np.eye(3)],axis=-1)
    p[cloth]=q+h*direction[...,None]
    nn=n[cloth]
    g=grad*np.sum(h*nn,axis=-1,keepdims=True)
    n[cloth]=unit(nn-g+np.sum(g*nn,axis=-1,keepdims=True)*nn)
def refine(p,n,uv,cls,which):
    # Four triangles per old triangle. Project new points slightly towards
    # the endpoint tangent planes to take the facets off the fingers.
    def split(a,mid=None):
        q=a[which]
        if mid is None:mid=.5*(q+np.roll(q,-1,axis=1))
        edges=np.concatenate([q,mid],axis=1)
        return np.concatenate([a[~which]]+[edges[:,ix] for ix in ([0,3,5],[1,4,3],[2,5,4],[3,4,5])])
    x=p[which];m=n[which]
    v=np.roll(x,-1,axis=1)
    h=(x+v)*.5
    def projected(q,N):return ((q-h)*N).sum(-1,keepdims=True)*N
    offset=projected(x,m)+projected(v,np.roll(m,-1,axis=1))
    h+=offset*np.minimum(.19,.071/np.maximum(np.linalg.norm(offset,axis=-1,keepdims=True),1e-8))
    return split(p,h),unit(split(n)),split(uv),np.r_[cls[~which],np.tile(cls[which],4)]
def protect(p,n,uv,c,side):
    # Each back-of-hand sits at a different height in the two poses.
    # Work in a right-hand canonical coordinate frame.
    from scipy.interpolate import RectBivariateSpline
    from scipy.ndimage import gaussian_filter
    sign=np.array([1.,1.,side])
    canonical=p*sign
    mould=canonical[c==18].reshape(-1,3)
    origin=(mould.min(0)+mould.max(0))*.5
    a,b,d=canonical[c==15].transpose(1,0,2)
    k=np.stack([b[:,1:]-a[:,1:],d[:,1:]-a[:,1:]],axis=-1)
    valid=abs(np.linalg.det(k))>1e-6
    k=np.linalg.inv(k[valid]);a,b,d=[v[valid] for v in (a,b,d)]
    sy=np.arange(-8,4.76,.25);sz=np.arange(-5,5.01,.25)
    vals=[]
    for y in sy:
        samples=np.stack([np.full(len(sz),y),sz],axis=1)+origin[1:]
        u,v=np.einsum('nij,nkj->ink',k,samples[None]-a[:,None,1:])
        inside=(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
        x=a[:,None,0]+u*(b-a)[:,None,0]+v*(d-a)[:,None,0]
        vals.append(np.min(np.where(inside,x,-1.94),axis=0))
    grid=RectBivariateSpline(sy,sz,gaussian_filter(vals,1.46))
    def surface(y,z):
        return grid(y,z,grid=False)
    # Remove the flat stub bands that bridge empty space on the old pose.
    # The clasp and cuff at the wrist remain as manufactured.
    keep=(c!=18)&(c!=23)&~((c==20)&(canonical[:,:,1].mean(1)>origin[1]-4.15))
    pp=[p[keep]];nn=[n[keep]];tt=[uv[keep]]
    palette={}
    for key in np.unique(c):
        q=uv[c==key]
        i,j=(q[:,1:]-q[:,:1]).transpose(1,0,2)
        best=q[np.argmax(abs(i[:,0]*j[:,1]-i[:,1]*j[:,0]))]
        palette[key]=best.mean(0)*.8+best*.2
    def piece(y,z,length,width,floor,height,mat,rounding=.16,bevel=.061,free=False):
        # A radiused edge with a convex shoulder. Concentric rings follow
        # the back across their full width to avoid floating metal edges.
        depth=height-floor
        rad=min(rounding,.47*min(length,width))
        cham=min(bevel,rad*.84,depth*.5)
        def outline(delta):
            q=[]
            for i,(l,w) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                angle=np.linspace(i,i+1,4)*np.pi/2
                corner=np.array([l*(.5*length-rad),w*(.5*width-rad)])
                arc=corner+np.stack([np.cos(angle),np.sin(angle)],1)*(rad-delta)
                q.append(arc)
                nsteps=1+int((width if i%2 else length)/.42)
                l2,w2=(-l,w) if not i%2 else (l,-w)
                end=arc[-1]+[(l2-l)*(.5*length-rad),(w2-w)*(.5*width-rad)]
                q.append(np.linspace(arc[-1],end,nsteps+1)[1:-1])
            return np.concatenate(q)
        outline0=outline(0.)
        layers=[(outline0,floor),(outline0,height-cham),
                (outline(cham*.29),height-cham*.29),(outline(cham),height)]
        for v in np.linspace(.81,.14,max(2,round(max(width,length)*1.1))):
            layers.append((outline(cham)*v,height+.019*(1.-v*v)))
        N=len(outline0);l=len(layers)
        yz=np.concatenate([np.concatenate([a for a,h in layers]),np.zeros((1,2))])+[y,z]
        base=surface(yz[:,0],yz[:,1]) if not free else origin[0]-.744
        x=base-np.r_[np.repeat([h for a,h in layers],N),height+.019]
        pos=np.column_stack([x,yz+origin[1:]])*sign
        inds=np.arange(l*N).reshape(l,N)
        i=inds[:-1].ravel();j=np.roll(inds[:-1],-1,1).ravel()
        end=inds[-1]
        f=np.vstack([np.stack([i,j,j+N],1),np.stack([i,j+N,i+N],1),
                     np.stack([end,np.roll(end,-1),np.full(N,N*l)],1)])
        if side<0:f=f[:,::-1]
        q=pos[f]
        norm=-unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]))
        acc=np.zeros_like(pos)
        for t in range(3):np.add.at(acc,f[:,t],norm)
        normal=unit(acc)[f]
        pp.append(q);nn.append(normal);tt.append(np.broadcast_to(palette[mat],(len(f),3,2)))
    # A single wide cinch with two narrow stitched welts.
    piece(-3.24,0.,2.11,8.99,-.18,.202,21,.43,.106)
    piece(-3.24,0.,1.76,8.77,.158,.266,23,.3)
    for edge in (-1,1):
        piece(-3.24+.718*edge,0.,.093,8.48,.244,.308,18,.044,.021)
    # Two flexible ridged splints. Each has a soft pad, three guards and
    # a narrow wear strip. Their shadows break up the back of the mitt.
    for i in (-1,1):
        z=1.41*i
        piece(-.06,z,7.36,1.73,-.18,.339,17,.495,.133)
        for y,length in ((-2.46,2.13),(-.125,2.28),(2.207,2.135)):
            piece(y,z,length,1.398,.292,.492,18,.288,.105)
            piece(y+.035,z,length-.43,.86,.458,.546,23,.189,.036)
        piece(-3.18,z,.246,1.122,.494,.557,25,.094,.027)
    # A recessed metal catch and two guide rails on the wrist lock.
    piece(-5.6,.11,2.19,2.96,-.21,.076,17,.38,.06,True)
    piece(-5.51,.11,1.13,2.05,.025,.19,20,.195,.068,True)
    piece(-5.53,.11,.33,1.44,.174,.247,25,.09,.028,True)
    for i in (-1,1):
        piece(-5.61,.11+1.236*i,1.78,.217,.019,.204,19,.095,.063,True)
    return np.concatenate(pp),np.concatenate(nn),np.concatenate(tt),len(pp[0])
def fit_rail(p,n,classes,side):
    # In the original pose the centre of the 34 mm rail is the local
    # Z axis through this point. Identify the thumb by its connectivity
    # and reach, independently of which parts point into the camera.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    parts=np.flatnonzero(np.isin(classes,[15,16,17]))
    x=p[parts]
    l,f=np.unique(x.reshape(-1,3),axis=0,return_inverse=True)
    f=f.reshape(-1,3)
    graph=coo_matrix((np.ones(f.size),(f.ravel(),np.roll(f,-1,1).ravel())),shape=(len(l),len(l)))
    num,ids=connected_components(graph,directed=False)
    finger=ids[l[:,2].argmax() if side>0 else l[:,2].argmin()]
    assert num==7
    thumb=(ids[f]==finger)
    centre=np.array([2.3173,17.1075])
    def ease(t):
        a=np.clip(t,0,1)
        return a*a*(3.-2.*a)
    def bend(pos):
        z=pos[:,:,2]*side
        xy=pos[:,:,:2]-centre
        r=np.maximum(np.linalg.norm(xy,axis=-1),1.e-7)
        a=np.arctan2(xy[:,:,1],xy[:,:,0])
        # Curl the thumb pad under the rail; compress the fabric at the
        # contact patch. Keep the wrist and palm anchored to the sleeve.
        u=ease((z-5.9)/4.14)*thumb
        a+=u*(.37+.092*ease((pos[:,:,1]-13.)/4.4))
        r1=r-.103*(1-ease((r-2.4)/2.44))-u*(.54+.34*ease((r-2.22)/2.44))
        # A differentiable minimum clearance. The web between fingers
        # stays flexible instead of folding on a hard clamp.
        gap=r1-1.648
        r1=1.648+.5*(gap+np.sqrt(gap*gap+.0087))
        return np.stack([centre[0]+np.cos(a)*r1,centre[1]+np.sin(a)*r1,
                         side*(z-.648*u)],axis=-1)
    # Preserve continuity of shading across the UV islands.
    grad=np.stack([(bend(x+.004*e)-bend(x-.004*e))/.008 for e in np.eye(3)],axis=-2)
    q=n[parts]
    normal=np.linalg.solve(grad+.065*np.eye(3),q[...,None])[...,0]
    p[parts]=bend(x);n[parts]=unit(normal)

def rebuild(code,report=False):
    with np.load(PARTS/('tris_'+code+'.npz')) as m:
        p=m['lp']*[100.,-100.,100.]
        n=unit(m['wn']@m['mats'][0,:3,:3]*[1.,-1.,1.])
        uv=m['uv'].astype('f8')/2048.
        cls=m['cls'];name=str(m['names'][0])
    side=1 if code[1]=='R' else -1
    arm=code[0]=='F'
    if code[0]=='G':fit_rail(p,n,cls,side)
    # Fingers, liner and wrist seal all use the source shading normals.
    p,n,uv,cls=refine(p,n,uv,cls,np.isin(cls,[1] if arm else [15,16,17]))
    drape(p,n,cls==(1 if arm else 15),arm,1 if arm else side)
    base=len(p)
    if not arm:p,n,uv,base=protect(p,n,uv,cls,side)
    if code=='FR':
        from trim import manometer
        p,n,uv=manometer(p,n,uv,cls)
    a,b,c=p.transpose(1,0,2)
    # Prevent shading normals on narrow bevels from falling through the
    # local face after the straps have been bent over the knuckles.
    plane=-unit(np.cross(b-a,c-a))[:,None,:]
    dot=(plane*n).sum(-1,keepdims=True)
    n=unit(n+plane*np.maximum(.15-dot,0.))
    u,v=(uv[:,1:]-uv[:,:1]).transpose(1,0,2)
    det=u[:,0]*v[:,1]-v[:,0]*u[:,1]
    sg=np.where(det>0,1.,-1.)[:,None]
    du=unit(((b-a)*v[:,1:2]-(c-a)*u[:,1:2])*sg)
    dv=unit(((c-a)*u[:,0:1]-(b-a)*v[:,0:1])*sg)
    # Weld by position, normal, UV and chart orientation.
    attrs=np.concatenate([p,n,uv,np.broadcast_to(sg[:,None],(len(p),3,1))],axis=-1)
    data,f=np.unique(attrs.reshape(-1,9).astype('f4'),axis=0,return_inverse=True)
    f=f.reshape(-1,3)
    p=data[:,:3];n=data[:,3:6];uv=data[:,6:8]
    t=np.zeros_like(n);s=np.zeros_like(n)
    for j in range(3):
        np.add.at(t,f[:,j],du);np.add.at(s,f[:,j],dv)
    t=unit(t-n*(n*t).sum(1,keepdims=True))
    bad=np.linalg.norm(t,axis=1)<.99
    t[bad]=unit(np.cross(n[bad],np.eye(3)[np.argmin(abs(n[bad]),axis=1)]))
    tangent=np.ones((len(p),8))
    tangent[:,:3]=t;tangent[:,4:7]=n
    tangent[:,7]=np.where((np.cross(n,t)*s).sum(1)>0.,1.,-1.)
    assert len(p)<65500 and np.min(np.linalg.norm(n,axis=1))>.99
    assert np.all(np.isfinite(tangent))
    data=(name,p,np.rint(tangent*127.).astype('i1'),uv,f)
    return data+(base,) if report else data
def restore(assets,code):
    name,p,t,uv,f=rebuild(code)
    key=name+'.uasset'
    b=(assets/key).read_bytes()
    _,_,bo,total,_,_,entry=next(r for r in exports(b,names(b)) if r[1]==name)
    assert bo+total==len(b)
    a=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    ids=np.flatnonzero((a[:-12]==12)&(a[4:-8]>1000)&(a[4:-8]<4000)&(a[8:-4]==12)&(a[12:]==a[4:-8]))
    assert len(ids)==1
    j=int(ids[0]);old=int(a[j+4]);u=j+16+old*12
    v=u+26+old*8;ix=v+8+old*4
    count=int(a[ix+18]);end=ix+22+count
    lamp=code[0]!='F'
    section=j-(158 if lamp else 118)
    offset=88 if lamp else 76
    assert a[section]==1+lamp and a[end+offset]==24*old+count
    out=bytearray(b[:j])
    k=len(f);n=len(p)
    pack_into('<4I',out,section+8,0,k,0,n-1)
    if lamp:
        # The lamp has its own emissive material, excluded from the fabric bake.
        assert a[section+52]==12 and a[section+48]==count//2-36
        ids,ord_=np.unique(np.frombuffer(b,'<u2',36,end-72),return_inverse=True)
        p=np.vstack([p,np.frombuffer(b,'<f4',old*3,j+16).reshape(-1,3)[ids]])
        t=np.vstack([t,np.frombuffer(b,'i1',old*8,u+26).reshape(-1,8)[ids]])
        uv=np.vstack([uv,np.frombuffer(b,'<f2',old*2,v+8).reshape(-1,2)[ids]])
        f=np.vstack([f,ord_.reshape(-1,3)+n])
        pack_into('<4I',out,section+48,k*3,12,n,len(p)-1)
    N=len(p)
    assert 0<=f.min()<=f.max()<N<65535
    out+=pack('<4I',12,N,12,N)+p.astype('<f4').tobytes()
    out+=b[u:u+6]+pack('<5I',N,0,0,8,N)+t.tobytes()
    out+=pack('<2I',4,N)+uv.astype('<f2').tobytes()
    out+=b[ix:ix+18]+pack('<I',len(f)*6)+f.astype('<u2').tobytes()
    out+=b[end:end+offset]+pack('<I',24*N+len(f)*6)+b[end+offset+4:]
    pack_into('<Q',out,entry+8,len(out)-bo)
    assert len(out)==len(b)+(N-old)*24+len(f)*6-count
    print(name,N,'vertices,',len(f),'triangles')
    return key,bytes(out)
def hands(assets):
    return dict(restore(assets,code) for code in ('GR','GL','HR','HL','FR','FL'))
