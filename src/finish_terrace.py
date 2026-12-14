"""Fixed broadcast positions for the stand-alone, synchronized final-corner replay.

The four positions are fixed in world space. All optical settings are a function
of the original one-based show time, including the fractional shutter handles.
The main scene, original camera, race path and editorial clock are never changed.
"""
from bisect import bisect_right
from math import exp, sin, radians, atan
from mathutils import Euler, Vector
from route import road

CUTS = [2710, 2820, 2893, 2945]
LAST = 2983
_NAMES = ('West stand', 'Exit tower', 'Pit entry', 'Finish stand')
_FRONT = Vector((0., 2.948, .071))
_CENTRE = Vector((0., 0., .46))

# Zoom marks of the four broadcast lenses in millimetres on a 36 mm sensor.
_GLASS = (
    ((2707,170.),(2720,143.),(2727,106.),(2734,72.),(2741,41.),(2746,33.),
     (2749,33.),(2755,45.),(2764,84.),(2776,140.),(2792,211.),(2810,289.),(2826,344.)),
    ((2817,191.),(2831,156.),(2839,118.),(2846,66.),(2853,32.),(2858,31.),
     (2863,31.7),(2870,66.),(2879,131.),(2896,182.)),
    ((2890,296.),(2902,242.),(2908,185.),(2914,111.),(2919,57.),
     (2924,27.),(2926,26.5),(2932,42.),(2939,74.),(2948,109.)),
    ((2942,216.),(2950,194.),(2957,142.),(2962,91.),(2967,49.),(2971,25.),
     (2974,18.8),(2976,18.6),(2980,23.5),(2986,38.)),
)


def _interpolate(knots, n):
    """Monotonic cubic interpolation, holding a zero speed at each reversal."""
    def slope(i):
        x0, v0 = knots[i]
        x1, v1 = knots[i+1]
        return (v1-v0)/(x1-x0)

    def speed(i):
        if i == 0:
            return slope(0)
        if i == len(knots)-1:
            return slope(i-1)
        a, b = slope(i-1), slope(i)
        if a*b <= 0.:
            return 0.
        h0 = knots[i][0] - knots[i-1][0]
        h1 = knots[i+1][0] - knots[i][0]
        return 3*(h0+h1) / ((2*h1+h0)/a + (h1+2*h0)/b)

    i = max(0,min(len(knots)-2,bisect_right(knots,(n,float('inf')))-1))
    a, va = knots[i]
    b, vb = knots[i+1]
    t = min(1.,max(0.,(n-a)/(b-a)))
    return va+(vb-va)*t*t*(3.-2.*t)+(b-a)*t*(1.-t)*((1.-t)*speed(i)-t*speed(i+1))


def _index(n):
    if n < CUTS[0]-.5 or n >= LAST+.5:
        raise ValueError(f'No broadcast replay for frame {n}')
    return bisect_right(CUTS, n+.5)-1


def _car(scene, number, n):
    name = 'GPT-6.3' if number == 63 else 'Claude'
    action = scene.objects[name+' | chassis rig'].animation_data.action
    def sample(key):
        return tuple(action.fcurves.find(key,index=i).evaluate(n) for i in range(3))
    loc = Vector(sample('location'))
    rot = Euler(sample('rotation_euler'), 'XYZ').to_quaternion()
    return loc + _CENTRE, loc + rot @ _FRONT


def _position(scene, index):
    if index == 0:
        return road(2157., -23.50, 10.45)
    if index == 1:
        # The tower is aligned with the *actual* leading edges at the instant
        # of the pass. A lateral sightline puts both tips in the same column.
        a, b = (_car(scene, code, 2858.)[1] for code in (63, 52))
        x = 11.0
        return Vector((x, a.y+(x-a.x)*(a.y-b.y)/(a.x-b.x), 14.35))
    if index == 2:
        return road(-177., 16., 9.55)
    return road(-2., -15.9, 7.45)


def shutter(n):
    """Exposure time in frames, tightened during each fast rotation."""
    for i,(lo, hi) in enumerate(zip(CUTS,CUTS[1:]+[LAST+1])):
        if lo-.5 <= n < hi-.5:
            t,w,depth = ((2751.,10.,.155),(2858.,9.,.207),
                         (2925.,7.,.182),(2974.,8.,.175))[i]
            return .31-depth*exp(-((n-t)/w)**2)
    return .32


def pose(scene, n):
    """Return the world origin, WXYZ rotation, and lens, focus, f-stop, shifts."""
    i = _index(n)
    origin = _position(scene, i)
    a, nose_a = _car(scene,63,n)
    b, nose_b = _car(scene,52,n)
    mm = _interpolate(_GLASS[i],n)
    t = (n-CUTS[i])/24.
    lead = exp(-((n-2858.)/8.)**2) if i == 1 else 0.
    da = (a.lerp(nose_a,lead)-origin).normalized()
    db = (b.lerp(nose_b,lead)-origin).normalized()
    sight = (da+db).normalized()
    bank = (1.-lead)*radians((.52,-.12,-.59,.26)[i]+.11*sin(3.2*t))
    if i == 1:
        # Ease out the fast rotation of the vertical axis when the cars run
        # under the head. Keep their forward direction monotone on screen.
        u = n-2858.
        bank += .745 * atan(u/4.35) * exp(-(u/9.25)**2)
    q = sight.to_track_quat('-Z','Y') @ Euler((0.,0.,bank)).to_quaternion()
    inv = q.inverted()
    va, vb = inv @ (a-origin), inv @ (b-origin)
    # Frame the pair around their image-space midpoint. Focal distance favours
    # the 63, with enough depth of field for the 52 at both ends of each pan.
    dx = -(va.x/va.z + vb.x/vb.z)*.5*mm/36.
    dy = -(va.y/va.z + vb.y/vb.z)*.5*mm/36.
    dx += (1.-lead)*(-.017,.006,.009,-.019)[i]
    dy += (-.012,-.005,-.006,-.008)[i]
    focus = -(va.z*.56+vb.z*.44)
    stop = (5.6,6.3,5.6,6.3)[i]
    return tuple(origin), tuple(q), [float(mm),float(focus),stop,float(dx),float(dy)]


def setup(scene):
    """Describe the mounts. This shot uses the existing railings and catch fencing."""
    data = {'first':CUTS[0], 'last':LAST, 'cuts':list(CUTS), 'cameras':{}}
    for i,name in enumerate(_NAMES):
        data['cameras'][name] = {
            'position':list(_position(scene,i)),
            'first':CUTS[i],
            'last':CUTS[i+1]-1 if i+1 < len(CUTS) else LAST,
        }
    return data
