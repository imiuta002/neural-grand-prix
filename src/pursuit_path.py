"""Continuous virtual FPV camera on the physical race clock.
This is not a cut-down version of the feature. All coordinates, angles,
zoom and focus are continuous, including through the start/finish gantry.
The eye can lead or trail. The azimuth is unwrapped so the orbit in S2
travels in one direction as the track turns below the camera.
"""
from pathlib import Path
import json,math,sys,os
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from race import FPS,CARS,H,coords,angle,road,PASS
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'build'
P=DIR/'pursuit-path.json'
L=1152
# Race seconds, flight azimuth around 63, horizontal radius, altitude (m),
# desired focal length (36mm aperture), bank in degrees and aim lead (m).
MARKS=[
 (7.1,  -45,  6.7,   1.9,  28,  -5.5, 0.0),
 (8,    -36,  8.3,   2.5,  31,  -4.4, .20),
 (9.6,   -6, 12.9,   4.4,  30,  -1.6, 1.18),
 (10.7,  11, 14.6,   5.2,  30,   2.6, 1.36),
 (12.3,  31, 13.0,   5.8,  32,   5.2,  .4),
 (13.5,  16, 15.6,   4.7,  33,   3.8,  .1),
 (14.8,  -5, 17.8,   3.55,  31,  -1.2,  .13),
 (16.1, -25, 14.9,   5.8,  32,  -4.6,  .12),
 (17.7, -18, 14.5,  10.8,  31,  -1.1, 1.85),
 (19,    12, 15.7,   9.7,  34,   6.4, 1.3),
 (20.3,  32, 12.8,   7.6,  34,   8.6, .2),
 (21.7,   9, 10.7,   5.9,  26,  -3.2,  .6),
 (22.7, -15, 13.9,   3.9,  31,  -6.1,  0.0),
 (23.3, -17, 13.6,   3.65,  30,  -5.4,  .18),
 (24.3,  -2, 12.3,   6.7,  32,  -1.0, 1.02),
 (25.2,  34, 11.5,  10.7,  32,   3.7, .76),
 (26.3,  88,  9.35, 11.8,  36,   7.9, .05),
 (27.7, 151, 12.5,  12.1,  33,   5.6,-.4),
 (28.85,193, 14.0,  10.6,  35,   1.2,-.12),
 (30.25,263, 10.5,   8.9,  34,  -5.2, .2),
 (31.65,327, 12.7,   8.0,  34,  -8.3, .49),
 (32.75,351, 13.1,   7.0,  32,  -3.7, 1.5),
 (33.85,366, 11.7,   4.95, 29,   2.2, 1.03),
 (35.05,382, 13.6,   4.9,  30,   5.9,  .15),
 (36.1, 388, 13.5,   6.5,  31,   5.6,  .7),
 (37.1, 366, 12.0,   8.8,  32,   1.2,  .82),
 (38.3, 331, 11.95,  8.2,  34,  -5.5,  .05),
 (39.9, 349, 13.7,   5.0,  27,  -7.8, 1.5),
 (41,   377, 14.7,   5.1,  29,   6.8, 1.29),
 (42,   395, 13.3,   7.7,  31,   8.6, .54),
 (43.1, 378, 11.8,   8.9,  33,  -1.7, .10),
 (44.2, 349, 12.9,  12.3,  33,  -6.6,1.52),
 (45.25,332, 15.9,  11.2,  32,   -.4,2.24),
 (46.5, 339, 16.8,   5.3,  32,   7.3,1.78),
 (47.55,355, 13.8,   3.15, 24,   5.8,1.67),
 (48.4, 378, 12.5,   4.9,  27,   2.6,1.35),
 (49.5, 404, 10.7,   7.6,  31,   5.1, .76),
 (50.65,438,  8.9,   7.2,  34,   7.3, .24),
 (51.22,450,  8.5,   6.4,  36,   2.8, .14),
 (52,   438,  9.55,  5.2,  34,  -2.7, .22),
 (53.3, 390, 12.7,   5.3,  34,  -6.4, .58),
 (54.38,358, 14.6,   4.5,  34,  -3.1,1.8),
 (55.2, 343, 15.8,   3.1,  31,   1.1,1.55),
 (56,   338, 19.8,   5.8,  30,   3.0,1.2),
 (57,   344, 25.,   12.0,  34,   3.6,1.1)]
def smooth(x,period):return gaussian_filter1d(x,period*FPS,axis=0,mode='nearest')
def column(v):return v[:,None]
def normal(v):return v/np.linalg.norm(v,axis=1)[:,None]
def widths(x):return np.linalg.norm(x,axis=-1)
def derivative(x):return np.gradient(x,1./FPS,axis=0)
def path(save=True,verbose=False):
    margin=24
    time=8+np.arange(-margin,L+margin)/FPS
    T=len(time)
    ids=np.arange(margin,T-margin)
    F=np.arange(1,L+1)
    # Physical positions are independent of the theatrical film's retiming.
    sx=np.array([[coords(i,t) for i in range(H+1)] for t in time])
    xy=np.array([[road(s,x) for s,x in row] for row in sx])
    s=sx[:,H,0]
    theta=np.unwrap([angle(x) for x in s])
    tangent=np.array([np.sin(theta),np.cos(theta),np.zeros(T)]).T
    across=np.array([np.cos(theta),-np.sin(theta),np.zeros(T)]).T
    m=np.array(MARKS)
    spin,radius,z,ideal,bank,lead=CubicSpline(m[:,0],m[:,1:],bc_type='natural')(time).T
    # Move the flight path toward the centre of the track, independent of
    # the sharper steering movements. Stay clear of the spectator fence.
    phase=np.deg2rad(spin)
    lateral=radius*np.sin(phase)+.32*smooth(sx[:,H,1],.32)
    lateral=np.sign(lateral)*(np.abs(lateral)-.56*np.logaddexp(0,(np.abs(lateral)-9.25)/.56))
    trail=radius*np.cos(phase)
    # Track the front wings on the approach. A center-of-car chase would
    # let perspective put the nearer white wing 197px ahead at a dead heat.
    # This short advance is calibrated to both real chassis transforms and
    # the fixed reference on their leading edges (0, 2.948, 0.125).
    entry=np.exp(-.5*((time-49.90)/.84)**2)
    trail-=3.53653*entry
    z+=1.1*entry
    base=np.array([road(d,x,0) for d,x in zip(s,lateral)])
    eye=smooth(base-tangent*column(trail),.204)
    eye[:,2]=smooth(z,.151)
    # A residual of the stabilized gimbal remains, without random shake.
    eye+=np.array([.026*np.sin(3.3*time),.022*np.cos(2.91*time),.03*np.sin(3.83*time-.5)]).T
    centered=xy[:,H].copy()
    weight=np.exp(-.5*((time[:,None]-np.array(PASS)[None,:])/.81)**2)
    weight[:,:9]*=1.10
    weight[:,0]=1.15*np.exp(-.5*((time-PASS[0])/1.28)**2)
    weight=.426*weight/np.maximum(1.,weight.sum(axis=1)[:,None])
    centered+=((xy[:,:H]-xy[:,H:H+1])*weight[:,:,None]).sum(axis=1)
    centered+=tangent*column(lead)
    aim=smooth(centered,.18)
    aim[:,2]=.59+.11*np.cos(.97*time)
    forward=normal(aim-eye)
    right=normal(np.cross(forward,[0,0,1]))
    up=np.cross(right,forward)
    rr=np.deg2rad(smooth(bank,.17)+.095*np.sin(4.23*time))
    right,up=(right*column(np.cos(rr))+up*column(np.sin(rr)),
              up*column(np.cos(rr))-right*column(np.sin(rr)))
    basis=np.stack((right,up,-forward),axis=2)
    qs=Rotation.from_matrix(basis).as_quat()[:,[3,0,1,2]]
    for i in range(1,T):
        if qs[i]@qs[i-1]<0:qs[i]*=-1
    # Fit each car's sill, wings and roll structure. A conservative pair
    # of high and low envelopes keeps the body clear on a steep bank.
    corners=np.array([(x,y,h) for x in (-1.055,1.055) for y in (-2.65,3.04) for h in (0.,1.05)])
    corners=np.vstack((corners,[(0.,-.46,1.29),(0.,-1.64,1.13)]))
    d=xy[2:]-xy[:-2]
    d=np.pad(d,((1,1),(0,0),(0,0)),mode='edge')
    yaw=np.arctan2(d[...,0],d[...,1]);yaw[time<10.24]=0.
    cy,sy=np.cos(yaw)[...,None],np.sin(yaw)[...,None]
    verts=xy[:,:,None,:]+np.stack((cy*corners[:,0]+sy*corners[:,1],cy*corners[:,1]-sy*corners[:,0],np.broadcast_to(corners[:,2],(T,H+1,len(corners)))),axis=3)
    cam=np.einsum('tckm,tmb->tckb',verts-eye[:,None,None,:],basis)
    screen=cam[...,:2]/np.clip(-cam[...,2:],.01,None)/np.array([36.,-16.2])
    dev=np.abs(screen).max(axis=(2,3))
    zoom=.395/dev[:,H]
    for i,when in enumerate(PASS):
        distance=np.abs(time-when)
        factor=.405+np.maximum(0.,distance-.52)**2*4.6
        zoom=np.minimum(zoom,np.where(distance<.68,factor/dev[:,i],1e4))
    # Look ahead to the approaches and ease the lens into each two-shot.
    def limit(envelope):
        candidate=np.minimum(envelope,zoom)
        # Conservative lens pull limited to 5mm/s, then smooth at 24fps.
        for j in range(1,len(candidate)):
            candidate[j]=min(candidate[j],candidate[j-1]+4.8/FPS)
        for j in range(len(candidate)-2,-1,-1):
            candidate[j]=min(candidate[j],candidate[j+1]+4.8/FPS)
        return smooth(candidate,.39)
    focal=limit(ideal)
    focus=widths(xy[:,H]-eye+np.array([0.,0.,.38]))-.22
    focus=smooth(focus,.225)
    # Shift the image plane to hold both the signal heads and #63 in view
    # for the start. The lens follows the launch after a 0.2 s settle.
    # Zero velocity and acceleration at either end. The flight path, roll,
    # focal pull and projected spacing between cars stay the same.
    def follow(u):
        x=np.clip(u,0.,1.)
        return x*x*x*(10.+x*(6.*x-15.))
    signal=follow((time-8.25)/1.95)*follow((12.-time)/1.8)
    shift=.008+.005*np.sin(.56*time)+.042*signal
    shutter=.28+.035*2**(-((time-10)/6)**2)+.05*np.clip((52.-time)*.7,0,1)
    speed=widths(derivative(eye));accel=widths(derivative(derivative(eye)))
    av=np.rad2deg((Rotation.from_matrix(basis[1:])*Rotation.from_matrix(basis[:-1]).inv()).magnitude())*FPS
    rate=np.gradient(focal)*FPS
    size=np.ptp(screen[:,H],axis=1)*column(focal)
    pixels=.5+screen*focal[:,None,None,None]+np.array([0.,1/.45])[None,None,None,:]*shift[:,None,None,None]
    safe=.5-np.abs(pixels-.5).max(axis=(2,3))
    dual=[safe[np.abs(time-p)<=.52,i].min()for i,p in enumerate(PASS)]
    def stats(a):
        a=a[ids];return dict(min=round(float(min(a)),4),max=round(float(max(a)),4),avg=round(float(np.mean(a)),4),
                               low=int(F[np.argmin(a)]),high=int(F[np.argmax(a)]))
    quality={name:stats(v) for name,v in [('z',eye[:,2]),('focal',focal),('rate',rate),('focus',focus),('speed',speed),('accel',accel),('angular',av),('hero_w',size[:,0]),('hero_h',size[:,1]),('clearance',safe[:,H])]}
    quality['dual']={CARS[i]['number']:round(float(s),4)for i,s in enumerate(dual)}
    if verbose:
        print('  t     s   eyeZ  left   lag     mm  speed    acc   yaw   W%    H%    safety')
        for i in ids:
            if not F[i-margin]%24==1 and min(abs(time[i]-p) for p in PASS)>.0209:continue
            print('%4.1f %5d   %4.1f %5.1f %5.1f  %5.1f  %4.1f  %4.1f %5.1f   %2d    %2d     %2d'%
                  (time[i],s[i],eye[i,2],lateral[i],trail[i],focal[i],speed[i],accel[i],av[i],size[i,0]*100,size[i,1]*100,safe[i,H]*100))
    for k,v in quality.items():print(k,v)
    # Extra handles before and after the take give a centered shutter.
    def sample(i):
        frame=i-margin+1
        return dict(frame=int(frame),t=float(time[i]),eye=eye[i].tolist(),q=qs[i].tolist(),lens=float(focal[i]),focus=float(focus[i]),
            stop=5.2,shift=float(shift[i]),shutter=float(shutter[i]),bank=float(rr[i]*180/np.pi),
            kph=float(speed[i]*3.6),track=float(s[i]),margin=float(safe[i,H]))
    rows=[sample(i) for i in ids]
    report=dict(fps=FPS,first=8,last=rows[-1]['t'],length=L,metrics=quality,handles=[sample(ids[0]-1),sample(ids[-1]+1)],rows=rows)
    if save:
        out=Path(os.getenv('PILOT_FILE',str(P)))
        out.parent.mkdir(exist_ok=True,parents=True)
        out.write_text(json.dumps(report,ensure_ascii=False,indent=1))
    return report
if __name__=='__main__':path(True,'--verbose'in sys.argv)
