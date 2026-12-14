"""Keep the first slow exposure in sync with the selected chassis.
Camera handles only. Neither an on-frame pose nor a race clock changes.
"""
from pathlib import Path
import os,sys,json,math,bpy,hashlib
from mathutils import Vector, Quaternion, Euler
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'src'))
from film import CARS,FRAMES,PORTRAITS,H,N
from detail_unit import curves,sample
B=HERE/'build'
DOS=B/'entrance'
def digest(p):
    with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def transform(keys,n):
    return Vector(sample(keys[:3],n)),Euler(sample(keys[3:],n),'XYZ').to_quaternion()
RETURN_FRAMES=(584,828,1095,1293,1496,1676,1988,2222,2492,2710)
def project(cam,lens,rig,t,onboard=False):
    xyz,rot=transform(rig,t)
    loc=Vector(sample(cam[:3],t))
    inv=Quaternion(sample(cam[3:],t)).normalized().conjugated()
    l,sx,sy=sample(lens,t)
    def xy(point):
        r=inv@(xyz+rot@Vector(point)-loc)
        assert r.z<-.001
        return Vector(((-r.x/r.z*l/36-sx+.5)*3840,(r.y/r.z*l/36+sy)*3840+864))
    if onboard:return [xy(p) for p in [(0.,1.,.48),(0.,2.4,.2),(.7,1.6,.36),(-.7,1.6,.36)]]
    return [xy(p) for p in [(0.,0.,.46),(0.,2.4,.2),(0.,-2.2,.3),(.7,.95,.33),(-.7,-1.2,.24)]]
def detect(cam,lens,rig,frame):
    d=.16
    a,b,c=[project(cam,lens,rig,frame+s,onboard=frame in (1676,1677))for s in (-d,0,d)]
    return dict(trail=round(max((x-y).length for x,y in zip(a,c)),4),
        leading=round(max((x-y).length for x,y in zip(a,b)),4),
        trailing=round(max((x-y).length for x,y in zip(c,b)),4),
        asymmetry=round(max((x+z-2*y).length for x,y,z in zip(a,b,c)),4))
def align(sc,detail=False):
    assert sc.frame_start==1 and sc.frame_end==N and sc.render.fps==24
    assert 'slow_entry_optics' not in sc
    camera=sc.camera
    cam=curves(camera,'location')+curves(camera,'rotation_quaternion')
    lens=[curves(camera.data,k)[0]for k in ('lens','shift_x','shift_y')]
    rigs=[curves(sc.objects[c['name']+' | chassis rig'],'location')+
          curves(sc.objects[c['name']+' | chassis rig'],'rotation_euler') for c in CARS]
    keys={i:dict((round(p.co.x,2),j)for j,p in enumerate(fc.keyframe_points))for i,fc in enumerate(cam)}
    samples_before=[sample(cam,n)for n in range(1,N+1)]
    changes=[]
    for p in PORTRAITS:
        f=p.first+1
        assert abs(FRAMES[f-1].src-FRAMES[f-2].src-1.)<.0001
        ph=round(f-.36,2)
        r=rigs[p.car]
        before=detect(cam,lens,r,f)
        # This is the actual time used by a pre-roll handle in portraits.pick.
        # The car rig interpolates across the last full-rate frame, and so
        # will be farther back when the shutter opens than the profile clock.
        htime=f+p.offset(-.36)
        prev,q=transform(r,htime)
        aim,rot=transform(r,ph)
        change=(rot@q.conjugated()).normalized()
        mount=Vector(sample(cam[:3],ph))
        turn=Quaternion(sample(cam[3:],ph))
        R=(change@turn).normalized()
        if R.dot(turn)<0:R.negate()
        loc=aim+change@(mount-prev)
        for i,v in enumerate([*loc,*R]):
            key=cam[i].keyframe_points[keys[i][ph]]
            assert key.interpolation=='LINEAR' and abs(key.co.x-ph)<.00015
            key.co.y=v
        for fc in cam:fc.update()
        after=detect(cam,lens,r,f)
        record=dict(car=p.name,f=f,handle=ph,delta_m=(loc-mount).length,before=before,after=after,
                second=detect(cam,lens,r,f+1),last=detect(cam,lens,r,f+p.length-1))
        changes.append(record)
        print('MATCH',p.name,f,round(before['asymmetry'],2),round(after['asymmetry'],2),round(after['trail'],2),round(record['second']['trail'],2),flush=True)
    assert all(sample(cam,n)==q for n,q in enumerate(samples_before,1))
    sc['slow_entry_optics']='13 camera handles in sync with the bodies inside the incoming half exposure'
    return changes
def recover(sc):
    """On leaving the portrait, reflect the camera velocity in car space.
    The race clock varies across the cut. Transport the relative motion
    along the actual chassis path, with the pair's midpoint for the last shot.
    West terrace and two dedicated tracking shots have their own clocks.
    """
    assert 'slow_entry_optics' in sc and 'slow_return_optics' not in sc
    camera=sc.camera
    cam=curves(camera,'location')+curves(camera,'rotation_quaternion')
    lens=[curves(camera.data,k)[0]for k in ('lens','shift_x','shift_y')]
    rigs=[curves(sc.objects[c['name']+' | chassis rig'],'location')+
          curves(sc.objects[c['name']+' | chassis rig'],'rotation_euler') for c in CARS]
    keys={i:dict((round(p.co.x,2),j)for j,p in enumerate(fc.keyframe_points))for i,fc in enumerate(cam)}
    samples_before=[sample(cam,n)for n in range(1,N+1)]
    changes=[]
    ends={p.first+p.length+1:p for p in PORTRAITS}
    assert set(ends)-set(RETURN_FRAMES)=={704,945,1832}
    for f in RETURN_FRAMES:
        p=ends[f]
        car=p.car if f==1496 else H
        r=rigs[car]
        ph=round(f-.36,2)
        def frame(t):
            v,q=transform(r,t)
            if f==2710:
                other,b=transform(rigs[0],t)
                v=v.lerp(other,.5)
                q=q.slerp(b,.5)
            return v,q
        def rel(t):
            pos,rot=frame(t)
            eye=Vector(sample(cam[:3],t))
            turn=Quaternion(sample(cam[3:],t)).normalized()
            return rot.conjugated()@(eye-pos),rot.conjugated()@turn
        before=detect(cam,lens,r,f)
        x,q=rel(f)
        y,tq=rel(f+.36)
        offset=x+(x-y)
        previous=(q@tq.conjugated()@q).normalized()
        anchor,rotation=frame(ph)
        mount=Vector(sample(cam[:3],ph))
        old=Quaternion(sample(cam[3:],ph))
        loc=anchor+rotation@offset
        turn=(rotation@previous).normalized()
        if turn.dot(old)<0:turn.negate()
        for i,v in enumerate([*loc,*turn]):
            key=cam[i].keyframe_points[keys[i][ph]]
            assert key.interpolation=='LINEAR' and abs(key.co.x-ph)<.00015
            key.co.y=v
        for fc in cam:fc.update()
        after=detect(cam,lens,r,f)
        record=dict(car=CARS[car]['name'],following=p.name,f=f,handle=ph,delta_m=(loc-mount).length,
             before=before,after=after,second=detect(cam,lens,r,f+1))
        if f==2710:record['other']=detect(cam,lens,rigs[0],f)
        changes.append(record)
        print('RETURN',p.name,f,round(before['asymmetry'],2),round(after['asymmetry'],2),round(after['trail'],2),round(record['second']['trail'],2),round(record['delta_m'],3),flush=True)
    assert all(sample(cam,n)==q for n,q in enumerate(samples_before,1))
    sc['slow_return_optics']='10 incoming handles transported with the follow rigs'
    return changes
if __name__=='__main__':
    DOS.mkdir(exist_ok=True)
    base=B/'final-lap.blend'
    file=DOS/'picture-ready.blend'
    bpy.ops.wm.open_mainfile(filepath=str(base),load_ui=False,use_scripts=False)
    sc=bpy.context.scene
    data=align(sc,True)
    returns=recover(sc)
    sc.frame_set(2590)
    assert not bpy.utils.blend_paths(packed=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    report=dict(source=digest(base),sha256=digest(file),entries=data,returns=returns,centres=N)
    (DOS/'optics.json').write_text(json.dumps(report,indent=1,ensure_ascii=False))
    print('PREPARED',file)
