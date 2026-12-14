"""Factory details. Additional geometry is parented to the existing sprung
chassis. All static body pieces are rigid, and share their car's ID matte."""
from math import sin,cos,radians,pi,tau
import bpy
from mathutils import Vector
from cars import Fabricate,palette,plate_yz,material,catmull
from environment import lamp
from film import CARS

def studio(sc):
    items=[]
    for i,side,a,b in [(9,-1,224,281),(2,1,2240,2275)]:
        name=CARS[i]['name']
        rig=sc.objects[name+' | chassis rig']
        # Narrow, long reflection in the shoulder of the forged spokes.
        # Scrim on the opposite edge gives the calliper an outline.
        for k,(x,y,z,power,col,w,h) in enumerate([
            (1.79,1.49,.93,8.5 if i==9 else 24.,(1.,.88,.76) if i==9 else (.65,.86,1.),.94,.29),
            (1.38,2.35,.43,4.0 if i==9 else 11.,(.71,.87,1.) if i==9 else (1.,.8,.68),.123,.73),
            (1.62,1.17,.247,2.2 if i==9 else 7.,(1.,.73,.47) if i==9 else (.55,.71,1.),.16,.45)]):
            ob=lamp(f'Macro light | {name} | {k+1}','AREA',(side*x,y,z),(.937*side,1.683,.38),power*(.75 if i==9 else .47),col,w,h)
            ob.parent=rig
            for toggle in ('hide_render','hide_viewport'):
                for n,off in [(1,True),(a,False),(b+1,True)]:
                    setattr(ob,toggle,off)
                    ob.keyframe_insert(toggle,frame=n)
            for f in ob.animation_data.action.fcurves:
                for p in f.keyframe_points:p.interpolation='CONSTANT'
            items.append(ob.name)
    parent=sc.objects['GPT-6.3 | chassis rig']
    for k,(loc,energy,col,width,height) in enumerate([
            ((-.597,-2.886,.961),4.5,(.63,.83,1.),.16,.434),
            ((.398,-2.742,.315),2.8,(1.,.51,.29),.24,.083)]):
        ob=lamp('Scrim | Tail '+str(k+1),'AREA',loc,(0.,-2.229,.47),energy,col,width,height)
        ob.parent=parent
        for prop in ('hide_render','hide_viewport'):
            for n,off in ((1,True),(326,False),(386,True)):
                setattr(ob,prop,off);ob.keyframe_insert(prop,frame=n)
        for fc in ob.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='CONSTANT'
        items.append(ob.name)
    return items




def washer(F,p,q,r,finish='chrome',n=12):
    v=Vector(q)-Vector(p);e=v.normalized()
    F.tube([p,Vector(p)+v*.18,Vector(q)-v*.12,q],[.91*r,r,r,.88*r],finish,n)
    F.rod(q,Vector(q)+e*.0012,r*.46,'zero',6)
def along(F,p,q,a,b,r,mat='silver',n=10):
    v=Vector(p);w=Vector(q)
    F.rod(v.lerp(w,a),v.lerp(w,b),r,mat,n)
def suspension(F,era,ax):
    # Reinforced tie rod, push rod sleeve, clevises, pivot bushings. Match
    # both pick-up points in cars.suspension for each wheelbase.
    vintage=era=='vintage';classic=era=='classic'
    for sign in (-1,1):
        for front in (True,False):
            j=0 if front else 1
            center=.77 if vintage else .935 if classic else .996
            W=((.191,.259) if vintage else (.305,.381) if classic else (.313,.401))[j]
            R=(.295,.335)[j] if vintage else .33 if classic else .36
            x=sign*(center-W);y=ax if front else -ax
            p=(sign*.172,y-.089,.344 if vintage else .448)
            q=(x+sign*.025,y+.014,.162)
            for a,b,r,k,n in [(.44,.49,.021,'silver',12),(.485,.526,.020,'bronze',6),(.522,.618,.014,'carbon' if not vintage else 'glass',8),(.612,.635,.017,'silver',8),(.721,.775,.0138,'hi',9),(.826,.898,.014,'dark',10)]:
                along(F,p,q,a,b,r,k,n)
            a=(sign*.161,y+.165,.305);b=(x+sign*.055,y+.122,R*.946)
            along(F,a,b,.60,.73,.0125,'silver',10)
            along(F,a,b,.717,.78,.0144,'bronze',6)
            along(F,a,b,.764,.875,.011,'chrome',8)
            for t in (.64,.69):
                along(F,a,b,t-.005,t+.005,.0133,'black',8)
            # Clevises and safety clips where the wishbones meet the uprights.
            for height,spread,z1 in ((.178,.332,.188),(.399,.302,.442)):
                if vintage:height*=.845;spread*=.795;z1*=.832
                start=.164 if vintage else .23 if front else .212
                for side in (-1,1):
                    p=(sign*start*.7,y+side*spread,height)
                    q=(x+sign*.071,y+.021*side,z1)
                    A=Vector(p);B=Vector(q)
                    if vintage:
                        along(F,p,q,.49,.52,.014,'bronze',8)
                        along(F,p,q,.795,.858,.015,'dark',10)
                    else:
                        F.rod(A.lerp(B,.79),A.lerp(B,.861),.0176 if height>.25 else .0194,'silver',10,normal=(0,0,1),flat=2.58)
                        F.rod(A.lerp(B,.8),A.lerp(B,.845),.0189 if height>.25 else .0206,'carbon',10,normal=(0,0,1),flat=2.55)
                    v=A.lerp(B,.826)
                    washer(F,v+Vector((0,0,.01)),v+Vector((0,0,.019 if vintage else .023)),.0113,'chrome',8)
            # Metal inserts in the transmission pick-ups, and a pair of
            # drop brackets for the low nose connections.
            if not vintage:
                for side in (-1,1):
                    y1=y+side*.302
                    if not front:
                        for t in (-1,1):
                            F.rod((sign*.144,y1+t*.03,.382),(sign*.223,y1+t*.03,.405),.0142,'dark',9)
                        F.rod((sign*.212,y1-.042,.401),(sign*.212,y1+.042,.401),.016,'silver',10)
                        washer(F,(sign*.212,y1-.042,.401),(sign*.212,y1-.054,.401),.0135,'bronze',10)
                    else:
                        low=(sign*.164,y+side*.332,.178)
                        F.rod((sign*.124,y+side*.321,.32),low,.025,'carbon',10,normal=(1,0,0),flat=1.76)
                        F.rod(low,(sign*.221,y+side*.282,.185),.0192,'silver',10)
                        washer(F,(sign*.156,y+side*.35,.182),(sign*.156,y+side*.36,.182),.012,'bronze',9)
            # Period braided lines and modern carbon wheel-speed sensor wiring.
            if front:
                F.tube(catmull([(sign*.19,y-.24,.39 if not vintage else .32),
                                 (sign*.273,y-.227,.401 if not vintage else .337),
                                 (x*.83,y-.116,R+.09),(x-sign*.061,y-.076,R+.069),
                                 (x-sign*.025,y-.02,R+.053)],3),.0046,'bronze' if vintage else 'dark',6)
def vintage_v8(F):
    # The period eight-stacks get a cross shaft, individual throttle arms,
    # metal clips, return springs and low-profile bellmouth ferrules.
    for s in (-1,1):
        F.rod((s*.178,-1.257,.669),(s*.178,-.606,.669),.0053,'bronze',14)
        for j in range(4):
            y=-.702-.145*j
            F.rod((s*.178,y-.011,.669),(s*.178,y+.011,.669),.0104,'silver',12)
            F.rod((s*.178,y,.669),(s*.143,y,.692),.0052,'bronze',8)
            F.rod((s*.146,y,.697),(s*.133,y,.664),.006,'silver',8)
            F.rod((s*.202,y-.041,.638),(s*.202,y-.041,.658),.0081,'chrome',10)
            F.rod((s*.202,y-.041,.655),(s*.18,y-.041,.673),.0042,'bronze',8)
            for v in (-1,1):
                F.rod((s*.178,y+.026*v,.669),(s*.178,y+.033*v,.669),.0079,'chrome',10)
            if j in (0,3):
                F.tube([(s*.178+.009*cos(a),y-.029+.046*j/3+.00023*k,.669+.009*sin(a)) for k,a in enumerate(tau*i/10 for i in range(106))],.0011,'silver',5)
            F.tube([(s*.23,y-.044,.633),(s*.24,y-.039,.65),(s*.232,y-.022,.656),(s*.224,y-.01,.644)],.003,'bronze',6)
        for j in range(5):
            p=(s*(.142+j*.026),-.599,.638)
            F.rod(p,(p[0],-.595,.638),.0067,'bronze',8)
        for i in range(2):
            a=(s*.288,-1.486,.336);b=(s*.261,-1.987,.356)
            k=.445+.41*i
            along(F,a,b,k,k+.042,.058,'bronze',24)
            along(F,a,b,k+.017,k+.031,.0587,'silver',24)
            washer(F,(s*.276,-1.49-k*.50,.396),(s*.276,-1.49-k*.50,.403),.011,'chrome',8)

def wing_hardware(F,ax,era):
    classic=era=='classic'
    y=-ax-(.613 if classic else .681)
    top=.981 if classic else 1.014
    half=.548 if classic else .612
    if not classic:
        # A rigid flap in wet conditions. A tapered carbon actuator fairing
        # encapsulates the existing jack. The exposed ram stops at the flap.
        F.tube([(0,y+.256,top-.239),(0,y+.216,top-.164),
                (0,y+.176,top-.103),(0,y+.139,top-.075),(0,y+.103,top-.068)],
               [.026,.032,.038,.034,.02],'carbon',14,flat=.85,normal=(1,0,0))
        F.rod((0,y+.12,top-.072),(0,y+.071,top-.063),.0144,'chrome',12)
        F.rod((-.027,y+.049,top-.061),(.027,y+.049,top-.061),.014,'silver',12)
        for s in (-1,1):
            F.tube([(s*.016,y+.239,top-.227),(s*.028,y+.181,top-.107),
                    (s*.021,y+.135,top-.058),(s*.013,y+.106,top-.055)],.0025,'hi',6)
            washer(F,(s*.018,y+.049,top-.061),(s*.032,y+.049,top-.061),.011,'bronze')
            F.tube([(s*.122,y+.26,.606),(s*.115,y+.31,.696),(s*.055,y+.258,.77),
                    (s*.019,y+.191,.875)],.0058,'dark',7)
            # Articulated front flap screw, fixed clevis and mechanical stop.
            for x in (.263,.917):
                k=x/.985
                base=2.948-.217*k**1.74-.243
                h=.135+.053*k**3
                F.rod((s*x,base-.057,h+.017),(s*x,base-.208,h+.176),.0075,'dark',9)
                F.rod((s*x,base-.134,h+.095),(s*x,base-.192,h+.161),.010,'silver',8)
                F.rod((s*x,base-.155,h+.12),(s*x,base-.181,h+.153),.0113,'bronze',6)
                for v in (-1,1):
                    F.rod((s*x+v*.009,base-.224,h+.157),(s*x+v*.009,base-.207,h+.183),.007,'carbon',8)
                washer(F,(s*x,base-.207,h+.177),(s*x,base-.213,h+.194),.011,'silver',10)
    for s in (-1,1):
        # Hinge and endplate collars, clear of the number and sponsor marks.
        for h,z in ((.035,-.065),(.137,-.177),(.30,-.105)):
            F.rod((s*(half-.034),y+h,top+z),(s*(half+.016),y+h,top+z),.013,'dark',12)
            washer(F,(s*(half+.011),y+h,top+z),(s*(half+.021),y+h,top+z),.0094,'chrome',10)
        if era in ('hero','modern'):
            # Individually recessed lamps on the rear-facing edge. No flashing.
            F.box((s*(half-.0015),y-.007,.721),(.038,.027,.318),'carbon')
            F.box((s*(half-.0015),y-.0213,.721),(.023,.005,.271),'ruby')
            for i in range(13):
                z=.721+.020*(i-6)
                F.box((s*(half-.0015),y-.024,z),(.0145,.005,.013),'led')
                F.box((s*(half-.0015),y-.027,z+.0038),(.012,.002,.0022),'red')
            for z in [.572,.870]:
                washer(F,(s*(half-.0015),y-.018,z),(s*(half-.0015),y-.023,z),.0058,'silver')
        # Rear camera pod. Glass, anodised ring, connector and fasteners.
        if not classic:
            for x in (.098,):
                p=(s*x,-.449,1.069)
                F.rod(p,(s*x,-.468,1.069),.0153,'silver',14)
                F.rod((s*x,-.469,1.069),(s*x,-.477,1.069),.013,'dark',14)
                F.rod((s*x,-.477,1.069),(s*x,-.478,1.069),.009,'glass',14)
                F.rod((s*x+.002,-.478,1.071),(s*x+.002,-.479,1.071),.003,'hi',10)
            for yy in (-.43,-.382):
                washer(F,(s*.115,yy,1.088),(s*.115,yy,1.095),.004,'silver',8)


def remove_blanks(ob,ax):
    # Retire the nine solid placeholder cylinders, identified as connected
    # components using the centre of each pair of circular profiles.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    y=-ax-.446
    expected=[]
    for x,r,z in [(0,.064,.515),(-.084,.021,.48),(.084,.021,.48)]:
        expected.extend([(x,y+.2405,z-.0425),(x,y+.0005,z-.0005),(x,y-.015,z)])
    close=set(v for v in bm.verts if abs(v.co.x)<.111 and abs(v.co.y-y)<.541 and .339<v.co.z<.606)
    remove=[]
    while close:
        v=close.pop();verts={v};queue=[v]
        while queue:
            for edge in queue.pop().link_edges:
                for other in edge.verts:
                    if other in close:
                        close.discard(other)
                        verts.add(other);queue.append(other)
        if len(verts)!=40:continue
        mid=sum((v.co for v in verts),Vector())/len(verts)
        if min((mid-Vector(p)).length for p in expected)<.00002:
            remove.extend(verts)
    assert len(remove)==360,(ob.name,len(remove))
    bmesh.ops.delete(bm,geom=remove,context='VERTS')
    bm.to_mesh(ob.data);bm.free()
    ob.data.update()

def hot_end(F,ax,era):
    # The existing tail pipe tapers into the engine cover. Its last 120 mm
    # get a rolled Inconel lip, welded heat bands and a sprung V-band clamp.
    y=-ax-.446
    for x,r,z in ((0,.064,.515),(-.084,.021,.48),(.084,.021,.48)):
        a=(x,y+.49,z-.085);b=(x,y-.009,z)
        def ring(u,radius,steps=64):
            return [(x+radius*cos(tau*i/steps),y+u,z-.17*(u+.009)+radius*sin(tau*i/steps)) for i in range(steps)]
        # Arc-welded Inconel sleeve, real inner wall and heat-affected zones.
        thickness=.0027 if x==0 else .0018
        out=[(.49,.983,'bronze'),(.139,1.,'steelblue'),(.10,1.,'temper'),
             (.089,1.013,'silver'),(.085,1.018,'temper'),(.048,1.,'steelblue'),
             (.031,1.,'oxide'),(.014,1.,'temper'),(.005,1.,'silver'),(.002,1.013,'steelblue'),
             (-.004,1.011,'temper'),(-.013,1.017,'chrome'),(-.0165,1.012,'chrome'),
             (-.0175,.996,'silver')]
        for (ka,ra,m),(kb,rb,_) in zip(out,out[1:]):
            F.grid([ring(ka,r*ra),ring(kb,r*rb)],m,True)
        inner=r-thickness
        F.grid([ring(-.0175,.996*r),ring(-.0178,inner+.0007),ring(-.017,inner)],'chrome',True)
        last=-.017
        for k,m in [(-.014,'temper'),(-.011,'steelblue'),(.006,'bore'),(.008,'scale'),(.035,'bore'),(.038,'scale'),(.063,'bore'),(.066,'scale'),(.12,'carbon-smoke'),(.48,'zero')]:
            F.grid([ring(last,inner),ring(k,inner)],m,True)
            last=k
        # A shadow throat before the collector prevents sight through the
        # surrounding engine cover. Polished, then progressively soot-darkened.
        F.grid([ring(.013,inner),ring(.020,inner-.0014),ring(.023,inner-.0016)],'scale',True)
        F.grid([ring(.023,inner-.0016),ring(.036,inner-.003),ring(.049,inner-.007)],'carbon-smoke',True)
        F.quad(ring(.048,inner-.004),'zero')
    for ka,kb,r,m in [(.05,.077,.068,'steelblue'),(.052,.055,.069,'chrome'),(.073,.076,.069,'chrome')]:
        F.grid([[(r*cos(tau*i/56),y+k,.515-.17*(k+.009)+r*sin(tau*i/56))for i in range(56)]for k in (kb,ka)],m,True)
    for j in range(24):
        # Scalloped bead just inside the V-band.
        a=tau*j/24
        h=.06481
        F.tube([(h*cos(a+.083*k),y+.027-.0007*k,.509+h*sin(a+.083*k)) for k in range(4)],.00131,'temper' if j%3 else 'silver',5)
    for s in (-1,1):
        F.box((s*.016,y+.064,.571),(.012,.013,.019),'silver')
        washer(F,(s*.023,y+.064,.578),(s*.028,y+.064,.578),.006,'bronze',8)
        pivot=.023 if era!='classic' else .077
        F.tube(catmull([(s*.057,y+.065,.532),(s*.081,y+.053,.558),
                (s*.089,y+pivot,.586),(s*.121,y+pivot,.596)],3),.0037,'silver',10)
        F.rod((s*.091,y+pivot,.596),(s*.131,y+pivot,.596),.0102,'steelblue',12)
        washer(F,(s*.104,y+pivot,.596),(s*.104,y+pivot-.015,.596),.0064,'temper',10)
        # Load path from rear pushrod clevis to transmission housing.
        F.rod((s*.145,-ax-.088,.382),(s*.172,-ax-.089,.448),.025,'carbon',12)
        F.rod((s*.172,-ax-.064,.448),(s*.172,-ax-.114,.448),.021,'silver',12)
        washer(F,(s*.172,-ax-.113,.448),(s*.172,-ax-.122,.448),.013,'bronze',10)
    F.rod((-.026,y+.064,.578),(.026,y+.064,.578),.0039,'chrome',10)
    r=-ax-(.53 if era=='classic' else .59)
    for s in (-1,1):
        for z in (.255,.315):
            washer(F,(s*.14,r-.016,z),(s*.14,r-.0215,z),.0051,'chrome',12)
        for dx in (.09,.294,.437):
            # Diffuser trailing edge clips, under the beam wing.
            F.rod((s*dx,y-.018,.212),(s*dx,y-.027,.212),.0088,'silver',9)
        F.box((s*.073,r-.038,.179),(.008,.014,.092),'dark')
        F.box((s*.125,y+.012,.429),(.103,.012,.0022),'steelblue')
        # Recessed fasteners, heat shield strip and the thermocouple wiring.
        for dx in (.086,.113,.158):
            washer(F,(s*dx,y+.012,.429),(s*dx,y+.012,.432),.0052,'temper',12)
            washer(F,(s*dx,y+.006,.413),(s*dx,y+.002,.413),.004,'silver',10)
        F.tube(catmull([(s*.13,y+.029,.545),(s*.144,y+.032,.478),
            (s*.153,y+.044,.439),(s*.165,y+.09,.427)],3),.0031,'dark',7)
        F.rod((s*.121,y+.03,.542),(s*.14,y+.03,.542),.0052,'bronze',8)
        F.rod((s*.151,y+.043,.429),(s*.151,y+.043,.443),.006,'silver',10)
    for j in range(6):
        F.box((0,r-.048,.179+(j-2.5)*.017),(.125,.003,.0028),'ruby')
    F.box((0,r-.02,.226),(.138,.035,.0064),'carbon')

def install(sc):
    counts=[];meshes={}
    for i,c in enumerate(CARS):
        n=c['name'];era=c['era'];rig=sc.objects[n+' | chassis rig']
        ax=rig['wheelbase']*.5
        pal=palette(c)
        pal['steelblue']=material('Paddock / quenched alloy','#678eb2',.84,.253,.245)
        pal['temper']=material('Paddock / tempered nickel','#bd9666',.92,.212,.16)
        pal['oxide']=material('Paddock / nickel oxide','#845989',.82,.324,.12)
        pal['bore']=material('Paddock / liner','#a75635',.66,.37,.22,.095)
        pal['scale']=material('Paddock / scaling','#69311c',.74,.51,.04,.125)
        pal['carbon-smoke']=material('Paddock / soot','#3b1b12',.116,.71,.0,.079)
        if era!='vintage':remove_blanks(sc.objects[n+' | body and aero'],ax)
        pal['led']=material('Paddock / endplate LED','#ff230b',.10,.2,.51,1.95)
        group=['suspension','V8'] if era=='vintage' else ['suspension','actuator','exhaust']
        for key in group:
            # No unnecessary duplication of hardware shared by different teams.
            variant=(key,era if key!='exhaust' else 'classic' if era=='classic' else 'current')
            name=n+' | '+{'suspension':'wishbone hardware','V8':'throttle linkages','actuator':'wing and telemetry','exhaust':'tailpipe and diffuser'}[key]
            if variant not in meshes:
                F=Fabricate(pal)
                if key=='V8':vintage_v8(F)
                elif key=='suspension':suspension(F,era,ax)
                elif key=='actuator':wing_hardware(F,ax,era)
                elif key=='exhaust':hot_end(F,ax,era)
                ob=F.bake(name,rig)
                used=[next(k for k,v in pal.items() if v==m) for m in ob.data.materials]
                meshes[variant]=(ob.data,used)
            else:
                data,used=meshes[variant]
                ob=bpy.data.objects.new(name,data);sc.collection.objects.link(ob)
                ob.parent=rig
                for slot,k in zip(ob.material_slots,used):
                    if slot.material!=pal[k]:
                        slot.link='OBJECT';slot.material=pal[k]
            ob.pass_index=i+1;ob['system']=key;ob['team']=n
            counts.append(dict(id=ob.pass_index,object=ob.name,system=key,faces=len(ob.data.polygons)))
    return {'lamps':studio(sc),'parts':counts,'shared_meshes':len(meshes)}
