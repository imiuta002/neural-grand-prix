"""Look for inadvertent clipping at the start, middle or end of a shot."""
import sys,math,numpy as np
sys.path.insert(0,'src')
from camera import *
def project(t,p):
    cam,tar,mm,r,ff=shot(t)
    f=tar-cam;f/=np.linalg.norm(f)
    right=np.cross(f,[0,0,1]);right/=np.linalg.norm(right)
    up=np.cross(right,f)
    r=radians(r);rt=cos(r)*right+sin(r)*up;u=cos(r)*up-sin(r)*right
    v=p-cam
    a=np.dot(v,f)
    return (.5+np.dot(v,rt)*mm/(36*a),.5-np.dot(v,u)*mm/(16.2*a))
def coverage(k):
    start=TITLES[k][0];end=TITLES[k+1][0] if k+1<len(TITLES) else 60
    out=[]
    for i in range(round(start*FPS),round(end*FPS)):
        t=i/24.
        car=H if k>2 else 11-k
        l,r=[(2.95,-2.46),(2.55,-2.11),(2.081,-1.99)][max(0,car-9) if car<H else 0]
        z=.95 if car!=11 else .64
        side=1 if car!=11 else .77
        points=[eye(car,t,x,y,h) for x in [-side,side] for y,h in [(l,.08),(r,0.),(l-.8,.68),(r+.6,.68)]]
        points.extend([eye(car,t,x,r,z) for x in [-.55,.55]])
        points.append(eye(car,t,0,-.55,1.1 if car!=11 else .82))
        a=np.array([project(t,p) for p in points]);out.append([*a.min(axis=0),*a.max(axis=0)])
    q=np.array(out)
    print(k,TITLES[k][1].ljust(25), 'bounds',np.round(q.min(axis=0)[:2],3),np.round(q.max(axis=0)[2:],3),'off-edge frames',np.sum(np.any((q<-.01)|(q>1.01),1)))
if __name__=='__main__':
    for k in range(len(TITLES)):
        if k not in [4,12]:coverage(k)
