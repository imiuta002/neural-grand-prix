"""Blender 4.5. Verify rigid mount order, clearances, loop and projected anchors."""
import os,sys,math,json,bpy,itertools
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import mechanics as plate
p=plate.ROOT
f=p/'wheel.blend'
if not f.exists():f=ROOT.parent/'05号·前轮拆解.blend'
bpy.ops.wm.open_mainfile(filepath=str(f))
s=bpy.context.scene
parts=('wheel','lock','disc','caliper','carrier')
rig={parts[int(ob.name[:2])-1]:ob for ob in s.objects if ob.type=='EMPTY'}
assert set(rig)==set(parts)
assert s.frame_start==1 and s.frame_end==375 and s.render.fps==24
assert not [x for x in bpy.data.libraries]
m=plate.brakes._Dims('GPT-5','LF',156.5)
maxerr=0;gap_min=5.;poses=json.loads((p/'positions.json').read_text())
for frame in range(1,377):
    s.frame_set(frame)
    expected=plate.motion(frame,m)
    for k,ob in rig.items():
        err=(ob.location-Vector(expected[k][0])).length
        assert err<1.e-6 and (Vector(ob.rotation_euler)-Vector(expected[k][1])).length<1.e-5
        maxerr=max(err,maxerr)
    if frame==376:continue
    if expected['caliper'][0][1]<-.0001:assert expected['wheel'][0][0]<-.53
    if expected['wheel'][0][0]<-.025:assert expected['lock'][0][0]<expected['wheel'][0][0]-.12
    r=poses[frame-1]
    for k,target in [('wheel',(-.153,.153,.274)),('lock',(-.174,0,0)),('caliper',(-.102,.145*math.cos(m.angle),.145*math.sin(m.angle)))]:
        pt=world_to_camera_view(s,s.camera,rig[k].matrix_world@Vector(target))
        x,y,d=r[k]
        if 0<x<1 and 0<y<1:
            assert abs(x-pt.x)<.00001 and abs(y+pt.y-1)<.00001,(frame,k,x,pt)
    if 124<=frame<=181:
        for k in ('wheel','lock','disc','caliper','hub'):assert all(.035<z<.965 for z in r[k][:2]),(frame,k,r[k])
    if 207<=frame<=294:assert all(.055<z<.945 for z in r['caliper'][:2]),(frame,r)
    # Conservative camera clearance from the complete tyre cylinder.
    eye=rig['wheel'].matrix_world.inverted()@s.camera.matrix_world.translation
    sep=math.hypot(max(0,abs(eye.x)-.16),max(0,math.hypot(eye.y,eye.z)-.36))
    gap_min=min(gap_min,sep);assert sep>.05,(frame,sep)
def tree(ob):
    w=ob.matrix_world
    return BVHTree.FromPolygons([w@v.co for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons])
# Only compare different moving groups. Intra-group seams are intentionally
# pressed together within a permanently joined part.
counts={};cases=0
measure=list(range(1,376)) if not os.getenv('QUICK') else [1,48,62,78,132,154,176,208,231,243,252,256,261,267,274,283,307,322,335,353,375]
for frame in measure:
    s.frame_set(frame)
    trees={o:tree(o)for x in rig.values() for o in x.children}
    for i,j in itertools.combinations(rig,2):
        for a in rig[i].children:
            for b in rig[j].children:
                cases+=1
                hits=trees[a].overlap(trees[b])
                if hits:
                    tag=a.name+' / '+b.name
                    counts.setdefault(tag,[]).append((frame,len(hits)))
for k,records in counts.items():print('OVERLAP',k,len(records),records[:2],records[-1])
print('RIGID',len(poses),maxerr,'CLEARANCE',gap_min,'CASES',cases,'CROSSINGS',len(counts))
if not os.getenv('REVIEW'):assert not counts,counts
(p/'rig-check.json').write_text(json.dumps(dict(poses=len(poses),timings=measure,mounts=list(rig),camera_margin_m=gap_min,max_track_error_m=maxerr,different_group_tests=cases,intersections=counts),indent=2))
