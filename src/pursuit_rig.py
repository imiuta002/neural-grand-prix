"""Uncut 24 Hz race plate, eight seconds into the physical race. Blender 4.5.3.

Run from the project directory with
  build/Blender.app/Contents/MacOS/Blender -b -t 3 --factory-startup \
    --disable-autoexec --python-exit-code 96 -P src/pursuit_rig.py

Only scene elements from final-lap.blend are used. The source is never saved.
The shot camera, the editor's variable shutter and the old markers are removed.
No frame is rendered here.
"""
import sys
sys.dont_write_bytecode = True

from collections import Counter
from pathlib import Path
from math import atan2, cos, sin, hypot, sqrt, pi, tau
import hashlib
import json
import time

import bpy
import numpy as np
from mathutils import Euler, Vector


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "build" / "final-lap.blend"
if not SRC.is_file():
    SRC = ROOT.parent / "AI大奖赛.blend"
OUT = ROOT / "build" / "pursuit-body"
sys.path.insert(0, str(ROOT / "src"))
import race
import route

FPS, LAST, INITIAL, SUBDIV = 24, 1152, 8., 4
FRAMES = np.arange((LAST+1)*SUBDIV+1, dtype=np.float64)/SUBDIV
TIMES = INITIAL + (FRAMES-1.)/FPS
SITES = ("LF","RF","LR","RR")
EXTRAS = ("Strip | ", "Scrim | ", "Macro light | ", "Beads | ", "Hot | ", "Macro kit | ",
          "T1 | Front rail | ", "S bend | Upper deck | ")
BOUNCE = ((4.2,-3.2,4.), (-4.8,1.8,4.8), (.5,6.,5.5))
OUTPUT = OUT / "race.blend"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def channel(owner, path, index, values, frames=FRAMES, mode="LINEAR"):
    """Create the action on the ID block, including the Blender 4.5 action slot."""
    ad = owner.animation_data_create()
    if not ad.action:
        ad.action = bpy.data.actions.new("48s | " + owner.name)
    action = ad.action
    c = action.fcurves.new(data_path=path, index=index)
    n = len(frames)
    points = c.keyframe_points
    points.add(n)
    coords = np.empty((n,2), dtype=np.float32)
    coords[:,0], coords[:,1] = frames, values
    assert np.isfinite(coords).all() and np.all(np.diff(coords[:,0])>0)
    points.foreach_set("co", coords.ravel())
    enum = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items[mode].value
    points.foreach_set("interpolation", np.full(n,enum,dtype=np.int32))
    c.update()
    if ad.action_slot is None:
        ad.action_slot = action.slots[0]
    assert ad.action_slot is not None
    return c


def vector_keys(ob,path,values):
    for axis,data in enumerate(np.asarray(values).T):
        channel(ob,path,axis,data)


def prepare(sc):
    remove = [o for o in sc.objects if o.name.startswith(EXTRAS)]
    discarded = Counter(next(prefix for prefix in EXTRAS if o.name.startswith(prefix)) for o in remove)
    assert len(remove) == 89 and len(set(discarded)) == len(EXTRAS), discarded
    bpy.data.batch_remove(ids=remove)
    for collection in list(bpy.data.collections):
        if not collection.objects and not collection.children:
            bpy.data.collections.remove(collection)
    assert len(sc.objects) == 305
    sc.animation_data_clear()
    sc.timeline_markers.clear()
    if sc.sequence_editor:
        sc.sequence_editor_clear()
    for tag in ("edition","frame_rates","grid","last_pass","new_units"):
        if tag in sc:
            del sc[tag]
    sc["edition"] = "NEURAL GRAND PRIX / Pursuit / 48 s / 24 fps"
    sc["time_seconds"] = "8 + (frame - 1)/24"
    sc["grid"] = "F1 three lights | F11 four | F27 five | F49 out"
    sc["last_pass"] = "F1033 level | F1034 ahead | F1129 finish"
    sc.use_preview_range = False
    sc.frame_start, sc.frame_end, sc.frame_step = 1, LAST, 1
    sc.render.fps,sc.render.fps_base = FPS,1.
    sc.render.frame_map_old = sc.render.frame_map_new = 100
    sc.render.motion_blur_shutter = .32
    sc.render.use_motion_blur = True
    sc.render.filepath = "//frames/pursuit_"
    # A static version of the original camera is left for the next unit to key.
    camera = sc.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    camera.rotation_mode = "QUATERNION"
    camera.location = route.road(-113.,-5.,1.15)
    aim = route.road(-104.,-3.,.51)
    camera.rotation_quaternion = (aim-camera.location).to_track_quat("-Z","Y")
    camera.data.lens = 49.
    camera.data.shift_x = camera.data.shift_y = 0.
    camera.data.dof.focus_distance = (aim-camera.location).length
    camera.data.dof.aperture_fstop = 5.6
    return dict(discarded=dict(discarded), retained=len(sc.objects))


def unwrap(new, old):
    return old + (new-old+pi)%tau-pi


def bearing(i, t):
    """Actual tangent, without the victory-shot clock. Use double precision at the start."""
    if t <= 10.12:
        return 0.
    sa,xa = race.coords(i,t-.012)
    sb,xb = race.coords(i,t+.012)
    if t < 10.75:
        return race.ramp(t,10.12,10.75)*atan2(xb-xa,sb-sa) if sb > sa else 0.
    a,b = route.road(sa,xa),route.road(sb,xb)
    return atan2(b.x-a.x,b.y-a.y)


def vehicle(sc, i, spec, speeds):
    label = spec["name"]
    rig = sc.objects[label+" | chassis rig"]
    rig.animation_data_clear()
    assert rig.rotation_mode == "XYZ"
    parts = []
    for corner in SITES:
        prefix = label+" | "+corner+" "
        w, disc, cal = [sc.objects[prefix+role] for role in ("slick","rotor","caliper")]
        assert w.parent == cal.parent == rig and disc.parent == w
        w.animation_data_clear()
        assert w.rotation_mode == "XYZ" and cal.rotation_mode == "XYZ"
        assert cal.animation_data and not cal.animation_data.action
        driver = cal.animation_data.drivers[0]
        assert driver.array_index == 2 and driver.driver.variables[0].targets[0].id == w
        parts.append((w,cal,w.location.x,w.location.y,w["radius"],w["width"]*.5))
        w.cycles.motion_steps = disc.cycles.motion_steps = 3
    location,attitude = [],[]
    tracks = [[] for _ in SITES]
    travel = [0.]*4
    yaw,last = 0.,None
    for instant,(kmh,acceleration) in zip(TIMES,speeds):
        t = float(instant)
        s,x = race.coords(i,t)
        car = route.road(s,x)
        theta = unwrap(bearing(i,t),yaw)
        da = unwrap(bearing(i,t+.05),bearing(i,t-.05))-bearing(i,t-.05)
        vib = sin(137.*t+2*i)+sin(83.*t+4*i)
        ride = .004+.0013*vib*(.4+.6*min(1.,kmh/170.))
        pitch = .00085*vib + max(-.003,min(.003,.00048*acceleration))
        roll = max(-.013,min(.013,-da*.118))+.00035*vib
        rot = (pitch,roll,-theta)
        location.append((car.x,car.y,ride))
        attitude.append(rot)
        steer = max(-.06,min(.06,-da*.67))
        m = Euler(rot, "XYZ").to_matrix()
        dd = 0. if last is None else hypot(car.x-last.x, car.y-last.y)
        for j,(_,__,dx,dy,radius,half_width) in enumerate(parts):
            # Arc on the inside tyre is shorter by track offset times angle.
            # Use continuous angles, never the image-space spin modulo a turn.
            travel[j] += max(0.,dd-dx*(theta-yaw))
            turn = steer if j < 2 else 0.
            camber = m[2][0]*cos(turn)+m[2][1]*sin(turn)
            # Keep the crown on the road as the sprung body heaves and leans.
            # Raise the upright and its caliper together. The rotor inherits
            # its translation, steering and spin solely from the tyre.
            ground_z = (radius+.00049)*sqrt(max(0.,1.-camber*camber))+.69*half_width*abs(camber)
            height = (ground_z-ride-m[2][0]*dx-m[2][1]*dy)/m[2][2]
            tracks[j].append((-travel[j]/radius,turn,height))
        last,yaw = car,theta
    vector_keys(rig,"location",location)
    vector_keys(rig,"rotation_euler",attitude)
    for (w,cal,*_),track in zip(parts,tracks):
        spin,steer,z = np.array(track).T
        channel(w,"rotation_euler",0,spin)
        channel(w,"rotation_euler",1,0.)
        channel(w,"rotation_euler",2,steer)
        channel(w,"location",2,z)
        channel(cal,"location",2,z)
    print("RIG",label,"metres",[round(v,3) for v in travel],flush=True)
    return dict(name=label, distancesMeters=travel, start=location[SUBDIV], end=location[LAST*SUBDIV])


def reflectors(sc):
    """No switches from one car to another as the aircraft passes a rival."""
    for i,(dx,ds,z) in enumerate(BOUNCE):
        ob = sc.objects["Pursuit | bounce" + ((".%03d"%i) if i else "")]
        ob.animation_data_clear()
        ob.rotation_mode = "QUATERNION"
        xyz,quats = [],[]
        prev = None
        for instant in TIMES:
            s,x = race.coords(race.H,float(instant))
            pos = route.road(s+ds,x+dx,z)
            q = (route.road(s,x,.46)-pos).to_track_quat("-Z","Y")
            if prev is not None and q.dot(prev)<0:
                q.negate()
            xyz.append(tuple(pos))
            quats.append(tuple(q))
            prev = q
        vector_keys(ob,"location",xyz)
        vector_keys(ob,"rotation_quaternion",quats)


def effect_clocks(sc):
    """Read only the negative's sampling instants, never its variable playback clock."""
    from film import FRAMES as RELEASE
    release_times = np.array([fr.t for fr in RELEASE])
    assert np.min(np.diff(release_times)) >= 0.
    source_frames = np.interp(TIMES, release_times, np.arange(1,len(RELEASE)+1))
    meta = {}
    # Lights were switched on discrete 24 fps source frames, prior to the portraits.
    for j in range(1,6):
        tree = bpy.data.materials["NGP | Lights "+str(j)].node_tree
        orig = tree.animation_data.action.fcurves[0]
        marks = {0.:orig.evaluate(float(source_frames[0]))}
        for k in orig.keyframe_points:
            t = release_times[int(k.co.x)-1]
            n = round(1. + (t-INITIAL)*FPS)
            if n > 0:
                marks[n] = k.co.y
        assert list(marks) == [0,11,27,49]
        path = orig.data_path
        tree.animation_data_clear()
        channel(tree,path,0,list(marks.values()),list(marks),"CONSTANT")
    for mat in ("Condensate","Spark | floor","63 GP | Brake / M4 front under load"):
        nt = bpy.data.materials[mat].node_tree
        curves = nt.animation_data.action.fcurves
        queued = []
        for c in curves:
            p = c.data_path
            values = TIMES if '["Clock"]' in p else np.array([c.evaluate(float(f)) for f in source_frames])
            if "M4 thermal load" in p:
                meta["heat"] = [(round(float(1.+(release_times[int(pt.co.x)-1]-INITIAL)*FPS),5),
                                  round(float(pt.co.y),5)) for pt in c.keyframe_points if 1<pt.co.x<len(RELEASE)]
            queued.append((p,values))
        nt.animation_data_clear()
        for p,values in queued:
            channel(nt,p,0,values)
    for ob in sc.objects:
        if ob.name.startswith(("Spray | ","Ti | ")):
            ob.animation_data_clear()
            for path in ("hide_render","hide_viewport"):
                channel(ob,path,0,[1.,0.],[0.,49.],"CONSTANT")
    return meta


def pack():
    bundles = {}
    for im in bpy.data.images:
        assert im.packed_file and len(im.packed_files) == 1
        target = "//packed/"+Path(im.name).name
        im.filepath_raw = target
        im.packed_files[0].filepath = target
        bundles[im.name] = dict(bytes=im.packed_file.size, path=target,
                                sha256=hashlib.sha256(im.packed_file.data).hexdigest())
    assert not bpy.data.libraries and not bpy.utils.blend_paths(absolute=False,packed=False)
    return bundles


def main():
    tick = time.monotonic()
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.open_mainfile(filepath=str(SRC.resolve()),load_ui=False,use_scripts=False)
    sc = bpy.context.scene
    sc.frame_set(1)
    report = dict(source=SRC.name,sourceSHA256=sha(SRC), blender=bpy.app.version_string,
                  fps=FPS,startFrame=1,lastFrame=LAST,firstSecond=INITIAL,
                  lastSecond=float(TIMES[LAST*SUBDIV]), subdivisions=SUBDIV)
    report.update(prepare(sc))
    report.update(effect_clocks(sc))
    speeds = [(race.kph(float(t)),race.kph(float(t)+.1)-race.kph(float(t)-.1)) for t in TIMES]
    report["rigs"] = [vehicle(sc,i,spec,speeds) for i,spec in enumerate(race.CARS)]
    reflectors(sc)
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=True,do_recursive=True)
    report["images"] = pack()
    sc.frame_set(1)
    report["actions"] = len(bpy.data.actions)
    report["objects"] = dict(Counter(o.type for o in sc.objects))
    temp = OUT/"staging.blend"
    bpy.context.preferences.filepaths.save_version = 0
    assert bpy.ops.wm.save_as_mainfile(filepath=str(temp),relative_remap=False,compress=True,copy=True) == {"FINISHED"}
    temp.replace(OUTPUT)
    report["bytes"] = OUTPUT.stat().st_size
    report["sha256"] = sha(OUTPUT)
    report["seconds"] = round(time.monotonic()-tick,3)
    (OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    print("PURSUIT",report["objects"],report["actions"],"actions",report["bytes"],"bytes",
          report["seconds"],"seconds",flush=True)


if __name__ == "__main__":
    main()
