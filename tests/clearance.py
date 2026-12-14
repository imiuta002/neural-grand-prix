import bpy,sys,time,json
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'src'))
from route import road
from camera import shot,TITLES,take
from race import FPS,SECONDS
import circuit
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
start=time.perf_counter()
coll=circuit.build_track(road)
built=time.perf_counter()-start
meshes=list(coll.objects)
assert all(o.type=='MESH' for o in meshes)
assert not any(o.data.validate(verbose=False) for o in meshes)
print('VALIDATED')
ntris=sum(len(o.data.loop_triangles) for o in meshes)
assert ntris<4_000_000
steps=[(0,0),(6.3,1),(7,2),(7.7,3),(8.4,4),(9.1,5),(10,0)]
for t,n in steps:circuit.set_lights(n,round(t*FPS)+1)
def values():
    return [bpy.data.materials['NGP | Lights '+str(i)].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value for i in range(1,6)]
for f in range(1,280):
    scene.frame_set(f)
    expect=[n for t,n in steps if round(t*FPS)+1<=f][-1]
    assert values()==[13.5 if i<expect else 0. for i in range(5)],(f,values())
dg=bpy.context.evaluated_depsgraph_get()
shadowed=[]
near=[]
for k in range(FPS*SECONDS):
    t=k/FPS
    a,b,l,r,n=shot(t)
    vec=b-a
    ok,loc,normal,idx,obj,mat=scene.ray_cast(dg,a,vec.normalized(),distance=vec.length-.025)
    if ok:
        row=dict(frame=k+1,t=round(t,3),lens=TITLES[take(t)][1],occluder=obj.name,dist=round((loc-a).length,3))
        shadowed.append(row)
        if row['dist']<.22:near.append(row)
print('SHADOWED',len(shadowed),'TOO NEAR',len(near),flush=True)
print(*shadowed[:25],sep='\n')
report={'build_s':built,'mesh_count':len(meshes),'triangles':ntris,'light_frames_checked':279,'camera_frames_checked':FPS*SECONDS,'shadowed':shadowed,'near':near,'seconds':time.perf_counter()-start}
(root/'build'/'tracktest-clearance.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('DONE',report['seconds'],flush=True)
