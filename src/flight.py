"""Two independent, stabilized fly-pasts. All measurements are metres, in
the circuit's inertial coordinates. The aircraft move on smooth trajectories
as a function of physical race time, not the speed of the edited clip.
The turret follows a point interpolated between the actual car rigs.
"""
from math import pi, sin,cos, radians, floor
from mathutils import Vector, Quaternion, Euler
from detail_unit import curves,sample
from film import FRAMES,CARS,H
import os

def mix(a,b,u):return a+u*(b-a)
def ease(u):return u*u*(3.-2*u)
def sim(n):
    i=floor(n)
    return mix(FRAMES[i-1].t,FRAMES[i].t,n-i)
def pose(eye,aim,lens,roll,stop=4.5,focus=None,shake=(0.,0.),dx=0.,dy=0.):
    q=(aim-eye).to_track_quat('-Z','Y')@Euler((shake[0],shake[1],radians(roll))).to_quaternion()
    return tuple(eye),tuple(q),(lens,(aim-eye).length if focus is None else focus,stop,dx,dy)
class FlightUnit:
    def __init__(self,sc):
        self.mounts=[]
        for c in CARS:
            ob=sc.objects[c['name']+' | chassis rig']
            self.mounts.append([curves(ob,'location'),curves(ob,'rotation_euler')])
    def car(self,i,n):
        return Vector(sample(self.mounts[i][0],n))
    def aerial(self,n):
        first=n<1800
        a,b=(1348,1399) if first else (2530,2613)
        t=sim(n)-sim(a)
        u=t/(sim(b)-sim(a))
        w=ease(u)
        # Gentle isolation on the turret, eliminating chassis pitch and vibration.
        white=self.car(H,n)
        if first:
            # Fly parallel to the 500m bridge, finishing on the inside car in
            # the amphitheatre. Small sideways drift, no locked chase constraint.
            eye=Vector((67.3+3.1*u+1.0*u*u,517.+67.*u-2.*u*u,19.-10.*u+1.3*u*u))
            aim=white.lerp(self.car(7,n),.36*(1.-w)).lerp(self.car(6,n),.094+.377*w)
            lens=42.+5.*w-16.*sin(pi*u)
            roll=-6.2+10.2*w
        else:
            # A high, offset interception of Gemini becomes a low rear
            # pursuit of Claude. The last corner turns under the aircraft.
            eye=Vector((305.3-3.5*u-30.8*u*u,-257.-177.*u+10.*u*u,16.-10.*u+2.5*u*u))
            aim=white.lerp(self.car(1,n),.36*(1.-w)).lerp(self.car(0,n),.125+.365*w)
            lens=39.+41.*w+6.5*sin(pi*u)
            roll=5.4-9.4*w
        aim.z=.47
        # No random frame variables. Smooth residual vibration on all subframes.
        eye+=Vector((.17*sin(t*1.8),.21*cos(t*1.53),.18*sin(t*2.03+.8)))
        v=.00016
        jitter=(v*(sin(9.7*t)+.33*sin(34.*t)),v*(cos(11.2*t)+.24*sin(37.*t)))
        return pose(eye,aim,lens,roll+.18*sin(t*3.31),4.5,(white-eye).length-.25,jitter,0.,.013 if first else .005)
    def wheel(self,n):
        gold=n<1200
        a,b,i=(224,281,9) if gold else (2240,2275,2)
        t=(n-a)/(b-a)
        u=.61*t+.39*ease(t)
        r=Euler(sample(self.mounts[i][1],n),'XYZ').to_matrix()
        origin=self.car(i,n)
        def arm(a,b):return origin+r@Vector(a).lerp(Vector(b),u)
        if gold:
            eye=arm((-1.902,2.101,.426),(-1.486,1.581,.430))
            aim=arm((-.943,1.778,.383),(-.944,1.657,.401))
            lens=mix(43.,57.,u); stop=7.4;roll=-5.8+9.3*u
            focus=arm((-.987,1.747,.391),(-.949,1.646,.404))
        else:
            eye=arm((1.78,2.062,.472),(1.542,1.636,.414))
            aim=arm((.928,1.727,.394),(.943,1.693,.373))
            lens=mix(39.,49.,u);stop=8.4;roll=4.8-8.2*u
            focus=arm((.946,1.709,.407),(.944,1.681,.394))
        return pose(eye,aim,lens,roll,stop,(focus-eye).length)

    def launch(self,n):
        # A motorised probe dolly leaves the tailpipe and pulls back until
        # all twelve cars in front read as a single starting grid.
        t=(n-326.)/59.
        u=.16*t+.84*ease(t)
        r=Euler(sample(self.mounts[H][1],n),'XYZ').to_matrix()
        origin=self.car(H,n)
        def mount(dx,dy,dz):return origin+r@Vector((dx,dy,dz))
        eye=mount(-.31-1.15*sin(pi*u)+.017*u,-3.001-3.754*u,.594+.432*u)
        aim=mount(-.041-.124*sin(pi*u)+.115*u,-2.275+.796*u,.516+.006*u)
        focus=mount(0.,-2.256+.322*u,.493+.15*u)
        return pose(eye,aim,56.-13.*u,-3.7+4.2*u,5.4-1.6*u,(focus-eye).length)
