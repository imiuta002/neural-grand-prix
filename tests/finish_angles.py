"""Project actual tyres, body silhouettes, centre of front wings and front
hubs in the three additional angles. Validate continuity after saving the scene."""
import os,sys,bpy,json,math
from pathlib import Path
import numpy as np
from mathutils import Vector,Quaternion,Euler
HOME=Path(__file__).resolve().parents[1];B=HOME/'build'
sys.path.insert(0,str(HOME/'src'))
from iso_rigs import START,END
from detail_unit import sample,curves
from film import H,CARS,N,FRAMES
from portraits import car_cloud
from race import coords
key=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'air'
target=B/('replay-'+key+'.blend')
report=json.loads(target.with_suffix('.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(target))
sc=bpy.context.scene
cam=sc.camera;cd=cam.data
ep=curves(cam,'location');qr=curves(cam,'rotation_quaternion')
op=[curves(cd,p)[0]for p in ('lens','dof.focus_distance','dof.aperture_fstop','shift_x','shift_y')]
shutter=curves(sc,'render.motion_blur_shutter')[0]
assert sc['viewpoint']==key
assert not [x for x in bpy.utils.blend_paths(absolute=True,packed=False) if x and not x.startswith('<')]
rows=[];rays=[]
rigs=[sc.objects[CARS[i]['name']+' | chassis rig']for i in [0,H]]
mounts=[(curves(o,'location'),curves(o,'rotation_euler'),car_cloud(sc,CARS[i]))for o,i in zip(rigs,[0,H])]
for n in range(START,END+1):
    at=Vector(sample(ep,n));q=Quaternion(sample(qr,n))
    lens,focus,stop,dx,dy=sample(op,n)
    expected=report['poses'][str(n)]
    assert np.max(abs(np.asarray(at)-expected['eye']))<.00005
    assert abs(Quaternion(expected['q']).dot(q))>.999999
    assert abs(shutter.evaluate(n)-expected['shutter'])<.0001
    assert np.max(abs(np.asarray(sample(op,n))-expected['glass']))<.00005
    tr=np.asarray(q.to_matrix())
    r={'frame':n,'phase':FRAMES[n-1].t,'station_gap':coords(H,FRAMES[n-1].t)[0]-coords(0,FRAMES[n-1].t)[0],
       'blocked':[],'cars':[]}
    for j,(ls,qs,pts) in enumerate(mounts):
        loc=Vector(sample(ls,n));m=Euler(sample(qs,n),'XYZ').to_matrix()
        # On-board shot looks through the two near hub centres (52 RF,
        # 63 LF). The midpoint of the front axle is hidden by the chassis.
        hub=sc.objects[('Claude | RF' if j==0 else 'GPT-6.3 | LF')+' slick'].location
        v=np.vstack([pts,[0.,2.948,.125],list(hub),[0,0,.427]])
        world=v@np.asarray(m).T+np.asarray(loc)
        z=(world-np.asarray(at))@tr
        points=z[:,:2]/-z[:,2:3]*(lens/36.)-np.array([dx,dy])
        pix=points*np.array([1.,-1/.45])+.5
        own=key=='cam' and j==int(n<2810)
        inside=pix[:-3][z[:-3,2]<-.025]
        u,v=inside.min(axis=0) if len(inside) else (-1.,-1.)
        right,b=inside.max(axis=0) if len(inside) else (2.,2.)
        r['cars'].append(dict(mount=own,safe=None if own else min(u,v,1.-right,1.-b),box=[u,v,right,b],nose=pix[-3].tolist(),hub=pix[-2].tolist(),centre=pix[-1].tolist()))
        for label,pt in [('tip',(0.,2.948,.125)),('engine',(0,0,.55)),('tail',(0,-2.2,.90)),('left',(-.81,1.72,.34)),('right',(.81,1.72,.34))]:
            rays.append((r,at,loc+m@Vector(pt),j,label))
    r['screen_nose_px']=(r['cars'][1]['nose'][0]-r['cars'][0]['nose'][0])*1920.
    r['screen_hub_px']=(r['cars'][1]['hub'][0]-r['cars'][0]['hub'][0])*1920.
    rows.append(r)
for ob in list(sc.objects):
    if ob.type!='MESH' or ob.parent or not ob.name.startswith('NGP | '):bpy.data.objects.remove(ob,do_unlink=True)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for r,a,b,j,label in rays:
    d=b-a
    if d.length<.2:continue
    ok,_,_,_,obj,_=sc.ray_cast(dg,a,d.normalized(),distance=d.length-.06)
    if ok:r['blocked'].append([j,label,obj.name])
cuts=report['cuts']+[END+1]
print('ANGLE',key,cuts,len(rows),len(rays))
for x,y in zip(cuts,cuts[1:]):
    seg=rows[x-START:y-START]
    worst=min((c['safe'],r['frame'],j)for r in seg for j,c in enumerate(r['cars']) if not c['mount'])
    blocked=[r for r in seg if r['blocked']]
    issues=[r['frame']for r in blocked if any(b[1]=='engine'for b in r['blocked'])]
    print('SHOT',x,'worst',round(worst[0],3),worst[1:],'block',len(blocked),'deck',issues[:15],'obs',sorted(set(b[2]for r in blocked for b in r['blocked']))[:4])
for r in rows:
    if 2856<=r['frame']<=2860:
        print('TIP',r['frame'],round(r['station_gap'],4),'nose',round(r['screen_nose_px'],3),'hub',round(r['screen_hub_px'],3))
save=dict(viewpoint=key,start=START,last=END,cuts=report['cuts'],samples=len(rows),rays=len(rays),frames=rows)
(B/'quality'/('angles-'+key+'.json')).write_text(json.dumps(save,indent=2))
if os.getenv('CHECK'):
    assert all(not r['blocked']for r in rows if 2838<=r['frame']<=2876)
    if key in ('cam','air'):
        assert min(c['safe']for r in rows for c in r['cars'] if not c['mount'])>.01
        assert not any(r['blocked'] for r in rows if 2791<=r['frame']<=2905)
    keygap='screen_hub_px' if key=='cam' else 'screen_nose_px'
    previous,level,passed=[rows[i-START][keygap] for i in (2857,2858,2859)]
    assert previous*passed<0 and abs(level)<.52,(previous,level,passed)
    print('PASS',key,flush=True)
