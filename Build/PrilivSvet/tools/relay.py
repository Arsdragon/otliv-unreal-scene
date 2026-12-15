"""Printed panel legends and three solid exchange units on Mayak's relay.

Fine LOD detail for the original cooked movable actors. Preserve emissive
diagnostic lamps, materials, attachment points, collision and body setup.
"""
from struct import pack,pack_into
import numpy as np
from zen import exports,names
from trim import Plate

# Single-line industrial lettering. All points are parts of the instrument
# rather than a screen overlay. Heights are set for reading from the rail.
STROKES={
 'А': [[(0,0),(.32,1),(.405,1),(.725,0)],[(.094,.31),(.635,.31)]],
 'Б': [[(.674,1),(0,1),(0,0),(.49,0),(.635,.11),(.635,.381),(.49,.5),(0,.5)]],
 'Р': [[(0,0),(0,1),(.50,1),(.64,.85),(.64,.606),(.50,.461),(0,.461)]],
 '-': [[(.125,.419),(.573,.419)]],
 '1': [[(.105,.76),(.38,1),(.452,1),(.452,0)],[(.122,0),(.704,0)]],
 '2': [[(0,.8),(.105,1),(.52,1),(.65,.878),(.65,.682),(0,.082),(0,0),(.692,0)]],
 '3': [[(.014,1),(.641,1),(.641,.94),(.31,.59),(.49,.59),(.646,.448),(.646,.154),(.474,0),(.121,0),(0,.105)]],
}

def label(d,string,x,y,h,z,ink):
    w=.976
    start=-((len(string)-1)*w+.687)*.5
    for i,ch in enumerate(string):
        for line in STROKES[ch]:
            d.stroke((np.array(line)+[start+i*w,-.5])*h+[x,y],h*.141,z,ink)

def module(num):
    # Hue samples are at the centres of the original black ink, enamel and
    # steel charts on the 2048px atlas, unaffected by which module is lit.
    colors=(np.array([[1300,1175],[135,323],[319,1976],[1523,1122]])+.5)/2048.
    d=Plate([0.,0.,.40],[-1,0,0],[0,1,0],colors)
    d.rect(0.,-.946,14.65,7.42,.012,0)
    # Stamped identity, a ruled registration mark, two grip clips.
    label(d,'А'+str(num),.03,-.965,4.295,.03,1)
    for k in (-1,1):
        d.rect(k*6.92,-.96,.17,5.82,.03,1)
        for j in (-1,1):d.rect(k*6.584,-.96+2.81*j,.786,.198,.031,1)
        for j in range(3):
            d.rect(k*(4.79+.51*j),7.72,.267,1.12,.026,0,.102)
        d.rect(k*5.158,4.503,2.32,2.18,.023,3,.261)
    # Three matching bands align with the inspection diagram.
    for j in range(num):
        d.rect(5.49-(num-1)*.352+.705*j,-7.967,.405,1.625,.03,0,.065)
    return d.result()

def cover():
    colors=(np.array([[1950,590],[1310,1283],[1347,792],[1344,917]])+.5)/2048.
    d=Plate([35.10,0.,-1.162],[1,0,0],[0,1,0],colors)
    d.rect(0,0,24.88,32.84,.007,1)
    # Relay deck БР-2. Header, three circuit branches, earth symbol and
    # hazard triangle. No simulated tiny table of unreadable words.
    d.rect(0,11.48,22.55,7.85,.021,0,.426)
    label(d,'БР-2',-.14,11.557,4.46,.041,1)
    d.rect(0,6.66,22.55,.443,.026,0)
    d.rect(0,5.578,.365,1.93,.026,0)
    d.rect(0,4.755,14.47,.315,.028,0)
    for j in (-1,0,1):
        x=j*7.22
        d.rect(x,3.45,.378,2.62,.028,0)
        d.disk(x,4.758,.41,.031,0,12)
        d.rect(x,-.88,5.734,6.47,.024,0,.38)
        label(d,str(j+2),x,-.77,3.108,.051,1)
        d.rect(x,-5.396,.36,2.66,.03,0)
        d.disk(x,-6.768,.43,.032,0,12)
    d.rect(0,-6.784,14.654,.322,.028,0)
    d.rect(-6.65,-8.42,.418,3.292,.026,0)
    for j in range(3):d.rect(-6.65,-10.166-j*1.049,5.19-1.52*j,.403,.03,0)
    d.face([(1.56,-14.42),(10.993,-14.42),(6.27,-7.505)],.03,0)
    d.face([(2.69,-13.87),(9.878,-13.87),(6.279,-8.665)],.047,1)
    d.stroke([(6.773,-10.029),(5.804,-11.892),(6.89,-11.682),(5.894,-13.22)],.426,.067,0)
    return d.result()

def decorate(b,key,parts,lamps):
    name=key.split('.')[0]
    _,_,bo,n,_,_,entry=next(r for r in exports(b,names(b)) if r[1]==name)
    assert bo+n==len(b)
    words=np.ndarray(buffer=b,dtype='<u4',shape=(len(b)-4,),strides=(1,))
    ids=np.flatnonzero((words[:-12]==12)&(words[4:-8]>100)&(words[4:-8]<10000)&(words[8:-4]==12)&(words[12:]==words[4:-8]))
    assert len(ids)==1
    j=int(ids[0]);old=int(words[j+4])
    u=j+16+12*old;v=u+26+8*old;ix=v+8+4*old
    count=int(words[ix+18]);end=ix+22+count
    sec=j-118-40*bool(lamps)
    offset=76+12*bool(lamps)
    assert words[sec]==1+bool(lamps) and words[sec+12]+lamps==count//6
    assert words[end+offset]==24*old+count
    p,norm,chart=parts
    pp=p.reshape(-1,3)
    nr=norm.reshape(-1,3)
    axis=np.eye(3)[np.argmin(abs(nr),axis=1)]
    du=np.cross(nr,axis)
    du/=np.maximum(np.linalg.norm(du,axis=1,keepdims=True),1.e-10)
    tangent=np.zeros((len(nr),8))
    tangent[:,:3]=du;tangent[:,4:7]=nr;tangent[:,7]=1
    m=old+len(pp)
    assert m<65535 and np.isfinite(pp).all() and np.linalg.norm(nr,axis=1).min()>.999
    assert np.max((np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])*norm.mean(1)).sum(1))<0
    split=end-6*lamps
    out=bytearray(b[:j])
    pack_into('<4I',out,sec+8,0,count//6-lamps+len(p),0,m-1)
    if lamps:
        assert words[sec+48]==count//2-3*lamps and words[sec+52]==lamps
        pack_into('<I',out,sec+48,count//2-3*lamps+len(pp))
    out+=pack('<4I',12,m,12,m)+b[j+16:u]+pp.astype('<f4').tobytes()
    out+=b[u:u+6]+pack('<5I',m,0,0,8,m)+b[u+26:v]+np.rint(tangent*127).astype('i1').tobytes()
    out+=pack('<2I',4,m)+b[v+8:ix]+chart.astype('<f2').tobytes()
    out+=b[ix:ix+18]+pack('<I',count+len(p)*6)+b[ix+22:split]+np.arange(old,m,dtype='<u2').tobytes()+b[split:end]
    out+=b[end:end+offset]+pack('<I',24*m+count+len(p)*6)+b[end+offset+4:]
    pack_into('<Q',out,entry+8,len(out)-bo)
    assert len(out)==len(b)+len(pp)*26
    return bytes(out)
def panel(assets):
    k='rb_door.uasset'
    r={k:decorate((assets/k).read_bytes(),k,cover(),0)}
    for number in [1,2,3]:
        k='rb_module_A%d.uasset'%number
        r[k]=decorate((assets/k).read_bytes(),k,module(number),2)
    return r
