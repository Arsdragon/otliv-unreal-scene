"""Measure both glove bores on the exported frame data, including subframes."""
import numpy as np
from scipy.spatial.transform import Rotation as R
import handrail

def check(ch):
    # PrilivStory::Apply linearly interpolates translations and channels,
    # then normalizes each quaternion. Player gaze never moves the arms.
    start,end=6*20,496*20
    rows=np.arange(start,end+1)
    step=4
    def values(key):
        raw=ch[key][rows].astype(float)
        inter=raw[:-1,None]+np.diff(raw,axis=0)[:,None]*np.arange(step)[None,:,None]/step
        return np.concatenate([inter.reshape(-1,raw.shape[1]),raw[-1:]])
    assert (ch['X|hold'][rows]==1.).all()
    base=values('T|StationRoot')
    station=R.from_quat(base[:,3:]).inv()
    cam=values('T|CAM')
    eye=station.apply(cam[:,:3]-base[:,:3])
    # UE FRotator(-AnchorP, -Anchor, 0), in order yaw then pitch.
    head=R.from_euler('ZY',np.column_stack([-values('X|body'),values('X|bodyp')]),degrees=True)
    frame=station*R.from_quat(cam[:,3:])*head.inv()*R.from_quat(handrail.MOUNT)
    centers=[]
    for side in 'LR':
        for pose,state in [('grip',1),('free',0)]:
            key='H|S_sf_hand_'+pose+'_'+side
            assert (ch[key][rows]==state).all(),key
            assert (ch[key][end+1:13382]==(1-state)).all(),key
            assert (ch[key][13382:]==0.).all(),key
        hand=values('T|S_sf_hand_grip_'+side)
        wrist=hand[:,:3]
        elbow=values('T|S_sf_forearm_'+side)[:,:3]
        shoulder=values('T|S_sf_uparm_'+side)[:,:3]
        for length,v in [(33.,elbow-shoulder),(30.,wrist-elbow)]:
            assert np.max(abs(np.linalg.norm(v,axis=1)-length))<.011
        q=frame*R.from_quat(hand[:,3:])
        # Measured in suit.py on the fitted glove mesh, not at the wrist pivot.
        pt=eye+frame.apply(wrist)+q.apply([2.3173,17.1075,0.])
        axis=q.apply([0.,0.,1.])
        x,y,z=pt.T
        r=handrail.RADIUS
        b=handrail.BEND
        theta=np.where(y<=-b,np.arctan2(-y-b,x),np.where(x>0,0.,np.pi))
        delta_y=np.minimum(0.,y+b)+r*np.sin(theta)
        distances=np.sqrt((x-r*np.cos(theta))**2+delta_y**2+(z-handrail.HEIGHT)**2)
        angle=np.degrees(np.arccos(np.clip(-np.sin(theta)*axis[:,0]-np.cos(theta)*axis[:,1],-1.,1.)))
        print('Glove',side,len(pt),'samples, max offset (mm)',round(float(10.*distances.max()),4),
              'max angle (deg)',round(float(angle.max()),4))
        assert distances.max()<.045,(side,6+distances.argmax()/80,distances.max())
        assert angle.max()<.23,(side,6+angle.argmax()/80,angle.max())
        assert (y[x>0]<35.).all() and (y[x<0]<-b+9.).all()
        centers.append(pt)
    assert np.min(np.linalg.norm(centers[0]-centers[1],axis=1))>38.
    # Validate the helmet against the whole curved tube, including the far side.
    assert np.hypot(eye[:,0],np.minimum(0.,eye[:,1]+b)).max()<r-27.
