"""Vertical film-poster unit. This fresh 2:3 frame is exposed directly in
the trackside .blend, using the same two drivers' positions in the final sector."""
from pathlib import Path
import os,sys,bpy,time,json
from math import sin,cos,radians
from mathutils import Vector,Quaternion,Euler,Matrix
from bpy_extras.object_utils import world_to_camera_view
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
from flight import FlightUnit,sim
from film import H,CARS
from race import angle,coords,clock
from shoot import channels,configure
from detail_unit import reform,curves
# F, camera across, forward, height, field height, roll, x-aim, y-aim,
# optical rise, camera exposure, shutter, follow amount, spray multiplier
takes=[
 (2880,  .6, 1.85,12.6,14.4,-16, .0, .1,.064,-.16,.47,1.,1.3),
 (2887, 1.1, 4.9,11.6,15.4,-14, .0, .5,.074,-.19,.51,1.,1.9),
 (2881, 1.6, 8.6, 8.2,14.7,-11,-.1, .2,.067,-.13,.46,1.,1.5),
 (2885, 1.7,10.8, 5.7,13.8, -6, .0, .7,.081,-.16,.48,1.,1.4),
 (2873,-.5,  .5,15.4,13.5, 20,-.1, .1,.059,-.19,.61,1.,1.9),
 (2878,-.6, 6.1, 9.8,14.6, 18, .0, .2,.079,-.14,.55,1.,2.25),
 (2893,1.72,10., 6.4,15.1,-11, .45,.9,.040,-.19,.55,1.,2.2),
 (2894,3.1, 9.6, 4.8,14.5, -9, .73,.8,.059,-.28,.5,1.,2.4),
 (2877,2.3, 2.6,11.7,14.2,-25, .13,.0,.063,-.13,.63,1.,2.45),
 (2888,2.6,10.5, 3.4,13.5,-10, .72,.9,.065,-.19,.53,1.,2.67),
 (2883,.85, 6.9, 7.2,13.75,-11,.21,.57,.051,-.13,.51,1.,2.4),
 (2890,3.3, 10.7, 3.6,14.2,-8.,.85,.83,.068,-.18,.52,1.,2.75),
 (2872,1.9, 2.35,10.8,14.96,-23,.22,.10,.039, .05,.74,1.,2.75),
 (2874,.45, 2.8,11.3,14.31,-24,.04,.09,.030, .01,.65,1.,2.96),
 (2875,2.1, 2.3,10.1,14.81,-33,.27,-.22,.018,.18,.67,1.,2.88),
 (2877,1.6, 2.3,12.8,15.6,-23,.03,.13,.039,.05,.73,1.,2.63),
 (2879,-.18, 4.53,10.95,15.9,-21,.15,.23,.043,.035,.68,1.,2.38),
 (2880,.18, 3.25,10.5,15.7,-29,.05,.16,.037,.07,.73,1.,3.25),
 (2869,.38, 1.73,10.8,14.4,-18,.04,.07,.047,.05,.77,1.,2.65),
 (2876,-.57, 4.66,11.1,15.4,-16,-.17,.34,.054,.09,.56,1.,2.1),
 (2883, .89,7.4,8.3,15.42,-11,.15,.35,.031,.015,.50,1.,2.4),
 (2886, 2.9,10.3,4.1,12.23,-13,.50,.86,.052,-.03,.52,1.,2.47),
 (2870,-1.2, 1.45,11.2,15.47,21,-.1,.14,.077,.155,.73,1.,2.99),
 (2876,-1.1, 2.85,11.6,14.72,10,-.22,.21,.084,.125,.72,1.,2.82),
 (2872, 1.64,2.47,11.8,15.38,-27,.09,.13,.041,.09,.75,1.,2.93),
 (2876, 1.32,3.28,12.8,15.9,-26,.07,.11,.033,.16,.80,1.,3.1),
 (2879, .83, 3.93,11.8,16.3,-24,.11,.28,.031,.115,.69,1.,3.1),
 (2879,1.06,4.05,11.8,16.23,-29,.04,.27,.038,.08,.72,1.,3.35),
 (2871, .7, 2.25,12.3,15.3,-31,.10,.11,.047,.11,.82,1.,3.05),
 (2873,.54, 2.39,13.6,15.1,-24,.12,.15,.044,.19,.81,1.,3.25),
 (2874,2.25, 2.4,13.7,15.4,-28,.11,.24,.043,.13,.78,1.,3.3),
 (2880,1.57,2.62,12.9,16.3,-24,.16,.17,.026,.105,.84,1.,2.93)]
def pose(sc,take,k,unit):
    f,dx,dy,height,field,tilt,aim_x,aim_y,shift,ev,shutter,ratio,weight=take
    hero=unit.car(H,k);rival=unit.car(0,k)
    center=hero.lerp(rival,.5)
    theta=angle(coords(H,clock(sim(k)))[0])
    side=Vector((cos(theta),-sin(theta),0.))
    along=Vector((sin(theta),cos(theta),0.))
    eye=center+dx*side+dy*along
    eye.z=height
    aim=center+aim_x*side+aim_y*along
    aim.z=.43
    z=(eye-aim).normalized()
    x=-side
    y=z.cross(x).normalized();x=y.cross(z).normalized()
    q=Matrix((x,y,z)).transposed().to_quaternion()@Euler((0.,0.,radians(tilt))).to_quaternion()
    dist=(eye-aim).length
    return tuple(eye),q,dist,36.*dist/field
def expose():
    src=HOME/'build/final-lap.blend'
    if not src.is_file():src=HOME.parent/'AI大奖赛.blend'
    bpy.ops.wm.open_mainfile(filepath=str(src));s=bpy.context.scene
    configure(s)
    if os.getenv('COMPUTE')=='NONE':s.cycles.device='CPU'
    s.frame_end=3091
    s.render.resolution_y=round(s.render.resolution_x*1.5)
    out=HOME/'build'/os.getenv('DIR','poster-test')
    out.mkdir(exist_ok=True,parents=True)
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    unit=FlightUnit(s)
    fx={}
    for ob in s.objects:
        if ob.name.startswith('Stadium lights'):ob.visible_camera=False
        if ob.name in ('Ti | GPT-6.3','Ti | Claude','Spray | GPT-6.3','Spray | Claude') and ob.data.attributes.get('weight'):
            fx[ob.name]=[a.value for a in ob.data.attributes['weight'].data]
    for tag in args or [str(k+1)for k in range(len(takes))]:
        start=time.time();n=int(tag);take=takes[n-1]
        f,dx,dy,height,field,tilt,aim_x,aim_y,shift,ev,shutter,ratio,weight=take
        for name,orig in fx.items():
            strength=weight if name.startswith('Ti') else min(weight,1.9)
            for a,val in zip(s.objects[name].data.attributes['weight'].data,orig):a.value=strength*val
        cd=bpy.data.cameras.new('Portrait / '+tag)
        cam=bpy.data.objects.new('Sky unit / '+tag,cd)
        s.collection.objects.link(cam);s.camera=cam
        cd.sensor_fit='VERTICAL';cd.sensor_height=36.;cd.clip_start=.026;cd.clip_end=7000.
        cd.shift_y=shift;cd.dof.use_dof=True;cd.dof.aperture_fstop=5.
        cd.dof.aperture_blades=9;cd.dof.aperture_ratio=1.36
        cam.rotation_mode='QUATERNION'
        times=[f-1,f-.5,f,f+.5,f+1]
        rows=[pose(s,take,k,unit)for k in times]
        cd.dof.focus_distance=rows[2][2]-.47
        cd.lens=rows[2][3]
        for j in range(1,len(rows)):
            if rows[j][1].dot(rows[j-1][1])<0:rows[j][1].negate()
        channels(cam,'location',times,[r[0] for r in rows])
        channels(cam,'rotation_quaternion',times,[r[1]for r in rows])
        reform(curves(s,'render.motion_blur_shutter')[0],[f-1,f+1],[shutter,shutter])
        s.frame_set(f);s.view_settings.exposure=ev
        s.render.filepath=str(out/f'{n:02}.png')
        bpy.ops.render.render(write_still=True)
        print('STILL',n,'frame',f,'seconds',round(time.time()-start,2),flush=True)
if __name__=='__main__':expose()
