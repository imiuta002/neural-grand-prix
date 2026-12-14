"""Bake the 80-second editorial timeline, including six dedicated macro/tracking cameras.
Run under Blender 4.5 from the project directory. Never modifies the 60 s original."""
import bpy,sys,time,os,math,json
from pathlib import Path
from mathutils import Vector,Quaternion,Euler
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from cut import *
from shoot import configure,channels
from math import pi,sin,cos,radians
env=os.getenv
# local camera path, local aim, focal length, roll angle, aperture, focus bias (metres)
GLASS={
 'trumpets':(11,(-.820,-1.39,1.138),(-.718,-.778,1.100),(-.075,-.961,.679),(-.063,-.863,.684),51,43,-7,-2,3.7,-.01,-.06),
 'cockpit':(10,(-.922,-.47,1.604),(-.473,-.609,1.75),(-.052,.117,.55),(-.028,.198,.558),36,39,2,9,2.55,0,.0),
 'gold':(9,(-1.855,2.370,.335),(-1.717,1.55,.555),(-.954,1.835,.392),(-.959,1.737,.347),39,35.3,-5,6,4.0,.00,-.025),
 'sill':(12,(-2.435,-1.16,.243),(-2.49,.49,.552),(-.805,-.347,.245),(-.802,-.244,.362),38,36,6,-3,3.25,-.008,.018),
 'lime':(6,(-2.84,-1.20,.38),(-3.53,.91,.84),(-.80,-.332,.32),(-.60,-.18,.452),41,34,-6,-3,5.0,0,0),
 'pink':(2,(2.46,.95,.345),(3.29,-.82,.573),(.791,-.182,.364),(.704,-.29,.421),35.5,32,6,2,4.3,0,0)}
def lerp(a,b,u):return (1-u)*a+u*b
def curves(ob,path):
    return sorted([f for f in ob.animation_data.action.fcurves if f.data_path==path],key=lambda a:a.array_index)
def sample(fcs,f):return tuple(a.evaluate(f) for a in fcs)
def pose(key,u,src,mounts):
    (i,aa,ab,ba,bb,la,lb,ta,tb,stop,da,db)=GLASS[key]
    u=u*.72+.28*u*u*(3-2*u)
    tr,rot=mounts[i]
    rig=Vector(sample(tr,src));r=Euler(sample(rot,src),'XYZ')
    def arm(q):
        v=Vector(q);v.rotate(r);return rig+v
    a=arm(lerp(Vector(aa),Vector(ab),u));b=arm(lerp(Vector(ba),Vector(bb),u))
    q=(b-a).to_track_quat('-Z','Y')@Euler((0.,0.,radians(lerp(ta,tb,u)))).to_quaternion()
    return tuple(a),tuple(q),lerp(la,lb,u),(b-a).length+lerp(da,db,u),stop
def reform(fc,times,values):
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(times))
    fc.keyframe_points.foreach_set('co',[v for t,w in zip(times,values) for v in (t,w)])
    for k in fc.keyframe_points:k.interpolation='LINEAR'
    fc.update()
def bake(scene):
    cam=scene.camera;cd=cam.data
    pos=curves(cam,'location');rot=curves(cam,'rotation_quaternion');optics=[curves(cd,p)[0] for p in ['lens','dof.focus_distance','dof.aperture_fstop']]
    mounts={}
    for i,*_ in GLASS.values():
        car=scene.objects[CARS[i]['name']+' | chassis rig']
        mounts[i]=(curves(car,'location'),curves(car,'rotation_euler'))
    lensdata=[];rotdata=[];eyedata=[];cam_times=[];sample_times=[]
    cutset={a for a,n in CUTS}
    durations={k:sum(f.kind==k for f in FRAMES) for k in DETAILS}
    for k in range(-1,N+1):
        fr=FRAMES[k] if 0<=k<N else Exposure(-1. if k<0 else 1440.,'',0.,1)
        handles=([-.36] if k in cutset else [])+[0.]+([.36] if k+1 in cutset else [])
        for d in handles:
            step=(fr.src-FRAMES[k-1].src if d<0 and 0<k<N else FRAMES[k+1].src-fr.src if d>0 and 0<=k<N-1 else 1./max(fr.rate,1))
            f=fr.src+1+d*step
            if fr.kind in DETAILS:
                u=fr.u+d/(durations[fr.kind]-1)
                a,q,l,focus,stop=pose(fr.kind,u,f,mounts)
            else:
                a=sample(pos,f);q=sample(rot,f);l,focus,stop=sample(optics,f)
            if rotdata and Quaternion(q).dot(Quaternion(rotdata[-1]))<0:q=tuple(-x for x in q)
            cam_times.append(k+1+d);sample_times.append(f)
            eyedata.append(a);rotdata.append(q);lensdata.append((l,focus,stop))
    keep={cam.animation_data.action.name,cd.animation_data.action.name}
    for curveset,data in [(pos,eyedata),(rot,rotdata),(optics,lensdata)]:
        for c,vals in zip(curveset,zip(*data)):reform(c,cam_times,vals)
    count=0
    for action in bpy.data.actions:
        if action.name in keep:continue
        for fc in action.fcurves:
            pts=fc.keyframe_points
            if len(pts)==1442:
                dest=range(0,N+2)
                values=[fc.evaluate(x) for x in [0.]+[a.src+1 for a in FRAMES]+[1441.]]
                reform(fc,dest,values)
            elif len(pts)==1492:
                reform(fc,cam_times,[fc.evaluate(f) for f in sample_times])
            else:
                for pt in pts:
                    u=pt.co.x-1
                    delta=to_out(u)-u
                    pt.co.x+=delta
                    pt.handle_left.x+=delta;pt.handle_right.x+=delta
                fc.update()
            count+=1
    import inserts
    inserts.make()
    scene.timeline_markers.clear()
    for i,(frame,title) in enumerate(CUTS):scene.timeline_markers.new(f'{i+1:02} | {title}',frame=frame+1)
    scene.frame_end=N;scene.frame_set(308);scene.render.filepath='//frames/edition_'
    scene['edition']='NEURAL GRAND PRIX • #63 / 80 s'
    scene['frame_rates']='24 fps | detail inserts | slow motion captured at 48, 72 and 96 fps'
    print('BAKED',count,'curves + 10 camera curves',len(CUTS),'shots',flush=True)
def main():
    full=HOME/'build'/'edition.blend'
    fresh=env('BAKE') or not full.exists()
    bpy.ops.wm.open_mainfile(filepath=str(HOME/'build'/'neural-gp.blend' if fresh else full))
    sc=bpy.context.scene
    if fresh:
        bake(sc)
        if env('SAVE'):
            sc.render.resolution_x=3840;sc.render.resolution_y=1728;sc.cycles.samples=14
            bpy.context.preferences.filepaths.save_version=0
            bpy.ops.wm.save_as_mainfile(filepath=str(full),compress=True)
    if env('STOP'):return
    configure(sc);sc.frame_end=N
    folder=HOME/'build'/env('DIR','details-scans');folder.mkdir(exist_ok=True,parents=True)
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args:frames=[int(k) for k in args]
    elif env('SCAN'):
        frames=[]
        for key in GLASS:
            fs=[i+1 for i,f in enumerate(FRAMES) if f.kind==key];frames.extend((fs[0],fs[len(fs)//2],fs[-1]))
    else:
        frames=[i for i,f in enumerate(FRAMES,1) if not f.base and int(env('START','1'))<=i<=int(env('END','1920'))]
    start=time.time()
    for n in frames:
        out=folder/frame_name(n)
        if env('RESUME') and out.exists() and out.stat().st_size>2048:continue
        tt=time.time();sc.frame_set(n)
        sc.render.filepath=str(out.with_suffix('.part.png'))
        bpy.ops.render.render(write_still=True)
        os.replace(sc.render.filepath,out)
        print('READY',n,round((n-1)/FPS,3),round(time.time()-tt,3),round(time.time()-start,3),FRAMES[n-1].kind,flush=True)
if __name__=='__main__':main()
