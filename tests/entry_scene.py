"""Validate the repaired shutter against the original negative.
Use -- --final-only to inspect the finished portable .blend without a workshop copy.
"""
from pathlib import Path
import sys,bpy,json,hashlib,numpy as np
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from entry_optics import detect,curves,sample,CARS,PORTRAITS,N,digest,RETURN_FRAMES
B=HOME/'build'
ROOT=B/'entrance'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
reassembled='--rebuilt' in args
final='--final-only' in args or reassembled
manifest=json.loads((ROOT/'optics.json').read_text())
records={a['f']:a for a in manifest['entries']}
indices=[p.first+1 for p in PORTRAITS]
assert list(records)==indices and len(indices)==13
return_records={a['f']:a for a in manifest['returns']}
assert list(return_records)==list(RETURN_FRAMES)
affected=sorted(indices+list(RETURN_FRAMES))
handles=np.asarray([i-.36 for i in affected],dtype='f')
def push(h,*data):
    for v in data:
        a=v.tobytes() if isinstance(v,np.ndarray) else repr(v).encode()
        h.update(len(a).to_bytes(8,'big'));h.update(a)
def sample_scene(path,mode):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    assert sc.frame_current==2590 and not bpy.utils.blend_paths(packed=False)
    assert ('slow_entry_optics' in sc)==(mode=='after')
    lens=[curves(sc.camera.data,k)[0]for k in ('lens','shift_x','shift_y')]
    cam=curves(sc.camera,'location')+curves(sc.camera,'rotation_quaternion')
    act=sc.camera.animation_data.action
    chash=hashlib.sha256()
    meshhash=hashlib.sha256()
    imagehash=hashlib.sha256()
    ahash=hashlib.sha256()
    for mesh in sorted(bpy.data.meshes,key=lambda p:p.name):
        verts=np.empty(len(mesh.vertices)*3,dtype='f')
        mesh.vertices.foreach_get('co',verts)
        corners=np.empty(len(mesh.loops),dtype='i')
        mesh.loops.foreach_get('vertex_index',corners)
        mats=np.empty(len(mesh.polygons),dtype='i')
        mesh.polygons.foreach_get('material_index',mats)
        push(meshhash,mesh.name,verts,corners,mats,[m.name if m else None for m in mesh.materials])
    for im in sorted(bpy.data.images,key=lambda i:i.name):
        if im.packed_file:push(imagehash,im.name,hashlib.sha256(im.packed_file.data).hexdigest())
    push(meshhash,sorted(o.name for o in sc.objects),sorted(m.name for m in bpy.data.materials))
    points=controls=curvecount=0
    for a in sorted(bpy.data.actions,key=lambda a:a.name):
        for fc in sorted(a.fcurves,key=lambda v:(v.data_path,v.array_index)):
            n=len(fc.keyframe_points)
            co=np.empty((n,2),dtype='f')
            interp=np.empty(n,dtype='i')
            fc.keyframe_points.foreach_get('co',co.reshape(-1))
            fc.keyframe_points.foreach_get('interpolation',interp)
            if a==act and fc.data_path in ['location','rotation_quaternion']:
                mask=np.isin(co[:,0],handles)
                assert mask.sum()==len(affected)
                co[mask,1]=0
                controls+=len(affected)
            push(ahash,a.name,fc.data_path,fc.array_index,fc.extrapolation,co,interp)
            points+=n;curvecount+=1
    assert controls==len(affected)*7
    # Every projected centre and both ends of every OTHER exposure are invariant.
    shutter=curves(sc,'render.motion_blur_shutter')[0]
    checked=0
    for n in range(1,N+1):
        half=shutter.evaluate(n)*.5
        assert 0<half<.36
        for sign in (-1,0,1):
            if n in affected and sign==-1:continue
            push(chash,n,sign,sample(cam+lens,n+sign*half))
            checked+=1
    for p in PORTRAITS:
        n=p.first+1
        rig=sc.objects[p.name+' | chassis rig']
        ch=curves(rig,'location')+curves(rig,'rotation_euler')
        assert abs(shutter.evaluate(n)-.32)<1e-5
        actual=detect(cam,lens,ch,n)
        assert actual==records[n][mode],(p.name,actual,records[n][mode])
        assert detect(cam,lens,ch,n+1)==records[n]['second']
        if mode=='after':
            assert actual['asymmetry']<.12
            assert .75<actual['trail']/records[n]['second']['trail']<1.35
    for n,r in return_records.items():
        rig=sc.objects[r['car']+' | chassis rig']
        ch=curves(rig,'location')+curves(rig,'rotation_euler')
        h=shutter.evaluate(n)
        assert abs(h-.32)<1e-5,(n,h)
        actual=detect(cam,lens,ch,n)
        assert actual==r[mode],(r['car'],actual,r[mode])
        assert detect(cam,lens,ch,n+1)==r['second']
        if mode=='after':
            assert actual['asymmetry']<.65
            assert .75<actual['trail']/r['second']['trail']<1.35
        if mode=='after' and n==2710:
            other=sc.objects['Claude | chassis rig']
            rc=curves(other,'location')+curves(other,'rotation_euler')
            assert detect(cam,lens,rc,n)==r['other'] and r['other']['asymmetry']<1.5
    return dict(objects=len(sc.objects),meshes=len(bpy.data.meshes),materials=len(bpy.data.materials),
            points=points,curves=curvecount,permitted=controls,centres=N,poses=checked,
            geometry=meshhash.hexdigest(),packed=imagehash.hexdigest(),
            animation=ahash.hexdigest(),camera=chash.hexdigest())
a=B/'final-lap.blend'
b=HOME.parent/'AI大奖赛.blend' if final else ROOT/'picture-ready.blend'
assert digest(b)==manifest['sha256']
if final:
    ref=json.loads((ROOT/'verify.json').read_text())['invariant']
else:
    assert digest(a)==manifest['source']
    ref=sample_scene(a,'before')
actual=sample_scene(a if reassembled else b,'after')
assert ref==actual,{k:(ref[k],v)for k,v in actual.items() if ref[k]!=v}
if not final:
    rep=dict(source=manifest['source'],master=manifest['sha256'],invariant=actual,
        entries=indices,returns=list(RETURN_FRAMES),maximum_return_px=max(r['after']['asymmetry']for r in return_records.values()),maximum_px=max(r['after']['asymmetry']for r in records.values()))
    (ROOT/'verify.json').write_text(json.dumps(rep,indent=2))
print('PASS',actual['points'],'animation keys,',actual['poses'],'fixed shutter poses,',actual['objects'],'objects')
