"""Blender 4.5 LTS film generator.  Run in a background Blender, from Pole63."""
import bpy,sys,time,os,math,json,traceback
from pathlib import Path
HOME=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HOME/'src'))
from mathutils import Vector,Quaternion,Euler
from race import *
from camera import shot,take,TITLES
import circuit,cars,environment
env=os.getenv
def channels(obj,name,frames,values):
    part=obj.path_from_id(name) if obj!=obj.id_data else name
    block=obj.id_data
    block.animation_data_create()
    if not block.animation_data.action:block.animation_data.action=bpy.data.actions.new(block.name+' | 24fps')
    action=block.animation_data.action
    for axis,column in enumerate(zip(*values)):
        curve=action.fcurves.new(data_path=part,index=axis)
        ps=curve.keyframe_points;ps.add(len(column))
        ps.foreach_set('co',[a for ab in zip(frames,column) for a in ab])
        for k in ps:k.interpolation='LINEAR'
        curve.update()
    if block.animation_data.action_slot is None:block.animation_data.action_slot=action.slots[0]
def key_all(scene,rigs,sources,frames):
    # Add a pair of handles around each cut. No cross-shot blur from unrelated cameras.
    times=sorted(set(frames)|{min(frames)-1,max(frames)+1}|{x+j for x in frames for j in (-1,1)}) if len(frames)<1100 else list(range(0,1442))
    T=[(f-1)/FPS for f in times]
    for i,(rig,ws) in enumerate(rigs):
        xyz=[];rot=[];radii=[w['radius'] for w in ws];yaw=0;travel=[0,0,0,0];wheelAngles=[[] for _ in ws]
        for m,t in enumerate(T):
            tc=clock(t)
            s,x=coords(i,tc)
            a=heading(i,t);a=yaw+(a-yaw+pi)%(2*pi)-pi
            dA=(heading(i,t+.05)-heading(i,t-.05)+pi)%(2*pi)-pi
            k=min(1.,kph(tc)/170)
            v=math.sin(137*t+2*i)+math.sin(83*t+4*i)
            car=road(s,x,.004+.0013*v*(.4+k*.6))
            pitch=.00085*v+max(-.003,min(.003,(kph(tc+.1)-kph(tc-.1))*.00048))
            xyz.append(tuple(car))
            rot.append((pitch,max(-.013,min(.013,-dA*.118))+.00035*v,-a))
            if m:
                dd=math.hypot(car[0]-prev[0],car[1]-prev[1])
                for j,w in enumerate(ws): travel[j]+=max(0,dd-w.location.x*(a-yaw))
            for j,w in enumerate(ws):
                # Z steering angle before wheel spin about its local x axle
                wheelAngles[j].append((-travel[j]/radii[j],0.,max(-.06,min(.06,-dA*.67)) if j<2 else 0.))
            yaw=a;prev=car
        channels(rig,'location',times,xyz);channels(rig,'rotation_euler',times,rot)
        for j,w in enumerate(ws):
            channels(w,'rotation_euler',times,wheelAngles[j])
            w.cycles.motion_steps=3
    for t,count in [(0,0),(6.3,1),(7,2),(7.7,3),(8.4,4),(9.1,5),(10,0)]:
        circuit.set_lights(count,round(t*FPS)+1)
    cam=scene.camera
    cam.rotation_mode='QUATERNION'
    eye=[];qs=[];lens=[];focus=[];fstop=[];tm=[];sourcetrack=[([],[]) for s in sources]
    for f in times:
        t=(f-1)/FPS; ix=take(t)
        handles=[0.]
        if take(t+1./FPS)!=ix:handles.append(.36)
        if take(t-1./FPS)!=ix:handles.insert(0,-.36)
        for delta in handles:
            tf=t+delta/FPS
            a,b,l,r,n=shot(tf,ix)
            tt=clock(tf)
            q=(b-a).to_track_quat('-Z','Y')
            # Hand rig vibration scaled to lens and distance.
            alpha=.00052*(.32+.68*min(1,kph(tt)/230)) if ix not in [4,6,10,15,20,23] else .00016
            shake=Euler((alpha*(sin(tt*41)+.32*sin(tt*102)),alpha*(cos(tt*32)+.36*sin(tt*83)),radians(r)+.00091*sin(tt*20))).to_quaternion()
            q=q@shake
            if qs and q.dot(Quaternion(qs[-1]))<0:q.negate()
            tm.append(f+delta);eye.append(tuple(a));qs.append(tuple(q));lens.append([l]);fstop.append([n])
            focus.append([(b-a).length])
            ri=11-ix if ix<3 else H
            s,x=coords(ri,tt)
            for j,(box,dx,ds,h) in enumerate(sources):
                pt=road(s+ds,x+dx,h)
                sq=(road(s,x,.46)-pt).to_track_quat('-Z','Y')
                if sourcetrack[j][1] and sq.dot(Quaternion(sourcetrack[j][1][-1]))<0:sq.negate()
                sourcetrack[j][0].append(tuple(pt));sourcetrack[j][1].append(tuple(sq))
    channels(cam,'location',tm,eye);channels(cam,'rotation_quaternion',tm,qs)
    channels(cam.data,'lens',tm,lens);channels(cam.data.dof,'focus_distance',tm,focus);channels(cam.data.dof,'aperture_fstop',tm,fstop)
    for j,(box,*_) in enumerate(sources):
        box.rotation_mode='QUATERNION'
        channels(box,'location',tm,sourcetrack[j][0]);channels(box,'rotation_quaternion',tm,sourcetrack[j][1])
    for a,name in TITLES:scene.timeline_markers.new(name,frame=1+round(a*FPS))
def configure(sc):
    sc.render.engine='CYCLES'
    try:
        p=bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type=env('COMPUTE','METAL');p.refresh_devices()
        for d in p.devices: d.use=d.type==p.compute_device_type
        if any(d.use for d in p.devices):sc.cycles.device='GPU'
    except Exception as ex:print('GPU not found',ex)
    sc.render.fps=FPS
    sc.frame_start=1;sc.frame_end=FPS*SECONDS
    sc.cycles.samples=int(env('SS','6'))
    sc.cycles.max_bounces=4;sc.cycles.glossy_bounces=3;sc.cycles.diffuse_bounces=1
    sc.cycles.transparent_max_bounces=96;sc.cycles.transmission_bounces=2
    sc.cycles.sample_clamp_indirect=4.;sc.cycles.sample_clamp_direct=18.
    sc.cycles.use_denoising=True
    sc.cycles.use_auto_tile=False
    sc.cycles.denoising_use_gpu=env('DENOISE','GPU')=='GPU'
    sc.cycles.denoising_quality='HIGH'
    sc.cycles.denoising_prefilter=env('PREFILTER','FAST')
    sc.cycles.use_adaptive_sampling=False
    sc.render.use_persistent_data=True
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=float(env('SHUTTER','.32'))
    sc.render.resolution_x=int(env('W','1000'));sc.render.resolution_y=round(sc.render.resolution_x*.45)
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.color_depth=env('BITS','8')
    sc.render.image_settings.compression=12
    sc.render.filepath='//frames/ngp_'
    sc.render.film_transparent=False
def make(frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;configure(sc)
    camera=bpy.data.cameras.new('S35 | pursuit unit')
    sc.camera=environment.link(bpy.data.objects.new('Director',camera));camera.clip_start=.026;camera.clip_end=7000
    camera.dof.use_dof=True;camera.dof.aperture_blades=8;camera.dof.aperture_ratio=1.42
    sources=environment.backdrop(sc);environment.hills(sc)
    circuit.build_track(road)
    rigs=[cars.build_car(sp) for sp in CARS]
    key_all(sc,rigs,sources,frames)
    if os.path.exists(HOME/'src'/'wake.py') and env('FX','1')=='1':
        from wake import build_fx
        build_fx(sc,rigs,frames)
    environment.lens(sc)
    print('CIRCUIT COMPLETE',len(sc.objects), 'objects',len(bpy.data.materials),'materials',flush=True)
    return sc
def main():
    start=time.time()
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    folder=HOME/'build'/env('DIR','scout');folder.mkdir(exist_ok=True,parents=True)
    frames=[int(x[1:]) if x.startswith('f') else 1+round(float(x)*FPS) for x in args]
    if not args:
        frames=list(range(int(env('START','1')),int(env('END','1440'))+1,int(env('STEP','1'))))
    if env('LOAD'):
        bpy.ops.wm.open_mainfile(filepath=str(HOME/env('LOAD')))
        sc=bpy.context.scene;configure(sc)
    else:
        sc=make(range(1,1441) if env('SAVE') else frames)
    if env('SAVE'):
        sc.frame_set(171)
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type=='VIEW_3D':
                    area.spaces.active.region_3d.view_perspective='CAMERA'
                    area.spaces.active.overlay.show_overlays=False
                    area.spaces.active.clip_end=7500
        if env('PACK'):bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(HOME/env('SAVE')),compress=True)
    if env('STOP'):return
    print('SETUP',round(time.time()-start,2),'seconds',flush=True)
    for frame in frames:
        out=folder/('%04d.png'%frame)
        if env('RESUME') and out.exists() and out.stat().st_size>1024:continue
        t=time.time();sc.frame_set(frame);sc.render.filepath=str(out.with_suffix('.part.png'))
        assert (sc.camera.location-shot((frame-1)/24)[0]).length<.075, (sc.camera.location,frame)
        bpy.ops.render.render(write_still=True)
        os.replace(sc.render.filepath,out)
        print('READY',frame,round((frame-1)/24,3),round(time.time()-t,3),round(time.time()-start,3),flush=True)
if __name__=='__main__':main()
