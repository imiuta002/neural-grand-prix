"""Extract the finished mechanical kit from the packed show on a clean stage."""
import os,sys,json,time,math,hashlib
from pathlib import Path
from collections import Counter
from mathutils import Vector
import bpy
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'src'))
import cars
from race import CARS
from cars import material
top=os.getenv('PLAN_CAMERA')=='1'
out=root/('build/plan-cars' if top else 'build/cartest_grid');out.mkdir(exist_ok=True)
source_project=root/('build/pursuit-hfr.blend'if top else'build/final-lap.blend')
if top and not source_project.is_file():source_project=root.parent/'穿越机·一镜到底.blend'
bpy.ops.wm.open_mainfile(filepath=str(source_project))
source=bpy.context.scene
source.frame_set(1)
sc=bpy.data.scenes.new("Factory photography")
bpy.context.window.scene=sc
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=int(os.getenv('SS',8));sc.cycles.use_denoising=True
sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=1;sc.cycles.glossy_bounces=2
sc.cycles.sample_clamp_indirect=4.0;sc.cycles.use_adaptive_sampling=False
sc.render.use_persistent_data=True
sc.render.resolution_x=int(os.getenv('W','896'if top else'2080'))
sc.render.resolution_y=round(sc.render.resolution_x*(.40625 if top else .254))
if top:
    assert sc.render.resolution_x==896
    sc.cycles.denoising_use_gpu=False
sc.render.resolution_percentage=100
sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.03
sc.world=bpy.data.worlds.new('Pit 63');sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.35,.42,.54,1.)
bg.inputs[1].default_value=.62
def light(x,y,z,w,h,col,power):
    q=bpy.data.lights.new('Softbox','AREA')
    q.energy=power;q.color=col;q.shape='RECTANGLE';q.size=w;q.size_y=h
    o=bpy.data.objects.new('Softbox',q);sc.collection.objects.link(o)
    o.location=(x,y,z);o.rotation_euler=(Vector((0,0,.35))-o.location).to_track_quat('-Z','Y').to_euler()
light(1.95,-.2,4,1.2,6,(.86,.93,1.),330)
light(-3,2,3,1.1,4,(1.,.72,.47),650)
light(-2,-6,2,1,4,(.57,.82,1.),470)
light(3.42,4.73,1.4,1.05,2,(1.,.83,.72),181)
light(1.4,-4.92,1.85,.76,2.4,(.82,.92,1.),123)
bpy.ops.mesh.primitive_plane_add(size=160,location=(0,0,-.00069))
bpy.context.object.data.materials.append(material("Floor",'#34383d',.22,.325));bpy.context.object.visible_camera=False
ccd=bpy.data.cameras.new("inspection");cam=bpy.data.objects.new("inspection",ccd);sc.collection.objects.link(cam);sc.camera=cam
ccd.type='ORTHO'

for c in CARS:
    n=c['name']
    rig=source.objects[n+' | chassis rig']
    blocks=[rig]+[ob for ob in rig.children_recursive if ob.type=='MESH' and ob.pass_index==CARS.index(c)+1 and not ob.name.startswith("Macro kit")]
    assert sum(1 for o in blocks if o.get('brake_part')=='caliper')==4
    assert sum(1 for o in blocks if o.get('brake_part')=='rotor')==4
    for ob in blocks:
        sc.collection.objects.link(ob)
        ob.animation_data_clear()
        if top:ob.rotation_mode='XYZ'
        ob.rotation_euler=(0.,0.,0.)
        ob.hide_render=False
        ob.hide_viewport=False
    rig.location=(0.,0.,.001)
    mid=(rig['front']-rig['rear'])/2
    ccd.ortho_scale=5.776
    cam.location=(16,mid+.26,1.142)
    cam.rotation_euler=(Vector((0,mid,.531))-cam.location).to_track_quat('-Z','Y').to_euler()
    if top:
        # Orthographic scale 140 px/m. Chassis origin at the exact centre
        # for every livery, longitudinal axis positive to screen right.
        cam.location=(0.,0.,9.)
        cam.rotation_euler=(0.,0.,math.pi*.5)
        ccd.ortho_scale=6.4
    sc.render.filepath=str(out/(n+'.png'))
    bpy.ops.render.render(write_still=True,scene=sc.name)
    for ob in blocks:sc.collection.objects.unlink(ob)
    print('CAR READY',n,len(blocks),flush=True)
