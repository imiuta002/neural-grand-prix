"""Read back the portable production scene and verify all saved dependencies."""
import bpy,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from race import CARS,coords,H,clock,road
srcname=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'build/neural-gp.blend'
bpy.ops.wm.open_mainfile(filepath=str(Path(srcname).resolve()))
s=bpy.context.scene
paths=[p for p in bpy.utils.blend_paths(absolute=True,packed=False) if p and not p.startswith('<')]
report=dict(camera=s.camera.name,frame=s.frame_current,first=s.frame_start,last=s.frame_end,fps=s.render.fps,dimensions=[s.render.resolution_x,s.render.resolution_y],scale=s.render.resolution_percentage,engine=s.render.engine,device=s.cycles.device,samples=s.cycles.samples,objects=len(s.objects),materials=len(bpy.data.materials),markers=len(s.timeline_markers),external=paths,packed=[im.name for im in bpy.data.images if im.packed_file],views=[(a.spaces.active.region_3d.view_perspective,a.spaces.active.shading.type,a.spaces.active.shading.color_type) for a in bpy.context.screen.areas if a.type=='VIEW_3D'])
print('SCENE',report,flush=True)
assert s.frame_start==1 and s.frame_end==1440 and s.render.fps==24 and len(s.timeline_markers)==26
assert len(report['packed'])>=3
assert not paths
for frame in [1,171,241,321,352,386,482,542,626,698,770,842,914,1034,1226,1321,1362,1440]:
    s.frame_set(frame)
    t=clock((frame-1)/24)
    for i,c in enumerate(CARS):
        car=s.objects[c['name']+' | chassis rig']
        expected=road(*coords(i,t))
        assert abs(car.location.x-expected[0])<.003 and abs(car.location.y-expected[1])<.003,(frame,i,car.location,expected)
report['checked_locations']=18*13
(root/'build'/'scene-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('Location checks passed',report['checked_locations'])
