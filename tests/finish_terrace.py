"""CPU audit of all four replay cameras on the original show clock.

Run build/Blender.app/Contents/MacOS/Blender -b -t 3 --python-exit-code 1
-P tests/finish_terrace.py [-- build/replay-seat.blend]. The default source is
the read-only final-lap.blend. No rendering or scene save is required.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import finish_terrace as unit
from detail_unit import curves, sample

OUT = ROOT / 'build' / 'terrace-replay'
OUT.mkdir(parents=True, exist_ok=True)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
source = Path(args[0]).resolve() if args else ROOT / 'build' / 'final-lap.blend'
bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
sc = bpy.context.scene
sc.cycles.device = 'CPU'
cam = sc.camera
baked = sc.get('viewpoint') == 'seat'
assert sc.render.fps == 24 and cam.data.sensor_width == 36
assert sc.render.resolution_y / sc.render.resolution_x == .45
assert unit.CUTS == [2710, 2820, 2893, 2945] and unit.LAST == 2983
assert not any(2820 < v <= 2890 for v in unit.CUTS)


def fingerprint():
    """Check that camera and vehicle timing data stay untouched."""
    result = hashlib.sha256()
    rigs = [o for o in sc.objects if o.name.endswith(' | chassis rig')]
    assert len(rigs) == 13
    for obj in [cam, cam.data, *rigs]:
        for fc in obj.animation_data.action.fcurves:
            data = np.empty(len(fc.keyframe_points)*2, dtype=np.float32)
            fc.keyframe_points.foreach_get('co', data)
            result.update(data.tobytes())
    return result.hexdigest()


old = fingerprint()
report = unit.setup(sc)
assert unit.setup(sc) == report and sc.camera == cam and old == fingerprint()
assert report['cuts'] == unit.CUTS
json.dumps(report, allow_nan=False)

if baked:
    eyekeys = curves(cam, 'location')
    rotkeys = curves(cam, 'rotation_quaternion')
    data = ['lens', 'dof.focus_distance', 'dof.aperture_fstop', 'shift_x', 'shift_y']
    lenskeys = [curves(cam.data, p)[0] for p in data]
    gate = curves(sc, 'render.motion_blur_shutter')[0]


def check_camera(n, eye, q, glass):
    assert abs(q.magnitude - 1) < 1.e-6 and np.isfinite(glass).all()
    mm, focus, stop, dx, dy = glass
    assert 18 < mm < 350 and 10. < focus < 160. and 4. < stop < 9.
    assert abs(dx) < .25 and abs(dy) < .1
    assert .1 < unit.shutter(n) <= .32
    if baked:
        assert (Vector(sample(eyekeys, n))-eye).length < .0003, n
        assert abs(Quaternion(sample(rotkeys, n)).dot(q)) > .999995, n
        assert max(abs(x-y) for x,y in zip(sample(lenskeys,n),glass)) < .003, n
        if n == int(n):
            assert abs(gate.evaluate(n)-unit.shutter(n)) < .0001, n


def car(name):
    """Use every chassis vertex and a swept tyre envelope with steering clearance."""
    rig = sc.objects[name + ' | chassis rig']
    mesh = next(o.data for o in rig.children if 'body and aero' in o.name)
    vertices = np.empty(len(mesh.vertices)*3, dtype=np.float32)
    mesh.vertices.foreach_get('co', vertices)
    vertices = vertices.reshape(-1,3).astype(np.float64)
    # The geometric front edge is the reference for both the pass and finish.
    tip = vertices[vertices[:,1] > vertices[:,1].max()-.0004].mean(axis=0)
    assert np.max(abs(tip-np.array([0.,2.948,.071]))) < .0001
    ring = []
    for tire in (v for v in rig.children if 'radius' in v):
        x,y,z = tire.location
        r,w = tire['radius'], tire['width']*.5+.035
        ring.extend((x+side*w, y+r*math.cos(i*math.pi/32), z+r*math.sin(i*math.pi/32))
                    for i in range(64) for side in (-1,1))
    anchors = [tip, (0.,0.,.55), (0.,-2.2,.90), (-.81,1.72,.34), (.81,1.72,.34),
               (0.,0.,.18), (0.,2.948,.125), (-.7,0.,.55), (.7,0.,.55),
               (-.86,2.92,.10), (.86,2.92,.10)]
    return (curves(rig,'location'), curves(rig,'rotation_euler'), np.vstack([vertices,ring]),
            [Vector(v) for v in anchors])


trees = {}
dg = bpy.context.evaluated_depsgraph_get()
for obj in sc.objects:
    if obj.type != 'MESH' or obj.parent or not obj.name.startswith('NGP | '):
        continue
    assert obj.location.length < .00001
    trees[obj.name] = BVHTree.FromObject(obj,dg,deform=False)

cars = [car('GPT-6.3'), car('Claude')]
shots, passes, crossings, blocked = [], {}, {}, []
rays = 0
for mount, end in zip(report['cameras'].values(), unit.CUTS[1:]+[unit.LAST+1]):
    start = mount['first']
    assert end == mount['last']+1
    safety, zoom, head, widths, exposures = [], [], [], [[],[]], []
    prev = None
    for n in [start-.36,*range(start,end),end-.64]:
        at, wxyz, glass = unit.pose(sc,n)
        eye, q = Vector(at), Quaternion(wxyz)
        assert (eye-Vector(mount['position'])).length < .0001
        check_camera(n,eye,q,glass)
        if n != int(n):
            continue
        if prev is not None:
            theta = math.degrees(2*math.acos(min(1.,abs(q.dot(prev)))))
            head.append(theta)
            assert theta < 12, (n,theta)
        prev = q
        mm, _, _, dx, dy = glass
        zoom.append(mm)
        exposures.append(unit.shutter(n))
        orient = np.asarray(q.to_matrix())
        offset = np.array([.5-dx,.5+dy/.45])
        nose_px, nose_y = [], []
        for j,(ls,rs,points,marks) in enumerate(cars):
            pos = Vector(sample(ls,n))
            mat = Euler(sample(rs,n),'XYZ').to_matrix()
            relative = np.einsum('ik,jk->ij',points,np.asarray(mat))+np.asarray(pos-eye)
            eye_local = np.einsum('ik,kj->ij',relative,orient)
            assert np.isfinite(eye_local).all() and eye_local[:,2].max() < -2.
            uv = offset+eye_local[:,:2]/(-eye_local[:,2:])*mm/(36.,-16.2)
            margin = min(float(uv.min()),1.-float(uv.max()))
            assert margin > .025, (n,j,margin)
            safety.append((margin,n,j))
            widths[j].append(float(np.ptp(uv[:,0])))
            nose = pos+mat@marks[0]
            camtip = q.inverted()@(nose-eye)
            nose_px.append(float((.5-dx-camtip.x/camtip.z*mm/36.)*1920))
            nose_y.append(float(nose.y))
            for k,mark in enumerate(marks):
                delta = (pos+mat@mark)-eye
                direction = delta.normalized()
                rays += 1
                for label,tree in trees.items():
                    if tree.ray_cast(eye,direction,delta.length-.035)[0] is not None:
                        blocked.append((n,j,k,label))
        if 2820 <= n <= 2892:
            passes[n] = nose_px[0]-nose_px[1]
        if n in (2971,2972,2973,2977,2978):
            crossings[n] = nose_y
    shot = dict(start=start, end=end-1, lens=[min(zoom),max(zoom)],
                exposure=[min(exposures),max(exposures)], turn=max(head),
                min_margin=min(safety), width=[[min(a),max(a)] for a in widths])
    shots.append(shot)
    print('SEAT',shot,flush=True)

assert old == fingerprint() and sc.camera == cam
assert abs(passes[2858]) < .52
assert all(delta*(n-2858) > 0 for n,delta in passes.items() if n != 2858)
assert crossings[2971][0] < 0 < crossings[2973][0] and abs(crossings[2972][0]) < .012
assert crossings[2977][1] < 0 < crossings[2978][1]
result = dict(source=source.name, setup=report, baked=baked, shots=shots,
              rays=rays, blocked=blocked, pass_px=passes, finish_y=crossings)
dest = OUT / ('baked.json' if baked else 'validation.json')
dest.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
print('Pass 63 minus 52 in px',[(k,round(passes[k],3)) for k in (2857,2858,2859)])
print('Finish Y',crossings)
print('Occluded',len(blocked),blocked[:15])
assert not blocked, blocked
print('Verified 274 frames and eight cut handles',dest,flush=True)
