"""An editable four-scene negative of the last corner. Shared meshes, materials,
wheel rotations and trajectories, four independent cameras and shutter tracks.
The camera actions are baked locally and compared against the render rigs."""
from pathlib import Path
import bpy,sys,os,json
import numpy as np
HOME=Path(__file__).resolve().parents[1];B=HOME/'build'
sys.path.insert(0,str(HOME/'src'))
from iso_rigs import START,END,NAMES,install
from detail_unit import curves,sample,reform
from film import CUTS,CARS
KINDS=['film','air','seat','cam']
TITLES={'film':'01 · 正片   |   Film','air':'02 · 直升机   |   Aerial','seat':'03 · 看台   |   Grandstand','cam':'04 · 车载   |   Onboard'}
NAME='决胜弯·四机位.blend'
TARGET=B/'director'/'suite.blend'
def source(key):
    if key=='film':return Path(os.getenv('MAIN_SCENE',str(B/'final-lap.blend'))).resolve()
    return B/('replay-'+key+'.blend')
def stage(sc,key):
    sc.name=TITLES[key];sc['viewpoint']=key
    sc.render.filepath='//frames/finish_'+key+'_'
    sc.frame_end=END;sc.frame_start=START;sc.use_preview_range=False
    sc.timeline_markers.clear()
    if key=='film':
        for number,label in CUTS:
            if START<=number+1<=END:sc.timeline_markers.new(label,frame=number+1)
    else:
        report=json.loads((B/('replay-'+key+'.json')).read_text())
        for j,frame in enumerate(report['cuts'],1):
            sc.timeline_markers.new(key.upper()+'   /   '+str(j),frame=frame)
    for n,name in [(2858,'并排  ·  Level'),(2859,'63  ·  P1'),(2972,'63  ·  Finish'),(2978,'52  ·  Finish')]:
        sc.timeline_markers.new(name,frame=n)
    sc.frame_set(2858)
def make():
    bpy.ops.wm.open_mainfile(filepath=str(source('film')))
    original=bpy.context.scene
    stage(original,'film')
    for key in KINDS[1:]:
        alt=original.copy()
        if alt.animation_data.action==original.animation_data.action:
            alt.animation_data.action=original.animation_data.action.copy()
        alt.animation_data.action.name='Shutter | '+NAMES[key]
        install(alt,key,save=False,log=False)
        alt.render.resolution_x=1920;alt.render.resolution_y=864;alt.render.resolution_percentage=100
        alt.cycles.samples=14
        stage(alt,key)
    assert len(bpy.data.scenes)==4
    for tab in bpy.data.screens:
        for a in tab.areas:
            if a.type=='VIEW_3D':
                view=a.spaces.active;view.use_local_camera=False
                view.overlay.show_overlays=False;view.region_3d.view_perspective='CAMERA'
    bpy.context.window.scene=bpy.data.scenes[TITLES['air']]
    bpy.context.scene.frame_set(2858)
    bpy.context.preferences.filepaths.save_version=0
    TARGET.parent.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
def sample_scene(sc):
    c=sc.camera
    fcs=curves(c,'location')+curves(c,'rotation_quaternion')
    if len(fcs)<7:fcs=curves(c,'location')+curves(c,'rotation_euler')
    assert len(fcs) in (6,7)
    fcs+=[curves(c.data,d)[0]for d in ['lens','dof.focus_distance','dof.aperture_fstop','shift_x','shift_y']]
    fcs+=curves(sc,'render.motion_blur_shutter')
    return np.array([sample(fcs,n+sub)for n in range(START,END+1)for sub in [-.25,0,.25]])
def verify():
    reference={}
    for k in KINDS:
        bpy.ops.wm.open_mainfile(filepath=str(source(k)))
        reference[k]=sample_scene(bpy.context.scene)
    bpy.ops.wm.open_mainfile(filepath=str(TARGET))
    assert len(bpy.data.scenes)==4
    assert not [x for x in bpy.utils.blend_paths(absolute=True,packed=False) if x and not x.startswith('<')]
    master=bpy.data.scenes[TITLES['film']]
    report={}
    for k in KINDS:
        s=bpy.data.scenes[TITLES[k]]
        assert s.frame_start==START and s.frame_end==END and s.frame_current==2858
        assert s.camera.name==(master.camera.name if k=='film' else NAMES[k])
        for car in CARS:
            for name in ['chassis rig','LF slick','RF slick','LR slick','RR slick']:
                item=car['name']+' | '+name
                assert s.objects[item]==master.objects[item],(k,item)
        spray=[ob for ob in s.objects if ob.name.startswith('Spray | Claude')]
        assert len(spray)==1 and bool(spray[0].material_slots[0].material.get('fitted_near_spray'))==(k=='cam')
        assert spray[0].parent==master.objects['Claude | chassis rig']
        diff=np.abs(reference[k]-sample_scene(s))
        assert diff.max()<1.e-5,(k,diff.max(),np.unravel_index(diff.argmax(),diff.shape))
        print('CAMERA',k,s.name,s.camera.name,len(s.timeline_markers),diff.shape,diff.max(),flush=True)
        report[k]=dict(scene=s.name,camera=s.camera.name,sample_rows=len(diff),curves=diff.shape[1],max_error=float(diff.max()),shared_moving_objects=65)
    (TARGET.parent/'suite-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':
    if '--check' not in sys.argv:make()
    verify()
