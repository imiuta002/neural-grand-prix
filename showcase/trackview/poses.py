"""Extract the exact continuous 60p master chassis and wheel transforms."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import bpy,numpy as np,json
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from race import CARS,coords,kph
from route import angle
D=ROOT/'build'/'trackview'
sc=bpy.context.scene
assert sc.frame_end==2880
def curves(obj):
    return {(fc.data_path,fc.array_index):fc for fc in obj.animation_data.action.fcurves}
poses=[]
for i,c in enumerate(CARS):
    n=c['name'];body=curves(sc.objects[n+' | chassis rig'])
    wheels=[curves(sc.objects[n+' | '+s+' slick']) for s in ['LF','RF','LR','RR']]
    ch=[body[path,j] for path in ['location','rotation_euler'] for j in range(3)]
    for w in wheels:
        ch.extend([w['rotation_euler',0],w['rotation_euler',2],w['location',2]])
    poses.append([])
    for frame in range(1,2881):
        t=8+(frame-1)/60
        s,x=coords(i,t)
        kmh=kph(t) if i==12 else (coords(i,t+.01)[0]-coords(i,t-.01)[0])*180
        poses[i].append([fc.evaluate(frame) for fc in ch]+[s,x,kmh,angle(s)])
a=np.array(poses,dtype='<f4')
print('EXPOSURES',a.shape,a[[0,-1],2580,-4:])
assert np.isfinite(a).all() and a[-1,2580,-4]==a[0,2580,-4]
a.tofile(D/'poses.bin')
