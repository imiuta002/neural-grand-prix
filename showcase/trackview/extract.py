"""Blender background export of the rendered circuit. Never writes to the .blend."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import bpy, numpy as np, json
BASE=Path(__file__).resolve().parents[2]/'build'/'trackview'
def read(seq,key,dtype,n=1):
    a=np.empty(len(seq)*n,dtype=dtype);seq.foreach_get(key,a)
    return a.reshape((-1,n)) if n>1 else a
def emit(m):
    name=m.name.split(' | ')[-1]
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    rgb=np.array(m.diffuse_color[:3])
    emit=b.inputs['Emission Strength'].default_value
    pre=0
    if name.startswith('Lights '):pre=30+int(name[-1]);rgb=np.array([1.,.014,.004])
    elif name in ['tarmac','apron','line','kerb','cyan','edge','pitline']:pre=1+['tarmac','apron','line','kerb','cyan','edge','pitline'].index(name)
    elif name in ['window','window2','window3','glasslit']:pre=10
    elif name.startswith('Ridge'):pre=20+int(name[-1])
    elif name in ['Moss / wet earth','lawn']:pre=11
    elif emit>2:pre=14 if name in ['warm','radiant','tangerine','amber'] else 15
    elif emit>.01:pre=13
    elif name in ['steel','bolt','rebar','arch']:pre=9
    elif name in ['compute','ink','shade','wallblue']:pre=16
    if 13<=pre<=15:rgb=np.array(b.inputs['Emission Color'].default_value[:3])
    return [max(0,min(255,round(255*e**.454545))) for e in rgb]+[pre]
vertices=[];indices=[];n=0
for m in bpy.data.meshes:
    name=m.name
    if not (name.startswith('NGP | ') or name.startswith('Reservoir peaks ') or name in ['Floodplain','Cypress horizon']):continue
    m.calc_loop_triangles()
    v=read(m.vertices,'co',np.float32,3)
    tri=read(m.loop_triangles,'vertices',np.int32,3)
    mat=read(m.polygons,'material_index',np.int32)
    mit=mat[read(m.loop_triangles,'polygon_index',np.int32)]
    col=np.array([emit(c) for c in m.materials],dtype=np.uint8)
    packed=np.zeros(len(v),dtype=[('xyz','<f4',3),('col','u1',4),('uv','<f4',2)])
    packed['xyz']=v
    if m.uv_layers:
        uvs=m.uv_layers[0]
        packed['uv'][read(m.loops,'vertex_index',np.int32)]=read(uvs.data,'uv',np.float32,2)
    packed['col'][tri]=col[mit][:,None,:]
    vertices.append(packed);indices.append(tri.astype('<u4')+n);n+=len(v)
    print(name,len(v),len(tri),flush=True)
np.savez(BASE/'stage.npz',v=np.concatenate(vertices),t=np.concatenate(indices))
sky=bpy.data.images['sky.hdr']
sky.scale(3072,1536)
s=np.empty(3072*1536*4,dtype='f4')
sky.pixels.foreach_get(s)
s=s.reshape(1536,3072,4)[:,:,:3]
s=np.maximum(0,s*1.24-s.mean(-1,keepdims=True)*.24)
print(np.percentile(s,[0,50,75,90,98,99,99.9,100]),flush=True)
np.save(BASE/'sky.npy',s.astype('f2'))
