"""Extract the film's seeded droplet and spark meshes, emission curves and brake temperatures."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import bpy,numpy as np,json,struct,gzip
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from race import CARS
D=ROOT/'build'/'trackview'
def data(items,field,n=1,typ='<f4'):
    buf=np.empty(len(items)*n,dtype=typ)
    items.foreach_get(field,buf)
    return buf.reshape((-1,n))
def curve(name,node):
    action=bpy.data.materials[name].node_tree.animation_data.action
    for fc in action.fcurves:
        if node in fc.data_path:return [round(fc.evaluate(i),5) for i in range(1,2881)]
    raise ValueError(name+' '+str([f.data_path for f in action.fcurves]))
spray=curve('Condensate','Wake')
flame=curve('Spark | floor','Wake')
heat=curve('63 GP | Brake / M4 front under load','M4 thermal load')
meta=dict(spray=spray,flame=flame,heat=heat,parts=[])
print('Heat peak at',np.argmax(heat)+1,'flame at equality',flame[2580],flush=True)
v=[];t=[];n=0;j=0
for i,car in enumerate(CARS):
    for key in ['Spray','Ti']:
        o=bpy.context.scene.objects.get(key+' | '+car['name'])
        if not o:continue
        m=o.data;m.calc_loop_triangles()
        vert=data(m.vertices,'co',3)
        cols=[data(m.attributes[k].data,'value') for k in ['weight','delay']]
        tri=data(m.loop_triangles,'vertices',3,'<i4')
        meta['parts'].append([i,int(key=='Ti'),j,tri.size])
        v.append(np.concatenate([vert,*cols],axis=1))
        t.append(tri+n)
        n+=len(vert);j+=tri.size
vertices=np.concatenate(v);indices=np.concatenate(t)
meta['offset']=vertices.nbytes
head=json.dumps(meta,separators=(',',':')).encode();head+=b' '*(-len(head)%4)
(D/'wake.gz').write_bytes(gzip.compress(struct.pack('<I',len(head))+head+vertices.tobytes()+indices.tobytes(),compresslevel=4,mtime=0))
print('Spray mesh',vertices.shape,indices.shape)
