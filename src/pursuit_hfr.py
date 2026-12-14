"""Sample the physical, continuous flight at 60 real exposures per second.

Do not resample a movie. Keep the subframe chassis and wheel data, light
switches, physical clocks and shutter handles in the 3D scene. Move time
keys only. The camera is a cubic through the original 24 Hz flight survey.
"""
from pathlib import Path
import hashlib,json,math,os,sys
from collections import Counter
import bpy,numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from race import CARS,PASS
D=ROOT/'build'
SOURCE=D/'pursuit.blend'
TARGET=D/'pursuit-hfr.blend'
FPS=60;COUNT=48*FPS
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def coords(fc):
    sets=fc.keyframe_points
    data=np.empty(len(sets)*2,dtype=np.float32)
    sets.foreach_get('co',data)
    return data.reshape(-1,2)
def keys(fc,data):
    items=fc.keyframe_points
    if len(items)!=len(data):
        items.clear();items.add(len(data))
        for a in items:a.interpolation='LINEAR'
    items.foreach_set('co',np.ascontiguousarray(data,dtype=np.float32).ravel())
    fc.update()
def sample(values,xs):
    # Interpolate in physical time. The optical path has one original
    # 24 Hz exposure handle on either side of the 1,152 main samples.
    x=np.floor(xs).astype(int)
    u=xs-x
    v=np.pad(values.astype('f8'),(1,2),'reflect',reflect_type='odd')
    a,b,c,d=v[x],v[x+1],v[x+2],v[x+3]
    return b+.5*u*((c-a)+u*((2*a-5*b+4*c-d)+u*(3*(b-c)+d-a)))
def transfer():
    if (D/'pursuit-uhd/source.txt').is_file() and not os.getenv('PILOT_REBUILD'):
        raise RuntimeError('The 60p negative is in use. Choose a separate build first.')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    assert sc.frame_end==1152 and sc.render.fps==24 and sc.camera.name.startswith('Pursuit')
    origin=sc['trajectory_sha256']
    assert origin==digest(D/'pursuit-path.json')
    cam=sc.camera
    optical={o.animation_data.action for o in (sc,cam,cam.data)}
    counts=Counter();samples=0
    for act in bpy.data.actions:
        for fc in act.fcurves:
            before=coords(fc)
            assert len(before)>1 and np.min(np.diff(before[:,0]))>0
            samples+=len(before)
            interp=fc.keyframe_points[0].interpolation
            if act in optical:
                assert interp=='LINEAR' and np.array_equal(before[:,0],np.arange(1154))
                times=np.arange(-1.5,COUNT+1.001,.5)
                values=sample(before[:,1],1+(times-1.)*24/FPS)
                if fc.data_path=='render.motion_blur_shutter':
                    # 158° to 198° at 60 Hz. Reflections retain some speed
                    # streaking but distant car edges remain separable.
                    values=.44+1.27*(values-.28)
                result=np.stack([times,values],axis=1)
                counts['camera']+=1
            else:
                assert interp in ['CONSTANT','LINEAR']
                result=before.copy()
                result[:,0]=(before[:,0]-1.)*2.5+1.
                counts[interp]+=1
            keys(fc,result)
            assert np.array_equal(coords(fc),np.asarray(result,dtype='f4'))
    assert counts['camera']==12 and counts['CONSTANT']==41
    sc.frame_start=1;sc.frame_end=COUNT;sc.use_preview_range=False
    sc.render.fps=FPS;sc.render.fps_base=1.
    sc['edition']='NEURAL GRAND PRIX  /  Pursuit  /  one uninterrupted shot  /  4K 60p'
    sc['time_seconds']=sc['time_formula']='8.0 + (frame - 1) / 60.0'
    sc['grid']='F1 three lights  /  F26 four  /  F66 five  /  F121 start'
    sc['last_pass']='F2581 level  /  F2582 P1  /  F2821 finish'
    sc.render.filepath='//frames/Pursuit60_'
    sc.timeline_markers.clear()
    markers=[(1,'GRID / P13'),(121,'LIGHTS OUT'),(1537,'LIGHT GALLERY'),(2581,'FRONT WINGS LEVEL'),(2821,'FINISH')]
    for i,t in enumerate(PASS):
        markers.append((math.floor((t-8)*FPS+1e-6)+2,'P'+str(i+1)+' / Clear of '+CARS[i]['name']))
    for n,name in sorted(markers):sc.timeline_markers.new(name,frame=n)
    sc.frame_set(2581)
    assert .43<sc.render.motion_blur_shutter<.56 and sc.camera==cam
    assert not bpy.utils.blend_paths(packed=False)
    # This is the single shot. The older static convenience camera would be
    # mistaken for a selectable second shot, so the delivered scene omits it.
    old=sc.objects.get('Director')
    if old and old.type=='CAMERA' and old!=cam:
        data=old.data
        bpy.data.objects.remove(old,do_unlink=True)
        if data.users==0:bpy.data.cameras.remove(data)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
    report=dict(basis=digest(SOURCE),path=origin,file=TARGET.name,sha256=digest(TARGET),
                fps=FPS,frames=COUNT,counts=dict(counts),sourceKeys=samples,markers=sorted(markers))
    TARGET.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print('BAKED',counts,samples,report['sha256'],flush=True)
if __name__=='__main__':transfer()
