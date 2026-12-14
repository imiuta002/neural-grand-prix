"""Read back the saved show, verify the physical animation and ray-test all introduction frames."""
from pathlib import Path
import os,sys,bpy,json,math
from mathutils import Vector,Quaternion
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from film import *
from race import coords,clock,road
from detail_unit import curves,sample
srcname=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'build/final-lap.blend'
bpy.ops.wm.open_mainfile(filepath=str(Path(srcname).resolve()))
sc=bpy.context.scene
paths=[p for p in bpy.utils.blend_paths(absolute=True,packed=False) if p and not p.startswith('<')]
rep=dict(camera=sc.camera.name,frame=sc.frame_current,first=sc.frame_start,last=sc.frame_end,fps=sc.render.fps,dimensions=[sc.render.resolution_x,sc.render.resolution_y],scale=sc.render.resolution_percentage,engine=sc.render.engine,device=sc.cycles.device,samples=sc.cycles.samples,objects=len(sc.objects),materials=len(bpy.data.materials),markers=len(sc.timeline_markers),external=paths,packed=[im.name for im in bpy.data.images if im.packed_file])
print(rep,flush=True)
assert sc.frame_start==1 and sc.frame_end==N and sc.render.fps==24
assert sorted(x.frame for x in sc.timeline_markers)==[k+1 for k,_ in CUTS]
assert len(rep['packed'])>=3 and not paths and rep['dimensions']==[3840,1728]
carPos=[curves(sc.objects[c['name']+' | chassis rig'],'location') for c in CARS]
lens=curves(sc.camera.data,'lens')[0]
camPos=curves(sc.camera,'location')
rot=curves(sc.camera,'rotation_quaternion')
maxDelta=0;locs=0;minLens=200;maxLens=0
for k,fr in enumerate(FRAMES,1):
    src=fr.src;before=math.floor(src);frac=src-before
    v=lens.evaluate(k);minLens=min(v,minLens);maxLens=max(v,maxLens)
    if 2324<=k<=2395:assert 40<v<235,(k,v)
    else:assert 10<v<120,(k,v)
    assert .999<Quaternion(sample(rot,k)).magnitude<1.001
    for i,pos in enumerate(carPos):
        p0=road(*coords(i,clock(before/FPS)))
        p1=road(*coords(i,clock((before+1)/FPS)))
        expected=p0.lerp(p1,frac)
        a=sample(pos,k);d=math.hypot(a[0]-expected[0],a[1]-expected[1])
        maxDelta=max(d,maxDelta);locs+=1
        assert d<.004,(k,i,d)
rep.update(location_checks=locs,maximum_error_m=maxDelta,lens_mm=[minLens,maxLens])
print('LOCATION',locs,'max err',maxDelta,flush=True)
controls=[]
for p in PORTRAITS:
    car=sc.objects[p.name+' | chassis rig']
    ids=[o for o in car.children if o.pass_index==p.car+1]
    assert len(ids)>=5
    water=sc.objects['Beads | '+p.name];assert water.data.shape_keys
    corners=[]
    for k in [p.first,p.first+1,p.first+p.length//2,p.first+p.length,p.first+p.length+1]:
        sc.frame_set(k)
        active=p.first<k<=p.first+p.length
        assert bool(water.hide_render)!=active
        assert sum(not o.hide_render for o in sc.objects if o.name.startswith('Strip | '))==3*int(active)
        if active:
            car=sc.objects[p.name+' | chassis rig']
            expected=sample(carPos[p.car],k)
            assert (car.location-Vector(expected)).length<.001
            corners.append(tuple(car.location))
    travel=(Vector(corners[0])-Vector(corners[-1])).length
    assert 3.<travel<29.
    controls.append({'car':p.name,'time':p.start,'seconds':p.end-p.start,'displacement_m':travel,'sampled_speed_min':'1/36','id_meshes':len(ids)})
rep['slow_motion']=controls
# Keep only track / static obstacles in RAM for the ray test, leaving the file untouched.
rays=[]
for p in PORTRAITS:
    for k in range(p.first+1,p.first+p.length+1):
        a=Vector(sample(camPos,k));z=Vector(sample(carPos[p.car],k))
        rays.append((k,p.name,a,z))
for ob in list(sc.objects):
    if ob.type!='MESH' or ob.parent or not ob.name.startswith('NGP | '):bpy.data.objects.remove(ob,do_unlink=True)
assert len(sc.objects)>=30
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
blocked=[]
for k,n,a,z in rays:
    for h in [.19,.62,1.]:
        d=z+Vector((0,0,h))-a
        ok,loc,normal,idx,ob,mat=sc.ray_cast(dg,a,d.normalized(),distance=d.length-.04)
        if ok:
            blocked.append((k,n,h,ob.name,round((loc-a).length,3)))
rep.update(circuit_meshes=len(sc.objects),shots_checked=len(rays),ray_count=3*len(rays),occluded=blocked)
print('OCCLUDED',len(blocked),blocked[:5],flush=True)
(root/'build/feature-scene-report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2))
assert not blocked,blocked[:10]
print('PASS',len(rays),'shutter positions clear',flush=True)
