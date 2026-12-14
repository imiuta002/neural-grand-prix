"""Lay an independent low flying chase rig onto the physical 48 second race."""
import os,bpy,sys,json,time,hashlib,math
from pathlib import Path
from mathutils import Quaternion
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from shoot import channels,configure
from race import FPS,CARS,PASS
D=ROOT/'build'
P=Path(os.getenv('PILOT_FILE',D/'pursuit-path.json'))
TRACK=json.loads(P.read_text())
N=TRACK['length']
assert N==1152 and TRACK['fps']==FPS==24
env=os.getenv
def camera(sc):
    cam=bpy.data.objects.new('Pursuit | FPV',bpy.data.cameras.new('Continuous  /  stabilized zoom'))
    sc.collection.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    cd=cam.data;cd.sensor_width=36.;cd.sensor_fit='HORIZONTAL'
    cd.clip_start=.036;cd.clip_end=6800.
    cd.dof.use_dof=True;cd.dof.aperture_blades=9;cd.dof.aperture_ratio=1.42
    cd.passepartout_alpha=1
    sc.timeline_markers.clear()
    sc.camera=cam
    return cam
def rig(sc):
    assert sc.frame_start==1 and sc.frame_end==N
    cam=camera(sc);cd=cam.data
    r=TRACK
    rows=[r['handles'][0]]+r['rows']+[r['handles'][1]]
    times=[d['frame']for d in rows]
    assert times==list(range(N+2))
    assert all(Quaternion(a['q']).dot(Quaternion(b['q']))>.995 for a,b in zip(rows,rows[1:]))
    assert all(12<x['lens']<72 and 0.2<=x['shutter']<=.41 for x in rows)
    channels(cam,'location',times,[d['eye']for d in rows])
    channels(cam,'rotation_quaternion',times,[d['q']for d in rows])
    for ob,key,spec in [(cd,'lens','lens'),(cd.dof,'focus_distance','focus'),(cd.dof,'aperture_fstop','stop'),
                        (cd,'shift_y','shift'),(sc,'render.motion_blur_shutter','shutter')]:
        if ob==sc and sc.animation_data and sc.animation_data.action:
            a=sc.animation_data.action
            for fc in list(a.fcurves):
                if fc.data_path==key:a.fcurves.remove(fc)
        channels(ob,key,times,[[d[spec]] for d in rows])
    sc.use_preview_range=False
    sc.frame_start=1;sc.frame_end=N;sc.render.fps=FPS;sc.render.fps_base=1.
    sc.render.resolution_x=3840;sc.render.resolution_y=1728;sc.render.resolution_percentage=100
    sc.render.use_motion_blur=True
    sc.render.filepath='//frames/FPV_'
    sc.cycles.samples=18
    # Markers are navigation aids. None of them switch cameras.
    seq=[(1,'GRID  /  P13'),(49,'LIGHTS OUT'),(608,'LIGHT GALLERY'),(1129,'FINISH')]
    for i,t in enumerate(PASS):
        seq.append((math.floor((t-8)*FPS+.00001)+2,'P'+str(i+1)+'  /  Clear of '+CARS[i]['name']))
    for n,title in sorted(seq):
        sc.timeline_markers.new(title,frame=n)
    sc['edition']='NEURAL GRAND PRIX  /  Full-speed pursuit  /  48 seconds'
    sc['viewpoint']='One continuous, virtual FPV flight. 24 fps. 2 seconds to the start.'
    sc['time_formula']='t = 8.0 + (frame - 1) / 24.0'
    sc['trajectory_sha256']=hashlib.sha256(P.read_bytes()).hexdigest()
    sc.frame_set(1033)
    assert sc.camera==cam
    return cam
def build():
    base=D/'pursuit-body/race.blend'
    bpy.ops.wm.open_mainfile(filepath=str(base))
    sc=bpy.context.scene
    c=rig(sc)
    dest=Path(env('PILOT_SCENE',D/'pursuit.blend')).resolve()
    dest.parent.mkdir(exist_ok=True,parents=True)
    bpy.context.preferences.filepaths.save_version=0
    if not env('PILOT_REBUILD') and (D/'pursuit-uhd/source.txt').is_file() and dest==(D/'pursuit.blend').resolve():
        raise RuntimeError('This take is in production. Choose PILOT_SCENE for a new version.')
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    print('PURSUIT',dest,sc.frame_end,c.name,sc['trajectory_sha256'])
def render(order,proof=False):
    # The stand-in preview is used for framing before the physical rig is
    # ready. It can never write to the final frame directory.
    if proof:
        from film import FRAMES
        from race import clock
        table=[clock(f.t) for f in FRAMES]
        from bisect import bisect_left
        scene=D/'final-lap.blend'
    else:scene=Path(env('PILOT_SCENE',D/'pursuit.blend'))
    bpy.ops.wm.open_mainfile(filepath=str(scene.resolve()))
    sc=bpy.context.scene
    if proof:cam=camera(sc)
    else:
        assert sc.camera.name.startswith('Pursuit | FPV') and sc.frame_end==N and sc.render.fps==24
        cam=sc.camera
    width=int(env('W','3840'));ss=int(env('SS','18'))
    os.environ['W']=str(width);os.environ['SS']=str(ss)
    configure(sc);sc.frame_end=3091 if proof else N
    if env('COMPUTE')=='NONE':sc.cycles.device='CPU'
    location=D/env('DIR','pursuit-uhd')
    if location.name=='pursuit-uhd':
        assert not proof and width==3840 and ss==18
    location.mkdir(parents=True,exist_ok=True)
    for n in order:
        assert 1<=n<=N
        out=location/f'{n:04d}.png'
        if out.is_file() and not env('REPLACE'):continue
        start=time.time()
        if proof:
            row=TRACK['rows'][n-1]
            index=min(max(bisect_left(table,row['t']),1),len(table)-1)
            prev=table[index-1];f=(row['t']-prev)/max(table[index]-prev,1e-6)
            if row['t']<10.00001:index=min(index,421 if row['t']<10 else 422);f=0.
            sc.frame_set(index,subframe=min(1.,max(0.,f)))
            cam.location=row['eye'];cam.rotation_quaternion=Quaternion(row['q'])
            cam.data.lens=row['lens'];cam.data.dof.focus_distance=row['focus']
            cam.data.dof.aperture_fstop=row['stop'];cam.data.shift_y=row['shift']
            sc.render.use_motion_blur=False
        else:
            sc.frame_set(n)
        sc.render.filepath=str(out.with_suffix('.part.png'))
        assert sc.camera==cam
        bpy.ops.render.render(write_still=True)
        os.replace(sc.render.filepath,out)
        print('READY',n,round(time.time()-start,3),flush=True)
if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if not argv or argv[0]=='build':build()
    else:
        assert argv[0] in ['render','standin']
        order=[int(i)for seq in argv[1:]for i in seq.split(',')]
        render(order or range(1,N+1),argv[0]=='standin')
