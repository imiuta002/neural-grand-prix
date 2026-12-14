"""Trackside edition. Work from the packed, previously conformed negative.
Every transform of the 13 chassis and 52 wheels remains on the same race clock.
Run with Blender's --python-exit-code 1 -P src/unit2.py, from this directory.
"""
from pathlib import Path
import sys,os,json,bpy
from mathutils import Quaternion
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from film import CUTS,FRAMES,FPS,N
from detail_unit import curves,reform,sample
from flight import FlightUnit
tracks=[(224,281,'wheel'),(326,385,'tail'),(945,998,'terrace'),(1348,1399,'aerial'),
        (2240,2275,'wheel'),(2324,2395,'terrace'),(2530,2613,'aerial')]
def optical(sc,incl):
    cam=sc.camera;cd=cam.data
    old=curves(cam,'location')+curves(cam,'rotation_quaternion')+[
        curves(cd,p)[0] for p in ['lens','dof.focus_distance','dof.aperture_fstop','shift_x','shift_y']]
    rig=FlightUnit(sc)
    functions={'wheel':rig.wheel,'aerial':rig.aerial,'tail':rig.launch}
    if 'terrace' in incl:
        import terrace
        functions['terrace']=lambda n:terrace.pose(sc,n)
    edits={f:kind for a,b,kind in tracks for f in range(a,b+1) if kind in functions}
    starts={k+1 for k,_ in CUTS}
    times=[];data=[];qprev=None;report={}
    for no in range(N+2):
        for offset in ([-.36] if no in starts else [])+[0.]+([.36] if no+1 in starts else []):
            n=no+offset
            if no in edits:
                a,q,l=functions[edits[no]](n)
                if not offset:report[str(no)]=dict(shot=edits[no],at=list(a),q=list(q),optics=list(l))
            else:
                base=sample(old,n)
                a,q,l=base[:3],base[3:7],base[7:]
            q=Quaternion(q)
            if qprev and q.dot(qprev)<0:q.negate()
            qprev=q
            times.append(n);data.append(list(a)+list(q)+list(l))
    assert len(times)==N+2+2*len(CUTS)
    assert all(len(row)==len(old) for row in data)
    for c,vals in zip(old,zip(*data)):reform(c,times,vals)
    # The wheel turns at road speed even when the race clock slows down.
    # A short physical shutter reveals the edge of each rotating spoke.
    shutter={1:.32,2239:.32,2240:.125,2275:.125,2276:.32}
    if 'terrace' in incl:
        for a,b,kind in tracks:
            if kind=='terrace':
                for n in range(a,b+1):shutter[n]=float(terrace.shutter(n))
                shutter[b+1]=.32
    for frame,v in sorted(shutter.items()):
        sc.render.motion_blur_shutter=v
        sc.keyframe_insert(data_path='render.motion_blur_shutter',frame=frame)
    for p in curves(sc,'render.motion_blur_shutter')[0].keyframe_points:p.interpolation='CONSTANT'
    sc.timeline_markers.clear()
    for idx,(f,title) in enumerate(CUTS):sc.timeline_markers.new(f'{idx+1:02} | {title}',frame=f+1)
    return report
def bake(name='final-lap',incl=('terrace','brakes','mechanics')):
    base=HOME/'build'/'roadshow.blend'
    bpy.ops.wm.open_mainfile(filepath=str(base))
    sc=bpy.context.scene
    assert sc.frame_end==N and sc.render.fps==FPS
    facts={'layers':sorted(incl),'shots':tracks}
    if 'brakes' in incl:
        import brake_kit
        facts['brakes']=brake_kit.install(sc)
    if 'mechanics' in incl:
        import paddock
        facts['mechanics']=paddock.install(sc)
    if 'terrace' in incl:
        import terrace
        facts['terrace']=terrace.setup(sc)
    facts['optical']=optical(sc,incl)
    import entry_optics
    facts['entries']=entry_optics.align(sc)
    facts['returns']=entry_optics.recover(sc)
    sc['edition']='NEURAL GRAND PRIX  /  Trackside cut  /  24 fps'
    sc['new_units']='06 · Brake assembly    08 · Diffuser    18 · West terrace    23 · Air 1    35 · Thermal    37 · East terrace    40 · Air 2'
    sc.frame_set(2590)
    sc.cycles.samples=18
    sc.render.filepath='//frames/NGP_'
    target=HOME/'build'/(name+'.blend')
    assert target!=base
    bpy.context.preferences.filepaths.save_version=0
    target.parent.mkdir(exist_ok=True,parents=True)
    target.with_suffix('.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2,default=str))
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    print('SHOT UNIT',name,len(sc.objects),len(bpy.data.materials),len(facts['optical']),flush=True)
if __name__=='__main__':
    bake(os.getenv('PROJECT','final-lap'),set(filter(None,os.getenv('KIT','terrace,brakes,mechanics').split(','))))
