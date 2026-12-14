"""Independent readback of the uncut plate. No display, renderer or GPU required."""
import sys
sys.dont_write_bytecode = True

from collections import Counter
from math import atan2, pi, tau, hypot, cos, sin
from pathlib import Path
import hashlib
import math
import json

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import race
import route

OUT = ROOT/"build"/"pursuit-body"
SOURCE = ROOT/"build"/"final-lap.blend"
if not SOURCE.is_file():
    SOURCE = ROOT.parent/"AI大奖赛.blend"
PLATE = OUT/"race.blend"
STATIONS = ("LF","RF","LR","RR")
N = 1152
FPS = 24


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def open_scene(file):
    assert bpy.ops.wm.open_mainfile(filepath=str(file.resolve()),load_ui=False,use_scripts=False) == {"FINISHED"}
    return bpy.context.scene


def signed(a):
    return (a+pi)%tau-pi


def source_geometry(scene):
    """Check the underlying vertex streams, topology, applied materials and FX attributes."""
    out,meshes = {},{}
    car_names = tuple(c["name"]+" | " for c in race.CARS)
    for ob in scene.objects:
        if ob.type != "MESH":
            continue
        if not ob.name.startswith((*car_names,"Spray | ","Ti | ","NGP | ","Reservoir peaks ",
                                   "Cypress horizon","Floodplain")):
            continue
        m = ob.data
        if m not in meshes:
            h = hashlib.sha256()
            def field(items,prop,columns,dtype):
                data = np.empty(len(items)*columns,dtype=dtype)
                items.foreach_get(prop,data)
                h.update(data.tobytes())
            field(m.vertices,"co",3,"<f4")
            field(m.loops,"vertex_index",1,"<i4")
            field(m.polygons,"material_index",1,"<i4")
            for k in ("weight","delay"):
                if k in m.attributes:
                    field(m.attributes[k].data,"value",1,"<f4")
            meshes[m] = h.hexdigest()
        out[ob.name] = (meshes[m],ob.parent.name if ob.parent else None,ob.pass_index,
                        [slot.material.name for slot in ob.material_slots])
    return out


def attachment(scene, source, original, report):
    assert (scene.frame_start,scene.frame_end,scene.render.fps,scene.render.fps_base) == (1,N,FPS,1.)
    assert not scene.use_preview_range and not scene.animation_data and not scene.timeline_markers
    assert scene.render.frame_map_old == scene.render.frame_map_new == 100
    assert not scene.camera.animation_data and not scene.camera.data.animation_data
    assert scene.camera.name == "Director" and not scene.camera.constraints
    assert abs(scene.render.motion_blur_shutter-.32)<1e-6
    assert not bpy.data.libraries and not bpy.data.texts and not bpy.utils.blend_paths(packed=False)
    assert not bpy.data.shape_keys and not scene.sequence_editor
    assert all(x.startswith("//packed/") and ".." not in x for x in bpy.utils.blend_paths(packed=True))
    assert len(bpy.data.images) == 3 and len(bpy.data.scenes) == 1
    for im in bpy.data.images:
        assert im.packed_file and im.filepath_raw == "//packed/"+im.name
        assert im.packed_files[0].filepath == im.filepath_raw
        assert hashlib.sha256(im.packed_file.data).hexdigest() == original[im.name]
    assert len(scene.objects) == 305
    mesh = source_geometry(scene)
    assert len(mesh) == 266 and source == mesh, sorted(set(source)^set(mesh))
    assert {o.name for o in scene.objects if o.type=="MESH"} == set(mesh)
    assert len([ob for ob in scene.objects if ob.type=="LIGHT"]) == 25
    lamps = [ob.name for ob in scene.objects if ob.type=="LIGHT"]
    assert all(n.startswith(("Last light","Overcast","Trackside softbox","Pursuit | bounce")) for n in lamps)
    assert len([n for n in mesh if n.startswith("NGP | 12 | Spectators")]) == 13
    assert len([n for n in mesh if n.startswith("NGP | 10 | Terrace")]) == 4
    assert len([n for n in mesh if n.startswith("NGP | 11 | Canopy")]) == 4
    assert scene.world.name == "Copper & ice | Belfast Sunset" and scene.world.use_nodes
    assert scene.use_nodes and any(n.type=="GLARE" for n in scene.node_tree.nodes)
    paths, curve_count, keys = Counter(),0,0
    for action in bpy.data.actions:
        assert action.users and len(action.slots)==1
        for c in action.fcurves:
            count = len(c.keyframe_points)
            xy = np.empty((count,2),dtype="<f4")
            c.keyframe_points.foreach_get("co",xy.ravel())
            assert np.isfinite(xy).all()
            if count==4613:
                assert np.array_equal(xy[:,0],np.arange(4613)*.25)
            else:
                assert list(xy[:,0]) in ([0.,11.,27.,49.],[0.,49.])
                assert all(p.interpolation=="CONSTANT" for p in c.keyframe_points)
            paths[count]+=1
            curve_count+=1
            keys+=count
    assert len(bpy.data.actions)==146 and paths[2]==36 and paths[4]==5
    report["inventory"] = dict(meshes=len(mesh),allSourceMeshHashesEqual=True,objects=len(scene.objects),
                               actions=len(bpy.data.actions),curves=curve_count,totalKeys=keys,
                               curveLengths=dict(paths),noCuts=True,lights=len(lamps),externalLinks=0,
                               packedImages=list(original),packedBytes=sum(i.packed_file.size for i in bpy.data.images))


def find_hazards(sc):
    """Measure overhead clearance against the actual retained bridge geometry."""
    hazards = []
    for name,lower,upper,step in [
        ("NGP | 06 | Timing 12",11.,16.,.025),
        ("NGP | 06 | Timing 500",499.,504.,.025),
        ("NGP | 06 | Timing 2112",2111.,2116.,.025),
        ("NGP | 08 | Kinetic light viaduct",1229.,1331.,.0625)]:
        ob = sc.objects[name]
        geo = ob.data
        tree = BVHTree.FromPolygons([ob.matrix_world@v.co for v in geo.vertices],
                                    [p.vertices[:] for p in geo.polygons])
        hits = []
        for x in (-7.5,-4.13,-2.,0.,2.,4.13,7.5):
            for s in np.arange(lower,upper,step):
                loc = route.road(s,x,.01)
                p,_,_,d = tree.ray_cast(loc,(0.,0.,1.),20.)
                if d is not None:
                    hits.append((p.z,float(s),x))
        assert hits
        a,b = min(v[1] for v in hits),max(v[1] for v in hits)
        frm = np.arange(1,N+1)
        marker = [race.leader(8+(n-1.)/24.) for n in frm]
        rows = [[round(float(np.interp(m+off,marker,frm)),2) for m in (a,b)]
                for off in (0,2700.) if b+off<=marker[-1]]
        hazards.append(dict(name=name,stationRangeMeters=[round(a,3),round(b,3)],
                            minZAtSampledOffsets=round(min(hits)[0],4),
                            centerlineMinZ=min((round(v[0],4) for v in hits if v[2]==0.),default=None),
                            heroCenterFrameWindows=rows))
    return hazards


def tangent(i,t):
    if t <= 10.12:
        return 0.
    ax,bx = race.coords(i,t-.012),race.coords(i,t+.012)
    if t<10.75:
        return race.ramp(t,10.12,10.75)*atan2(bx[1]-ax[1],bx[0]-ax[0])
    a,b=route.road(*ax),route.road(*bx)
    return atan2(b.x-a.x,b.y-a.y)


def group(sc,i):
    name=race.CARS[i]["name"]
    rig=sc.objects[name+" | chassis rig"]
    stations=[]
    envelopes=[]
    for k in STATIONS:
        prefix=name+" | "+k+" "
        rim,rotor,cal=[sc.objects[prefix+role] for role in ("slick","rotor","caliper")]
        assert rim.parent==rig and rotor.parent==rim and cal.parent==rig
        assert all(not ob.hide_render and ob.pass_index==i+1 for ob in (rim,cal,rotor))
        assert rotor.rotation_euler[:] == cal.rotation_euler[:2]+(0.,) == (0.,0.,0.)
        d=cal.animation_data.drivers[0]
        assert d.driver.type=="AVERAGE" and d.array_index==2
        tc=d.driver.variables[0].targets[0]
        assert tc.id==rim and tc.data_path=="rotation_euler[2]"
        assert abs(rim.location.z-rim["radius"])<.02
        assert all(v.cycles.motion_steps>=3 for v in (rim,rotor))
        stations.append((rim,rotor,cal,rim["radius"],rim.location.x))
        # At a given tilt, the lower tangent of each actual tread ring is
        # independent of the instantaneous tread phase. The tyre's finite
        # circumference segmentation adds at most 0.3 mm to this lower bound.
        rings={}
        for v in rim.data.vertices:
            x,y,z=v.co
            r=hypot(y,z)
            if r>=rim["radius"]-.01:
                rings[x]=max(r,rings.get(x,0.))
        assert len(rings)>=2
        envelopes.append(list(rings.items()))
    dims=[rig["front"],rig["rear"],rig["width"]*.5]
    return dict(root=rig,stations=stations,dims=dims,envelopes=envelopes,last=None)


def separation(a,b):
    # Conservative footprint of the entire car, not just the wheel centres.
    x,y,u,v,f,r,w=a
    X,Y,U,V,F,R,W=b
    dx=X+(F-R)*.5*U-x-(f-r)*.5*u
    dy=Y+(F-R)*.5*V-y-(f-r)*.5*v
    axis=(u*U+v*V)
    side=(u*V-v*U)
    return max(abs(dx*u+dy*v)-(f+r)*.5-(F+R)*.5*abs(axis)-W*abs(side),
               abs(dx*v-dy*u)-w-(F+R)*.5*abs(side)-W*abs(axis),
               abs(dx*U+dy*V)-(F+R)*.5-(f+r)*.5*abs(axis)-w*abs(side),
               abs(dx*V-dy*U)-W-(f+r)*.5*abs(side)-w*abs(axis))


def dynamics(sc,report):
    rigs=[group(sc,i) for i in range(13)]
    def nodes(mat):
        return bpy.data.materials[mat].node_tree.nodes
    start_lights=[nodes("NGP | Lights "+str(i+1))["Principled BSDF"].inputs["Emission Strength"] for i in range(5)]
    rain=nodes("63 GP | Rain light")["Principled BSDF"].inputs["Emission Strength"]
    endplate=nodes("63 GP | Paddock / endplate LED")["Principled BSDF"].inputs["Emission Strength"]
    heat=nodes("63 GP | Brake / M4 front under load")["M4 thermal load"].outputs[0]
    hot_rotors=[o.name for o in sc.objects if o.type=="MESH" and any(
                slot.material.name.endswith("M4 front under load") for slot in o.material_slots)]
    assert sorted(hot_rotors)==["MiniMax | LF rotor","MiniMax | RF rotor"]
    wakes=[(nodes(mat)["Clock"].outputs[0], nodes(mat)["Wake"].outputs[0]) for mat in ("Condensate","Spark | floor")]
    trails=[o for o in sc.objects if o.name.startswith(("Spray | ","Ti | "))]
    assert len(trails)==18 and sum(o.name.startswith("Spray | ") for o in trails)==13
    assert all("weight" in o.data.attributes and "delay" in o.data.attributes and o.parent for o in trails)
    bounce=[(sc.objects["Pursuit | bounce"+((".%03d"%j) if j else "")],data)
            for j,data in enumerate(((4.2,-3.2,4.),(-4.8,1.8,4.8),(.5,6.,5.5)))]
    checks=Counter()
    pos_err=aim_err=clock_err=ground_err=travel_err=axle_err=max_steer=max_step=0.
    closest=(1e6,None,None,None)
    contact_min,contact_max=1.,-1.
    light_changes={}
    lastlights=None
    passes=[None]*12
    history=[]
    for n in range(1,N+1):
        sc.frame_set(n)
        t=8.+(n-1)/24.
        state=tuple(round(l.default_value,4) for l in start_lights)
        lights=3 if n<11 else 4 if n<27 else 5 if n<49 else 0
        assert state==(13.5,)*lights+(0.,)*(5-lights), (n,state)
        if state!=lastlights:
            light_changes[n]=lights
            lastlights=state
        assert abs(rain.default_value-3.8)<1e-5 and abs(endplate.default_value-1.95)<1e-5
        for c,fade in wakes:
            clock_err=max(clock_err,abs(c.default_value-t))
            assert -.0001<=fade.default_value<=1.001
            if n<=49:
                assert abs(fade.default_value)<1e-6
        assert all(o.hide_render==(n<49) and o.hide_viewport==(n<49) for o in trails)
        # Blender does not evaluate world matrices of hidden objects on the grid.
        if n >= 49:
            assert all((o.matrix_world.translation-o.parent.matrix_world.translation).length<1.e-5 for o in trails), n
        if n<653 or n>=767:
            assert heat.default_value<1e-6
        sh,xh=race.coords(race.H,t)
        for ob,(dx,ds,z) in bounce:
            expect=route.road(sh+ds,xh+dx,z)
            assert (ob.location-expect).length<1.e-5
            aim=(route.road(sh,xh,.46)-ob.location).normalized()
            assert aim.dot(ob.rotation_quaternion@Vector((0.,0.,-1.)))>.99999
        boxes=[]
        for i,group_data in enumerate(rigs):
            o=group_data["root"]
            s,x=race.coords(i,t)
            target=route.road(s,x)
            actual=o.matrix_world.translation
            pos_err=max(pos_err,hypot(actual.x-target.x,actual.y-target.y))
            assert abs(x)+group_data["dims"][2]<8.12
            assert .001<actual.z<.007
            yaw=-o.rotation_euler.z
            aim_err=max(aim_err,abs(signed(yaw-tangent(i,t))))
            boxes.append((actual.x,actual.y,sin(yaw),cos(yaw),*group_data["dims"]))
            last=group_data["last"]
            if last:
                x0,y0,a0,s0,spin0=last
                assert s>=s0-1.e-8
                dist=hypot(actual.x-x0,actual.y-y0)
                dyaw=yaw-a0
                max_step=max(max_step,abs(dyaw))
            spins=[]
            for j,(rim,disc,cal,r,dx) in enumerate(group_data["stations"]):
                spin,_,turn=rim.rotation_euler
                max_steer=max(max_steer,abs(turn))
                assert abs(turn)<=.060001 and (j<2 or abs(turn)<1.e-7)
                assert abs(cal.rotation_euler.z-turn)<2.e-6 and abs(cal.rotation_euler.x)<1.e-7
                assert cal.animation_data.drivers[0].driver.is_valid
                assert (rim.location-cal.location).length<1.e-7
                m=rim.matrix_world
                axis=m.col[0].xyz
                assert (axis-cal.matrix_world.col[0].xyz).length<1.e-5
                assert (m.col[1].xyz-disc.matrix_world.col[1].xyz).length<1.e-5
                axle_err=max(axle_err,(m.translation-cal.matrix_world.translation).length,
                             (m.translation-disc.matrix_world.translation).length)
                ground_err=max(ground_err,abs(m.translation.z-r))
                radial=math.sqrt(1.-axis.z*axis.z)
                gap=m.translation.z+min(axis.z*dx0-r0*radial for dx0,r0 in group_data["envelopes"][j])
                contact_min=min(contact_min,gap)
                contact_max=max(contact_max,gap)
                if n<=49:
                    assert abs(spin)<1.e-6 and abs(turn)<1.e-6
                if last:
                    step=r*(spin0[j]-spin)
                    assert step>=-1.e-6
                    travel_err=max(travel_err,abs(step-(dist-dx*dyaw)))
                spins.append(spin)
                checks["rollingAndFixedAssemblies"]+=1
            group_data["last"]=(actual.x,actual.y,yaw,s,spins)
            checks["carPoses"]+=1
            if i<12 and passes[i] is None and sh>s+1.e-6:
                passes[i]=n
        for i in range(13):
            for j in range(i):
                if abs(boxes[i][0]-boxes[j][0])>8 or abs(boxes[i][1]-boxes[j][1])>8:
                    continue
                closest=min(closest,(separation(boxes[i],boxes[j]),n,i,j))
        history.append((n,t,sh,sh-race.coords(0,t)[0],race.coords(2,t)[0],
                        heat.default_value,wakes[0][1].default_value,wakes[1][1].default_value))
        if n%288==0:
            print("VERIFIED",n,"of",N,flush=True)
    print("ERROR BOUNDS",pos_err,aim_err,clock_err,ground_err,travel_err,axle_err,max_step,closest,flush=True)
    assert pos_err<.00005 and aim_err<.000005 and clock_err<.000003
    assert ground_err<.004 and axle_err<.00005 and travel_err<.003
    assert max_step<.13 and max_steer>.025 and closest[0]>0.
    for i,t in enumerate(race.PASS):
        expected=math.floor(1.+(t-8)*24.+1.e-8)+1
        assert passes[i]==expected,(i,t,expected,passes[i])
    hist=np.array(history)
    assert abs(hist[1032,3])<1.e-8 and hist[1031,3]<0<hist[1033,3]
    assert abs(hist[1128,2]+rigs[-1]["dims"][0]-route.LENGTH)<.00001
    assert np.min(np.diff(hist[1128:,2]))>3.5
    peak=int(np.argmax(hist[:,5]))+1
    assert 708<=peak<=710 and 1.07<hist[:,5].max()<1.09
    assert hist[684,5]<hist[696,5]<hist[708,5] and hist[708,5]>hist[726,5]>hist[745,5]
    speed=np.gradient(hist[:,4])*24*3.6
    assert speed[684]>speed[708]>speed[726]
    assert hist[:,6].max()>.99 and hist[:,7].max()>.99 and hist[-1,6]>.82
    assert contact_min>=-.00005 and contact_max<.0005,(contact_min,contact_max)
    report["checks"]=dict(checks)
    report["treadEnvelopeGapMeters"]=[contact_min,contact_max]
    report["maxError"]=dict(planarMeters=pos_err, headingRad=aim_err, effectClockSeconds=clock_err,
                            hubCoincidenceMeters=axle_err, contactHeightMeters=ground_err,
                            rollingArcMinusChordMeters=travel_err, angularStepRad=max_step)
    report["closestBoxes"]=dict(gapMeters=closest[0],frame=closest[1],
        cars=[race.CARS[i]["name"] for i in closest[2:]])
    report["lightChanges"]=light_changes
    report["overtakes"]={race.CARS[i]["name"]:passes[i] for i in reversed(range(12))}
    report["finish"]=dict(levelFrame=1033, leadFrame=1034, finishFrame=1129, finalStation=float(hist[-1,2]),
                          lastSecondSpeedMinKph=float(np.min(np.diff(hist[1128:,2]))*24*3.6))
    report["brakes"]=dict(heating=hot_rotors,peakFrame=peak,peakLoad=float(hist[:,5].max()),
                         entryAndExitKph=[float(speed[684]),float(speed[726])])
    report["effects"]=dict(sprayCars=13,sparkCars=5, rainLightStrength=rain.default_value,
                           endplateStrength=endplate.default_value,finalClock=float(wakes[0][0].default_value))


def subframe_support(sc):
    """Sample the original rig at prospective 60 fps exposure centres without retiming it."""
    errors=[]
    for i,spec in enumerate(race.CARS):
        o=sc.objects[spec["name"]+" | chassis rig"]
        action=o.animation_data.action
        xy=[action.fcurves.find("location",index=k) for k in (0,1)]
        for n in range(2880):
            p=route.road(*race.coords(i,8+n/60))
            f=1+n*.4
            errors.append(hypot(xy[0].evaluate(f)-p.x,xy[1].evaluate(f)-p.y))
    assert max(errors)<.002, max(errors)
    return dict(probedAtHz=60,poses=len(errors),maxPlanarInterpolationErrorMeters=max(errors),
                maxFrameCoordinate=1+2879*.4,availableToFrame=1153)


def main():
    before=digest(SOURCE)
    src=open_scene(SOURCE)
    original=source_geometry(src)
    packed={i.name:hashlib.sha256(i.packed_file.data).hexdigest() for i in bpy.data.images}
    report={"plateSHA256":digest(PLATE),"sourceSHA256":before,"bytes":PLATE.stat().st_size}
    sc=open_scene(PLATE)
    attachment(sc,original,packed,report)
    report["overhead"]=find_hazards(sc)
    print("HAZARDS",report["overhead"],flush=True)
    dynamics(sc,report)
    report["subframeReadback"]=subframe_support(sc)
    assert before==digest(SOURCE)
    (OUT/"verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    print("VERIFIED",report["checks"],report["finish"],flush=True)


if __name__=="__main__":
    main()
