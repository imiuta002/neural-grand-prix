"""Lens and dolly marks. World-space tracking camera with rolling take and cut handles."""
import math
from race import *
try: from mathutils import Vector
except ImportError:
    from numpy import array as Vector
def loc(s,x,z):return Vector(road(s,x,z))
def eye(i,t,dx=0,ds=0,z=.5):
    s,x=coords(i,clock(t))
    return loc(s+ds,x+dx,z)
def follow(i,t,dx,ds,height,ax,ay,az,mm,roll=0.,f=4.):
    return eye(i,t,dx,ds,height),eye(i,t,ax,ay,az),mm,roll,f
def aerial(i,t,ds,offset,h,mm,roll,lead=0.):
    s,x=coords(i,clock(t))
    return loc(s+ds,offset,h),loc(s+lead,x*.45,.15),mm,roll,6.3
def passes(t,near,side):
    # Pan just enough for the axle to flick past the kerb, then hold on the spray.
    s=leader(near)
    dt=t-near
    st,x=coords(H,clock(t))
    a=loc(s,side*9.7,.53+.76*ramp(dt,-.5,.8))
    b=loc(st-.42*math.tanh(dt*2),x*.55+.06,.82)
    return a,b,42-20*math.exp(-dt**2*4),-side*3,5.6
def smooth(u):return u*u*(3-2*u)
def left(t):return 1.-smooth(t)
def close(t,u,car):
    w=[1,1,1,1,1,1,1,1,1,.925,.855,.723][car]
    a=blend(1.23,.64,u)
    return follow(car,t,-w*8.45*sin(a),w*8.45*cos(a),w*(1.52-.75*u),0,w*(.18+.67*u),.485*w,39.5+10*u,-1.8,1.78)
def duel(t,i,side,ds,hh,off,mm,roll,lead=.45):
    q=eye(H,t,0,lead,.49);v=eye(i,t,0,lead,.5)
    s,x=coords(H,clock(t))
    return loc(s+ds,x+off*side,hh),q*.64+v*.36,mm,roll,4.0
def target(i,t):return eye(i,t,0,.3,.48)
TITLES=[
(0,'Origins • 3'),(2.5,'Ground effect • 4'),(4.5,'Hybrid • 5'),(6,'Astra • 63'),
(8.5,'Five reds'),(10,'Launch'),(12.75,'Generations'),(16.5,'First flyby'),
(19,'Inside • DeepSeek'),(21.25,'Switchback • Grok'),(23.5,'The amphitheatre'),(25.25,'Apex • GLM'),
(27.5,'On board • Qwen'),(30.25,'Slipstream • Muse'),(33,'The tunnel • Kimi'),
(36,'Braking • MiniMax'),(39,'Second flyby'),(42,'Side by side • Gemini'),(44.5,'The last target'),
(46.5,'Close the door'),(48.5,'The cutback'),(50,'Wheel to wheel • Claude'),
(52.25,'Clean air'),(54,'The stripe'),(55.25,'Astra • P1'),(58,'Winner')]
def take(t):return max(0,bisect_right([s for s,_ in TITLES],t)-1)
def shot(t,number=None):
    if number is None:number=take(t)
    k=number
    a=TITLES[k][0];b=TITLES[k+1][0] if k+1<len(TITLES) else SECONDS
    u=(t-a)/(b-a); v=smooth(u)
    if k<=2:return close(t,u,11-k)
    if k==3:return follow(H,t,-2.51+2.22*v,-5.94-.83*u,.77+.27*u,.16,-1.35,.527,44-1*u,-.6,2.7)
    if k==4:return loc(1.19+.58*u,-.36+1.91*u,3.2+.7*u),loc(11.85,0,5.77),72+u*9,1.35,3.2
    if k==5:return follow(H,t,-.57+1.44*u,-6.29-3.04*v,1.2+1.54*v,0,.76+1.18*u,.62,36-7*u,1.7*u,3.8)
    if k==6:return aerial(H,t,-11.5+6*u,-3.1+6.8*u,8.3+5*u,24.8,-8+14*u,1.16+u*1.27)
    if k==7:return passes(t,17.7,1.)
    if k==8:return duel(t,8,1,10.-2.1*u,1.69-.88*u,1.42+1.26*u,32.85,-4)
    if k==9:return duel(t,7,-1,-8.7+1.27*u,1.4+.9*u,1.2,32.,4.25,-.72)
    if k==10:return aerial(H,t,-46+10*v,24-11*u,47-8*u,28,-9+6*u,3.6)
    if k==11:return duel(t,6,1,8.65-1.81*u,1.12+.8*u,3.75,35,-5.5)
    if k==12:return follow(H,t,.11,-.28,1.158,-.43-1.9*math.sin(math.pi*u),6.8,.495,15.8,-1.4,6.6)
    if k==13:return duel(t,4,-1,9.65-1.3*u,1.4-.6*u,2.4+1.5*u,38,4.2)
    if k==14:return duel(t,3,1,-8.38-.62*u,1.64-.83*u,2.4,33,-2.8,-.12)
    if k==15:return aerial(H,t,-5.9+6*u,-5.4+4.7*u,15.+5*u,24,14-20*u,1.8-u)
    if k==16:return passes(t,40.5,-1.)
    if k==17:return duel(t,1,-1,8.4+3.5*u,.81+2.25*u,3.6-2.12*u,37.5+3*u,5.2-2.*u)
    if k==18:return follow(H,t,1.57+1.11*u,-10.7+1.26*u,2.6-.72*u,-.54,4.18,.57,43,2.,4.)
    if k==19:
        a=eye(0,t,-.51,-2.575,.94)
        b=eye(H,t,0,.86,.55)*.75+eye(0,t,0,-12,.62)*.25
        return a,b,34.5+4.5*v,2.1-3*u,4.4
    if k==20:return aerial(H,t,-6.+5.*v,-3.2+5.32*u,17.4-2.57*u,25.6,-12+16*u,1.53)
    if k==21:return duel(t,0,-1,11.07-2*u,1.79-.98*u,3.0+u*1.5,33.6,3.2-5.7*u)
    if k==22:return follow(H,t,-2.9+2.5*v,9.25-1.25*u,.79+.31*u,.32,.9,.48,52-2*u,-1.7,4.7)
    if k==23:
        s,x=coords(H,clock(t))
        return loc(s+3.8-6.5*u,1.8,38-12*u),loc(s-5.95,0,.01),25.6,88,8
    if k==24:
        a=.10+u*.835
        return follow(H,t,8.85*sin(a),8.85*cos(a),1.15+.45*v,-.23,1.1-.77*u,.49,58-17*v,2.1-u*5,3.6)
    return follow(H,t,7.42+.78*u,6.1-.96*u,1.18+.33*u,.71,-1.64,.45,29.75+.52*u,0.,3.0)
if __name__=='__main__':
    for i,(a,title) in enumerate(TITLES):
        b=TITLES[i+1][0] if i+1<len(TITLES) else SECONDS
        t=(a+b)/2
        p,q,l,r,f=shot(t)
        print(i,title,t,tuple(round(float(x),2) for x in p),tuple(round(float(x),2) for x in q))
