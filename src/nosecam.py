"""Pole 63 · Four on-board cameras, one uninterrupted physical race.

All marks are one-based frames of final-lap.blend. Nothing is created or
keyed here. The caller bakes the returned world poses, including handles.
Camera centres remain fixed in chassis space. Only the stabilized heads pan.
"""
from math import atan2, cos, radians, sin, tanh
from mathutils import Euler, Vector

CUTS = [2710, 2770, 2810, 2895]
LAST = 2983
HERO, RIVAL = 'GPT-6.3', 'Claude'

# +X across the car to the right, +Y forward, +Z up. Units are metres.
# The transverse lens is set 27.592 mm aft of the front axle plane.
# This makes the #52 RF hub and the #63 LF hub coincide horizontally on
# the timing beat despite their different depths and the pitch of the lens.
MOUNTS = (
    (HERO, 'Intake camera', (-.067, -.335, 1.136)),
    (HERO, 'Left mirror', (-.846, .577, .884)),
    (RIVAL, 'Across the front axle', (-.372, 1.734408, 1.143)),
    (RIVAL, 'Intake camera', (-.088, -.325, 1.143)),
)
# Fixed prime, focus in metres, f-number. Retain detail on both hub planes.
GLASS = ((18., 5.15, 10.), (21., 5.1, 9.4),
         (18.62, 2.42, 13.), (30.7, 9.4, 11.6))


def _shot(n):
    if not CUTS[0] - .5 <= n < LAST + .5:
        raise ValueError(f'Outside the on-board reel: {n}')
    return sum(n >= first - .5 for first in CUTS) - 1


def _car(scene, car, n):
    """Evaluate the approved animated centre and attitude without setting time."""
    fc = scene.objects[car + ' | chassis rig'].animation_data.action.fcurves
    xyz, angles = ([fc.find(path, index=i).evaluate(n) for i in range(3)]
                   for path in ('location', 'rotation_euler'))
    return Vector(xyz), Euler(angles, 'XYZ').to_quaternion()


def _ease(n, begin, end):
    k = max(0., min(1., (n-begin) / (end-begin)))
    return k*k*(3.-2.*k)


def _look(yaw, tilt, side=False):
    x, y = (cos(yaw), sin(yaw)) if side else (sin(yaw), cos(yaw))
    return Vector((x*cos(tilt), y*cos(tilt), sin(tilt))).to_track_quat('-Z', 'Y')


def shutter(n):
    """Exposure in frames. Shorten smoothly as the timing stripe reaches #52."""
    shot = _shot(n)
    if shot == 3:
        freeze = _ease(n, 2958., 2971.) * (1. - _ease(n, 2977.5, 2983.))
        return .335 - .261*freeze
    return (.325, .282, .274)[shot]


def pose(scene, n):
    """Return (world XYZ, WXYZ quaternion, [mm, focus, f-stop, shift X, Y])."""
    j = _shot(n)
    name, _, arm = MOUNTS[j]
    origin, attitude = _car(scene, name, n)
    other, _ = _car(scene, RIVAL if name == HERO else HERO, n)
    eye = Vector(arm)
    delta = attitude.conjugated() @ (other-origin)
    bearing = atan2(delta.x-eye.x, max(.001, delta.y-eye.y))
    if j == 0:
        # Over the halo, with the first lane change visible under the bridge.
        head = _look(.39*bearing, radians(-7.8))
    elif j == 1:
        # The white car's front tyre stays in the near right foreground.
        head = _look(.77*bearing - radians(8.), radians(-6.64))
    elif j == 2:
        # A single damped pan through the entire pass. Both hubs remain on
        # the same optical side. No cut, rig switch, zoom or animated offset.
        yaw = radians(-6.53 + 30.6*tanh(delta.y/3.81))
        head = _look(yaw, radians(-14.27), side=True)
    else:
        # Start on the #63 flank, straighten as the leader opens its gap,
        # then stay on #52 until both cars have crossed the stripe.
        gain = .84 + .36*(1.-_ease(n, 2895., 2921.))
        head = _look(gain*bearing, radians(-6.37))
    return tuple(origin + attitude @ eye), tuple(attitude @ head), [*GLASS[j], 0., 0.]


def setup(scene):
    """Describe the four installations, leaving the scene and camera untouched."""
    shots = []
    for k, (name, station, arm) in enumerate(MOUNTS):
        a, b = CUTS[k], (CUTS + [LAST+1])[k+1]-1
        lens, focus, stop, _, _ = pose(scene, a)[2]
        shots.append(dict(first=a, last=b, car=name, mount=station,
                          arm_m=list(arm), lens_mm=lens, focus_m=focus, aperture=stop,
                          shutter_range=[min(shutter(f) for f in range(a, b+1)),
                                         max(shutter(f) for f in range(a, b+1))]))
    return dict(first=CUTS[0], last=LAST, frames=LAST-CUTS[0]+1, cuts=list(CUTS),
                shots=shots, axle_alignment=2858, first_ahead=2859)
