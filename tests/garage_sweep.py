"""Offline swept-volume and close-up camera checks for the actual packed LF wheels.

Run Blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 97
-P tests/garage_sweep.py. PREVIEW=1 checks the identical unshaded preview geometry.
The animation here follows the unpanned, default brake shot in src/garage.js.
No window, render, GPU, .blend load, or web server is required.
"""
import sys
sys.dont_write_bytecode = True

import hashlib
import json
import math
import os
import re
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "build" / "garage-data"
if os.getenv("PREVIEW") == "1":
    DIR = DIR / "preview"
JS = re.sub(r"\s+", "", (ROOT / "src" / "garage.js").read_text())
SHIFT = float(re.search(r"x-=([.\d]+)\*ease\(lift/\.48\)", JS).group(1))
ROLL = float(re.search(r"roll=ease\(\(lift-\.48\)/\.52\)\*([.\d]+)", JS).group(1))
assert "spin=-roll/(actor.origin[2]+.0005)" in JS
assert "old?78:73,old?9:8,old?.688:.845,old?.442:.519" in JS
assert "old?1.06:1.26" in JS and "old?.72:.865" in JS
assert "ease((t-.17)/.83)" in JS and "ease(t/.83)" in JS
assert "clamp((t-(unload>start?0:.26))/.74,0,1)" in JS
PROFILES = {"portrait":.64, "5:4":5/4, "16:9":16/9, "21:9":21/9}
LENSES = (35, 58, 85, 110)
STEPS = 300
FLOOR = -.0005


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3.-2.*x)


def packed(number):
    doc = json.loads((DIR/(number + ".json")).read_text())
    raw = (DIR/(number + ".bin")).read_bytes()
    xyz = np.ndarray((doc["totalVertices"],3), dtype="<f4", strides=(24,4), buffer=raw)
    index = np.frombuffer(raw, dtype="<u4", offset=doc["offset"])
    per_actor = {}
    origin = None
    cursor = 0
    for a in doc["actors"]:
        p = xyz[cursor:cursor+a["vertices"]]
        t = index[a["first"]:a["first"]+a["count"]].reshape(-1,3)-cursor
        assert t.max() < len(p)
        if a["code"] == "LF-wheel":
            origin = Vector(a["origin"])
        per_actor[a["code"]] = p.copy(), t, np.array(a["origin"])
        cursor += a["vertices"]
    assert cursor == len(xyz) and origin and len(per_actor) == 13
    body, faces = [], []
    for code,(p,t,center) in per_actor.items():
        if code != "LF-wheel":
            faces.extend((t+len(body)).tolist())
            body.extend((p+center).tolist())
    support = float(min(p[0] for p in body))
    static = BVHTree.FromPolygons(body, faces, all_triangles=True)
    wheel, tris, _ = per_actor["LF-wheel"]
    brake = np.concatenate([per_actor[k][0] for k in ("LF-rotor", "LF-caliper")])
    return dict(number=number, sha256=hashlib.sha256(raw).hexdigest(), c=origin, wheel=wheel,
                faces=tris.tolist(), static=static, left=support, brake=brake,
                tree=BVHTree.FromPolygons(wheel.tolist(), tris.tolist(), all_triangles=True))


def rigid(car):
    """Prove separation over the whole rolling interval. Rotation preserves all X values."""
    c, wheel, other = car["c"], car["wheel"], car["left"]
    radius = float(np.hypot(wheel[:,1], wheel[:,2]).max())
    required = c.x + float(wheel[:,0].max()) - other
    clear = SHIFT - required
    floor = c.z-radius-FLOOR
    assert 0 < required < SHIFT and clear > .1 and floor > -1.e-7
    spin = -ROLL/(c.z-FLOOR)
    assert spin < 0
    slip = ROLL+spin*radius
    assert abs(slip) < .0002
    poses = [(required+.001,0.), ((required+SHIFT)*.5,0.)]
    poses.extend((SHIFT, ROLL*ease(i/8)) for i in range(9))
    for lateral, traveled in poses:
        rot = np.asarray(Matrix.Rotation(-traveled/(c.z-FLOOR), 3, "X"))
        pts = np.einsum("ij,nj->ni", rot, wheel)+np.array((c.x-lateral,c.y+traveled,c.z))
        assert pts[:,0].max() < other and pts[:,2].min() >= FLOOR-1e-7
        tire = BVHTree.FromPolygons(pts.tolist(), car["faces"], all_triangles=True)
        assert not car["static"].overlap(tire), (car["number"], lateral, traveled)
    return dict(widthCertificateBeginsMeters=round(required,7), minRollSideGapMeters=round(clear,7),
                minFloorGapMeters=round(floor,8), rollingTravelErrorMeters=round(slip,8),
                spinRadians=round(spin,8), posesCompared=len(poses), triangleCollisions=0)


def camera(car, lens, aspect, returning):
    """Sweep the eye in wheel space and test the exact near-plane corners' bounding sphere."""
    old = car["number"] == "03"
    yaw,pitch = map(math.radians,(78,9) if old else (73,8))
    axis = Vector((-math.sin(yaw)*math.cos(pitch), math.cos(yaw)*math.cos(pitch), math.sin(pitch)))
    tree, c = car["tree"], car["c"]
    h = 18./lens
    minimum = hull_gap = near_gap = float("inf")
    hit_at = 0.
    lifted_eye = None
    for idx in range(STEPS+1):
        t = idx/STEPS
        f = 1.-ease(t/.83) if returning else ease((t-.17)/.83)
        u = max(0., min(1., 1.-(t-.26)/.74 if returning else t/.74))
        w = 1.06-.372*f if old else 1.26-.415*f
        height = .72-.278*f if old else .865-.346*f
        distance = max(w*(.936 if aspect < 1. else 1.), height*aspect) / (2.*h)
        near = max(.008,min(.205,distance*.005))
        extent = near*math.sqrt(1+h*h+(h/aspect)**2)
        eye = axis*distance + Vector((-.108,-.019,0.))
        if u == 1. and f == 1.:
            lifted_eye = eye.copy()
        delta = ROLL*ease((u-.48)/.52)
        if delta:
            assert ease(u/.48) == 1.
        unshifted = eye + Vector((SHIFT*ease(u/.48),-delta,0.))
        p = Matrix.Rotation(delta/(c.z-FLOOR),3,"X") @ unshifted
        gap = tree.find_nearest(p)[3]
        if gap < minimum:
            minimum, hit_at = gap,t
        near_gap = min(near_gap, gap-extent)
        hull_gap = min(hull_gap, car["left"]-(c.x+eye.x)-extent)
        if idx:
            segment = p-prev
            if segment.length > 0.:
                assert tree.ray_cast(prev,segment,segment.length)[3] is None, (car["number"],lens,aspect,t)
        prev = p
    assert lifted_eye is not None and hull_gap > 0. and near_gap > 0.
    return dict(lens=lens, aspect=aspect, returning=returning, minimum=minimum,
                closestAt=hit_at, nearGap=near_gap, bodyGap=hull_gap, forwardEye=lifted_eye)


def sightline(car, sweeps):
    # At full removal every ray between the eye and any brake vertex is contained
    # in the Y slab between the most forward eye and the most forward brake vertex.
    eye = max((s["forwardEye"] for s in sweeps), key=lambda v:v.y)
    wheel = car["wheel"]
    radius = float(np.hypot(wheel[:,1], wheel[:,2]).max())
    gap = ROLL - radius - max(eye.y,float(car["brake"][:,1].max()))
    assert gap > 0.
    inverse = Matrix.Rotation(ROLL/(car["c"].z-FLOOR),3,"X")
    probes = car["brake"].tolist()
    shift = Vector((-SHIFT,ROLL,0))
    hidden = 0
    for p in map(Vector,probes):
        direction = eye-p
        hit = car["tree"].ray_cast(inverse@(p-shift),inverse@direction,direction.length)
        hidden += hit[3] is not None
    assert hidden == 0
    return dict(brakeVertices=len(probes), wheelObstructions=hidden, minForwardGapMeters=round(gap,7))


def test_car(number):
    car = packed(number)
    assembly = rigid(car)
    cases = [camera(car,focal,a,back) for focal in LENSES
             for a in PROFILES.values() for back in (False,True)]
    closest = min(cases,key=lambda case:case["minimum"])
    det = dict(lensMm=closest["lens"], aspect=round(closest["aspect"],6),
               mode="install" if closest["returning"] else "remove",
               timeFraction=round(closest["closestAt"],6))
    return dict(sha256=car["sha256"], rigid=assembly, sightline=sightline(car,cases),
                paths=len(cases), triangleCrossings=0, closest=det,
                minEyeToWheelMeters=round(closest["minimum"],7),
                minNearToWheelMeters=round(min(c["nearGap"] for c in cases),7),
                minNearToBodyMeters=round(min(c["bodyGap"] for c in cases),7))


def run():
    grid = json.loads((ROOT/"assets/grid.json").read_text())
    cars = {}
    for spec in grid:
        number = spec["number"].zfill(2)
        cars[number] = test_car(number)
        print("CHECKED",number, cars[number]["minEyeToWheelMeters"],flush=True)
    assert len(cars) == 13
    values = list(cars.values())
    total = sum(c["paths"] for c in values)
    summary = dict(cars=len(cars), paths=total, cameraPositions=total*(STEPS+1),
                   eyeSegments=total*STEPS, cameraWheelIntersections=0,
                   minEyeToWheelMeters=min(c["minEyeToWheelMeters"] for c in values),
                   minNearToWheelMeters=min(c["minNearToWheelMeters"] for c in values),
                   minNearToBodyMeters=min(c["minNearToBodyMeters"] for c in values),
                   minRollSideGapMeters=min(c["rigid"]["minRollSideGapMeters"] for c in values),
                   minFloorGapMeters=min(c["rigid"]["minFloorGapMeters"] for c in values),
                   detachedPoses=sum(c["rigid"]["posesCompared"] for c in values),
                   detachedRigidCollisions=0,
                   exposedBrakeTargets=sum(c["sightline"]["brakeVertices"] for c in values),
                   wheelObstructions=0)
    report = dict(summary=summary, lensMm=LENSES, aspects=PROFILES, segmentsPerPath=STEPS,
                  sideMeters=SHIFT, rollMeters=ROLL, floorMeters=FLOOR,
                  scope="Default centered brake shot in both directions. No arbitrary drag or pan.",
                  rigidProof="After release, the maximum wheel X remains below the minimum X of all 12 other actors. Rotation about X leaves this separation invariant.",
                  cars=cars)
    (DIR/"sweep.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("PASS",summary,flush=True)


if __name__ == "__main__":
    run()
