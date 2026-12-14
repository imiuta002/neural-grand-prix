"""Inspect the actual lamp, steering, axle and position curves in the released .blend.
Run: blender -b --factory-startup --python-exit-code 1 -P tests/grid_motion.py
"""
import sys,math,bpy,json
from pathlib import Path
import numpy as np
from mathutils import Vector,Euler,Quaternion
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home/'src'))
from film import *
from race import heading,angle,coords,road,clock
from detail_unit import sample,curves
from portraits import car_cloud
source=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else home/'build/final-lap.blend'
bpy.ops.wm.open_mainfile(filepath=str(source.resolve()))
scene=bpy.context.scene
out={'fps':FPS,'launch_frame':422,'first_follow_frame':428}
lamp=[]
for j in range(1,6):
    tree=bpy.data.materials[f'NGP | Lights {j}'].node_tree
    fc=tree.animation_data.action.fcurves[0]
    series=np.asarray([fc.evaluate(k) for k in range(1,489)])
    assert all(v.interpolation=='CONSTANT' for v in fc.keyframe_points)
    assert np.all(series[399:421]==13.5) and np.all(series[421:]==0.)
    lamp.append(np.where(np.diff(series)!=0.)[0].tolist())
out['lamp_changes']=[[n+2 for n in row] for row in lamp]
assert out['lamp_changes']==[[333,422],[350,422],[367,422],[384,422],[400,422]]
assert next(a for a,t in CUTS if t=='Launch')==427
c0=curves(scene.camera,'location')
assert max((Vector(sample(c0,n))-Vector(sample(c0,n+1))).length for n in range(419,427))<.12
assert (Vector(sample(c0,427))-Vector(sample(c0,428))).length>50
fleet=[];cars={};positions=[]
ts=np.arange(421.,488.01,.125)
for i,c in enumerate(CARS):
    ob=scene.objects[c['name']+' | chassis rig']
    tr=curves(ob,'location');rot=curves(ob,'rotation_euler')
    p=np.asarray([sample(tr,k) for k in ts])
    yaw=np.asarray([rot[2].evaluate(k) for k in ts])
    perframe=np.degrees(np.diff(yaw[::8]))
    if i in [10,6,4,H]:cars[i]=tr,rot,car_cloud(scene,c)
    homebox=np.asarray(sample(tr,1)[:2])
    assert max(np.linalg.norm(np.array(sample(tr,k)[:2])-homebox) for k in range(1,423))<.00001
    assert np.all(np.diff(p[8:,1])>=0.),(i,'rolled back')
    assert np.all(np.diff(p[8::8,1])>0.),(i,'missing forward motion')
    assert np.max(np.abs(perframe))<1.1 and np.min(np.cos(yaw))>.99,(i,'spin')
    assert np.max(np.abs(np.diff(yaw)))<math.radians(1.1/8+.0002)
    assert abs(p[8,0]-(-3 if i%2==0 else 3))<.0001
    assert abs(p[8,1]+8*(i+1))<.0001
    travel=np.hypot(*np.diff(p[8::8,:2],axis=0).T)
    alphas=np.diff(yaw[8::8])
    wheels={}
    for w in ob.children:
        if 'radius' not in w:continue
        spin,_,steer=curves(w,'rotation_euler')
        a=np.asarray([spin.evaluate(n) for n in range(422,489)])
        b=np.asarray([steer.evaluate(n) for n in range(421,489)])
        assert np.max(np.abs(b))<=.0601 and np.max(np.abs(np.diff(b)))<.034
        assert np.max(np.diff(a))<.00001
        dist=-np.diff(a)*w['radius']
        expected=np.maximum(0.,travel+alphas*w.location.x)
        mismatch=float(abs(dist-expected).sum()/expected.sum())
        assert mismatch<.026,(i,w.name,mismatch)
        wheels[w.name]={'max_steering_deg':round(float(max(abs(np.degrees(b)))),5),
                   'rolling_error_pct':round(mismatch*100,5),'turns':round(float((a[0]-a[-1])/math.tau),5)}
    assert len(wheels)==4
    row={'name':c['name'],'max_yaw_step_deg':round(float(max(abs(perframe))),6),
         'first_forward_mm':round(float(travel[0]*1000),5),'wheels':wheels}
    fleet.append(row)
    # Independently reconstruct race progress by projecting the saved position
    # onto the circuit tangent. Use one millimetre as the tolerance for a tie.
    progress=[]
    for n,f in enumerate(FRAMES,1):
        t=clock(f.t);s,x=coords(i,t);a=angle(s)
        dx,dy,z=Vector(sample(tr,n))-road(s,x)
        progress.append(s+dx*math.sin(a)+dy*math.cos(a))
    positions.append(progress)
out['cars']=fleet
out['largest_yaw_step_degrees']=max(r['max_yaw_step_deg'] for r in fleet)
print('GRID',out['lamp_changes'],'max step',out['largest_yaw_step_degrees'],flush=True)
stations=np.asarray(positions)
order=13-np.sum(stations[:H] < stations[H]-.001,axis=0)
changes=(np.where(np.diff(order)!=0)[0]+2).tolist()
assert changes==POSITION_CHANGES,(changes,POSITION_CHANGES)
assert np.all(np.diff(stations[:H],axis=0)<0.)
assert np.all(order==np.asarray([on_track_position(f.t) for f in FRAMES]))
out['position_changes']=changes
print('LEADERBOARD',changes,flush=True)
first=[n for n in range(1,N+1) if stations[H,n-1]+2.948>=2699.999][0]
assert first==2972 and abs(stations[H,first-1]+2.948-2700)<.001
out['finish_frame']=first;out['winning_margin_m']=round(float(stations[H,first-1]-stations[0,first-1]),4)
print('LINE',first,out['winning_margin_m'],flush=True)
cam=scene.camera
lens=[curves(cam.data,key)[0] for key in ('lens','shift_x','shift_y')]
rot=curves(cam,'rotation_quaternion')
tests=[];rays=[];hits=[]
for start,end,car in [(704,731,10),(1520,1579,6),(1832,1891,4)]:
    gap=[];edges=[];hud=[]
    for n in range(start,end+1):
        loc=Vector(sample(c0,n));q=Quaternion(sample(rot,n)).to_matrix()
        mm,x,y=sample(lens,n)
        front=[]
        for i in (car,H):
            p,a,cloud=cars[i]
            center=Vector(sample(p,n))
            matrix=Euler(sample(a,n),'XYZ').to_matrix()
            verts=np.vstack((cloud,[[0.,float(cloud[:,1].max()),.125]]))
            obj=(verts@np.asarray(matrix).T+np.asarray(center-loc))@np.asarray(q)
            assert obj[:,2].max()<-.3
            uv=(obj[:,:2]/-obj[:,2:]*mm/36-np.asarray([x,y]))*np.asarray([1,-1/.45])+.5
            edges.append(float(min(uv.min(),1.-uv.max())))
            if np.any((uv[:,0]<.215)&(uv[:,1]<.199)):hud.append([n,i])
            front.append(float(uv[-1,0]))
            for offset in [(0.,0.,.48),(0.,2.41,.12),(0.,-1.93,.8)]:
                rays.append((n,i,loc,center+matrix@Vector(offset)))
        gap.append(front[1]-front[0])
    switch=(np.where(np.diff(np.signbit(gap)))[0]+start+1).tolist()
    print('TRACK',car,'projection crossover',switch,'min margin',min(edges),'HUD',len(hud),hud[:4],flush=True)
    tests.append(dict(car=CARS[car]['name'],first=start,last=end,frames=end-start+1,screen_x_crossings=switch,min_margin=min(edges),corner_hud=hud))
    assert min(edges)>.04 and not hud
    if car in [6,4]:
        assert switch==[1544 if car==6 else 1868]
out['duo']=tests
for ob in list(scene.objects):
    if ob.type!='MESH' or ob.parent or not ob.name.startswith('NGP | '):bpy.data.objects.remove(ob,do_unlink=True)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for n,i,a,b in rays:
    d=b-a
    ok,x,_,_,mesh,_=scene.ray_cast(dg,a,d.normalized(),distance=d.length-.035)
    if ok:hits.append((n,i,mesh.name))
print('BRIDGE',len(rays),'hits',len(hits),hits[:8],flush=True)
out.update(rays=len(rays),static_obstructions=hits)
assert not hits
(home/'build/grid-motion.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
print('PASS',len(fleet),'cars',sum(len(row['wheels']) for row in fleet),'wheels')
