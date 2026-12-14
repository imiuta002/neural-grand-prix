"""Read-only numerical checks for the on-board replay, including its handles.

  build/Blender.app/Contents/MacOS/Blender -b -t 3 --factory-startup \
      --disable-autoexec --python-exit-code 1 -P tests/nosecam.py
"""
from pathlib import Path
import sys,json,math
import bpy
import numpy as np
from mathutils import Vector,Quaternion,Euler
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import nosecam as cam

WIDTH,HEIGHT=720,324
cars=(cam.HERO,cam.RIVAL)


def state(sc):
    return (sc.frame_current,sc.frame_subframe,sc.camera,sc.render.filepath,
            len(sc.objects),len(bpy.data.actions),sc.camera.data.lens,
            sc.render.resolution_x,sc.render.resolution_y,
            sorted(a.name for a in bpy.data.actions))


def wheel_position(sc,car,station):
    return sc.objects[car+' | '+station+' slick'].location.copy()


def geometry(sc,car):
    """Actual rigid mesh positions and conservative animated tyre envelopes.

    Separate local BVHs permit sightline checks through the moving wheel
    assemblies without ever retiming the scene or baking another action.
    """
    rig=sc.objects[car+' | chassis rig']
    data=[];rays=[]
    for child in rig.children:
        if child.type!='MESH' or not child.pass_index or child.name.endswith('caliper'):
            continue
        m=child.data
        bvh=BVHTree.FromPolygons([v.co for v in m.vertices],[p.vertices[:] for p in m.polygons])
        if child.name.endswith('slick'):
            curves=child.animation_data.action.fcurves
            angles=tuple(curves.find('rotation_euler',index=i) for i in range(3))
            rays.append((bvh,child.location.copy(),angles,None))
            half=child['width']*.5+.032
            radius=child['radius']+.018
            x,y,z=child.location
            data.append(np.array([(x+u,y+radius*math.cos(a),z+radius*math.sin(a))
                                   for u in (-half,half)
                                   for a in np.linspace(0,2*math.pi,48)]))
        else:
            coords=np.empty((len(m.vertices),3),np.float32)
            m.vertices.foreach_get('co',coords.ravel())
            tr=child.matrix_local
            data.append(np.einsum('ij,kj->ik',coords,np.asarray(tr.to_3x3()))+np.asarray(tr.translation))
            rays.append((bvh,None,None,tr.inverted()))
    return np.vstack(data),rays


def clear(rays,frame,source,goal):
    for tree,offset,angles,transform in rays:
        if angles:
            inv=Euler(tuple(fc.evaluate(frame) for fc in angles),'XYZ').to_quaternion().conjugated()
            a=inv@(source-offset);b=inv@(goal-offset)
        else:
            a=transform@source;b=transform@goal
        v=b-a
        if tree.ray_cast(a,v.normalized(),v.length-.036)[0] is not None:return False
    return True


def project(matrix,eye,optics,point):
    mm,_,_,sx,sy=optics
    x,y,z=matrix@(point-eye)
    assert z<-.022
    return (WIDTH*(.5-x/z*(mm/36.)-sx),HEIGHT*.5+WIDTH*(y/z*(mm/36.)+sy))


def run(sc):
    before=state(sc)
    report=cam.setup(sc)
    assert cam.setup(sc)==report
    assert cam.CUTS==[2710,2770,2810,2895] and report['last']==2983
    assert report['frames']==274 and not any(2820<n<=2890 for n in cam.CUTS)
    json.dumps(report,allow_nan=False)
    geom={name:geometry(sc,name) for name in cars}
    wheel={name:wheel_position(sc,name,'RF' if name==cam.RIVAL else 'LF') for name in cars}
    worst_mount=0.;max_turn=0.;prev=None;gaps=[];rays=0
    boxes=[];details=[];finish=[];blocked=[];handles=0;centres=[]
    static_blocked=[]
    graph=bpy.context.evaluated_depsgraph_get()
    # The circuit itself is static. For an arbitrary existing scene frame,
    # only stationary circuit objects in this ray test are significant.
    for n in range(cam.CUTS[0],cam.LAST+1):
        idx=cam._shot(n);name,_,mount=cam.MOUNTS[idx]
        rival=cars[1-cars.index(name)]
        # Pose, fixed mounting and interpolation checks at the opening, centre
        # and close of every shutter, including both sides of each edit.
        for d in (-.36,.36,0.):
            f=n+d
            xyz,quat,opt=cam.pose(sc,f)
            assert cam._shot(f)==idx
            assert len(xyz)==3 and len(quat)==4 and len(opt)==5
            assert all(math.isfinite(v) for v in (*xyz,*quat,*opt))
            assert 10.<opt[0]<55 and 1.<opt[1]<20 and 3.<opt[2]<22
            assert .035<cam.shutter(f)<.6
            Q=Quaternion(quat);eye=Vector(xyz)
            assert abs(Q.magnitude-1.)<1e-5
            pos,rot=cam._car(sc,name,f)
            mount_error=(rot.conjugated()@(eye-pos)-Vector(mount)).length
            worst_mount=max(worst_mount,mount_error)
            handles+=1
        if prev is not None and n not in cam.CUTS:
            step=math.degrees(2*math.acos(min(1.,abs(prev.dot(Q)))))
            max_turn=max(max_turn,step)
        prev=Q
        # Raw pixel bounds use vertices from the final body, not an approximate
        # box that would include empty space above the tip of the front wing.
        R=Q.conjugated().to_matrix()
        P,A=cam._car(sc,rival,n)
        gap=P-eye
        m=R@A.to_matrix()
        v=np.einsum('ij,kj->ik',geom[rival][0],np.asarray(m))+np.asarray(R@gap)
        assert v[:,2].max()<-.02
        uv=v[:,:2]/-v[:,2:3]*opt[0]/36-np.array(opt[3:])
        xy=uv*np.array((WIDTH,-WIDTH))+np.array((WIDTH/2,HEIGHT/2))
        box=[*xy.min(0).tolist(),*xy.max(0).tolist()]
        assert all(math.isfinite(value) for value in box)
        boxes.append(box)
        row=dict(frame=n,shot=idx,other_px=[round(x,2) for x in box])
        # The mass of the donor car must never mask the opponent's identity.
        targets=[(0.,-2.37,.914)] if idx!=2 else [wheel[rival],(-.785,-.103,.41),(0.,2.948,.085)]
        for pt in targets:
            local=rot.conjugated()@(P-pos+A@Vector(pt))
            if not clear(geom[name][1],n,Vector(mount),local):
                blocked.append((n,rival,tuple(pt)))
            line=P+A@Vector(pt)-eye
            hit,where,_,_,ob,_=sc.ray_cast(graph,eye,line.normalized(),distance=line.length-.035)
            if hit and not ob.parent and ob.name.startswith('NGP |'):
                static_blocked.append((n,rival,ob.name,round((where-eye).length,3)))
            rays+=1
        if idx==2:
            own=project(R,eye,opt,pos+rot@wheel[name])
            other=project(R,eye,opt,P+A@wheel[rival])
            gap_px=other[0]-own[0]
            gaps.append(gap_px)
            centres.append([*own,*other])
            row.update(axle_delta_px=round(gap_px,5),near_hub=own,far_hub=other)
        if n>=2969:
            y=[float((c+q@Vector((0,2.948,.085))).y)
               for c,q in [cam._car(sc,i,n) for i in cars]]
            finish.append((n,*y))
            row.update(front_y_m=y)
            if n==2977:
                stripe=[project(R,eye,opt,Vector((pos.x,y,.006))) for y in (-.59,.59)]
                report['stripe_height_px_2977']=round(abs(stripe[0][1]-stripe[1][1]),3)
                assert all(0<x<WIDTH and 0<y<HEIGHT for x,y in stripe)
        details.append(row)
    box=np.asarray(boxes)
    hubs=np.asarray(centres)
    margins=(float(box[:,0].min()),float(box[:,1].min()),
             float(WIDTH-box[:,2].max()),float(HEIGHT-box[:,3].max()))
    report.update(rendered_size_reference=[WIDTH,HEIGHT],poses_checked=handles,
                  max_mount_drift_mm=worst_mount*1000,max_turn_deg=max_turn,
                  rival_margins_ltrb_px=margins,own_car_sightlines=rays,
                  own_car_obstructions=blocked,static_track_sightlines=rays,
                  static_track_obstructions=static_blocked,alignment_delta_px=dict(
                    (str(n),round(gaps[n-cam.CUTS[2]],5)) for n in range(2856,2861)),
                  axle_screen_step_min_px=float(-max(np.diff(gaps))),
                  axle_screen_step_max_px=float(-min(np.diff(gaps))),
                  finish=[f for f in finish if 2971<=f[0]<=2979])
    print(json.dumps(report,ensure_ascii=False),flush=True)
    dest=root/'build/nose-replay'
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    (dest/'frames.json').write_text(json.dumps(details,ensure_ascii=False,indent=1))
    assert state(sc)==before, "Replay module changed the original scene"
    assert worst_mount<.0001 and max_turn<3.
    assert min(margins)>6.,margins
    assert not blocked,blocked[:6]
    assert not static_blocked,static_blocked[:6]
    assert hubs[:,::2].min()>0 and hubs[:,::2].max()<WIDTH
    assert hubs[:,1::2].min()>0 and hubs[:,1::2].max()<HEIGHT
    assert max(np.diff(gaps))<0.,"Changing order of the axle projections"
    a=2858-cam.CUTS[2]
    assert gaps[a-1]>6.0 and abs(gaps[a])<.07 and gaps[a+1]<-6.0
    lines={n:(w,c) for n,w,c in finish}
    assert lines[2971][0]<0 and abs(lines[2972][0])<.003 and lines[2973][0]>0
    assert lines[2977][1]<0 and lines[2978][1]>0
    assert report['stripe_height_px_2977']>24
    print('PASS fixed installs, visibility, single axle crossing and both finishes',flush=True)

if __name__=='__main__':
    p=root/'build/final-lap.blend'
    if not bpy.data.filepath or Path(bpy.data.filepath).resolve()!=p.resolve():
        bpy.ops.wm.open_mainfile(filepath=str(p))
    run(bpy.context.scene)
