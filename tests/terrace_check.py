"""Read-only Blender validation of the two spectator shots on the show clock.

From the project root, run
  build/Blender.app/Contents/MacOS/Blender -b -t 4 --python-exit-code 1 \
    -P tests/terrace_check.py -- build/roadshow.blend
Pass a baked Trackside cut in place of the original to check the delivered lens
keys as well. No rendering or scene save is performed.
"""
from pathlib import Path
import sys, json, math
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / 'src'))
import terrace

out = root / 'build' / 'terrace-lab'
out.mkdir(exist_ok=True,parents=True)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
file = Path(args[0]).resolve() if args else root / 'build' / 'roadshow.blend'
bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False)
scene = bpy.context.scene
scene.cycles.device = 'CPU'
baked = terrace._GROUP in scene.collection.children
cam = scene.camera
assert scene.frame_end == 3091 and scene.render.fps == 24
assert cam.data.sensor_width == 36.0
assert scene.render.resolution_y / scene.render.resolution_x == .45


def capture_camera():
    return [[(fc.data_path,fc.array_index,tuple(tuple(pt.co) for pt in fc.keyframe_points))
             for fc in target.animation_data.action.fcurves] for target in (cam,cam.data)]


before = capture_camera()
report = terrace.setup(scene)
assert terrace.setup(scene) == report
assert scene.camera == cam and before == capture_camera()
group = scene.collection.children[terrace._GROUP]
assert len(group.objects) == sum(row['objects'] for row in report.values())
assert all(ob.pass_index == 0 for ob in group.objects)
result = dict(scene=file.name,baked=baked,setup=report,shots={})
assert all(row['triangles'] < 100000 for row in report.values())


def vertices(ob):
    a = np.empty(len(ob.data.vertices)*3,dtype=np.float32)
    ob.data.vertices.foreach_get('co',a)
    return a.reshape(-1,3).astype(np.float64)


def local_bvh(ob):
    vs = [v.co.copy() for v in ob.data.vertices]
    return BVHTree.FromPolygons(vs,[tuple(p.vertices) for p in ob.data.polygons])


def gates(frame):
    k = math.floor(frame)
    scene.frame_set(k,subframe=frame-k)
    active = []
    for ob in group.objects:
        visible = ob['shot_first']-.5 <= frame < ob['shot_last']+.5
        assert ob.hide_render == ob.hide_viewport == (not visible), (frame,ob.name)
        if visible:
            active.append(ob)
    return active


def check_baked(frame, pos, q, glass):
    if not baked:
        return
    d = cam.data
    read = (d.lens,d.dof.focus_distance,d.dof.aperture_fstop,d.shift_x,d.shift_y)
    assert (cam.location-Vector(pos)).length < .0002, frame
    assert abs(Quaternion(q).dot(cam.rotation_quaternion)) > .999995, frame
    assert max(abs(x-y) for x,y in zip(read,glass)) < .002, (frame,read,glass)
    if int(frame)==frame:
        assert abs(scene.render.motion_blur_shutter-terrace.shutter(frame)) < 1.e-5


def bounds(v):
    return [float(min(v)),float(max(v))]


def ray_hit(tree, p, q):
    delta = q-p
    return tree.ray_cast(p,delta.normalized(),delta.length-.015)[0] is not None


def car_shape(name):
    rig = scene.objects[name+' | chassis rig']
    body = next(ob for ob in rig.children if 'body and aero' in ob.name)
    pts = vertices(body)
    assert body.location.length < 1.e-5
    rings = []
    for tire in (ob for ob in rig.children if 'radius' in ob):
        x,y,z = tire.location
        r,w = tire['radius'],tire['width']*.5+.035
        rings.extend([(x+a,y+r*math.cos(k*math.pi/16),z+r*math.sin(k*math.pi/16))
                      for a in (-w,w) for k in range(32)])
    return rig,np.vstack([pts,rings])


# Shared static circuit in world space. Keep the moving spectator mesh BVHs
# in object space and transform the short test rays at each exposure instead.
static = {}
dag = bpy.context.evaluated_depsgraph_get()
for ob in scene.objects:
    if (ob.type == 'MESH' and ob.name.startswith('NGP | ') and
        ob.name.split(' | ')[1] in ('04','05','06','07','08','10','11','12','13','14','16')):
        assert ob.location.length < 1.e-6
        static[ob.name] = BVHTree.FromObject(ob,dag,deform=False)
extras = {ob.name:local_bvh(ob) for ob in group.objects}
for f in (1,944,944.36,998.64,999,1550,2323.36,2395.64,2396,3091):
    assert not gates(f)
anchors = ((0.,0.,.55),(0.,2.,.32),(0.,-2.,.79),(0.,0.,.18))
all_occluded = []
for bank in (terrace._LOW,terrace._HIGH):
    actors = {c:car_shape(c) for c in ('GPT-6.3',bank.rival)}
    sdata = dict(blocked=[],frames=[],hero_width=[],rival_width=[],pan=[],focal=[],shutter=[])
    prev = None
    for handle in (bank.first-.36, bank.last+.36):
        assert gates(handle)
        pos, q, glass = terrace.pose(scene,handle)
        check_baked(handle,pos,q,glass)
    for n in range(bank.first,bank.last+1):
        active = gates(n)
        pos, q, glass = terrace.pose(scene,n)
        check_baked(n,pos,q,glass)
        assert abs(Quaternion(q).magnitude - 1) < 1.e-6
        assert (Vector(pos) - bank.origin).length < .0001
        mm,focus,stop,sx,sy = glass
        assert 20 < mm < 235 and 8. < focus < 105 and 2.2 < stop < 11.
        assert .11 < terrace.shutter(n) <= .32
        R = np.asarray(Quaternion(q).to_matrix())
        uv0 = np.array([.5-sx,.5+sy/.45])
        if prev is not None:
            turn = math.degrees(math.acos(float(np.clip(np.dot(prev,R[:,2]),-1,1))))
            sdata['pan'].append(turn)
            assert turn < (15. if bank is terrace._LOW else 7.)
        prev = R[:,2]
        sdata['focal'].append(mm)
        sdata['shutter'].append(terrace.shutter(n))
        row = dict(frame=n)
        cc = Vector(pos)
        transforms = [(ob.name,ob.matrix_world.inverted()) for ob in active]
        for name,(rig,pts) in actors.items():
            body = np.asarray(rig.matrix_world)
            xyz = np.einsum("ik,jk->ij",pts,body[:3,:3]) + body[:3,3] - np.asarray(pos)
            cam_local = np.einsum("ik,kj->ij",xyz,R)
            assert np.isfinite(cam_local).all()
            assert cam_local[:,2].max() < -2
            uv = uv0 + cam_local[:,:2]/(-cam_local[:,2:])*mm/(36.,-16.2)
            x0,y0 = uv.min(axis=0)
            x1,y1 = uv.max(axis=0)
            row[name] = [round(float(x),5) for x in (x0,y0,x1,y1)]
            assert min(x0,y0,1.-x1,1.-y1) > .025, (n,name,row[name])
            # Top-left timing tower, including the shadow of the full-opacity title.
            assert not np.any((uv[:,0]<.215)&(uv[:,1]<.20)), (n,name,'timing tower')
            sdata['hero_width' if name=='GPT-6.3' else 'rival_width'].append(float(x1-x0))
            for j,point in enumerate(anchors):
                target = rig.matrix_world @ Vector(point)
                for label,tree in static.items():
                    if ray_hit(tree,cc,target):
                        sdata['blocked'].append((n,name,j,label))
                for label,mat in transforms:
                    if ray_hit(extras[label],mat@cc,mat@target):
                        sdata['blocked'].append((n,name,j,label))
        sdata['frames'].append(row)
    for k in ('focal','shutter','pan','hero_width','rival_width'):
        sdata[k]=bounds(sdata[k])
    all_occluded.extend(sdata['blocked'])
    result['shots'][bank.name]=sdata
    print(bank.name, {k:v for k,v in sdata.items() if k!='frames'}, flush=True)

assert before == capture_camera()
target = out / ('baked-check.json' if baked else 'check.json')
target.write_text(json.dumps(result,ensure_ascii=False,indent=2))
assert not all_occluded, all_occluded
print('All spectator shots passed',target,flush=True)
