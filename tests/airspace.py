"""Line-of-sight audit. For all flown frames, check visibility at the nose,
engine cover and tail of 63, and check the true flight line against scenery."""
from pathlib import Path
import sys,json,math,os,bpy
from mathutils import Quaternion,Euler,Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from film import FRAMES,CARS,H
from detail_unit import curves,sample
target=Path(os.environ.get('SCENE','build/final-lap.blend')).resolve()
bpy.ops.wm.open_mainfile(filepath=str(target))
sc=bpy.context.scene
from unit2 import tracks
c=sc.camera;cd=c.data
eye=curves(c,'location');rot=curves(c,'rotation_quaternion')
opt=[curves(cd,k)[0] for k in ('lens','shift_x','shift_y')]
rigs={i:[curves(sc.objects[d['name']+' | chassis rig'],p)for p in ('location','rotation_euler')]for i,d in enumerate(CARS)}
report={}
todo=[]
def uv(pt):
    xyz=inv@(pt-a)
    assert xyz.z<0
    return [.5+xyz.x*mm/(-xyz.z*36)-sx,.5-(xyz.y*mm/(-xyz.z*36)-sy)/.45]
for x,y,style in tracks:
    if style!='aerial' and (style!='terrace' or not any('terrace' in m.name.lower() for m in sc.timeline_markers) or not os.getenv('TERRACES')):continue
    last=None;lastv=None;lastq=None
    data=[];rays=0
    for n in range(x,y+1):
        a=Vector(sample(eye,n));q=Quaternion(sample(rot,n))
        mm,sx,sy=sample(opt,n);inv=q.inverted()
        t=FRAMES[n-1].t
        d=dict(frame=n,alt=a.z,lens=mm,center={},blocked=[])
        if last is not None:
            dt=t-FRAMES[n-2].t
            v=(a-last)/dt
            d['speed_kmh']=v.length*3.6
            if lastv is not None:d['acc_mss']=(v-lastv).length/(.5*(dt+lastdt))
            diff=lastq.rotation_difference(q).angle
            d['pan_deg']=math.degrees(min(diff,2.*math.pi-diff))
            if (a-last).length>.01:todo.append((last,a,d,'flight'))
            lastv=v;lastdt=dt
        last=a;lastq=q
        for i in ([12,6,7] if x==1348 else [12,0,1] if x==2530 else [12,8,9] if x==945 else [12,1,2]):
            loc=Vector(sample(rigs[i][0],n));angle=Euler(sample(rigs[i][1],n),'XYZ').to_matrix()
            def cp(o):return loc+angle@Vector(o)
            center=cp((0,0,.43))
            d['center'][i]=uv(center)
            if i==H:
                for name,p in [('wing',(0,2.57,.17)),('deck',(0,-.33,.57)),('tail',(0,-2.21,.76)),('left',(-.8,.9,.32)),('right',(.8,.9,.32))]:
                    todo.append((a,cp(p),d,name));rays+=1
                support=[uv(cp((k*.97,j,z))) for j in (-2.38,2.83) for k in (-1,1) for z in (.07,.88)]
                d['safe']=min(min(u,1.-u,v,1.-v)for u,v in support)
        data.append(d)
    report[x]={'end':y,'frames':data,'rays':rays}
for ob in list(sc.objects):
    if ob.type!='MESH' or ob.parent or not ob.name.startswith('NGP | '):
        bpy.data.objects.remove(ob,do_unlink=True)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for start,end,d,point in todo:
    v=end-start
    if v.length<.1:continue
    hit,pos,_,_,ob,_=sc.ray_cast(dg,start,v.normalized(),distance=v.length-.04)
    if hit:d['blocked'].append([point,ob.name,round((pos-start).length,3)])
for x,row in report.items():
    data=row['frames']
    def bounds(k):
        xx=[r[k] for r in data if k in r]
        return (round(min(xx),3),round(max(xx),3))
    print('SHOT',x,len(data),{k:bounds(k) for k in ['lens','alt','speed_kmh','acc_mss','pan_deg','safe']},flush=True)
    blocked=[[r['frame'],r['blocked']]for r in data if r['blocked']]
    print('OBSTRUCTION',len(blocked),blocked[:2],flush=True)
    print('CENTER',[(r['frame'],list(map(lambda a:round(a,2),r['center'][12])))for r in data[::12]])
(root/'build'/(target.stem+'-sightlines.json')).write_text(json.dumps(report,indent=2))
if os.getenv('CHECK'):
    assert not any(pt[0] in ('flight','deck') for r in report.values()for d in r['frames']for pt in d['blocked'])
    assert min(d['safe']for r in report.values()for d in r['frames'])>0
