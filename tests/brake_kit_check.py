"""Offline regression for the rotating brakes and fixed calipers.

From the project directory:
  build/Blender.app/Contents/MacOS/Blender -b -t 4 --factory-startup \
      --disable-autoexec --python-exit-code 1 -P tests/brake_kit_check.py
An existing integrated blend may optionally follow '--'. No rendering or saving.
"""
from pathlib import Path
import bpy
import json
import sys
import math
import hashlib
from array import array
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"src"))
import brake_kit as kit
from race import CARS

def digest(action):
    h=hashlib.sha256()
    for fc in action.fcurves:
        h.update(f"{fc.data_path} {fc.array_index}".encode())
        for key in ("co","handle_left","handle_right"):
            verts=array('f',[0.])*(2*len(fc.keyframe_points))
            fc.keyframe_points.foreach_get(key,verts)
            h.update(verts.tobytes())
    return h.hexdigest()

def outer_footprint(o):
    # The sidewall, compounds and every printed glyph lie outside this radius.
    r=.169 if o.parent["era"]=="vintage" else .175 if o.parent["era"]=="classic" else .232
    cloud=sorted((x,y,z) for x,y,z in (v.co[:] for v in o.data.vertices)
                 if y*y+z*z>r*r)
    h=hashlib.sha256()
    h.update(array('f',(c for point in cloud for c in point)).tobytes())
    for m in o.data.materials:h.update(m.name.encode())
    return h.hexdigest()

def tree(mesh,angle=0.):
    R=Matrix.Rotation(angle,3,'X')
    return BVHTree.FromPolygons([R@v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons])

def exterior(wheel,cam,point,mesh_tree):
    local=wheel.matrix_world.inverted()
    a=local@cam; b=local@point
    v=b-a
    return mesh_tree.ray_cast(a,v.normalized(),max(0.,v.length-.0004))[0] is None

def diff(a,b):
    return max(abs(x-y) for r,s in zip(a,b) for x,y in zip(r,s))

def paths():
    return sorted(p for p in bpy.utils.blend_paths(absolute=True,packed=False)
                  if p and not p.startswith("<"))

def run(scene):
    f0=scene.frame_current;sub0=scene.frame_subframe
    wheels=[(i,c['name'],side,scene.objects[c["name"]+" | "+side+" slick"])
            for i,c in enumerate(CARS) for side in kit.SIDES]
    first_install=not any(o.get('brake_kit') for o in scene.objects)
    before={a.name:digest(a) for a in bpy.data.actions}
    camera=scene.camera
    body={o.name:o.data for o in scene.objects if o.name.endswith("body and aero")}
    lights={o.name:o.data for o in scene.objects if o.type=="LIGHT"}
    rubber={o.name:outer_footprint(o) for _,_,_,o in wheels}
    refs=paths()
    report=kit.install(scene)
    assert kit.install(scene)==report, "Mounting the kit twice must not duplicate geometry"
    assert scene.frame_current==f0 and scene.camera==camera
    assert before=={name:digest(bpy.data.actions[name]) for name in before}
    assert body=={o.name:o.data for o in scene.objects if o.name.endswith("body and aero")}
    assert lights=={o.name:o.data for o in scene.objects if o.type=="LIGHT"}
    assert paths()==refs, "Kit introduced unpacked data"
    assert rubber=={w.name:outer_footprint(w) for _,_,_,w in wheels}
    assert report["calipers"]==report["rotors"]==len(wheels)==52
    assert report["shared_meshes"]<52
    assert report["unique_faces"]<165000
    assert report["instance_faces"]<350000
    assert len(set(o.name for o in scene.objects if o.get("brake_kit")))==104
    # Check actual triangles rather than comparing overlapping bounding boxes.
    validated=set();tested=set();tri_tests=0;marked=[]
    min_radial=1.;min_axial=1.;pairs=[]
    for i,name,station,w in wheels:
        prefix=name+" | "+station+" "
        cal=scene.objects[prefix+"caliper"];rotor=scene.objects[prefix+"rotor"]
        pairs.append((cal,rotor,w))
        assert cal.parent==w.parent and rotor.parent==w
        assert cal.pass_index==rotor.pass_index==w.pass_index==i+1
        assert not cal.hide_render and not rotor.hide_render
        assert cal.animation_data.action is None
        drivers=list(cal.animation_data.drivers)
        assert len(drivers)==1 and drivers[0].array_index==2
        target=drivers[0].driver.variables[0].targets[0]
        assert target.id==w and target.data_path=="rotation_euler[2]"
        for m in (cal.data,rotor.data):
            if m not in validated:
                scratch=m.copy()
                assert not scratch.validate(verbose=False),m.name
                bpy.data.meshes.remove(scratch)
                validated.add(m)
        if any(slot.material and slot.material.name.endswith("M4 front under load")
               for slot in rotor.material_slots):marked.append(rotor.name)
        barrel=.153 if name=="GPT-3" else .160 if name=="GPT-4" else .218
        min_radial=min(min_radial,barrel-max(math.hypot(v.co.y,v.co.z) for v in cal.data.vertices))
        side=-1 if station[0]=="L" else 1
        # Closest inboard spoke plane. A thin wheel may never eat the caliper,
        # even when the wheel has rotated to put a spoke directly over the logo.
        back=(w["width"]*.345-.003 if name=="GPT-3" else w["width"]*.4475-.027)
        min_axial=min(min_axial,back-max(v.co.x*side for v in cal.data.vertices))
        key=(cal.data,rotor.data,station)
        if key in tested:continue
        tested.add(key)
        b=tree(cal.data)
        for angle in (0.,.161,.335):
            for rotating in (rotor,w):
                hit=b.overlap(tree(rotating.data,angle))
                assert not hit,(cal.name,rotating.name,angle,hit[:3])
                tri_tests+=1
    assert min_radial>.002 and min_axial>.003
    assert sorted(marked)==["MiniMax | LF rotor","MiniMax | RF rotor"]
    macro=scene.objects[kit.MACRO]
    p=scene.objects["GPT-5 | LF slick"].location
    assert all(math.hypot(v.co.y-p.y,v.co.z-p.z)>.215 for v in macro.data.vertices)
    assert len(macro.data.vertices)>0
    # Full-turn Euler spin must not contaminate the fixed half. Subframe
    # evaluations also cover motion-blur interpolation at both ends of cuts.
    frames=(1,224,251,281,422,423.375,435,536,941,1097.125,1327,
            1531.625,1907,2125,2222.45,2245,2257.5,2275,2299,2566,2844.25,3091)
    worst=0.
    for exposure in frames:
        n=math.floor(exposure);scene.frame_set(n,subframe=exposure-n)
        for cal,rotor,w in pairs:
            assert abs(cal.rotation_euler.x)+abs(cal.rotation_euler.y)<1e-8
            assert abs(cal.rotation_euler.z-w.rotation_euler.z)<1e-7
            assert diff(rotor.matrix_world,w.matrix_world)<1e-6
            fixed=Matrix.Translation(w.location)@Matrix.Rotation(w.rotation_euler.z,4,'Z')
            # matrix_local is recovered from large world translations.
            # Compare its bases independently from the original local centres.
            assert (cal.location-w.location).length < 1e-8
            assert (cal.matrix_world.translation-w.matrix_world.translation).length < 2e-4
            worst=max(worst,diff(cal.matrix_local.to_3x3(),fixed.to_3x3()))
        if n==2257:
            assert abs(scene.objects["MiniMax | RF slick"].rotation_euler.x)>4000
    assert worst<1e-5,worst
    # The hot material is on the spinning surface itself, not the stationary
    # holder. Confirm the real evaluated contact curve rises and returns cold.
    heat=bpy.data.materials["63 GP | Brake / M4 front under load"]
    values={}
    for f,v in kit.HEAT_KEYS:
        scene.frame_set(f)
        x=heat.node_tree.nodes["M4 thermal load"].outputs[0].default_value
        assert math.isclose(x,v,abs_tol=1e-5),(f,x,v)
        values[f]=x
    assert values[1]==values[2346]==values[3091]==0
    assert values[2221]<values[2240]<values[2275]>values[2306]>values[2325]>0
    # The static badge is between two untouched gold spokes. For a spinning
    # wheel intermittent occlusion is physically expected and is measured.
    visible={}
    for prefix,window in (("GPT-5 | LF ",range(224,282)),("MiniMax | RF ",range(2222,2276))):
        w=scene.objects[prefix+"slick"];c=scene.objects[prefix+"caliper"]
        mesh_tree=tree(w.data);n=0
        for frame in window:
            scene.frame_set(frame)
            if prefix.startswith("MiniMax"):
                pos=Vector((1.78,2.025,.475)).lerp(Vector((1.545,1.655,.40)),(frame-2222)/53)
                cam=w.parent.matrix_world@pos
            else:cam=camera.matrix_world.translation
            point=c.matrix_world@Vector(c["logo_local_m"])
            n+=int(exterior(w,cam,point,mesh_tree))
        visible[prefix.strip()]=[n,len(window)]
        assert n>len(window)*(.8 if prefix.startswith("GPT-5") else .4),(prefix,n)
    scene.frame_set(f0,subframe=sub0)
    report.update(first_install=first_install,unchanged_actions=len(before),
                  unchanged_wheel_exteriors=len(rubber),unchanged_lights=len(lights),
                  checked_geometry_pairs=len(tested),triangle_overlap_checks=tri_tests,
                  minimum_caliper_to_barrel_mm=round(1000*min_radial,3),
                  minimum_caliper_to_spokes_mm=round(1000*min_axial,3),
                  steering_samples=len(frames)*len(pairs),fixed_matrix_error=worst,
                  unobstructed_badge_centers=visible,additional_external_paths=[])
    return report

if __name__=="__main__":
    src=Path(sys.argv[sys.argv.index("--")+1]) if "--" in sys.argv else root/"build/roadshow.blend"
    if not bpy.data.filepath or Path(bpy.data.filepath).resolve()!=src.resolve():
        bpy.ops.wm.open_mainfile(filepath=str(src.resolve()))
    report=run(bpy.context.scene)
    destination=root/"build/brake-lab"
    destination.mkdir(parents=True,exist_ok=True)
    (destination/"brake-report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print("PASS",json.dumps(report,ensure_ascii=False),flush=True)
