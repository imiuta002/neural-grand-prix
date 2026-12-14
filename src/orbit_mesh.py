"""Extract the rigid objects from the shot model. One packed 16-byte vertex
per unique (position, split normal, material). Short-range diffuse occlusion
is measured against both the isolated part and the complete assembly."""
import bpy,numpy as np,json,sys,os,time,struct,math,hashlib
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'build/orbit'
HERE.mkdir(exist_ok=True,parents=True)
src=ROOT/'build/mechanics/wheel.blend'
if not src.is_file():src=ROOT.parent/'05号·前轮拆解.blend'
bpy.ops.wm.open_mainfile(filepath=str(src.resolve()))
sc=bpy.context.scene
assert sc.frame_end==375 and sc.render.fps==24
scene=[o for o in sc.objects if o.type=='MESH' and o.parent is not None]
start=time.time()
K=('wheel','lock','disc','caliper','carrier')
groups=[dict(code=k,verts=[],tris=[],seen={}) for k in K]
mats=[]
for ob in sorted(scene,key=lambda o:o.name):
    key=int(ob.parent.name[:2])-1
    g=groups[key]
    g['parent']=ob.parent
    assert not ob.modifiers
    mat=ob.matrix_local
    norm=mat.to_3x3().inverted().transposed()
    m=ob.data
    m.calc_loop_triangles()
    vs=[tuple(mat@v.co)for v in m.vertices]
    mtl={}
    for p in m.loop_triangles:
        idx=p.material_index
        if idx not in mtl:
            mx=m.materials[idx]
            if mx not in mats:mats.append(mx)
            mtl[idx]=mats.index(mx)
        seq=[]
        for l in p.loops:
            xyz=vs[m.loops[l].vertex_index]
            n=norm@m.corner_normals[l].vector
            if n.length<.2:n=norm@p.normal
            if n.length<.01:n=Vector((0.,0.,1.))
            n.normalize()
            item=(xyz,tuple(round(v,5)for v in n),mtl[idx])
            if item not in g['seen']:
                g['seen'][item]=len(g['verts'])
                g['verts'].append(item)
            seq.append(g['seen'][item])
        g['tris'].append(seq)
    print('mesh',ob.name,len(g['verts']),len(g['tris']),flush=True)
colors=[]
for mat in mats:
    b=mat.node_tree.nodes.get('Principled BSDF')
    params=[*b.inputs['Base Color'].default_value[:3],*[b.inputs[k].default_value for k in ('Metallic','Roughness','Coat Weight')]]
    tag=mat.name.split(' | ')[-1].replace('Brake / ','')
    style=(1 if 'C-C' in tag else 2 if 'twill'in tag else 3 if any(key in tag for key in ('Slick','Vulcanised','ridge'))else 4 if 'Braided' in tag else 5 if 'Vermilion' in tag else 6 if 'printed' in tag else 0)
    colors.append(dict(key=tag,props=[round(float(k),5) for k in params]+[style,0]))
assert len(colors)<32
track=[]
for n in range(1,376):
    sc.frame_set(n);out=[]
    for g in groups:
        o=g['parent']
        assert o.parent is None and max(abs(v)for v in o.rotation_euler[1:])<.000001
        assert all(abs(v-1)<.00001 for v in o.scale)
        out.append([round(v,7)for v in (*o.location,o.rotation_euler[0])])
    track.append(out)
sc.frame_set(1)
all_tri=[];all_v=[]
for g in groups:
    p=g['parent'].matrix_world
    g['matrix']=p.copy()
    pts=[Vector(pt)for pt,n,c in g['verts']]
    pts_world=[p@v for v in pts]
    g['bvh']=BVHTree.FromPolygons(pts,g['tris'],all_triangles=True)
    offset=len(all_v)
    all_v+=pts_world
    all_tri.extend([a+offset,b+offset,c+offset]for a,b,c in g['tris'])
    cloud=np.array(pts)
    g['mins']=cloud.min(axis=0).round(6).tolist()
    g['maxs']=cloud.max(axis=0).round(6).tolist()
    assert abs(cloud).max()<.4
complete=BVHTree.FromPolygons(all_v,all_tri,all_triangles=True)
samples=int(os.getenv('SAMPLES','36'))
gold=math.pi*(3.-math.sqrt(5))
hemisphere=[Vector((math.cos(gold*i)*math.sqrt(r),math.sin(gold*i)*math.sqrt(r),math.sqrt(1.-r))) for i in range(samples) for r in [(i+.5)/samples]]
# A fixed low-discrepancy cosine hemisphere keeps adjacent fasteners coherent.
def shade(o,n,bvh):
    if not hemisphere:return 255
    normal=Vector(n).normalized()
    basis=normal.to_track_quat('Z','Y')
    start=Vector(o)+normal*.00028
    result=0.
    for w in hemisphere:
        d=bvh.ray_cast(start,basis@w,.109)[3]
        if d is not None:result+=(1.-min(1.,d/.109))**1.54
    return max(16,min(255,round(255*(1.-result/len(hemisphere)))))
vdata=bytearray()
idata=bytearray()
meta=[]
for g in groups:
    x=g['matrix'];R=x.to_3x3()
    row=dict(code=g['code'],first=len(idata)//4,count=3*len(g['tris']),vertices=len(g['verts']),mins=g['mins'],maxs=g['maxs'])
    base=len(vdata)//16
    occlusion={}
    for p,n,mid in g['verts']:
        if (p,n)not in occlusion:
            a=shade(p,n,g['bvh'])
            b=shade(x@Vector(p),R@Vector(n),complete)
            occlusion[p,n]=(a,min(a,b))
        x0,x1=occlusion[p,n]
        vdata.extend(struct.pack('<hhhhhhBBBB',*[round(w*80000) for w in p],*[round(w*32767)for w in n],mid,x0,x1,0))
    idata.extend((np.array(g['tris'],dtype='<u4')+base).tobytes())
    meta.append(row)
    print('PART',row,round(time.time()-start,3),'seconds',flush=True)
obj=dict(actors=meta,materials=colors,poses=track,triangles=len(idata)//12,totalVertices=len(vdata)//16,offset=len(vdata),samples=samples)
raw=bytes(vdata+idata)
tag='test' if samples==0 else 'geometry'
doc=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
(HERE/(tag+'.json')).write_text(doc)
(HERE/(tag+'.bin')).write_bytes(raw)
(HERE/(tag+'-check.json')).write_text(json.dumps(dict(objects=len(scene),groups=meta,samples=samples,poses=len(track),materials=len(colors),
    triangles=len(idata)//12,vertices=len(vdata)//16,byte_count=len(raw),sha256=hashlib.sha256(raw).hexdigest()),indent=2))
print('PACKED',tag,len(raw),round(time.time()-start,2),'seconds',flush=True)
