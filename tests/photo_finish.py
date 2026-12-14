"""Measure the physical lap, film speed and visible overtake in the final .blend."""
import bpy,sys,json,math,os
from pathlib import Path
import numpy as np
from mathutils import Vector, Euler, Quaternion
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from film import *
from race import coords
from portraits import car_cloud
from detail_unit import curves,sample
scenepath=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'build/final-lap.blend'
bpy.ops.wm.open_mainfile(filepath=str(Path(scenepath).resolve()))
sc=bpy.context.scene
cam=sc.camera
cd=cam.data
origin=curves(cam,'location');rotation=curves(cam,'rotation_quaternion')
glass=[curves(cd,key)[0] for key in ('lens','shift_x','shift_y')]
cars={}
for j in (0,H):
    rig=sc.objects[CARS[j]['name']+' | chassis rig']
    cars[j]=curves(rig,'location'),curves(rig,'rotation_euler'),car_cloud(sc,CARS[j])
rows=[]
hud=[];noses=[];light=[]
rays=[]
for n in range(CHASE+1,CLEAR+1):
    k=n-1
    src=FRAMES[k].src; t=src/FPS
    assert abs(outtime(t)*FPS-k)<1.e-7
    at=Vector(sample(origin,n))
    az=Quaternion(sample(rotation,n)).to_matrix()
    mm,sx,sy=sample(glass,n)
    s,x=coords(H,t)
    v,y=coords(0,t)
    row=dict(frame=n,preview_s=(n-2566)/FPS,source_s=t,delta_m=s-v,rate=FRAMES[k+1].src-src,
             travel_m=s,lens=mm,racers=[])
    for j in [0,H]:
        trs,rot,cloud=cars[j]
        loc=Vector(sample(trs,n))
        basis=Euler(sample(rot,n),'XYZ').to_matrix()
        # The central front-wing tip, the silhouette and the number in projection.
        vertices=np.vstack([cloud,[0.,2.948,.125],[0.,1.835,.36]])
        world=vertices@np.asarray(basis).T+np.asarray(loc)
        view=(world-np.asarray(at))@np.asarray(az)
        assert view[:,2].max()<0.
        p=view[:,:2]/-view[:,2:3]*(mm/36.)-np.array([sx,sy])
        uv=p*np.array([1.,-1/.45])+.5
        u,v=uv[:-2].min(axis=0);r,b=uv[:-2].max(axis=0)
        assert u>.02 and r<.98 and b<.976 and v>.02,(n,j,u,v,r,b)
        if np.any((uv[:,0]<.215)&(uv[:,1]<.199)):
            hud.append([n,j,round(float(v),4)])
        row['racers'].append(dict(lane=j,box=[u,v,r,b],tip=uv[-2].tolist(),number=uv[-1].tolist()))
        for offset in [(0.,0.,.55),(0.,2.82,.125),(0.,-2.29,.76),(-.93,1.57,.32),(.95,-1.6,.31)]:
            rays.append((n,j,at,loc+basis@Vector(offset)))
    orange,white=row['racers']
    gap=white['tip'][0]-orange['tip'][0]
    row['screen_gap']=gap
    noses.append(gap)
    light.append((mm,src))
    rows.append(row)
rem=[]
for ob in list(sc.objects):
    if ob.type!='MESH' or ob.parent or not ob.name.startswith('NGP | '):
        bpy.data.objects.remove(ob,do_unlink=True)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for n,j,a,z in rays:
    d=z-a
    ok,loc,normal,idx,ob,mat=sc.ray_cast(dg,a,d.normalized(),distance=d.length-.055)
    if ok:rem.append((n,j,ob.name,round((loc-a).length,3)))
speeds=np.diff([v['travel_m'] for v in rows])
jump=np.diff(speeds)
switches=np.where(np.diff(np.signbit(noses)))[0]+CHASE+2
print('HUD',len(hud),hud[:6],'static visibility',len(rem),rem[:3])
print('Nose crossover',switches,'gap on the beat',round(noses[LEVEL-CHASE]*3840,2),'px')
print('Travel',np.min(speeds),np.max(speeds),'max step',abs(jump).max(),flush=True)
print('FRAME  LENS    METRES   NOSE X       BOUNDS')
for row in rows:
    if row['frame']%7==0 or row['frame'] in [2710,2752,2788,2858,2905]:
        print('%4d %7.2f %7.3f  %6.3f'%(row['frame'],row['lens'],row['delta_m'],row['screen_gap']),
             ' '.join('(%.2f-%.2f, %.2f-%.2f)'%(r['box'][0],r['box'][2],r['box'][1],r['box'][3]) for r in row['racers']))
report=dict(start=CHASE+1,cross=LEVEL+1,end=CLEAR,occluded=rem,rays=len(rays),title_conflicts=hud,
            tip_change=switches.tolist(),max_step_m=float(abs(jump).max()),measurements=rows)
(root/'build/photo-finish.json').write_text(json.dumps(report,ensure_ascii=False))
assert len(switches)==1 and abs(switches[0]-(LEVEL+1))<=1
assert all(a['delta_m']<b['delta_m'] for a,b in zip(rows,rows[1:]))
assert abs(jump).max()<.013 and np.min(speeds)>1.78
assert not rem and not hud
print('PASS held both cars in shot until the pass was complete')
