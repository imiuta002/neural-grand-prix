"""Closed, C2 continuous park circuit.  Metres along racing centreline / right / up."""
import math
try:
    from mathutils import Vector
except ImportError:
    Vector=tuple
LENGTH=2700.0
# mirror about circuit midpoint, continuous clothoid entries
def angle(s):
    s=s%LENGTH
    def turn(d,a,b):
        u=(d-a)/(b-a)
        k=.17
        if u<=0:return 0.
        if u>=1:return 1.
        if u<k:return .5*u*u/(k-k*k)
        if u>1-k:return 1-.5*(1-u)**2/(k-k*k)
        return (u-.5*k)/(1-k)
    m=s%1350
    return math.radians(180*(s//1350)+32*turn(m,240,372)-42*turn(m,372,520)+90*turn(m,520,761)+100*turn(m,761,1040))
# quadrature at 25 cm, use exact residual at per-vertex coordinates
_X=[0.];_Y=[0.]
for i in range(int(LENGTH*4)):
    a=angle((i+.5)/4)
    _X.append(_X[-1]+.25*math.sin(a));_Y.append(_Y[-1]+.25*math.cos(a))
def road(s,x=0,z=0):
    s %= LENGTH
    i=int(s*4)
    d=s-.25*i
    m=angle(s-d*.5)
    a=angle(s)
    return Vector((_X[i]+math.sin(m)*d+x*math.cos(a),_Y[i]+math.cos(m)*d-x*math.sin(a),z))
if __name__=='__main__':
    for k in range(0,2701,100):print(k,road(k))
