"""High-speed unit. A continuous 3D orbit around each moving car.
The same car, lighting, pack and asphalt remain in shot. One ID pass makes
it possible to run the matching race number BEHIND the physical chassis.
"""
import os,sys,json,math,time,bpy
from pathlib import Path
import numpy as np
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from math import sin,cos,pi,radians
from mathutils import Vector,Quaternion,Euler
from film import *
from detail_unit import curves,reform,sample
from shoot import configure,channels
env=os.getenv
# Rig in car coordinates. Azimuth 0 = down the nose, positive shows the right side.
# azA azB, eye heights, lens radius, roll A/B, fraction of display occupied, f/stop.
RIGS={
 'GPT-3':(100,60,2.8,1.1,6.20,-3.5,1.8,.59,1.94),
 'GPT-4':(-29,-75,.64,1.32,7.70,1.8,-2.5,.60,2.1),
 'GPT-5':(118,48,.38,1.36,6.98,5.3,-2.4,.59,2.22),
 'GPT-6.3':(-87,-29,1.49,.365,8.24,-3.5,2.35,.61,1.88),
 'DeepSeek':(-41,-97,2.77,.55,7.08,-4.8,1.25,.59,2.1),
 'Grok':(70,21,.32,1.06,8.15,1.5,-3.9,.60,1.8),
 'GLM':(-123,-55,.66,1.38,6.93,4.8,-2.9,.59,2.3),
 'Qwen':(-45,-105,.89,3.9,7.91,-6.1,3.2,.58,2.1),
 'Muse':(116,54,2.76,.38,7.82,-3.6,-1.2,.60,2.1),
 'Kimi':(-81,-25,.47,1.83,6.3,-4.2,2.85,.58,2.25),
 'MiniMax':(39,94,2.28,.64,5.91,-4.2,1.3,.60,2.1),
 'Gemini':(109,56,.54,2.77,7.98,1.8,4.4,.58,2.22),
 'Claude':(-86,-24,1.78,.45,8.47,3.1,-1.7,.60,1.92)}
def mix(a,b,t):return a+(b-a)*t
def car_cloud(scene,c):
    rig=scene.objects[c['name']+' | chassis rig']
    body=scene.objects[c['name']+' | body and aero']
    m=body.data
    v=np.zeros(len(m.vertices)*3,dtype=np.float32)
    m.vertices.foreach_get('co',v)
    pts=[v.reshape(-1,3)]
    # Axisymmetric support for the slick tyres eliminates sub-pixel zoom pumping.
    for w in rig.children:
        if 'radius' not in w:continue
        x,y,z=w.location
        pts.append(np.asarray([[x+w['width']*.5*a,y+w['radius']*cos(b),z+w['radius']*sin(b)] for b in np.arange(160)*pi/80 for a in (-1.,1.)]))
    # Retain the most external vertex in every direction on a Fibonacci sphere.
    vertices=np.vstack(pts).astype(np.float32)
    lo=vertices.min(axis=0);hi=vertices.max(axis=0)
    print('DIMS',c['name'],list(map(float,lo)),list(map(float,hi)),flush=True)
    inds=set()
    for j in range(360):
        z=2*(j+.5)/360-1;h=(1-z*z)**.5;a=j*2.3999632
        vec=np.array([h*cos(a),h*sin(a),z],dtype=np.float32)
        inds.add(int((np.einsum('ij,j->i',vertices,vec)).argmax()))
    return vertices[sorted(inds),:]
def pick(p,j,base,mounts,clouds):
    car=p.car;c=CARS[car];name=c['name']
    u=j/(p.length-1);v=.66*u+.34*u*u*(3-2*u)
    az0,az1,z0,z1,r,r0,r1,width,stop=RIGS[name]
    az=radians(mix(az0,az1,v));side=1 if az0>0 else -1
    r=r*(1.04-.085*v-.018*sin(v*pi))
    af=Vector((r*sin(az),r*cos(az)+.18,mix(z0,z1,v)))
    aim=Vector((.0,.17,.42 if name=='GPT-3' else .47))
    oq=(aim-af).to_track_quat('-Z','Y')@Euler((0.,0.,radians(mix(r0,r1,v)))).to_quaternion()
    pts=np.einsum('ij,jk->ik',clouds[car]-np.array(af),np.array(oq.to_matrix()))
    assert pts[:,2].max()<-.25
    proj=pts[:,:2]/-pts[:,2:3];lo=proj.min(axis=0);hi=proj.max(axis=0);mid=(lo+hi)/2
    w=width*(.92+.071*v+.073*sin(v*pi))
    a=w/(hi[0]-lo[0]);b=.659*.45/(hi[1]-lo[1])
    zoom=(a**(-18.)+b**(-18.))**(-1./18.)
    lens=zoom*36
    size=(hi-lo)*zoom/np.array([1.,.45])
    # Only a restrained lateral drift. Keep all four tyres and the wing on-screen.
    cx=.5+side*(.158-.013*sin(pi*v)+.006*(1-2*v))
    cy=.59+.018*sin(pi*v)-.021*(mix(z0,z1,v)-1.)
    sx=.5+mid[0]*zoom-cx;sy=(cy-.5)*.45+mid[1]*zoom
    # The lens holds the outer nose and the sidepod lettering together.
    focus=(aim-af).length-(.48+.56*abs(cos(az)))*min(r,7.5)/7.5
    tr,rot=mounts[car]
    pos=Vector(sample(tr,base));q=Euler(sample(rot,base),'XYZ').to_quaternion()
    box=[cx-size[0]*.5,cy-size[1]*.5,cx+size[0]*.5,cy+size[1]*.5]
    return tuple(pos+q@af),tuple(q@oq),[lens,focus,stop,sx,sy],dict(box=list(map(float,box)),az=math.degrees(az),cx=cx,cy=cy,side=side,lens=lens,distance=focus)
def assign_index(sc):
    for i,c in enumerate(CARS):
        for ob in sc.objects[c['name']+' | chassis rig'].children:
            if ob.name.endswith(('aero','slick')) or ob.name.startswith('Macro kit'):ob.pass_index=i+1
def masks(sc,folder):
    folder.mkdir(exist_ok=True,parents=True)
    bpy.context.view_layer.use_pass_object_index=True
    bpy.context.view_layer.update()
    tree=sc.node_tree;nodes=tree.nodes
    src=next(n for n in nodes if n.type=='R_LAYERS')
    out=nodes.new('CompositorNodeOutputFile')
    out.base_path=str(folder.resolve());out.file_slots[0].path='plate_'
    out.format.file_format='PNG';out.format.color_mode='BW';out.format.color_depth='8';out.format.compression=10
    out.format.color_management='OVERRIDE'
    out.format.view_settings.view_transform='Raw';out.format.view_settings.look='None'
    out.format.view_settings.exposure=0;out.format.view_settings.gamma=1.
    mat=nodes.new('CompositorNodeIDMask');mat.use_antialiasing=True
    tree.links.new(src.outputs['IndexOB'],mat.inputs[0]);tree.links.new(mat.outputs[0],out.inputs[0])
    return mat
def bake(sc):
    import continuity
    continuity.reline(sc)
    cam=sc.camera;cd=cam.data
    pos=curves(cam,'location');rot=curves(cam,'rotation_quaternion')
    optics=[curves(cd,p)[0] for p in ['lens','dof.focus_distance','dof.aperture_fstop']]
    mounts={};clouds={}
    for i,c in enumerate(CARS):
        rig=sc.objects[c['name']+' | chassis rig']
        mounts[i]=(curves(rig,'location'),curves(rig,'rotation_euler'))
        clouds[i]=car_cloud(sc,c)
    cam_times=[];sample_times=[];eyedata=[];rotdata=[];lensdata=[];poses={}
    cutset={k for k,n in CUTS}
    from final_lap import plan
    action_unit=plan(mounts,clouds)
    action_unit.update(continuity.pickups(mounts,clouds))
    for k in range(-1,N+1):
        fr=FRAMES[k] if 0<=k<N else Frame(0,-1. if k<0 else float(cut.N))
        for d in ([-.36] if k in cutset else [])+[0.]+([.36] if k+1 in cutset else []):
            if fr.portrait:
                p=fr.portrait;j=k-p.first+d;base=p.base+1+p.offset(j)
                a,q,l,box=pick(p,j,base,mounts,clouds)
                if d==0:poses[str(k+1)]={**box,'name':p.name,'u':j/(p.length-1),'base':base}
            elif (k,d) in action_unit:
                a,q,l,base=action_unit[(k,d)]
            elif k+1 in TURN_FRAMES and fr.kind in ('lime','pink'):
                from detail_unit import pose
                marks=cut.FRAMES[int(fr.base)]
                base=fr.exposure+1+d
                length=sum(g.kind==fr.kind for g in cut.FRAMES)
                a,q,mm,focus,stop=pose(fr.kind,marks.u+d/(length-1),base,mounts)
                l=[mm,focus,stop,0.,0.]
            else:
                base=fr.exposure+1+d
                a=sample(pos,base);q=sample(rot,base);l=list(sample(optics,base))+[0.,0.]
            if rotdata and Quaternion(q).dot(Quaternion(rotdata[-1]))<0:q=tuple(-x for x in q)
            cam_times.append(k+1+d);sample_times.append(base)
            eyedata.append(a);rotdata.append(q);lensdata.append(l)
    (HOME/'build'/(env('REPORT','profile-poses')+'.json')).write_text(json.dumps(poses,ensure_ascii=False))
    keep={cam.animation_data.action.name,cd.animation_data.action.name}
    for curveset,data in [(pos,eyedata),(rot,rotdata),(optics,lensdata)]:
        for fc,vals in zip(curveset,zip(*data)):reform(fc,cam_times,vals)
    for i,key in enumerate(('shift_x','shift_y')):channels(cd,key,cam_times,[[v[i+3]] for v in lensdata])
    count=0
    for action in bpy.data.actions:
        if action.name in keep:continue
        for fc in action.fcurves:
            pts=fc.keyframe_points
            if len(pts)>=cut.N+2:
                if len(pts)==cut.N+2:
                    times=range(0,N+2);orig=[0.]+[f.exposure+1 for f in FRAMES]+[cut.N+1.]
                else:times=cam_times;orig=sample_times
                reform(fc,times,[fc.evaluate(x) for x in orig])
            elif 'Clock' in fc.data_path or 'Wake' in fc.data_path:
                orig=[0.]+[f.exposure+1 for f in FRAMES]+[cut.N+1.]
                reform(fc,range(0,N+2),[fc.evaluate(x) for x in orig])
            else:
                for pt in pts:
                    old=pt.co.x-1;delta=project(old)-old
                    pt.co.x+=delta;pt.handle_left.x+=delta;pt.handle_right.x+=delta
                fc.update()
            count+=1
    continuity.grid(sc)
    import highspeed_fx
    highspeed_fx.make(sc,RIGS,env("NO_SPRAY"))
    assign_index(sc)
    sc.timeline_markers.clear()
    for i,(frame,title) in enumerate(CUTS):sc.timeline_markers.new(f'{i+1:02} | {title}',frame=frame+1)
    sc.frame_end=N;sc.frame_set(PORTRAITS[3].first+49);sc.render.filepath='//frames/feature_'
    sc['edition']='NEURAL GRAND PRIX | #63 / 13 high-speed studio passes'
    sc['last_pass']='Two-car coverage | F2710–2905 | level at F2858, #63 in front from F2859'
    sc['frame_rates']='24 fps | 48/72/96 fps | 13 tracking ramps to 1/36 speed (864 fps equivalent)'
    print('BAKED',count,'curves + camera,',len(CUTS),'shots',flush=True)
def main():
    full=HOME/'build'/'final-lap.blend'
    fresh=env('BAKE') or not full.exists()
    bpy.ops.wm.open_mainfile(filepath=str(HOME/'build'/'edition.blend' if fresh else full))
    sc=bpy.context.scene
    if fresh:
        bake(sc)
        if env('SAVE'):
            sc.render.resolution_x=3840;sc.render.resolution_y=1728;sc.cycles.samples=14
            bpy.context.preferences.filepaths.save_version=0
            bpy.ops.wm.save_as_mainfile(filepath=str(full),compress=True)
    if env('STOP'):return
    configure(sc);sc.frame_end=N
    folder=HOME/'build'/env('DIR','portrait-test');folder.mkdir(exist_ok=True,parents=True)
    matte=None if env('NO_ID') else masks(sc,folder.parent/(folder.name+'-mattes'))
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args:frames=[int(k) for k in args]
    elif env('SCAN'):
        us=[float(a) for a in env('POINTS','.5').split(',')]
        frames=[p.first+round((p.length-1)*u)+1 for u in us for p in PORTRAITS]
    else:frames=[i for i,f in enumerate(FRAMES,1) if not f.normal and int(env('START','1'))<=i<=int(env('END',str(N)))]
    start=time.time()
    for n in frames:
        fr=FRAMES[n-1]
        assert fr.portrait
        out=folder/frame_name(n)
        mask=folder.parent/(folder.name+'-mattes')/('plate_'+frame_name(n))
        if env('RESUME') and out.exists() and out.stat().st_size>2048 and (matte is None or mask.exists()):continue
        tt=time.time();sc.frame_set(n)
        sc.render.filepath=str(out.with_suffix('.part.png'))
        if matte is not None:matte.index=fr.car+1
        bpy.ops.render.render(write_still=True)
        if matte is not None:assert mask.exists() and mask.stat().st_size>800
        os.replace(sc.render.filepath,out)
        print('READY',n,round((n-1)/FPS,3),round(time.time()-tt,3),round(time.time()-start,3),fr.portrait.name,flush=True)
if __name__=='__main__':main()
