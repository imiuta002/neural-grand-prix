"""Three tracking heads for a single, readable pass. Blender 4.5.3."""
from math import sin, cos, pi, radians, exp
from mathutils import Vector, Euler, Quaternion
import numpy as np
from film import CHASE,CLEAR,LEVEL,race_clock,FPS,H,cut
from race import coords,road,angle,ramp
from detail_unit import sample
TRACKS=((CHASE,2751),(2751,2787),(2787,CLEAR))

def image(k,d,mounts,clouds):
    # Coordinates along and across the track. Keep both machines in view even
    # through the banking of the last bend. The moving film unit stays on the
    # same side of the action throughout the three angles.
    n=k+d
    t=race_clock(n)/FPS
    b=cut.to_out(t*FPS)+1.
    ps,px=coords(H,t);os,ox=coords(0,t)
    s=(ps+os)*.5;x=(px+ox)*.5
    center=Vector(road(s,x,.45))
    a=angle(s)
    ahead=Vector((sin(a),cos(a),0))
    right=Vector((cos(a),-sin(a),0))
    up=Vector((0,0,1))
    shot=next(i for i,(low,high) in enumerate(TRACKS) if low<=k<high)
    low,high=TRACKS[shot]
    u=(n-low)/(high-low)
    if shot==0:
        # Reveal #63 under the bridge, 12.57 m behind #52 at the cut.
        side=-9.65-x*.91
        along=4.65-6.35*u
        height=.84+1.06*u
        roll=1.70-4.6*u
        stop=4.1
        width=.893+.018*u;size=.73;cy=.563
    elif shot==1:
        # A higher look over the slipstream as #63 picks a different line.
        side=-6.2-2.*u
        along=-6.9+4.35*u
        height=17.3-6.9*u
        roll=-31.7+24.2*u
        stop=5.8
        width=.907-.027*u;size=.75;cy=.541-.016*u
    else:
        # Sweep from rear quarter to front quarter in the same take.
        # No camera flip, cut or speed ramp as the wings draw level.
        pre=ramp(n,low-12,LEVEL)
        post=ramp(n,LEVEL,high+6)
        side=-7.6-3.36*pre+2.78*post
        along=-4.4+7.348*pre+6.422*post
        height=2.04+4.44*pre-4.98*post
        roll=3.4*(1.-pre)-3.1*post
        stop=5.1
        width=.896;size=.739;cy=.555+.033*post
    lens_at=center+right*side+ahead*along+up*(height-.45)
    aim=center+ahead*(2.948*pre*(1.-post) if shot==2 else 0.)
    q=(aim-lens_at).to_track_quat('-Z','Y')@Euler((0.,0.,radians(roll))).to_quaternion()
    groups=[]
    for car in (0,H):
        loc,rot=mounts[car]
        xyz=Vector(sample(loc,b))
        rot=Euler(sample(rot,b),'XYZ').to_matrix()
        m=np.asarray(rot).T@np.asarray(q.to_matrix())
        pts=clouds[car]@m+np.asarray(xyz-lens_at)@np.asarray(q.to_matrix())
        assert pts[:,2].max()<-1.
        groups.append(pts[:,:2]/-pts[:,2:3])
    uv=np.vstack(groups)
    lo=uv.min(axis=0);hi=uv.max(axis=0)
    mid=(lo+hi)/2
    # Differentiable minimum between horizontal and vertical framing limits.
    z=( ((hi[0]-lo[0])/width)**14 + ((hi[1]-lo[1])/(.45*size))**14 )**(-1./14.)
    focus=(center-lens_at).length-.38
    return tuple(lens_at),tuple(q),[z*36.,focus,stop,mid[0]*z,(cy-.5)*.45+mid[1]*z],b

def plan(mounts,clouds):
    # Subframe handles at both sides of each edit for a clean 0.32 shutter.
    result={}
    for low,high in TRACKS:
        rows={(k,d):image(k,d,mounts,clouds) for k in range(low,high)
            for d in ([-.36] if k==low else [])+[0.]+([.36] if k+1==high else [])}
        # A damped head takes out tyre vibration when calculating the overall
        # bounds of a pair. Linear extrapolation avoids a pause at either cut.
        mat=np.array([rows[(k,0.)][2] for k in range(low,high)])
        def pose(k):
            if k<low:return mat[0]+(k-low)*(mat[4]-mat[0])*.25
            if k>=high:return mat[-1]+(k-high+1)*(mat[-1]-mat[-5])*.25
            return mat[k-low]
        for (k,d),(a,q,l,b) in rows.items():
            ls=np.average([pose(k+v) for v in range(-8,9)],axis=0,
                weights=[exp(-.5*((d-v)/2.8)**2) for v in range(-8,9)])
            result[(k,d)]=(a,q,ls.tolist(),b)
    return result
