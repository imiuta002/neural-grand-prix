"""Aerial unit for the optional live-cut replay. Two slanted tracks sandwich
a steep overhead shot of the last pass. No change to vehicle animation."""
from math import pi,sin,cos,radians,exp,atan2
from mathutils import Vector,Euler,Quaternion,Matrix
from flight import FlightUnit,pose,sim,ease
from film import H,CARS
from race import angle,coords
from detail_unit import sample
CUTS=[2710,2791,2906]
def setup(scene):
    global unit
    unit=FlightUnit(scene)
    return {'rig':'three gyro-stabilised aircraft','cuts':CUTS}
def shutter(n):
    return .237 if n<2790.5 else .216 if n<2905.5 else .216
def pose(scene,n):
    hero=unit.car(H,n);other=unit.car(0,n)
    center=.5*(hero+other)
    center.z=.427
    if n<2790.5:
        t=sim(n)-sim(2710)
        u=t/(sim(2790)-sim(2710))
        eye=Vector((140.-48.*t+2.*t*t,-471.+4.7*t+5.4*t*t,10.+8.4*u))
        aim=center
        aim.z=.425
        q=(aim-eye).to_track_quat('-Z','Y') @ Euler((0,0,radians(-4.+8.*ease(u)))).to_quaternion()
        lens=98.-47.*ease(u)
        return tuple(eye),tuple(q),(lens,(aim-eye).length,5.4,0.,.012)
    if n<2905.5:
        t=sim(n)-sim(2858)
        u=(sim(n)-sim(2791))/(sim(2905)-sim(2791))
        eye=Vector((2.60-14.*t+3.04*t*t,-337.762+69.8*t+2.42*t*t,41.6-5.66*u))
        s0,_=coords(0,sim(n));s1,_=coords(H,sim(n))
        theta=angle(.5*(s0+s1))
        # Stabilise the racetrack tangent in screen space. Resolve vectors as
        # a basis, so crossing the zenith cannot cause a 180 degree roll.
        tangent=Vector((sin(theta),cos(theta),0.))
        z=(eye-center).normalized()
        y=z.cross(tangent).normalized();x=y.cross(z).normalized()
        q=Matrix((x,y,z)).transposed().to_quaternion()
        # Set the distance and focal length independently. The centre of
        # the view is the true midpoint of the two rigs through the curve.
        dist=(center-eye).length
        field=19.3+1.4*cos(pi*u)-1.9*sin(pi*u)
        return tuple(eye),tuple(q),(36.*dist/field,dist,6.3,.015,0.)
    t=sim(n)-sim(2906)
    u=t/(sim(2983)-sim(2906))
    eye=Vector((-6.8+3.26*t,-277.+71.3*t+1.24*t*t,19.4-7.4*u))
    aim=center.lerp(hero,.23);aim.z=.48
    q=(aim-eye).to_track_quat('-Z','Y') @ Euler((0,0,radians(-4.2+6.4*ease(u)))).to_quaternion()
    return tuple(eye),tuple(q),(58.+18.*ease(u),(aim-eye).length,4.8,0.,.018)
