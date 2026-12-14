"""CPU visibility audit of the 48-second physical-clock pursuit at 24 or 60 Hz.

Run from Pole63R2 with
  nice -n 16 build/Blender.app/Contents/MacOS/Blender -b --factory-startup
    -noaudio -t 3 --python-exit-code 1 -P tests/pursuit_sight.py --
    [build/pursuit.blend] [--mode quick|full] [--alignment-px .5] [--strict]

For the 60 Hz master, pass build/pursuit-hfr.blend instead. The default
pass window spans half a second on either side, inclusive. Both modes sample
every image. Quick mode uses conservative object boxes.
Full mode projects all chassis and tyre vertices, checks other cars for
occlusion, and repeats the framing and static visibility tests at shutter
open and close. Static flight clearance is checked between all position keys.
No scene is rendered, saved or re-keyed.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
from pathlib import Path
import json
import math
import time
from itertools import product

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from race import H, CARS, PASS, coords
from route import road, angle
from pursuit_obstacles import Environment, trace, candidate_trees

START = 8.
OUT = ROOT/'build/pursuit-visibility'
OUT.mkdir(exist_ok=True,parents=True)
parser = argparse.ArgumentParser()
parser.add_argument('source',nargs='?',type=Path,default=ROOT/'build/pursuit.blend')
parser.add_argument('--mode',choices=('full','quick'),default='full')
parser.add_argument('--window',type=int,help='Frames either side of the pass, default 0.5 seconds')
parser.add_argument('--alignment-px',type=float,help='Optional pass tolerance for the projected wing centres')
parser.add_argument('--strict',action='store_true',help='Fail after writing diagnostics on actual defects')
opts = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
FULL = opts.mode == 'full'
source = opts.source.resolve()
start = time.monotonic()
with source.open('rb') as stream:
    scene_sha256 = hashlib.file_digest(stream,'sha256').hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
sc = bpy.context.scene
sc.cycles.device = 'CPU'
cam = sc.camera
cameras = [ob.name for ob in sc.objects if ob.type=='CAMERA']
cd = cam.data
FPS = int(sc.render.fps)
assert FPS in (24,60), FPS
LAST = FPS*48
if opts.window is None:
    opts.window = FPS//2
assert 0 <= opts.window <= 2*FPS
def frame_at(t):
    return 1.+(t-START)*FPS

def as_frame(t):
    return int(math.floor(frame_at(t)+.5))

LAUNCH, LEVEL, FINISH = map(as_frame,(10.,51.,55.))
assert (sc.frame_start,sc.frame_end,sc.render.fps,sc.render.fps_base)==(1,LAST,FPS,1.)
assert sc.render.frame_map_old == sc.render.frame_map_new
assert cd.type=='PERSP' and cd.sensor_fit in ('AUTO','HORIZONTAL')
assert not cam.parent and not cam.constraints and cam.rotation_mode=='QUATERNION'
assert all(m.camera in (None,cam) for m in sc.timeline_markers)
assert not sc.render.use_border
W = sc.render.resolution_x*sc.render.resolution_percentage//100
Y = sc.render.resolution_y*sc.render.resolution_percentage//100
ASPECT = Y*sc.render.pixel_aspect_y/(W*sc.render.pixel_aspect_x)
assert ASPECT < 1.
DIMS = np.array((W,Y))
SW = float(cd.sensor_width)
ENV = Environment(sc,bpy.context.evaluated_depsgraph_get())
assert any('Timing 12' in ob.name for ob in ENV.track)
assert any('Kinetic light viaduct' in ob.name for ob in ENV.track)


def curves(ob,path):
    ad = ob.animation_data
    if ad is None or not ad.action:
        return {}
    return {c.array_index:c for c in ad.action.fcurves if c.data_path == path}


def scalar(ob,path):
    fc = curves(ob,path).get(0)
    fallback = float(ob.path_resolve(path))
    return fc.evaluate if fc else lambda n:fallback


def sample(ch,n):
    return tuple(ch[i].evaluate(n) for i in range(len(ch)))


def frame_time(n):
    return START + (n-1.)/FPS


def mesh(obj):
    data = np.empty(len(obj.data.vertices)*3,dtype=np.float32)
    obj.data.vertices.foreach_get('co',data)
    return data.reshape(-1,3)


def box(verts):
    return np.array(list(product(*zip(verts.min(axis=0),verts.max(axis=0)))),dtype=np.float32)


def transformed(pts,rotation,translation):
    return np.einsum('ij,kj->ki',np.asarray(rotation,dtype=np.float32),pts) + np.asarray(
        translation,dtype=np.float32)


def projection_bounds(pts,rot,offset):
    xyz = transformed(pts,rot,offset)
    depth = -xyz[:,2]
    if depth.min() < .001:
        return np.array([-100.,-100.,100.,100.]),float(depth.min())
    uv = xyz[:,:2]/depth[:,None]
    return np.array([uv[:,0].min(),uv[:,1].min(),uv[:,0].max(),uv[:,1].max()]),float(depth.min())


def world(pose,pt):
    return pose[0]+pose[1]@Vector(pt)


LOC = curves(cam,'location')
ROT = curves(cam,'rotation_quaternion')
assert len(LOC)==3 and len(ROT)==4
assert all(k.interpolation=='LINEAR' for channel in LOC.values() for k in channel.keyframe_points)
LENS = scalar(cd,'lens')
SHIFT_X,SHIFT_Y = scalar(cd,'shift_x'),scalar(cd,'shift_y')
CLIP = scalar(cd,'clip_start')
EXPOSURE = scalar(sc,'render.motion_blur_shutter')


def camera(n):
    return (Vector(sample(LOC,n)),Quaternion(sample(ROT,n)).normalized(),
            LENS(n),SHIFT_X(n),SHIFT_Y(n),CLIP(n))


def samples(n):
    if not FULL or not sc.render.use_motion_blur:
        return [n]
    fraction = {'START':0., 'CENTER':.5, 'END':1.}[sc.render.motion_blur_position]
    span = EXPOSURE(n)
    return list(dict.fromkeys([n,n-fraction*span,n+(1-fraction)*span]))


PASS_CENTRES = [frame_at(t) for t in PASS]
PASS_FRAMES = [int(math.floor(n+.5)) for n in PASS_CENTRES]
KEY = ('nose','centre','tail','left front','right front','left rear','right rear',
       'intake','wing left','wing right','rear left','rear right','number')


class Body:
    def __init__(self, spec):
        tag = spec['name']+' | '
        self.name = spec['name']
        self.code = spec['number']
        rig = sc.objects[tag+'chassis rig']
        assert rig.parent is None and not rig.constraints and rig.rotation_mode=='XYZ'
        self.rig = rig
        self.origin = curves(rig,'location')
        self.attitude = curves(rig,'rotation_euler')
        self.fixed = []
        self.wheels = []
        self.hull = []
        body = sc.objects[tag+'body and aero']
        basis = mesh(body)
        nose = basis[basis[:,1]>basis[:,1].max()-.0004].mean(axis=0)
        self.nose = Vector((0.,float(basis[:,1].max()),float(nose[2])))
        tail = float(basis[:,1].min())
        for ob in rig.children:
            if ob.type!='MESH' or ob.hide_render or not ob.visible_camera:
                continue
            if 'radius' in ob or ob.name.endswith('caliper') or ob.name.startswith(('Spray | ','Ti | ')):
                continue
            assert not ob.constraints and not curves(ob,'location')
            local = ob.matrix_local
            pts = mesh(ob)
            self.fixed.append(transformed(pts,local.to_3x3(),local.translation))
        self.fixed = np.vstack(self.fixed)
        self.fixed_box = box(self.fixed)
        # Calipers and brake discs are included in the swept slick cylinders.
        centres = []
        for site in ('LF','RF','LR','RR'):
            ob = sc.objects[tag+site+' slick']
            wheel = mesh(ob)
            rr = max(float(ob['radius']),float(np.linalg.norm(wheel[:,1:],axis=1).max()))
            ww = float(np.abs(wheel[:,0]).max())
            x,y,z = ob.location
            centres.append((x,y,z))
            locus = curves(ob,'location').get(2)
            self.wheels.append((wheel,curves(ob,'rotation_euler'),x,y,z,locus,ww,rr))
        self.anchors = [Vector((0.,self.nose.y,.125)),Vector((0.,0.,.52)),Vector((0.,tail+.22,.74)),
                        *map(Vector,centres),Vector((0.,-.41,float(basis[:,2].max())-.08)),
                        Vector((-.81,self.nose.y-.06,.14)),Vector((.81,self.nose.y-.06,.14)),
                        Vector((-.73,tail+.24,.74)),Vector((.73,tail+.24,.74)),
                        Vector((0.,1.25,.41))]
        # A single sphere is the fast test. Slices form a much tighter cover.
        conservative = np.vstack([self.fixed_box]+[
            np.array(list(product((x-w-.055,x+w+.055),(y-r-.04,y+r+.04),(-.05,2*r+.06))))
            for _,_,x,y,_,_,w,r in self.wheels])
        self.bbox = box(conservative)
        self.spheres = []
        lo,hi = self.bbox.min(axis=0),self.bbox.max(axis=0)
        for count in (1,6,12):
            half = (hi-lo)*.5
            half[1] /= count
            radius = float(np.linalg.norm(half))+.01
            self.spheres.append([(Vector(((lo[0]+hi[0])*.5,lo[1]+(2*j+1)*half[1],
                                         (lo[2]+hi[2])*.5)),radius) for j in range(count)])
        # Dynamic line-of-sight checks are mesh based. The tyre support is
        # intentionally enlarged slightly to include the steering movement.
        if FULL:
            pts = [v.co.copy() for v in body.data.vertices]
            faces = [tuple(f.vertices) for f in body.data.polygons]
            for _,_,x,y,z,_,w,r in self.wheels:
                k = len(pts)
                pts.extend(Vector((x+a*(w+.025),y+(r+.015)*math.cos(i*math.pi/16),
                                   z+(r+.015)*math.sin(i*math.pi/16)))
                           for a in (-1,1) for i in range(32))
                faces.extend((k+j,k+(j+1)%32,k+32+(j+1)%32,k+32+j) for j in range(32))
                faces.extend([tuple(range(k+31,k-1,-1)),tuple(range(k+32,k+64))])
            self.hull = BVHTree.FromPolygons(pts,faces)

    def pose(self,n):
        return Vector(sample(self.origin,n)),Euler(sample(self.attitude,n),'XYZ').to_matrix()

    def bounds(self,pose,view,n):
        eye,q,lens,sx,sy,clip = view
        inv = q.inverted().to_matrix()
        M = inv@pose[1]
        delta = inv@(pose[0]-eye)
        projected,near = projection_bounds(self.fixed if FULL else self.bbox,M,delta)
        if FULL:
            for wheel,spin,x,y,z,fc,_,_ in self.wheels:
                R = Euler(sample(spin,n),'XYZ').to_matrix()
                p = Vector((x,y,fc.evaluate(n) if fc else z))
                region,d = projection_bounds(wheel,M@R,M@p+delta)
                projected[:2] = np.minimum(projected[:2],region[:2])
                projected[2:] = np.maximum(projected[2:],region[2:])
                near = min(near,d)
        centre = np.array([.5-sx,.5+sy/ASPECT])
        scale = np.array([lens/SW,-lens/(SW*ASPECT)])
        lo = centre + projected[[0,3]]*scale
        hi = centre + projected[[2,1]]*scale
        sides = np.array([*lo,*(1.-hi)])
        ctr = inv@(world(pose,self.anchors[1])-eye)
        visible = centre-np.array(ctr[:2])/ctr.z*scale if ctr.z < 0 else np.array([-99.,-99.])
        edge = ('left','top','right','bottom')[int(sides.argmin())]
        return dict(box=[*lo,*hi],centre=list(visible),margin=float(sides.min()),
                    edge=edge,px=float((sides.reshape(2,2)*DIMS).min()),near=float(near-clip))

    def clear_cone(self,pose,eye):
        for spheres in self.spheres:
            if all(ENV.cone_clear(eye,world(pose,p),r) for p,r in spheres):
                return True
        return False

BODIES = [Body(c) for c in CARS]


def start_sequence():
    # The material curves are discrete in the physical-clock scene.
    lamps = []
    for j in range(1,6):
        tree = bpy.data.materials['NGP | Lights '+str(j)].node_tree
        socket = tree.nodes['Principled BSDF'].inputs['Emission Strength']
        lamps.append(scalar(tree,socket.path_from_id('default_value')))
    history = []
    for n in range(1,LAST+1):
        active = [i+1 for i,light in enumerate(lamps) if light(n) > .001]
        if not history or history[-1]['lamps']!=active:
            history.append(dict(frame=n,lamps=active))
    return history


lights = start_sequence()

keys = sorted({float(k.co.x) for fc in LOC.values() for k in fc.keyframe_points
               if 0. <= k.co.x <= LAST+1} | set(range(LAST+2)))
assert all(fc.range()[0] <= 0. and fc.range()[1] >= LAST+1 for fc in LOC.values())
route_check,nodes = ENV.path([(f,camera(f)[0]) for f in keys],.005 if FULL else .03)
DISTANCES = {f:(d,ob) for f,_,d,ob in nodes}
print('PATH',route_check,flush=True)
print('RIG',[(b.code,len(b.fixed),len(b.wheels)) for b in BODIES],flush=True)


def make_mist(body):
    obj = sc.objects.get('Spray | '+body.name)
    if obj is None:
        return None
    local = obj.matrix_local
    data = transformed(mesh(obj),local.to_3x3(),local.translation)
    low,high = data.min(axis=0),data.max(axis=0)
    tree = BVHTree.FromPolygons(data.tolist(),[tuple(poly.vertices) for poly in obj.data.polygons])
    return (tree,scalar(obj,'hide_render'),Vector(low),Vector(high))


MIST = [make_mist(b) for b in BODIES] if FULL else []
mist_distance = []
mist_boxes = []
vehicle_distance = []
static_hits, other_hits, wake_lines, uncertified = [],[],[],[]
margins, margins_px, errors = [],[],[]
ray_count = 0
clock_error = []
frames = []


def near_moving(n,eye,positions):
    """Distances to actual spray triangles, independently of material phase."""
    if not FULL:
        return
    for j,(pos,rot) in enumerate(positions):
        frame = BODIES[j]
        inv_eye = rot.transposed()@(eye-pos)
        if inv_eye.length <= 32.:
            dist = frame.hull.find_nearest(inv_eye)[3]
            if dist is not None:
                vehicle_distance.append((dist,n,frame.code))
        if MIST[j] is None:
            continue
        tree,hidden,low,high = MIST[j]
        if hidden(n) > .5:
            continue
        if all(l < x < h for x,l,h in zip(inv_eye,low,high)):
            mist_boxes.append((n,frame.code))
        if inv_eye.length > 45.:
            continue
        dist = tree.find_nearest(inv_eye)[3]
        if dist is not None:
            mist_distance.append((dist,n,frame.code))


def interval_guards():
    """Conservative all-time bounds around every rigid plume and chassis.

    On a span with translational and Euler keys linear, the length of the
    camera path in car space is bounded by the relative translation plus the
    sum of absolute Euler changes times the largest source distance. Every
    distance to a static local box is 1-Lipschitz on that path. A positive
    lower bound certifies non-entry even between shutter samples.
    """
    if not FULL:
        return None
    def knot_times(channel):
        points = channel.keyframe_points
        times = np.empty(len(points)*2,dtype=np.float32)
        points.foreach_get('co',times)
        return times[::2]

    def outside(point,lo,hi):
        d2=0.
        for x,a,b in zip(point,lo,hi):
            d2 += max(a-x,0.,x-b)**2
        return math.sqrt(d2)

    results = []
    all_keys = np.asarray(keys)
    for b,mist in zip(BODIES,MIST):
        motion = [*b.origin.values(),*b.attitude.values()]
        valid = all(k.interpolation=='LINEAR' for fc in motion for k in fc.keyframe_points)
        if not valid:
            results.append(dict(number=b.code,reason='Nonlinear rig keys'))
            continue
        time_keys = [knot_times(fc) for fc in motion]
        knots = np.unique(np.concatenate([*time_keys,all_keys]))
        knots = [float(k) for k in knots if 0.<=k<=LAST+1]
        tracks = [('vehicle',Vector(b.bbox.min(axis=0)),Vector(b.bbox.max(axis=0)))]
        if mist:
            tracks.append(('spray',mist[2],mist[3]))
        previous = None
        intervals = {kind:(1.e9, -1., -1.) for kind,lo,hi in tracks}
        for n in knots:
            p = Vector(sample(LOC,n))-Vector(sample(b.origin,n))
            angles = Vector(sample(b.attitude,n))
            local = Euler(angles,'XYZ').to_matrix().transposed()@p
            clearance = [(kind,outside(local,lo,hi)) for kind,lo,hi in tracks]
            if previous:
                last,point,att,ds = previous
                motion_length = (p-point).length + max(p.length,point.length)*sum(abs(v) for v in angles-att)
                for (kind,a),(_,d) in zip(ds,clearance):
                    if kind=='spray' and n<LAUNCH:
                        continue
                    lower = max(0.,.5*(a+d-motion_length)-.00075)
                    intervals[kind] = min(intervals[kind], (lower,last,n))
            previous = (n,p,angles,clearance)
        results.append(dict(number=b.code,intervals=len(knots)-1,**intervals))
    return results


guards = interval_guards()


def candidates(eye,target,positions,index,radius):
    """Reject distant cars before an exact ray test in each local coordinate frame."""
    segment = target-eye
    length = segment.length
    direction = segment.normalized()
    out = []
    for j,(p,rot) in enumerate(positions):
        if j==index:
            continue
        centre = p+Vector((0.,0.,.52))
        rel = centre-eye
        along = rel.dot(direction)
        if along < -radius or along > length+radius or (rel-along*direction).length > radius:
            continue
        inv = rot.transposed()
        out.append((j,inv@(eye-p),inv))
    return out


def inspect(index,n,view,positions,central):
    global ray_count
    body = BODIES[index]
    eye = view[0]
    pose = positions[index]
    car_centre = world(pose,body.anchors[1])
    rect = body.bounds(pose,view,n)
    margins.append((rect['margin'],n,body.code,rect['edge']))
    margins_px.append((rect['px'],n,body.code))
    if min(rect['margin'],rect['near']) <= 0.:
        errors.append((n,body.code,rect['margin'],rect['edge'],rect['near']))
    ok = body.clear_cone(pose,eye)
    if not ok:
        uncertified.append((n,body.code))
    static = candidate_trees(ENV.all,eye,car_centre,3.8)
    blockers = candidates(eye,car_centre,positions,index,7.) if FULL else []
    haze = candidates(eye,car_centre,positions,index,18.) if FULL and central else []
    inv = pose[1].transposed()
    local_eye = inv@(eye-pose[0])
    for name,mark in zip(KEY,body.anchors):
        destination = world(pose,mark)
        hit = trace(static,eye,destination)
        ray_count += 1
        if hit:
            static_hits.append((n,body.code,name,hit.name,hit.distance))
        if not (blockers or haze):
            continue
        v = destination-eye
        distance = v.length-.02
        unit = v.normalized()
        own = body.hull.ray_cast(local_eye,inv@unit,distance)[3]
        if own is not None:
            distance = min(distance,own)
        for j,loc,mat in blockers:
            touch = BODIES[j].hull.ray_cast(loc,mat@unit,distance)[3]
            if touch is not None:
                other_hits.append((n,body.code,name,BODIES[j].code,touch))
        if name in ('centre','nose','number','intake','tail'):
            for j,loc,mat in haze:
                if not MIST[j] or MIST[j][1](n)>.5:
                    continue
                touch = MIST[j][0].ray_cast(loc,mat@unit,distance)[3]
                if touch is not None:
                    wake_lines.append((n,body.code,name,BODIES[j].code,touch))
    return rect


for n in range(0,LAST+2):
    t = frame_time(n)
    hero_s,hero_x = coords(H,t)
    indices = [H]+[i for i,mid in enumerate(PASS_FRAMES) if abs(n-mid)<=opts.window]
    primary = None
    for f in samples(n) if 1 <= n <= LAST else [n]:
        view = camera(f)
        eye,q,lens,sx,sy,near = view
        poses = [b.pose(f) for b in BODIES]
        near_moving(f,eye,poses)
        if f==n:
            for i,(location,rot) in enumerate(poses):
                ref = road(*coords(i,t))
                clock_error.append((math.hypot(location.x-ref.x,location.y-ref.y),n,BODIES[i].code))
            route_angle = angle(hero_s)
            dr = eye-poses[H][0]
            longitudinal = dr.x*math.sin(route_angle)+dr.y*math.cos(route_angle)
            lateral = dr.x*math.cos(route_angle)-dr.y*math.sin(route_angle)
            floor,structure = DISTANCES[n]
            primary = dict(frame=n,time=t,s=hero_s,x=hero_x,eye=list(eye),q=list(q),mm=lens,shift_x=sx,shift_y=sy,
                           shutter=EXPOSURE(f),clearance=floor.distance,closest=floor.name,
                           obstacle=structure.name,space=structure.distance,
                           azimuth=math.atan2(lateral,-longitudinal),
                           nose=list(world(poses[H],BODIES[H].nose)),cars={})
        for i in indices:
            box_on_film = inspect(i,f,view,poses,f==n)
            if f==n:
                primary['cars'][BODIES[i].code]=box_on_film
    frames.append(primary)
    if n%(FPS*8)==0:
        print('VIEW',n,'clip',len(errors),'static',len(static_hits),'dynamic',len(other_hits),
              'spray',len(mist_boxes),'time',round(time.monotonic()-start,2),flush=True)
print('RAYS',ray_count,'static',len(static_hits),'other',len(other_hits),'uncertain',len(uncertified),flush=True)
print('MARGINS',min(margins),min(margins_px),'time error',max(clock_error),flush=True)
print('NEAR',min(mist_distance,default=None),min(vehicle_distance,default=None),'boxes',mist_boxes[:4],flush=True)
print('PASS',[(n,frames[n]['nose'][1])for n in (FINISH-1,FINISH,FINISH+1)],flush=True)


WING = Vector((0.,2.948,.125))


def duel_reference(n):
    """Use actual frame matrices and cross-check the measured wing against Blender."""
    sc.frame_set(n)
    assert sc.camera == cam
    camera_eye = cam.matrix_world.translation
    Q = cam.matrix_world.to_quaternion().inverted()
    lens, sx, sy = cd.lens, cd.shift_x, cd.shift_y
    def px(v):
        p = Q@(v-camera_eye)
        return np.array([(.5-sx-p.x*lens/(p.z*SW))*W,
                         (.5+sy/ASPECT+p.y*lens/(p.z*SW*ASPECT))*Y])
    spans, native = [], []
    for i in (H,0):
        M = BODIES[i].rig.matrix_world
        marks = (Vector((0.,0.,.071)),Vector((0.,1.762,.34)),WING,BODIES[i].nose)
        points = np.array([px(M@v) for v in marks])
        uv = world_to_camera_view(sc,cam,M@WING)
        reference = np.array([W*uv.x,Y*(1.-uv.y)])
        assert np.abs(points[2]-reference).max() < .12, (n,i,points[2],reference)
        spans.append(points)
        native.append(reference)
    delta = spans[0]-spans[1]
    return dict(frame=n,station_m=coords(H,frame_time(n))[0]-coords(0,frame_time(n))[0],
                centre=delta[0].tolist(),hub=delta[1].tolist(),nose=delta[2].tolist(),
                wing_63=spans[0][2].tolist(),wing_52=spans[1][2].tolist(),
                blender_px=(native[0]-native[1]).tolist(),lowest_edge=delta[3].tolist())


def frame_groups(items):
    if not items:
        return []
    ordered = sorted({int(round(item[0])) for item in items})
    groups = []
    for n in ordered:
        if not groups or n!=groups[-1][-1]+1:
            groups.append([n])
        else:
            groups[-1].append(n)
    return [[seg[0],seg[-1]] for seg in groups]


def extrema(seq):
    return dict(low=min(seq),high=max(seq))


def limits(code,lo,hi):
    row = [f for f in frames[lo:hi+1] if code in f['cars']]
    return dict(coverage=len(row),
                margin=min((f['cars'][code]['margin'],f['frame'],f['cars'][code]['edge']) for f in row),
                edge_px=min((f['cars'][code]['px'],f['frame']) for f in row))


def pass_summary(i):
    n = PASS_FRAMES[i]
    vehicle = BODIES[i]
    before = int(math.floor(PASS_CENTRES[i]+1.e-6))
    def station_delta(j):
        t = frame_time(j)
        return coords(H,t)[0]-coords(i,t)[0]
    return dict(name=vehicle.name,number=vehicle.code,level=PASS_CENTRES[i],nearest=n,
                first_ahead=before+1,delta=[station_delta(before),station_delta(before+1)],
                duel=limits(vehicle.code,n-opts.window,n+opts.window),
                side_by_side=limits(vehicle.code,n-min(FPS//4,opts.window),n+min(FPS//4,opts.window)),
                at_pass=frames[n]['cars'][vehicle.code])


duels = [pass_summary(i) for i in range(len(PASS)-1,-1,-1)]
sequence = frames[1:-1]
trajectory = np.array([row['eye'] for row in frames])
speed = np.linalg.norm(np.diff(trajectory,axis=0),axis=1)*FPS
accel = np.linalg.norm(np.diff(trajectory,n=2,axis=0),axis=1)*FPS*FPS
attitude = np.array([row['q'] for row in frames])
turn = np.degrees(2.*np.arccos(np.clip(np.abs((attitude[:-1]*attitude[1:]).sum(axis=1)),0.,1.)))
spin = np.degrees(np.unwrap([f['azimuth'] for f in frames]))
orbital_indices = [f['frame'] for f in sequence if 500. <= f['s'] <= 1110.]
orbital = dict(first=orbital_indices[0],last=orbital_indices[-1],
               start_deg=float(spin[orbital_indices[0]]),end_deg=float(spin[orbital_indices[-1]]),
               min_deg=float(spin[orbital_indices].min()),max_deg=float(spin[orbital_indices].max()))
orbital['sweep_deg'] = orbital['end_deg']-orbital['start_deg']
for n in range(orbital_indices[0],LAST+1):
    if spin[n]-orbital['start_deg'] >= 360:
        orbital.update(revolution_frame=n,revolution_s=frames[n]['s'])
        break
hero = BODIES[H].code
critical = [hit for hit in other_hits if hit[1]==hero and hit[2] in ('centre','intake','number')]
summary = dict(source=source.name,sha256=scene_sha256,cameras=cameras,camera=cam.name,
               mode=opts.mode,fps=FPS,launch=LAUNCH,lights=lights,level=LEVEL,finish=FINISH,
               trajectory=sc.get('trajectory_sha256',''),
               actual_frames=LAST,handles=[0,LAST+1],size=[W,Y],dual_window=opts.window,
               all_car_timing_max_error_m=max(clock_error),
               hero=limits(hero,1,LAST),duels=duels,
               tightest_margin=margins and min(margins),tightest_pixels=min(margins_px),
               z=extrema([(f['eye'][2],f['frame']) for f in sequence]),
               speed_m_s=extrema([(float(s),n+.5) for n,s in enumerate(speed)]),
               max_accel_m_s2=[float(accel.max()),int(accel.argmax())+1],
               max_turn_deg=[float(turn.max()),int(turn.argmax())+.5],
               orbit=orbital,flight=route_check,
               camera_to_vehicle_m=min(vehicle_distance,default=None),
               camera_to_spray_m=min(mist_distance,default=None),
               camera_to_rival_spray_m=min((v for v in mist_distance if v[2]!=hero),default=None),
               interval_bounds_m=guards,
               camera_inside_spray=mist_boxes,projected_spray_samples=len(wake_lines),
               spray_frame_spans=frame_groups(wake_lines),static_rays=ray_count,
               observations=len(margins),uncertified_cones=uncertified,
               outside=errors,static=static_hits,car_hits=other_hits,
               vehicle_frame_spans=frame_groups(other_hits),hero_critical=critical,
               last_pass=[duel_reference(n) for n in range(LEVEL-FPS//2,LEVEL+FPS//2+1)],
               finish_nose_y=[[n,frames[n]['nose'][1]] for n in (FINISH-1,FINISH,FINISH+1)],
               flight_zones=[])
for m,k in [(131,181),(336,378),(370,580),(601,658),(924,963),(1016,1068),(1120,1147)]:
    lo,hi = [as_frame(START+(v-1)/24) for v in (m,k)]
    section = frames[lo:hi+1]
    summary['flight_zones'].append(dict(first=lo,last=hi,
        closest=min((f['space'],f['frame'],f['obstacle']) for f in section)))
problems = []
trio = summary['last_pass'][FPS//2-1:FPS//2+2]
gap = [f['nose'][0] for f in trio]
print('WING',LEVEL,gap,flush=True)
summary['alignment'] = dict(local_wing=[0.,2.948,.125],frames=[f['frame'] for f in trio],
                            delta_px=gap,native_blender_delta_px=[f['blender_px'][0] for f in trio],
                            marker='63 minus 52, positive to screen right')
direction = 1. if gap[2]>0 else -1.
summary['alignment']['misordered'] = [item['frame'] for item in summary['last_pass']
    if item['frame'] != LEVEL and direction*item['nose'][0]*item['station_m'] <= 0]
if opts.alignment_px is not None:
    if (abs(gap[1]) > opts.alignment_px or gap[0]*gap[2]>=0 or
            summary['alignment']['misordered']):
        problems.append('wing alignment')
if FPS == 60 and cameras != [cam.name]:
    problems.append('multiple cameras')
if lights[-1] != dict(frame=LAUNCH,lamps=[]) or lights[-2]['lamps']!=[1,2,3,4,5]:
    problems.append('start lights')
for key,fail in [('static',static_hits),('collision',route_check['crossings']),('clipping',errors),
                 ('timing',max(clock_error)[0]>.002),('finish',abs(frames[FINISH]['nose'][1])>.015),
                 ('hero obscured',critical),('mist volume',mist_boxes),
                 ('rival obscured',any(code!=hero and key in ('centre','intake','number')
                                       for _,code,key,_,_ in other_hits)),
                 ('duel length',any(d['duel']['coverage']!=2*opts.window+1 for d in duels)),
                 ('pass',duels[-1]['nearest']!=LEVEL or duels[-1]['first_ahead']!=LEVEL+1)]:
    if fail:
        problems.append(key)
summary['problems'] = problems
summary['runtime_s'] = round(time.monotonic()-start,3)
def default(x):
    if isinstance(x,np.generic):
        return x.item()
    raise TypeError(type(x).__name__)
prefix = f'{source.stem}-{FPS}fps-{opts.mode}'
if (OUT/(prefix+'.json')).is_file():
    previous = json.loads((OUT/(prefix+'.json')).read_text())
    old_path_hash = previous.get('trajectory','')
    if old_path_hash and old_path_hash != summary['trajectory']:
        for suffix in ('.json','-frames.json'):
            backup = OUT/(prefix+'-'+old_path_hash[:12]+suffix)
            current = OUT/(prefix+suffix)
            if current.is_file() and not backup.exists():
                backup.write_bytes(current.read_bytes())
(OUT/(prefix+'.json')).write_text(json.dumps(summary,indent=2,ensure_ascii=False,allow_nan=False,default=default))
(OUT/(prefix+'-frames.json')).write_text(json.dumps(dict(frames=frames,wake=wake_lines),
                                        ensure_ascii=False,allow_nan=False,default=default))
print('HERO',summary['hero'],'ORBIT',orbital,flush=True)
for d in duels:
    print('DUEL',d['number'],d['level'],d['duel'],flush=True)
print('SOURCE',scene_sha256,'CAMERAS',cameras,'LIGHTS',lights,flush=True)
print('RESULT',prefix,problems,'sec',summary['runtime_s'],flush=True)
if opts.strict:
    assert not problems, problems
