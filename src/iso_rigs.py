"""Synchronous multicamera inserts. Only the scene camera is replaced.
The animation, lighting, wheels, timing and shutter phase come from the film."""
from pathlib import Path
import os,sys,importlib,json,math
import bpy
from mathutils import Quaternion
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from detail_unit import sample,curves,reform
from film import FPS,N,CARS,H
from shoot import channels
START=2710;END=2983
MODS={'air':'finish_air','seat':'finish_terrace','cam':'nosecam'}
NAMES={'air':'02  /  Aerial','seat':'03  /  Grandstand','cam':'04  /  Onboard'}
def install(sc,key,save=True,log=True):
    mod=importlib.import_module(MODS[key])
    result=mod.setup(sc)
    if key=='cam':
        from spray_filter import fit
        fit(sc)
    cam=bpy.data.objects.new(NAMES[key],bpy.data.cameras.new(NAMES[key]+' | S35'))
    sc.collection.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    cd=cam.data;cd.sensor_width=36.;cd.clip_start=.025;cd.clip_end=7000.
    cd.dof.use_dof=True;cd.dof.aperture_blades=8;cd.dof.aperture_ratio=1.42
    times=[];data=[];report={};qprev=None;dur=[]
    for k in range(START,END+1):
        for ds in ([-.36] if k in mod.CUTS else [])+[0.]+([.36] if k+1 in mod.CUTS or k==END else []):
            n=k+ds
            a,q,l=mod.pose(sc,n)
            q=Quaternion(q).normalized()
            if qprev and q.dot(qprev)<0:q.negate()
            qprev=q
            times.append(n);data.append((list(a),list(q),list(l)))
            if not ds:
                gate=mod.shutter(k)
                report[k]=dict(eye=list(a),q=list(q),glass=list(l),shutter=gate)
                dur.append(gate)
    channels(cam,'location',times,[d[0]for d in data])
    channels(cam,'rotation_quaternion',times,[d[1]for d in data])
    for j,(block,p) in enumerate(((cd,'lens'),(cd.dof,'focus_distance'),(cd.dof,'aperture_fstop'),(cd,'shift_x'),(cd,'shift_y'))):
        channels(block,p,times,[[d[2][j]]for d in data])
    reform(curves(sc,'render.motion_blur_shutter')[0],range(START,END+1),dur)
    for k in curves(sc,'render.motion_blur_shutter')[0].keyframe_points:k.interpolation='CONSTANT'
    assert min(dur)>.01 and max(dur)<.71
    sc.camera=cam
    sc.timeline_markers.clear()
    for k in mod.CUTS:sc.timeline_markers.new(NAMES[key]+' '+str(k),frame=k)
    sc['viewpoint']=key;sc['edition']='NEURAL GRAND PRIX  /  Final sector  /  '+NAMES[key]
    sc.frame_set(2858);sc.use_preview_range=True
    sc.frame_preview_start=START;sc.frame_preview_end=END
    sc.render.filepath='//frames/iso_'+key+'_'
    bpy.context.preferences.filepaths.save_version=0
    build=HOME/'build'
    target=build/('replay-'+key+'.blend')
    if log:target.with_suffix('.json').write_text(json.dumps(dict(first=START,last=END,cuts=mod.CUTS,setup=result,poses=report),default=str,ensure_ascii=False,indent=2))
    if save:bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    print('READY',key,'frames',len(report),'cuts',mod.CUTS,flush=True)
if __name__=='__main__':
    keys=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else list(MODS)
    for key in keys:
        bpy.ops.wm.open_mainfile(filepath=str(HOME/'build/final-lap.blend'))
        install(bpy.context.scene,key)
