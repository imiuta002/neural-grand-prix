"""Pole 63 • circuit edition. Offline, stereo, 48 kHz, 24 bit.

The approved master is the negative. Replace only the camera-dependent
effects in seven one-based picture ranges. Preserve the music container,
the mathematical stem identities and every other PCM sample.
"""
from __future__ import annotations

import argparse
import contextlib
import gc
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import soundfile as sf
from scipy import signal, ndimage
from scipy.interpolate import PchipInterpolator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import film
import race

BASE = ROOT / "build" / "originalsound"
LAB = ROOT / "build" / "audio-lab"
OUT = ROOT / "build" / "audiofinal"
SR, FPS, SPF, N, PCM = 48000, 24, 2000, 6182000, 2**23
STEMS = ("engine", "foley", "sfx", "music", "mix")
SCORE_HASH = "3a5feba6f10c16d22e0ec6658ac91c73d49326dae9457a450df0d9a983d1c758"
EDIT = ((224, 281, "GPT-5 左前静止卡钳"),
        (326, 350, "63 号排气近场"),
        (945, 998, "低看台 · 右向左"),
        (1348, 1399, "弯道低空跟飞"),
        (2222, 2275, "MiniMax 制动 · 进特写"),
        (2324, 2395, "高看台 · 左向右"),
        (2530, 2613, "直道低空跟飞"))
# Measured blocking of the two spectator cameras. Per row: car, closest
# frame, cross-track range (metres), relative presence on the spot mic.
# The calls progress in race order. The white car gets the clearest channel.
SEATS = {945: (-14.2, 210.75, 7.35), 2324: (313.83142, -122.71018, 16.77)}
TERRACE = {
    945: (-1, ((3, 948, 12.91, .16), (4, 951, 13.66, .17), (5, 954, 13.02, .22),
               (6, 958, 12.17, .31), (7, 961, 12.85, .48), (8, 965, 11.60, .53),
               (12, 968, 13.84, 1.), (9, 971, 18.09, .53), (10, 975, 12.16, .40),
               (11, 979, 12.82, .29))),
    2324: (1, ((0, 2355.37, 30.10, .39), (1, 2360.28, 25.526, .54),
               (12, 2363., 27.485, 1.), (2, 2366.9, 26.341, .49),
               (3, 2371.33, 29.162, .35), (4, 2375.71, 28.994, .147),
               (5, 2380.05, 27.958, .116), (6, 2384.24, 28.122, .091),
               (7, 2388.49, 29.161, .071), (8, 2392.82, 28.996, .054)))
}


# Sparse positions from the approved air05 optical camera and sightlines.
# Each row is frame, camera height, then (screen x, 3D range in m) per car.
# Keep the snapshots embedded so audio does not require Blender to rebuild.
AIR = {
    1348: ((12, 6, 7), (
        (1348, 19.13, 0.547, 33.95, 0.685, 24.59, 0.384, 35.12),
        (1354, 18.26, 0.545, 30.06, 0.767, 22.27, 0.362, 31.49),
        (1360, 17.16, 0.53, 25.78, 0.864, 20.71, 0.312, 27.14),
        (1366, 15.99, 0.493, 22.45, 0.897, 20.79, 0.224, 23.09),
        (1372, 14.83, 0.445, 20.58, 0.821, 22.24, 0.126, 19.76),
        (1378, 13.68, 0.417, 20.28, 0.705, 24.5, 0.076, 17.32),
        (1384, 12.58, 0.418, 21.58, 0.62, 27.26, 0.106, 16.02),
        (1390, 11.54, 0.441, 24.21, 0.565, 30.5, 0.208, 16.25),
        (1396, 10.58, 0.485, 27.78, 0.514, 34.29, 0.344, 18.17),
        (1399, 10.13, 0.504, 29.98, 0.496, 36.18, 0.404, 19.79),
    )),
    2530: ((12, 0, 1), (
        (2530, 16.13, 0.455, 31.22, 0.467, 43.91, 0.597, 31.79),
        (2536, 15.76, 0.452, 31.76, 0.48, 44.35, 0.597, 31.82),
        (2542, 15.3, 0.449, 32.68, 0.498, 45.07, 0.595, 32.03),
        (2548, 14.67, 0.448, 34.29, 0.523, 46.34, 0.59, 32.64),
        (2554, 13.93, 0.448, 36.43, 0.546, 48.05, 0.58, 33.68),
        (2560, 13.18, 0.448, 38.47, 0.561, 49.78, 0.565, 34.78),
        (2566, 12.45, 0.446, 40.1, 0.573, 51.3, 0.548, 35.67),
        (2572, 11.75, 0.44, 41.27, 0.582, 52.51, 0.529, 36.26),
        (2578, 11.12, 0.433, 42.09, 0.588, 53.45, 0.513, 36.59),
        (2584, 10.56, 0.423, 42.74, 0.589, 54.29, 0.5, 36.82),
        (2590, 10.07, 0.417, 43.49, 0.587, 55.27, 0.499, 37.19),
        (2596, 9.65, 0.415, 44.65, 0.579, 56.69, 0.51, 38.01),
        (2602, 9.28, 0.432, 46.47, 0.559, 58.84, 0.547, 39.57),
        (2608, 8.94, 0.463, 49.37, 0.53, 61.98, 0.58, 42.28),
        (2613, 8.65, 0.493, 52.84, 0.505, 65.46, 0.608, 45.6),
    )),
}


def digest(file):
    with open(file, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rms(x):
    return float(np.sqrt(np.mean(x*x)))


def level(x):
    return round(float(20*np.log10(max(1.e-12, rms(x)))), 3)


def at_level(x, target=0.):
    return x * (10.**(target/20.) / max(rms(x), 1.e-12))


def smooth(a, b, t):
    u = np.clip((t-a)/(b-a), 0., 1.)
    return u*u*(3.-2.*u)


def gate(t, a=.06, b=.09):
    return smooth(t[0], t[0]+a, t)*smooth(t[-1], t[-1]-b, t)


def sin(x):
    return np.sin(2.*np.pi*x)


def stereo(x, p=0.):
    return np.column_stack((x*np.sqrt(1.-p), x*np.sqrt(1.+p)))


def mono(y):
    return y.mean(axis=1)


def lag(y, seconds):
    n = int(round(seconds*SR))
    out = np.zeros_like(y)
    out[n:] = y[:-n]
    return out


def band(x, lo=0, hi=0, order=2, aligned=False, rate=SR):
    mode, freq = ("bandpass", [lo, hi]) if lo and hi else (
        ("highpass", lo) if lo else ("lowpass", hi))
    sos = signal.butter(order, freq, mode, fs=rate, output="sos")
    fn = signal.sosfiltfilt if aligned else signal.sosfilt
    return fn(sos, x, axis=0)


def body(x, fc, q, rate=SR):
    b, a = signal.iirpeak(fc, q, fs=rate)
    return signal.lfilter(b, a, x, axis=0)


def cloud(t, rng, lo, hi, order=2):
    return at_level(band(rng.standard_normal(len(t)), lo, hi, order))


def drift(t, rng, rate):
    k = max(3, int(rate*(t[-1]-t[0]))+2)
    return np.interp(t, np.linspace(t[0], t[-1], k), rng.uniform(-1., 1., k))


def blend(base, fresh, gain, power=True):
    w = gain[:, None]
    if power:
        return base*np.cos(.5*np.pi*w) + fresh*np.sin(.5*np.pi*w)
    return base*(1.-w)+fresh*w


def diffuse(x, rng, predelay, tail, amount, lo=130, hi=3000):
    # Aperiodic late returns. Almost all useful left/right information comes
    # from the dry arrivals and explicit wall paths, never a stereo widener.
    a = band(mono(x), lo, hi)
    t = np.arange(round(SR*tail))/SR
    ring = np.exp(-6.*t/tail)*smooth(0., .023, t)
    y = np.zeros_like(x)
    for c in range(2):
        ir = ring*rng.standard_normal(len(t))
        y[:, c] = signal.oaconvolve(a, ir/np.linalg.norm(ir))[:len(a)]
    return x+amount*lag(y, predelay)


def speed(car, sec):
    return (race.coords(car, sec+.01)[0]-race.coords(car, sec-.01)[0])/.02


# Cylinder count, shift rpm and time through individual headers in ms.
# The earlier engines have the longer, unequal runners of the first cut.
UNITS = {
    11: (8, 10100, (.31, .54, .37, .68, .96, .57, .22, .76)),
    10: (10, 16300, (.72, .59, .64, .68, .69, .57, .72, .64, .63, .74)),
    12: (6, 13100, (.34, .47, .39, .29, .55, .39)),
    -1: (6, 12200, (.38, .53, .51, .33, .61, .44))
}


def combustion(t, car, rng, rpm_ratio, load):
    """Continuous crank. Fractional impulses in separate banks, valve noise,
    crank half-orders and a much quieter transmission and inverter layer."""
    cylinders, redline, runner = UNITS.get(car, UNITS[-1])
    jitter = .011*drift(t, rng, 64)+.004*drift(t, rng, 381)
    phase = np.cumsum((1.+jitter)*rpm_ratio*redline/(60.*SR))+rng.random()
    firing = phase*(cylinders*.5)
    k = np.flatnonzero(np.diff(np.floor(firing)) > 0)
    events = np.floor(firing[k+1]).astype(int)
    cyl = events % cylinders
    u = k+(events-firing[k])/(firing[k+1]-firing[k])
    u += .001*SR*(np.array(runner)[cyl]+rng.uniform(-.043, .043, len(k)))
    i = u.astype(int)
    amp = rng.uniform(.76, 1.14, cylinders)[cyl]*rng.uniform(.82, 1.18, len(k))
    pulse = np.zeros((len(t)+SR//100, 2))
    np.add.at(pulse, (i, cyl % 2), amp*(1.-(u-i)))
    np.add.at(pulse, (i+1, cyl % 2), amp*(u-i))
    pulse = pulse[:len(t)]
    q = np.arange(round(.027*SR))/SR
    growl = np.zeros_like(t)
    rotation = {11:179., 10:313., 12:226.}.get(car, 216.+car*3.3)
    for c in range(2):
        ir = np.zeros_like(q)
        for factor, mag, damping in ((1., .52, 312), (2.22, .82, 451),
                                     (3.78, .94, 555), (6.61, .71, 831),
                                     (9.22, .52, 1029), (14.85, .38, 1661),
                                     (21.45, .23, 2314)):
            ir += mag*sin(rotation*q*factor*(1.+.007*c))*np.exp(-q*damping)
        ir -= .37*lag(ir, .00154+c*.00013)
        ir += .32*lag(ir, .00327-c*.00007)
        growl += signal.oaconvolve(pulse[:, c], ir)[:len(t)]
    primary = at_level(band(growl, 65, 6800))
    intake = at_level(band(pulse.sum(axis=1), 79, 568))
    banks = at_level(band(pulse[:, 0]-.78*pulse[:, 1], 96, 1490))
    tone = sin(firing+.05*sin(phase)+.025*drift(t, rng, 1860))
    block = sin(phase*.5+.162*sin(phase*1.46)+.076*drift(t, rng, 130))
    block += .64*sin(phase+.048*drift(t, rng, 144))+.26*sin(1.5*phase+.18)
    block *= 1.+.268*drift(t, rng, 22)
    trans = sin(phase*(5.+.024*car)+.071*sin(.5*phase))
    if car == 12:
        inv = np.cumsum(391.+844.*rpm_ratio+5.*drift(t, rng, 16))/SR
        trans += .77*sin(inv)+.63*sin(2.*inv+.17*sin(3.*inv))
    raw = .73*primary+.46*banks+.37*intake+.46*block+.42*tone+.119*trans
    raw += .24*cloud(t, rng, 122, 4620)*(.88+.21*tone+.32*drift(t, rng, 374))
    raw += .116*cloud(t, rng, 1097, 9574)*(1.+.23*tone)
    motor = band(np.tanh(raw*(.72+.39*load)), 59, 8730)
    motor -= .33*body(motor, 653, 1.09)+.32*body(motor, 3250, 1.1)
    if car == 10:
        motor -= .39*body(motor, 1250, 1.2)
    return at_level(motor)*(.52+.48*load)


def track_source(t, first, car, closest, radius, direction, rng):
    """Two ears and one short image-source reflection. Anchor the acoustic
    nearest approach to picture by removing only the common delay r/c.
    Interpolate *arrival* so pitch changes follow the source velocity."""
    at = (closest-first)/FPS
    sec = film.FRAMES[round(closest)-1].t+(closest-round(closest))/FPS
    velocity = speed(car, sec)
    x = np.arange(-round((1.39*at+.17)*SR),
                  round((t[-1]-at+.12)*SR))/SR
    # Sample along the curved racing line. Straight-line longitudinal
    # travel alone would overstate radial speed at the second spectator bend.
    grid = np.linspace(x[0], x[-1], 152)
    path = np.array([race.position(car, float(sec+a)) for a in grid])
    distance = np.linalg.norm(path-SEATS[first], axis=1)
    center = PchipInterpolator(grid, distance)(x)
    assert abs(float(np.interp(0., grid, distance))-radius)<.15
    # Align the head axis with the track tangent at nearest approach.
    # Projecting world coordinates avoids the sign discontinuity of an
    # unsigned range estimate at the nearest integer frame.
    origin = np.array(race.position(car, sec))
    axis = np.array(race.position(car, sec+.01))-np.array(race.position(car, sec-.01))
    normal = origin-SEATS[first]
    normal /= np.linalg.norm(normal)
    axis -= normal*np.dot(axis, normal)
    axis /= np.linalg.norm(axis)
    travel = PchipInterpolator(grid, (path-origin)@axis)(x)
    speed_grid = np.linalg.norm(np.gradient(path, grid, axis=0), axis=1)
    road = np.interp(x, grid, speed_grid)
    rev = (.93 if car == 12 else rng.uniform(.78, .949))
    rev *= np.clip((road/velocity)**.74, .83, 1.05)
    rev += .012*drift(x, rng, 2.2)
    load = np.clip(.872+.073*drift(x, rng, 5.1), .63, .99)
    motor = combustion(x, car, rng, rev, load)
    cab = band(motor, 0, 1742)
    wall_motor = band(motor, 112, 2230)
    hiss = cloud(x, rng, 1080, 9160)*(.71+.34*drift(x, rng, 33))
    dry = cloud(x, rng, 167, 1373)
    gust = cloud(x, rng, 47, 239)
    spray = hiss*.53+dry*.27+gust*.22
    wake = np.exp(-((travel-2.9)/6.5)**2)
    spray += (hiss*.35+gust*.56+dry*.34)*wake
    engine = np.zeros((len(t), 2))
    foley = np.zeros_like(engine)
    low = first == 945
    extra = 5.4 if low else 15.2
    for ear, sign in enumerate((-1., 1.)):
        d = np.sqrt(center**2+.089**2-2.*sign*.089*direction*travel)
        arrival = x+(d-radius)/343.
        assert np.all(np.diff(arrival)>0.)
        # The tracked subject pans over the listener. A modest focus pull
        # follows the white car as it passes the microphone.
        pan = .858*direction*np.tanh((2.23 if low else 2.85)*travel/radius)
        direct = .5+.5*travel/d
        g = (radius/d)**(.97 if low else 1.21)
        g *= (.88+.24*direct)*np.sqrt(1.+sign*pan)
        presence = np.clip((1.-.0038*d)*(radius/d)**.33, .18, .97)
        sonic = cab + (motor-cab)*presence
        engine[:, ear] = np.interp(t-at, arrival, sonic*g)
        foley[:, ear] = np.interp(t-at, arrival, spray*g*(radius/d)**.14)
        wall = np.sqrt(d*d+extra*(2.*radius+extra))
        wall_t = x+(wall-radius)/343.
        wg = (radius/wall)**1.2*np.sqrt(1.-.63*sign*pan)
        engine[:, ear] += (.31 if low else .244)*np.interp(t-at, wall_t, wall_motor*wg)
    meta = dict(car=film.CARS[car]["name"], frame=round(closest), subframe=closest, range_m=radius,
                velocity_mps=round(velocity, 3),
                wall_delay_at_center_ms=round(1000*extra/343., 3),
                tangent_doppler_at_one_radius=[round(1./(1.+sgn*velocity/(343.*2**.5)), 5)
                                       for sgn in (-1., 1.)])
    return engine, foley, meta


def cry(rng, duration, pitch, spot=False):
    """Breath and an asymmetric glottal pulse at 12 kHz into three formants.
    Every spectator starts, breaks, holds and releases separately."""
    rate = SR//4
    t = np.arange(int(round(duration*rate)))/rate
    w = t/duration
    r = rng.uniform
    port = smooth(0., r(.16, .63), w)
    down = smooth(r(.46, .78), .98, w)
    freq = pitch*(.82+r(.24, .55)*port-r(.14, .44)*down)
    freq *= 1.+.025*sin(r(3.3, 7.6)*t+r())+.064*drift(t, rng, 19)+.032*drift(t, rng, 85)
    p = np.cumsum(freq)/rate+r()
    excitation = sin(p+.12*sin(p+.25))
    for n, amp in ((2, .68), (3, .36), (4, .26), (5, .183), (6, .149), (7, .114)):
        excitation += amp*sin(n*p+r())
    excitation += rng.standard_normal(len(t))*r(.29, .47)
    # Mostly open vowels. Keep the closer spectator a little rounded.
    vowels = ((462, 864, 2170), (703, 1120, 2310), (823, 1350, 2480))
    centers = vowels[rng.integers(0, 2 if spot else 3)]
    y = np.zeros_like(t)
    for f, mag, q in zip(centers, (1., .69, .30), (4.4, 5.75, 6.1)):
        y += mag*body(excitation, f*r(.89, 1.19), q, rate)
    amp = gate(t, duration*r(.062, .243), duration*r(.28, .53))
    amp *= 1.+.157*drift(t, rng, 23)+.13*drift(t, rng, 44)
    return at_level(y)*amp


def locate(dst, y, pos, gain, pan, rate=SR):
    offset = round(pos*rate)
    a, b = max(0, offset), min(len(dst), offset+len(y))
    if b > a:
        dst[a:b] += stereo(y[a-offset:b-offset]*gain, pan)


def terrace_crowd(t, rng, low):
    n = len(t)
    rate = SR//4
    d = n/SR
    r = rng.uniform
    bed = np.zeros((n//4, 2))
    near = np.zeros_like(bed)
    for _ in range(255 if low else 358):
        z = cry(rng, r(.31, 1.18), r(174., 447.))
        locate(bed, z, r(-.72, d), r(.48, 1.1), r(-.95, .95), rate)
    # A call behind the phone on the right at the lower stand. The brighter
    # answer follows the red cap at camera left. Reverse at the far terrace.
    calls = ((-.08, .68, 290, .66), (.21, .56, 245, .37),
             (1.17, .75, 268, -.74), (1.59, .89, 220, -.55)) if low else (
             (-.18, .82, 276, -.73), (.139, .59, 354, -.54), (.52, .91, 218, -.28),
             (1.92, .9, 286, .38), (2.32, .77, 249, .67))
    for a, d0, pitch, pan in calls:
        locate(near, cry(rng, d0, pitch, True), a, .9, pan, rate)
    crowd = at_level(bed)+.79*at_level(near)
    crowd = signal.resample_poly(crowd, 4, 1, axis=0)
    # Staggered pairs of palms with a brief 0.8–1.5 kHz cup resonance.
    palms = np.zeros_like(crowd)
    for person in range(7):
        when = r(-.25, .39)
        pan = r(-.88, .88)
        dt, note = r(.197, .34), r(776., 1530.)
        while when < d:
            s = np.arange(3840)/SR
            x = cloud(s, rng, 532, 8120)
            knock = at_level(body(x, note, 4.6))
            tap = (.73*x+.48*knock)*np.exp(-s*r(62., 122.))
            tap += .46*lag(tap, r(.0031, .0098))
            locate(palms, tap, when, r(.46, 1.), pan)
            when += dt*r(.86, 1.137)
    breeze = stereo(cloud(t, rng, 170, 1530))
    crowd = at_level(crowd)+.16*at_level(palms)+.176*breeze
    crowd = diffuse(crowd, rng, .016 if low else .054, .76 if low else 1.27, .445)
    return at_level(band(crowd, 158, 5200))


def spectator(t, first, rng):
    low = first == 945
    direction, field = TERRACE[first]
    e = np.zeros((len(t), 2))
    f = np.zeros_like(e)
    points = []
    for car, closest, radius, gain in field:
        motor, wake, meta = track_source(t, first, car, closest, radius, direction, rng)
        e += gain*motor
        f += gain*wake
        points.append(meta)
    # Broader decay off the opposing stand in the elevated telephoto take.
    g = (968-first)/FPS if low else (2363-first)/FPS
    wall = lag(band(e[:, ::-1], 119, 2495), .036 if low else .096)
    e += (.09 if low else .131)*wall
    e = diffuse(e, rng, .031 if low else .082, .53 if low else 1.18,
                .13 if low else .178)
    # A small increase in separation near the centre of the pass keeps
    # the star car legible when the surrounding pack masks its direction.
    focus = direction*.162*np.tanh((t-g)/.051)*np.exp(-((t-g)/.217)**2)
    pair = stereo(np.ones_like(t), focus)
    e = at_level(e*pair, -19.24 if low else -20.06)
    # Progressive compression only in the loudest arrivals. It keeps the
    # broad combustion note intact and avoids a hard clamp on the bus.
    e = .712*np.tanh(e/.712)
    e = at_level(e, -19.24 if low else -20.06)
    f = at_level(f*pair, -28.43 if low else -29.84)
    f = .241*np.tanh(f/.241)
    f = at_level(f, -28.43 if low else -29.84)
    calls = terrace_crowd(t, rng, low)
    duck = 1.-(.63 if low else .714)*np.exp(-((t-g)/(.51 if low else .57))**2)
    voices = at_level(calls, -26.47 if low else -26.66)*duck[:, None]
    f += voices
    # Hold the open-air ambience through the reverb decay.
    p = .36*sin(.31*t)
    breeze = stereo(cloud(t, rng, 61, 590), p)+.48*stereo(cloud(t, rng, 820, 4814), -p)
    f += at_level(breeze, -37.8 if low else -39.3)
    return e, f, dict(kind="terrace", closest=points, camera_xyz_m=SEATS[first],
                      crowd_rms_db=level(voices), wet_track_and_crowd_rms_db=level(f))


def helicopter(t, rng, alt, bank):
    """Barely open the helicopter mic. Three blades per revolution, with a
    broad loading pulse and a short blade/vortex edge. Keep the subsonic
    shaft fundamental out of the mix and a soft housing tone audible."""
    descent = (alt[0]-alt)/(alt[0]-alt[-1])
    rps = 6.08+.069*drift(t, rng, 2.7)+.083*descent
    rotor = np.cumsum(rps)/SR+rng.random()
    rev = 3.*rotor
    pulse = np.exp(-((rev+.5) % 1.-.5)**2/.013)
    pulse *= .91+.24*sin(rotor+.122)+.14*drift(t, rng, 25)
    slap = band(pulse, 39, 354, 3)
    low = at_level(body(slap, 113., 1.49))+.59*at_level(body(slap, 78., 1.95))
    mid = at_level(body(slap, 198., 2.3))
    intake = cloud(t, rng, 95, 914)*(.144+pulse)
    whump = .68*low+.483*mid+.739*at_level(intake)
    whump += .29*cloud(t, rng, 583, 2217)*(.19+1.82*pulse)
    # Lateral motion follows the banking aircraft, not the car's tires.
    hull = stereo(at_level(whump), np.clip(bank, -.27, .27))
    wash = stereo(cloud(t, rng, 72, 397)*(.81+.39*drift(t, rng, 6)))
    wash += stereo(cloud(t, rng, 261, 1493), -.53)
    wash += stereo(cloud(t, rng, 317, 1820), .56)
    wind = np.column_stack([cloud(t, rng, 511, 4675) for _ in range(2)])
    drivetrain = sin(26.*rotor+.047*drift(t, rng, 21))+.53*sin(41.*rotor+.022*sin(rotor))
    # A low reflection becomes audible off the tarmac as the aircraft drops.
    bounce = np.interp(t-2.*alt/343., t, mono(hull), left=0.)
    hull += stereo(bounce*(.077+.14*descent), -.61*bank)
    hull += .159*stereo(drivetrain, .166)
    hull += .356*at_level(wash)+.19*at_level(wind)
    hull *= (.82+.23*descent+.184*drift(t, rng, 3.1))[:, None]
    return band(hull, 40, 4519), [round(3.*float(a), 2) for a in (rps.min(), rps.max())]


def driverless_telemetry(t, shot, frames, seconds):
    # The #63 retains its existing shifts at the two new aerial angles.
    # Ratio and torque knots come from its performance in sound_foley.race.
    # Shift pressure recovers behind the short transmission interruption.
    if shot == 1348:
        start = 22.993
        controls = ((0,.922,.715),(.699,.887,.42),(1.289,.791,.44),(1.346,.958,.91),
                    (1.962,.838,.71),(2.441,.872,.774))
        shifts = (1.293,)
    else:
        start = 41.79
        controls = ((.557,.808,.86),(1.682,.967,.984),(1.751,.83,.942),
                    (2.779,.918,.965),(3.48,.988,1.),(3.554,.805,.93),
                    (4.061,.812,.36),(4.33,.74,.118),(4.41,.94,.934),
                    (4.549,.824,.277),(4.816,.719,.216))
        shifts = (1.682,3.48,4.332)
    ts = np.interp(shot+FPS*t, frames, seconds)-start
    knots, ratio, load = np.asarray(controls).T
    ratio = np.interp(ts,knots,ratio)
    load = np.interp(ts,knots,load)
    accents = np.zeros_like(t)
    for k in shifts:
        when = np.interp(start+k, seconds, frames)
        p = t-(when-shot)/FPS
        load *= 1.-.59*np.exp(-((p-.013)/.027)**2)
        accents += smooth(-.002, .005, p)*np.exp(-np.maximum(p,0.)/.038)
    return ratio, load, accents, [round(float(np.interp(start+k,seconds,frames)),3) for k in shifts]


def chase_air(t, first, rng):
    ids, anchors = AIR[first]
    data = np.array(anchors)
    f = first+t*FPS
    positions = PchipInterpolator(data[:, 0], data[:, 1:], axis=0)(f)
    h = positions[:, 0]
    u = t/t[-1]
    bend = first == 1348
    motor = np.zeros((len(t), 2))
    air = np.zeros_like(motor)
    aircraft, beats = helicopter(t, rng, h, (.20 if bend else -.17)*sin(u*.69-.09))
    actors = []
    source_frame = np.arange(first, int(data[-1, 0])+2)
    src = np.array([film.FRAMES[n-1].t for n in source_frame])
    hero_ratio, hero_load, accents, shifts = driverless_telemetry(t,first,source_frame,src)
    for j, car in enumerate(ids):
        screen, dist = positions[:, 1+2*j:3+2*j].T
        pan = np.clip((screen-.5)*1.75, -.83, .83)
        # Small relative Doppler shifts follow measured camera-to-car ranges.
        # An editorial focus change opens the orange car's intake as the lens
        # turns, even though its physical range increases on the second take.
        focus = {
            12: 1.+.127*smooth(.08, .68, u),
            6: .54+.31*smooth(.3, .88, u), 7: .345-.221*smooth(.0, .72, u),
            1: .63-.484*smooth(.09, .93, u), 0: .27+.77*smooth(.07, .89, u)
        }[car]
        times = np.linspace(t[0], t[-1], 48)
        src_sec = np.interp(first+times*FPS, source_frame, src)
        velocity = np.interp(t, times, [speed(car, float(v)) for v in src_sec])
        gear = 67. if bend else 69.
        ratio = np.clip(velocity/gear, .67, .976)+.008*drift(t, rng, 2.8)
        load = .747+.152*sin(u*.75+rng.uniform(-.09,.09))+.067*drift(t, rng, 3.2)
        if car == 12:
            ratio = hero_ratio+.004*drift(t,rng,3.2)
            load = hero_load
        elif car == 0:
            load += .144*smooth(.47, .94, u)
        # A brief emission handle preserves motion through the entire fade
        # for cars which get closer to the microphone during the aerial.
        handle = round(.094*SR)
        ext = np.arange(len(t)+handle)/SR
        engine = combustion(ext, car, rng, np.pad(ratio, (0, handle), mode="edge"),
                            np.pad(load, (0, handle), mode="edge"))
        top = band(engine, 78, 5018)
        body_only = band(top, 0, 1172)
        brightness = np.clip((43./dist)**.67, .57, 1.)*(.63 if car != 0 else .4+.56*u)
        engine = body_only+(top-body_only)*np.pad(brightness, (0, handle), mode="edge")
        gain = focus*(26./dist)**.76
        slope = (dist[-1]-dist[-201])*SR/200
        dist_ext = np.r_[dist, dist[-1]+(ext[len(t):]-t[-1])*slope]
        arrival = ext+(dist_ext-dist[0])/343.
        assert np.min(np.diff(arrival))>0. and arrival[-1]>=t[-1]
        car_audio = np.interp(t, arrival, engine)*gain
        if car == 12:
            soft_shift = cloud(t,rng,96,942)+.317*cloud(t,rng,780,3502)
            car_audio += .563*gain*soft_shift*np.interp(t,arrival[:len(t)],accents)
        motor += stereo(car_audio, pan)
        tire = cloud(t, rng, 133, 3162)*gain*(1.+.147*drift(t, rng, 20))
        air += stereo(tire, pan)
        actors.append(dict(car=film.CARS[car]["name"],
                     screen_x_in_out=[float(screen[0]), float(screen[-SPF])],
                     range_m_in_out=[float(dist[0]), float(dist[-SPF])]))
    motor = diffuse(motor, rng, .031, .643, .132)
    e = at_level(motor, -26.24 if bend else -23.48)
    rotor = at_level(aircraft, -26.35 if bend else -26.76)
    f = at_level(air, -36.1 if bend else -35.1)+rotor
    return e, f, dict(kind="helicopter", height_m=[float(h[0]), float(h[-SPF])],
                      blade_passage_hz=beats, rotor_rms_db=level(rotor),
                      hero_shift_frames=shifts, cars=actors)


def click(rng, weight):
    # Short contact of a pressure actuator against its seat.
    t = np.arange(10560)/SR
    snap = cloud(t, rng, 350, 6210)*np.exp(-t*137.)
    rim = np.zeros_like(t)
    for freq, mag, damp in ((315, .84, 42), (877, .74, 33), (1398, .44, 48),
                             (2045, .29, 31), (3300, .11, 68)):
        rim += mag*sin(t*freq*weight)*np.exp(-t*damp)
    rim += .144*sin(t*weight*2643.)*np.exp(-t*18.)
    return gate(t, .00044, .036)*(.743*snap+.684*rim)


def static_caliper(t, old, rng):
    # The car is parked. No shaft, pad drag or tire rotation. The pump is
    # heard through the upright. Short metal transients sit on image right.
    e = band(old, 0, 3394, aligned=True)*.952
    room = stereo(cloud(t, rng, 105, 1220), -.37)+stereo(cloud(t, rng, 192, 2870), .39)
    room += .44*stereo(cloud(t, rng, 58, 280))
    f = at_level(room, -36.82)
    progress = smooth(.12, 1.82, t)
    pan = .287+.256*progress
    pump = np.zeros_like(t)
    for start, run, pitch, scale in ((.171, .66, 223., 1.), (1.412, .385, 195., .53)):
        tau = t-start
        up = smooth(0., .11, tau)
        off = smooth(run*.61, run+.088, tau)
        v = pitch*(.56+.48*up-.467*off+.014*drift(t, rng, 72))
        p = np.cumsum(v)/SR
        y = sin(p)+.49*sin(2.*p+.07)+.35*sin(3.03*p+.04*sin(p))
        y += .31*cloud(t, rng, 120, 1221)*(1.+.64*sin(2.*p))
        y += .17*cloud(t, rng, 925, 4680)*(1.+.61*sin(p))
        pump += scale*y*up*(1.-off)
    f += stereo(at_level(pump, -30.46), pan)
    contacts = np.zeros_like(f)
    for at, gain, pitch, side in ((.147, .97, 1.02, .38), (.176, .42, .97, .36),
                                    (.713, .68, .84, .51), (.765, .38, 1.18, .5),
                                    (1.378, .54, .93, .59), (1.774, .5, 1.13, .53)):
        locate(contacts, click(rng, pitch), at, gain, side)
    f += at_level(contacts, -37.07)
    f = diffuse(f, rng, .012, .313, .13)
    return e, f, dict(kind="stationary_pressure", first_contact_s=.147, rotating=False)


def tailpipe(t, old):
    # Match the existing ignition cycle exactly. Use only a narrow band
    # of that same crank below the exhaust. No new notes or lamp transients.
    near = band(mono(old), 58, 218, order=3, aligned=True)
    near *= .248*(1.-smooth(.13, t[-1]-.02, t))
    return stereo(near, -.058)


def pad_contact(t, first, old_e, old_f, rng):
    # Match the heat interpolation in brake_kit. The airflow beat follows the
    # 54-vane brake in the wheel's picture clock, including its 3x exposure.
    fr = first+t*FPS
    frames = np.arange(first, 2277)
    seconds = np.array([film.FRAMES[n-1].t for n in frames])
    positions = np.array([race.position(2, float(s)) for s in seconds])
    yaw = np.unwrap([race.heading(2, float(s)) for s in seconds])
    # Same outside-wheel correction as the right-front rig in shoot.py.
    steps = np.linalg.norm(np.diff(positions[:, :2], axis=0), axis=1)-.8395*np.diff(yaw)
    travel = np.r_[0., np.cumsum(steps)]
    wheel = PchipInterpolator(frames, travel)(fr)/(2.*np.pi*.36)
    heat = PchipInterpolator([2221., 2228., 2240., 2257., 2275., 2290.],
                             [.145, .32, .76, .99, 1.08, .98])(fr)
    close = smooth(2236., 2242., fr)
    pan = -.14-.266*close-.17*smooth(2248., 2275., fr)
    pressure = np.sqrt(heat)*(.27+.73*close)
    # Keep the original rev-matched shift and the approach to the wheel.
    # The hot detail moves to the left with the stationary blue housing.
    e = old_e*(1.-.089*close[:, None])
    f = old_f*(1.-.632*close[:, None])
    texture = cloud(t, rng, 154, 3591)
    grit = cloud(t, rng, 1829, 6483)
    flutter = .81+.118*sin(wheel)+.092*sin(2.*wheel+.14)+.092*drift(t, rng, 19)
    flutter += .057*sin(wheel*12.+.28)
    sweep = sin(54.*wheel+.079*drift(t, rng, 153))
    # Dry friction spreads over bands. A deliberate short resonance under
    # load avoids a locked-wheel squeal or combustion sounds from the disc.
    surface = .57*texture+.23*grit+.42*at_level(body(texture, 627., 4.1))
    surface += .26*at_level(body(grit, 1256., 5.47))+.168*sweep
    surface *= flutter*(1.+.15*sweep)
    gravel = cloud(t, rng, 70, 631)*(.68+.26*sin(wheel+.21))
    pads = stereo((surface+.64*gravel)*pressure, pan)
    pads += stereo(lag(band(surface, 0, 1470), .0035)*.21*pressure, -.46*pan)
    pads = at_level(pads, -28.49)
    f += pads
    strand = cloud(t, rng, 342, 2332)
    resonant = at_level(body(strand, 916., 11.2))+.37*at_level(body(strand, 1734., 7.1))
    resonant *= np.exp(-((fr-2257.4)/10.4)**2)*pressure
    resonance = np.cumsum(861.+107.*heat+15.*drift(t, rng, 9))/SR
    resonant += .27*sin(resonance+.07*sin(wheel))*np.exp(-((fr-2254.)/6.8)**2)
    f += stereo(at_level(resonant, -34.5), pan)
    vane = np.gradient(54.*wheel)*SR
    return e, f, dict(kind="brake_load", insert_frame=2240, rotor_vanes=54,
                      vane_passage_hz=[round(float(a), 1) for a in (vane[0], vane[-1])],
                      wheel="RF", wheel_radius_m=.36, hot_pad_rms_db=level(pads))


def limit_local(e, f, music, mask):
    """Constrain rare sample peaks by smooth linked attenuation of effects.
    Never process the music. Every LSB of the two stem sums survives."""
    fx = e+f
    wave = fx+music
    # Limit only constructive energy. Do not attenuate phase cancellation.
    ratio = np.ones_like(fx)
    high = (np.abs(wave)>.706) & (wave*fx>0.)
    head = np.abs(wave[high])-.706
    ratio[high] = 1.-(head-.056*np.tanh(head/.056))/np.abs(fx[high])
    ratio = np.clip(np.min(ratio, axis=1), .07, 1.)
    peak = np.maximum(np.max(np.abs(fx),axis=1), .001)
    ratio = np.minimum(ratio, .813/peak)
    hard = ndimage.minimum_filter1d(ratio, size=253, mode="nearest")
    smooth_ratio = ndimage.uniform_filter1d(hard, size=225, mode="nearest")
    reduction = (1.-np.minimum(smooth_ratio, ratio))*mask
    meter = dict(peak_reduction_db=max(0.,round(float(-20.*np.log10(1.-np.max(reduction))), 5)),
                 altered_percent=round(float(np.mean(reduction>1.e-8)*100), 5))
    return e*(1.-reduction[:, None]), f*(1.-reduction[:, None]), meter


def piece(first, last, key, wav, source):
    start = (first-1)*SPF
    count = (last-first+1)*SPF
    rng = np.random.default_rng(633000+first)
    t = np.arange(count)/SR
    def read(k):
        source[k].seek(start)
        return source[k].read(count, dtype="int32") >> 8
    old_e = read("engine")/PCM
    old_f = read("foley")/PCM
    music = read("music")
    if first in TERRACE:
        e, f, info = spectator(t, first, rng)
        # A change of microphone reads inside the first exposure. The
        # opposite side of the original flyby must not lead the new shot.
        w = gate(t, .016, .091)
        e = blend(old_e, e, w)
        f = blend(old_f, f, w)
    elif first in AIR:
        e, f, info = chase_air(t, first, rng)
        w = gate(t, .143, .186)
        e = blend(old_e, e, w)
        f = blend(old_f, f, w)
    elif first == 224:
        e, f, info = static_caliper(t, old_e, rng)
        w = gate(t, .075, .112)
        e = blend(old_e, e, w, False)
        f = blend(old_f, f, w)
    elif first == 326:
        w = gate(t, .032, .083)
        detail = tailpipe(t, old_e)*w[:, None]
        e = old_e+detail
        f = old_f
        info = dict(kind="tailpipe", near_field_rms_db=level(detail))
    else:
        assert first == 2222
        e, f, info = pad_contact(t, first, old_e, old_f, rng)
        w = gate(t, .135, .093)
        e = blend(old_e, e, w, False)
        f = blend(old_f, f, w, False)
    e, f, peak = limit_local(e, f, music/PCM, w)
    ei = np.rint(e*PCM).astype(np.int32)
    fi = np.rint(f*PCM).astype(np.int32)
    fx = ei+fi
    mix = fx+music
    assert len(ei) == count == len(fi)
    for k, value in (("engine", ei), ("foley", fi), ("sfx", fx), ("mix", mix)):
        assert np.max(np.abs(value)) < PCM
        assert np.array_equal(value[[0,-1]], read(k)[[0,-1]])
        wav[k].seek(start)
        wav[k].write(value << 8)
    stats = dict(title=key, first_frame=first, last_frame=last, start_sample=start,
                 end_sample_exclusive=start+count, sfx_rms_db=level(fx/PCM),
                 music_rms_db=level(music/PCM), mix_rms_db=level(mix/PCM),
                 local_peak_control=peak, **info)
    print(f"{first:4}–{last:4}  {key}  FX {stats['sfx_rms_db']}  "
          f"mix {stats['mix_rms_db']}  GR {peak['peak_reduction_db']}", flush=True)
    return stats


def conform(stage):
    assert (film.FPS, film.N, film.BPM) == (24, 3091, 123)
    assert len(film.FRAMES)*SPF == N
    assert digest(BASE/"music.wav") == SCORE_HASH
    meta = json.loads((BASE/"mix-report.json").read_text())
    stage.mkdir(parents=True, exist_ok=True)
    for k in STEMS:
        src = BASE/(k+".wav")
        assert digest(src) == meta[k]["sha256"]
        shutil.copyfile(src, stage/src.name)
    results = []
    with contextlib.ExitStack() as stack:
        inputs = {k: stack.enter_context(sf.SoundFile(BASE/(k+".wav"))) for k in STEMS}
        files = {k: stack.enter_context(sf.SoundFile(stage/(k+".wav"), mode="r+"))
                 for k in STEMS if k != "music"}
        for a, b, title in EDIT:
            results.append(piece(a, b, title, files, inputs))
            gc.collect()
    (stage/"camera-sound.json").write_text(json.dumps(results, ensure_ascii=False, indent=2)+"\n")
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--draft", action="store_true", help="Audition under build/audio-lab/draft")
    p.add_argument("--verify", action="store_true", help="Check the published WAVs again")
    args = p.parse_args()
    check = [sys.executable, "-B", str(ROOT/"tests"/"r2_audio.py")]
    if args.verify:
        subprocess.run(check, check=True, cwd=ROOT)
        return
    stage = LAB/("draft" if args.draft else "staging")
    conform(stage)
    if args.draft:
        return
    subprocess.run(check+["--stage"], check=True, cwd=ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in (*[s+".wav" for s in STEMS], "mix-report.json"):
        os.replace(stage/name, OUT/name)
    print("Published", OUT)


if __name__ == "__main__":
    main()
