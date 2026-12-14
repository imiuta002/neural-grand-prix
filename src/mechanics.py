"""Wheel 05 | a single move around the actual racing assembly, repeated every
375 frames.  All translations act on separate rigid objects.  The displacements
are deliberately exaggerated for the technical display, not workshop instructions.
Run with Blender 4.5, -b --factory-startup -P src/mechanics.py [-- frame ...].
"""
from pathlib import Path
import os,sys,math,hashlib,json,time
from math import sin,cos,tau,pi,radians,hypot,sqrt
from bisect import bisect_right
import bpy,bmesh
from mathutils import Vector,Quaternion
from bpy_extras.object_utils import world_to_camera_view
HERE=Path(__file__).resolve().parents[1];BUILD=HERE/'build'
sys.path.insert(0,str(HERE/'src'))
from shoot import channels,configure
import brake_kit as brakes
from cars import material,lin,catmull
N=375;FPS=24
ROOT=BUILD/'mechanics'
MODEL='GPT-5';PREFIX=MODEL+' | LF '
POS=(1,26,47,63,74,94,115,137,164,186,212,228,248,262,276,293,310,328,348,360,375)
# The sightline passes outside the swept volume of the rim and lock, even
# during the thrust towards the carbon rotor. Yaw is measured from the axle.
# frame, target XYZ, field width, yaw, elevation, tilt, lens, focus trim, f stop
LENS=[
 (1,   .000, .000,.000,1.884, 18.,  6., 0., 65.,-.120,5.6),
 (25,  .000, .000,.000,1.889, 19.,  6.,-.4, 65.,-.103,5.6),
 (48, -.047, .000,.000,1.942, 28.,  7.,-.8, 69.,-.130,6.0),
 (78, -.220, .000,.000,2.055, 45.,  9.,-.7, 74.,-.130,6.3),
 (112,-.452,-.040,.000,2.139, 58., 10.,-.1, 79.,-.055,9.5),
 (145,-.450,-.060,.000,2.127, 56.,  8., .0, 82., .000,11.),
 (173,-.446,-.070,.004,2.061, 52.,  5., .0, 80., .000,10.),
 (191,-.351,-.092,.018,1.813, 49.,  3., .1, 73., .025,6.3),
 (216,-.032,-.176,.058,1.042, 45.,  4., .8, 58.,-.032,7.1),
 (238,-.034,-.189,.098, .798, 44.,  8.,1.2, 56.,-.049,9.5),
 (251,-.045,-.157,.076, .686, 42., 10.,1.3, 57.,-.055,8.0),
 (264,-.061,-.119,.046, .589, 40., 11.,1.4, 60.,-.032,8.0),
 (281,-.069,-.083,.026, .586, 39., 10.,1.6, 63.,-.012,8.0),
 (293,-.074,-.067,.031, .756, 41.,  8.,1.3, 61.,-.002,7.1),
 (319,-.264,-.027,.010,1.989, 50.,  5., .0, 68.,-.065,6.3),
 (336,-.123,-.006,.003,2.008, 31.,  6.,-.4, 67.,-.135,6.0),
 (361,-.005, .000,.000,1.902, 19.,  6., .0, 65.,-.128,5.6),
 (376, .000, .000,.000,1.884, 18.,  6., .0, 65.,-.120,5.6)]
def ease(t,a,b):
    f=min(1.,max(0.,(t-a)/(b-a)))
    return f*f*f*(10+f*(-15+6*f))
def smooth(t,rows):
    t=max(rows[0][0],min(rows[-1][0],t))
    k=min(len(rows)-2,bisect_right([r[0] for r in rows],t)-1)
    def slope(j,m):
        if j==0 or j==len(rows)-1:return 0.
        v0,v,v1=rows[j-1],rows[j],rows[j+1]
        a=(v[m]-v0[m])/(v[0]-v0[0]);b=(v1[m]-v[m])/(v1[0]-v[0])
        return 2*a*b/(a+b) if a*b>0 else 0.
    a=rows[k];b=rows[k+1];dt=b[0]-a[0];u=(t-a[0])/dt
    return [(1-u)**2*((1+2*u)*a[j]+u*dt*slope(k,j))+u*u*((3-2*u)*b[j]+(u-1)*dt*slope(k+1,j)) for j in range(1,len(a))]
def optical(t):
    x,y,z,width,yaw,pitch,bank,lens,trim,stop=smooth(t,LENS)
    ang,elev=radians(yaw),radians(pitch)
    axis=Vector((-cos(ang)*cos(elev),-sin(ang)*cos(elev),sin(elev)))
    dist=width*lens/36.
    at=Vector((x,y,z))
    pos=at+axis*dist
    q=(-axis).to_track_quat('-Z','Y') @ Quaternion(Vector((0.,0.,1.)),radians(bank))
    return pos,q,(lens,dist+trim,stop)
def motion(t,d):
    # Master scroll: the nut clears first. Only once the barrel has left
    # the braking plane can the casting move out radially. Reverse on return.
    stroke=ease(t,63,119)-ease(t,294,340)
    key=ease(t,37,82)-ease(t,321,359)
    twist=ease(t,28,60)-ease(t,334,364)
    lift=ease(t,106,155)-ease(t,219,264)
    wheel=-.757*stroke;lock=wheel-.362*key
    # Two turns on the display spindle while the rim is clear, then decelerate.
    spin=-tau*2*ease(t,171,287)
    # A free half-turn exposes the opposite sidewall lettering on the display.
    rim_spin=-pi*(ease(t,77,147)+ease(t,240,323))
    origin=radians(-1.25)
    q=d.angle
    return {
        'wheel':((wheel,0,0),(origin+rim_spin,0,0)),
        'lock':((lock,0,0),(origin-2*tau*twist,0,0)),
        'disc':((0,0,0),(origin+spin,0,0)),
        'caliper':((0,.347*cos(q)*lift,.347*sin(q)*lift),(0,0,0)),
        'carrier':((0,0,0),(0,0,0))}
def link(sc,name,data,owner=None):
    ob=bpy.data.objects.new(name,data)
    (owner or sc.collection).objects.link(ob)
    return ob
def part(sc,mat,tag,group):
    me=mat.mesh(tag)
    ob=link(sc,tag,me,group)
    return ob
def slice_by_face(ob,fn):
    # Keep original UVs, normals and material indices even on the inboard scoop.
    me=ob.data.copy()
    bm=bmesh.new();bm.from_mesh(me);bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if not fn(f)],context='FACES')
    bm.to_mesh(me);bm.free();me.update()
    return me
def wheel_well(M,d):
    # These surfaces are ordinarily concealed by the lock and the brake bell.
    a=d.half
    M.lathe([(a*.72,63.),(a*.979,58.),(a*.994,56.8),(a*.995,54.),
             (a*.994,47.8),(a*.989,47.59),(a*.948,47.59),
             (a*.948,44.),(a*.921,43.),(a*.921,27.9),
             (a*.808,27.9),(a*.806,40.5),(a*.715,40.5),(a*.72,63.)],'black',112)
    M.annulus(a*.813,a*.940,27.6,36.,'titanium',88,.58)
    M.lathe([(a*.941,28.),(a*.946,30.),(a*.946,36.),(a*.939,37.),
             (a*.917,38.)],'steel',108)
    for k in range(16):
        ang=tau*(k+.5)/16.
        M.segment(a*.84,a*.938,26.3,28.2,ang-.052,ang+.052,'nickel',.28,.56,3)
    for k in range(10):
        ang=tau*(k+.50)/10.
        M.screw(a*.936,39.45,ang,2.15,'steel',True)
    # Raised beads in the barrel, behind the forged face.
    for xx in [-.69,-.49,-.38,.245,.36]:
        p=a*xx
        M.lathe([(p-1.8,218.1),(p-.42,216.9),(p+.42,216.9),(p+1.8,218.1)],'black',116)
def hub(M,d):
    a=d.half
    # Hollow titanium stub axle, fluting carried inside the centre bore.
    M.lathe([(a*.76,35.),(a*.783,32.),(a*.78,25.3),(a*.906,25.3),
             (a*.931,24.),(a*.992,24.),(a*1.001,22.7),
             (a*1.001,16.6),(a*.989,15.6),(a*.64,15.6)],'titanium',108)
    M.lathe([(a*.65,16.),(a*.644,13.6),(a*.641,.02)],'well',64)
    M.lathe([(a*.784,36.),(a*.788,37.),(a*.79,39.26)],'nickel',96)
    for k in range(16):
        ang=tau*(k+.5)/16.
        M.segment(a*.78,a*.914,24.,25.97,ang-.065,ang+.065,'steel',.38,.52,3)
    for k in range(6):
        pos=a*.923+k*1.74
        M.lathe([(pos,23.99),(pos+.64,24.5),(pos+1.26,23.99)],'nickel',96)
    for k in range(6):
        ang=tau*(k+.5)/6.
        M.segment(a*.72,a*.757,15.,16.,ang-.164,ang+.164,'black',.18,.44,4)
def upright(M,d):
    # Fixed bearing carrier and the pickup ears behind the rotor. No tyre spin.
    M.lathe([(-104,20),(-99,35),(-86,47),(-75,47),(-71,57),(-34,57),(-29,55),
             (-29,47),(-22,43),(4,43),(5,33.7),(5,32.98)],'black',88)
    M.annulus(-71,-66,33.,59.,'mg',96,1.1)
    M.annulus(-34,-27,33.,58.,'titanium',96,1.2)
    M.lathe([(-70.9,54.),(-71.1,53.),(-71.1,47.)],'nickel',64)
    # A carbon duct channel bridges the original wheel-side intake.
    M.segment(-89.,-68.,44.,124.,-.124,.311,'carbon',3.2,8.,8)
    M.segment(-55.,-48.,41.,96.,-.10,.25,'black',1.4,7.,7)
    for side in (-1,1):
        ang=side*1.47
        M.segment(-77,-50,40,106,ang-.31,ang+.31,'black',2.3,6.,10)
        M.segment(-87,-46,77,104,ang-.17,ang+.17,'mg',2.3,4.,9)
        M.screw(-45.8,92.,ang,7.4,'steel',True)
        a=d.angle+side*.458
        M.segment(-50,-37,36.,111.,a-.14,a+.14,'black',2.2,5.,7)
        M.segment(-40,-16,92.,121.,a-.104,a+.104,'black',2.0,4.,8)
        M.screw(-16,108.,a,5.8,'gold',True)
    for k in range(12):
        a=tau*(k+.5)/12.
        M.screw(-27.6,52.,a,3.7,'steel',True)
def lock_return(M,d):
    a=d.half
    # Back surface of the removable centre lock.
    M.lathe([(a-5.95,35.),(a-5.84,25.8),(a-4.88,25.45),(a+.51,25.45),(a+3.97,20.)],'black',88)
    M.annulus(a-6.57,a-5.82,24.7,32.5,'titanium',96,.22)
    for k in range(12):
        phi=tau*(k+.5)/12.
        M.segment(a-5.96,a-4.,32.4,35.5,phi-.053,phi+.053,'black',.23,.36,2)
def assembly(sc,source):
    # The same batch functions used for the film. Compare coordinates before
    # distributing the batched rim, rotor and socket among separate carriers.
    def mk(name):return link(sc,name,None,groups)
    groups=bpy.data.collections.new('05  /  Left front');sc.collection.children.link(groups)
    rig={k:mk(tag) for k,tag in [('wheel','01  /  Tyre & forged rim'),('lock','02  /  Centre lock'),
        ('disc','03  /  Carbon rotor'),('caliper','04  /  Caliper'),('carrier','05  /  Upright')]}
    w=source.objects[PREFIX+'slick']
    d=brakes._Dims(MODEL,'LF',round(w['width']*500.,5))
    p=brakes._materials()
    p['register']=next((k for k in w.data.materials if ' | Stripe ' in k.name),p['register'])
    def tool():return brakes._Metal(p,d)
    def add(key,label,F):
        ob=part(sc,F,label,groups);ob.parent=rig[key];return ob
    # Remove only the concealed cap. It is cast solid on the race car,
    # but the disassembled version needs a continuous central bore.
    a=d.half
    hidden=[(.72*a,63.),(.979*a,58.),(1.008*a,45.),(1.016*a,26.),(.98*a,21.)]
    def visible(face):
        return not all(any(abs(-v.co.x*1000-u)<.04 and abs(1000*hypot(v.co.y,v.co.z)-r)<.04 for u,r in hidden)for v in face.verts)
    rim=link(sc,'05  /  Left front wheel',slice_by_face(w,visible),groups);rim.parent=rig['wheel']
    assert len(w.data.polygons)-len(rim.data.polygons)==144
    rim['original']=w.name;rim['width']=float(w['width'])
    R=tool();brakes._track(R)
    K=tool();G=tool()
    K.screw=G.screw
    brakes._lock(K)
    bolt_end=len(G.verts)
    brakes._forging(G)
    combined=source.objects[PREFIX+'rotor'].data
    # _track, _lock, the outboard fasteners and the forged skin maintain
    # identical vertex order to the packed car.
    polycount=sum(len(x.faces) for x in (R,K,G))
    merged=[(-v[0]*.001,v[1]*.001,v[2]*.001) for F in (R,K,G) for v in F.verts]
    assert len(combined.vertices)==len(merged) and len(combined.polygons)==polycount
    maxerr=max((v.co-Vector(x)).length for v,x in zip(combined.vertices,merged))
    assert maxerr<.000001,maxerr
    print('ORIGINAL',w.name,len(merged),'vertices',polycount,'faces',maxerr,'m',flush=True)
    # Machine the hidden shoulder of the axle for the open bore. A 0.95
    # mm radial land under each nut keeps the seats clear of the socket.
    for j,(x,y,z) in enumerate(R.verts):
        if d.half*.79-2.1<x<d.half*.79+1.1 and abs(hypot(y,z)-44.)<.001:
            R.verts[j]=(x,y*39.25/44.,z*39.25/44.)
    for j in range(bolt_end):
        x,y,z=G.verts[j];a=tau*(math.floor(math.atan2(z,y)*10/tau-.05)+.55)/10
        G.verts[j]=(x,y+.95*cos(a),z+.95*sin(a))
    add('disc','Ventilated carbon rotor   /   Ø329 mm',R)
    add('lock','Twelve-point socket',K)
    add('wheel','Lips & spoke forging',G)
    cal=source.objects[PREFIX+'caliper']
    # The separate inboard scoop has only positive Y and no connection to
    # the casting. It stays attached to the upright during radial extension.
    scoop=lambda face:face.calc_center_median().y>0.
    a=link(sc,'Opposed caliper   /   3 pairs',slice_by_face(cal,lambda face:not scoop(face)),groups)
    b=link(sc,'Brake duct inlet',slice_by_face(cal,scoop),groups)
    assert len(a.data.polygons)+len(b.data.polygons)==len(cal.data.polygons)
    assert len(a.data.polygons)>len(b.data.polygons)>100
    a.parent=rig['caliper'];b.parent=rig['carrier']
    a['original']=cal.name;a['piston_pairs']=3
    for tag,fn,title in [('wheel',wheel_well,'Recess & seat'),('disc',hub,'Hollow stub axle'),
                          ('carrier',upright,'Inboard bearing housing'),('lock',lock_return,'Lock | reverse')]:
        F=tool();fn(F,d);add(tag,title,F)
    for ob in groups.objects:
        if ob.data and ob.type=='MESH':ob.cycles.motion_steps=3
        if ob.type=='EMPTY':ob.empty_display_type='PLAIN_AXES';ob.empty_display_size=.024
    return rig,d
def cyclorama(sc):
    sc.world=bpy.data.worlds.new('Studio 05 | cove')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.19,.27,.38,1)
    bg.inputs['Strength'].default_value=.255
    room=bpy.data.collections.new('Studio 05   /   Light stage')
    sc.collection.children.link(room)
    def box(name,eye,look,w,h,c,power,spread=155,ellipse=False):
        data=bpy.data.lights.new('05   /   '+name,'AREA')
        data.shape='ELLIPSE' if ellipse else 'RECTANGLE'
        data.color=c;data.energy=power;data.size=w;data.size_y=h;data.spread=radians(spread)
        data.use_shadow=True
        ob=link(sc,name,data,room);ob.location=eye
        ob.rotation_euler=(Vector(look)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
        return ob
    # Orient the cove at the mean sightline. The continuous-radius return
    # leaves no horizon line through the rotating parts or the macro push.
    depth=Vector((.771,.63685,0.)).normalized()
    right=Vector((depth.y,-depth.x,0.))
    trail=[(-13,-.394),(1.35,-.394)]+[(1.35+1.1*sin(pi*t/50),-.394+1.1*(1-cos(pi*t/50))) for t in range(1,26)]+[(2.45,9.)]
    xyz=[tuple(depth*d+right*x+Vector((0,0,z))) for d,z in trail for x in (-14.,14.)]
    me=bpy.data.meshes.new("Studio | curved floor")
    me.from_pydata(xyz,[],[(i,i+1,i+3,i+2) for i in range(0,len(xyz)-2,2)])
    me.materials.append(material('Slate cyclorama','#111a20',.29,.415,.08))
    for p in me.polygons:p.use_smooth=True
    link(sc,'Seamless cove',me,room)
    warm=(1.,.83,.673);pearl=(1.,.956,.87);ice=(.481,.768,1.)
    box("Overhead silk",(-.435,-.145,1.823),(-.42,0,.1),2.6,1.06,pearl,112.,132)
    box("Gold key",(-1.418,.64,.943),(-.44,-.01,0),1.06,.452,warm,57.,90)
    box("Thin vertical strip",(-.897,-1.156,.295),(-.194,-.078,0),.117,1.272,pearl,14.,108)
    box("Blue edge",(1.031,-.342,.725),(-.24,-.048,-.057),.21,1.413,ice,69.,86)
    box("Rear skim",(.067,1.186,.575),(-.33,.032,0),2.34,.171,(.305,.855,1.),61.,86)
    box("Side wall",(-1.881,-.274,-.076),(-.48,-.051,.121),.446,.246,(1.,.58,.34),4.,105)
    box("Disc throw",(-.292,-.843,.692),(-.102,-.181,.056),.382,.221,(1.,.866,.723),6.3,96)
    box("Cove pool",(.237,.433,.917),(1.404,2.158,.431),2.1,.27,(.24,.61,.882),78.,64,True)
    box("Cove break",(1.031,.19,.924),(2.266,.919,.027),1.88,.24,(.201,.36,.535),43.,53,True)
    box("Rim face",(-1.905,.745,.067),(-.72,-.123,.022),.39,1.173,(1.,.873,.691),30.,73)
    box("Turned steel",(-1.678,-.419,.341),(-1.278,.021,0.),.143,.743,(.681,.938,1.),14.,49)
    box("Red kicker",(-.58,.7,.06),(-.03,-.02,.17),.041,1.32,(1.,.296,.125),6.7,76)
def metadata(sc,rig,d):
    rows=[]
    def point(pos):
        v=world_to_camera_view(sc,sc.camera,Vector(pos))
        return [round(v.x,6),round(1.-v.y,6),round(v.z,5)]
    # Track the selected pieces in normalised screen space for the offline player.
    for n in range(1,N+1):
        sc.frame_set(n)
        m=motion(n,d)
        target=lambda tag,loc:point(rig[tag].matrix_world @ Vector(loc))
        row={'f':n, 'wheel':target('wheel',(-.153,.153,.274)),
            'lock':target('lock',(-.174,0.,0.)),
            'caliper':target('caliper',(-.102,.145*cos(d.angle),.145*sin(d.angle))),
            'disc':point((-.071,.065,.119)),
            'carrier':point((.070,.09,.033)),
            'rim':point((m['wheel'][0][0]-.146,.124,-.168)),
            'spoke':point((m['wheel'][0][0]-.145,.128,-.102)),
            'screw':target('caliper',(-.098,.168*cos(d.angle+.4878),.168*sin(d.angle+.4878))),
            'top':target('caliper',(-.098,.168*cos(d.angle-.4878),.168*sin(d.angle-.4878))),
            'socket':target('lock',(-.162,.0,.037)),
            'band':point((-.070,.019,-.143)),
            'hub':point((-.157,.001,.001)),
            'wheel_mm':round(-1000*m['wheel'][0][0],1),
            'lock_mm':round(-1000*(m['lock'][0][0]-m['wheel'][0][0]),1),
            'caliper_mm':round(1000*hypot(*m['caliper'][0][1:]),1)}
        rows.append(row)
    assert rows[144]["lock"][0]<.35 and rows[144]["disc"][0]>.5,rows[144]
    (ROOT/'positions.json').write_text(json.dumps(rows,separators=(',',':')))
    for n in (1,74,145,173,216,238,264,281,319,361):
        row=rows[n-1]
        print('STAGE',n,*(' '.join([k]+[str(round(z,2))for z in row[k][:2]])for k in ['lock','wheel','disc','caliper']),flush=True)
def bake(save=True):
    ROOT.mkdir(exist_ok=True)
    filename=BUILD/'final-lap.blend'
    if not filename.is_file():filename=HERE.parent/'AI大奖赛.blend'
    bpy.ops.wm.open_mainfile(filepath=str(filename))
    source=bpy.context.scene
    sc=bpy.data.scenes.new('05   /   Wheel study')
    bpy.context.window.scene=sc
    rig,d=assembly(sc,source)
    bpy.data.scenes.remove(source)
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=True,do_recursive=True)
    configure(sc)
    sc.render.resolution_percentage=100
    sc.render.resolution_x=3840;sc.render.resolution_y=1728;sc.render.filepath='//frames/05_'
    sc.render.motion_blur_shutter=.288
    sc.frame_start=1;sc.frame_end=N;sc.render.fps=FPS
    sc.cycles.samples=40;sc.cycles.transparent_max_bounces=8
    sc.cycles.sample_clamp_indirect=5.;sc.cycles.sample_clamp_direct=36.
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=float(os.getenv('EV','-3.0'))
    cyclorama(sc)
    cam=link(sc,'Lens   /   LF dolly',bpy.data.cameras.new('Wheel 05   /   Prime'))
    sc.camera=cam;cam.rotation_mode='QUATERNION'
    cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36.
    cam.data.clip_start=.009;cam.data.clip_end=70.
    cam.data.dof.use_dof=True;cam.data.dof.aperture_blades=9
    cam.data.dof.aperture_ratio=1.05
    times=[i*.5 for i in range(2*N+4)]
    poses=[optical(t) for t in times]
    transforms=[motion(t,d) for t in times]
    for k,obj in rig.items():
        for j,key in enumerate(('location','rotation_euler')):
            channels(obj,key,times,[state[k][j]for state in transforms])
    prev=None
    for p,q,l in poses:
        if prev is not None and prev.dot(q)<0:q.negate()
        prev=q
    channels(cam,'location',times,[p for p,q,l in poses])
    channels(cam,'rotation_quaternion',times,[q for p,q,l in poses])
    for j,(obj,k) in enumerate(((cam.data,'lens'),(cam.data.dof,'focus_distance'),(cam.data.dof,'aperture_fstop'))):
        channels(obj,k,times,[[l[j]]for p,q,l in poses])
    for n,title in [(1,'05  /  Wheel assembly'),(37,'Centre lock'),(84,'Forged rim'),
                    (145,'Exploded view'),(217,'Opposed pistons'),(264,'Pad sweep'),(294,'Return')]:
        sc.timeline_markers.new(title,frame=n)
    sc['description']='Studio cutaway of car 05 from Neural Grand Prix. Artistic clearances.'
    sc['length']=N
    sc.frame_set(154)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.overlay.show_overlays=False
                space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=8.
                space.shading.color_type='MATERIAL'
    bpy.context.preferences.filepaths.save_version=0
    if save:
        labels={k:ob.name for k,ob in rig.items()}
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'wheel.blend'),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(ROOT/'wheel.blend'))
        sc=bpy.context.scene
        rig={k:sc.objects[name] for k,name in labels.items()}
        metadata(sc,rig,d)
        sc.frame_set(154)
    return sc
def expose(order,sc=None,folder=None):
    if sc is None:
        file=ROOT/'wheel.blend'
        if not file.is_file():file=HERE.parent/'05号·前轮拆解.blend'
        bpy.ops.wm.open_mainfile(filepath=str(file))
        sc=bpy.context.scene
    out=ROOT/(folder or os.getenv('DIR','raw'));out.mkdir(exist_ok=True,parents=True)
    os.environ.setdefault('W','3840');os.environ.setdefault('SS','40');os.environ.setdefault('SHUTTER','.288')
    configure(sc)
    if os.environ.get('COMPUTE')=='NONE':sc.cycles.device='CPU'
    sc.frame_end=N
    sc.cycles.transparent_max_bounces=8
    sc.cycles.sample_clamp_indirect=5.;sc.cycles.sample_clamp_direct=36.
    for i in order:
        file=out/f'{i:04}.png'
        if file.is_file() and os.getenv('REPLACE')!='1':continue
        start=time.time()
        sc.frame_set(i);sc.render.filepath=str(file.with_suffix('.part.png'))
        bpy.ops.render.render(write_still=True)
        os.replace(sc.render.filepath,file)
        print('READY',i,round(time.time()-start,3),flush=True)
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    sc=bake() if not os.getenv('FROM_PACKED') else None
    if args:
        seq=range(1,N+1) if args[0]=='all' else POS if args[0]=='keys' else [int(n) for n in args]
        expose(seq,sc)
