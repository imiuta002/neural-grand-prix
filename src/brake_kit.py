"""Pole 63 R2 · four independently articulated outboard brakes per entrant.

Use install(scene) after loading roadshow.blend. No lights, camera, frame changes,
scripted expressions, external textures or changes to existing animation keys. Parts are built in
millimetres along the outward axle and converted to the tyre's metre basis once.
Only the two original wheel inserts occupying the new brake volume are retired.
"""
from math import cos, sin, radians, hypot, tau
from dataclasses import dataclass
import bpy
import bmesh
from cars import Fabricate, material, lin, catmull
from race import CARS

VERSION = "R2.3"
SIDES = ("LF", "RF", "LR", "RR")
MACRO = "Macro kit | GPT-5 • drilled disc"


def _surface(name, base, metal, rough, grain, strength, rings=False, coat=.12):
    """A local, millimetre-scale finish that travels with the actual surface."""
    m = material("Brake / "+name,base,metal,rough,coat)
    if m.get("finish"): return m
    tree=m.node_tree
    n=tree.nodes
    link=tree.links.new
    b=n.get("Principled BSDF")
    uv=n.new("ShaderNodeTexCoord")
    uv.location=(-860,0)
    if rings:
        tex=n.new("ShaderNodeTexWave")
        tex.wave_type="RINGS"
        tex.rings_direction="X"
        tex.inputs["Distortion"].default_value=1.14
        tex.inputs["Detail Scale"].default_value=2.45
    else:
        tex=n.new("ShaderNodeTexNoise")
    tex.location=(-660,0)
    tex.inputs["Scale"].default_value=grain
    tex.inputs["Detail"].default_value=2.
    link(uv.outputs["Object"],tex.inputs["Vector"])
    bump=n.new("ShaderNodeBump")
    bump.location=(-285,-78)
    bump.inputs["Distance"].default_value=.000135
    bump.inputs["Strength"].default_value=strength
    link(tex.outputs["Fac"],bump.inputs["Height"])
    link(bump.outputs[0],b.inputs["Normal"])
    sheen=n.new("ShaderNodeMath")
    sheen.operation="MULTIPLY_ADD"
    sheen.location=(-315,174)
    sheen.inputs[1].default_value=.17
    sheen.inputs[2].default_value=rough-.08
    link(tex.outputs["Fac"],sheen.inputs[0])
    link(sheen.outputs[0],b.inputs["Roughness"])
    m["finish"]=VERSION
    return m


def _materials():
    GP=lambda name:bpy.data.materials["63 GP | "+name]
    return {
        "steel":GP("Stainless"), "mg":GP("Magnesium"), "ink":GP("Ink"),
        "well":GP("Inside duct"), "carbon":GP("2x2 twill"),"black":GP("Satin graphite"),
        "titanium":GP("Hot titanium"), "gold":GP("Machined brass"),
        "ivory":GP("Screen printed white"),
        "polish":material("Brake / Turned gold","#ffd784",.82,.19,.31),
        "honey":material("Brake / Forged channel","#c38532",.72,.32,.18),
        "mark14":material("Brake / Reflective number","#fffdf0",.045,.296,.11,.82),
        "register":material("Brake / Lock register","#bcc9d0",.57,.235,.32),
        "rotor":_surface("C-C track","#7f858a",.36,.32,445,.104,True),
        "iron":_surface("Scored iron","#afb5b4",.79,.29,398,.11,True),
        "edge":_surface("Carbon edge","#42484e",.27,.405,390,.22),
        "pad":_surface("Sintered lining","#6d5750",.24,.48,330,.25),
        "nickel":_surface("Nickel plate","#b6ab94",.76,.25,510,.077),
        "red":_surface("Vermilion enamel","#f42f18",.195,.235,620,.047,coat=.62),
        "cyan":_surface("Cobalt enamel","#228aea",.19,.22,620,.046,coat=.59),
        "green":_surface("Astra cerakote","#17eac0",.27,.25,630,.05,coat=.46),
        "brass":_surface("Machined alloy","#d1a16a",.72,.255,500,.084),
        "cast":_surface("Sand casting","#80746a",.63,.43,420,.27),
        "hose":_surface("Braided line","#333d43",.31,.425,650,.275),
        "blue":material("Brake / Anodised union","#1554bc",.48,.224,.52),
        "red_nut":material("Brake / Left retainer","#b52219",.59,.24,.44),
    }


@dataclass(frozen=True)
class _Dims:
    model: str
    station: str
    half: float

    @property
    def side(self): return -1 if self.station[0]=="L" else 1
    @property
    def front(self): return self.station[1]=="F"
    @property
    def old(self): return self.model=="GPT-3"
    @property
    def classic(self): return self.model=="GPT-4"
    @property
    def macro(self): return self.model=="GPT-5" and self.station=="LF"
    @property
    def high(self): return self.macro or (self.model in ("GPT-6.3","MiniMax") and self.front)
    @property
    def style(self): return self.model if self.model in ("GPT-3","GPT-4","GPT-5","GPT-6.3","MiniMax") else "field"
    @property
    def R(self):
        if self.old:return 117.5 if self.front else 111.
        if self.classic:return 132. if self.front else 126.
        return 164.5 if self.front else 139.5
    @property
    def thickness(self):
        if self.old:return 12.
        if self.classic:return 26.
        return 32. if self.front else 28.
    @property
    def face(self):
        # Axial clearance to the inboard face of the original spokes.
        return self.half*.69-38. if self.old else self.half*.895-70.
    @property
    def center(self): return self.face-.5*self.thickness
    @property
    def angle(self):
        return radians((153. if self.classic else 163.) if self.front else 17.)
    @property
    def paint(self):
        return {"GPT-3":"cast","GPT-4":"nickel","GPT-5":"red","GPT-6.3":"green","MiniMax":"cyan"}.get(self.model,"brass")


def _p(x,r,a):
    return (x,r*cos(a),r*sin(a))


class _Metal(Fabricate):
    """One batched mesh per independently moving body; no primitive operators."""
    def __init__(self,pal,d):
        super().__init__(pal)
        self.d=d

    def lathe(self,profile,key,n=48,at=(0,0),start=0.,smooth=True):
        y,z=at
        cs=[(cos(start+tau*j/n),sin(start+tau*j/n)) for j in range(n)]
        self.grid([[(x,y+r*c,z+r*s) for c,s in cs] for x,r in profile],
                  key,True,smooth=smooth)

    def annulus(self,x0,x1,ri,ro,key,n=44,b=.55):
        b=min(b,(ro-ri)*.35,(x1-x0)*.34)
        self.lathe([(x0,ri),(x0,ro-b),(x0+b,ro),(x1-b,ro),(x1,ro-b),
                    (x1,ri+b),(x1-b,ri),(x0,ri)],key,n)

    def segment(self,x0,x1,ri,ro,a0,a1,key,b=1.,corner=3.,n=8):
        # Loft rounded annular sections with a machined outer edge.
        def outline(x,shrink):
            i,o=ri+shrink,ro-shrink
            lo=a0+shrink/ri;hi=a1-shrink/ri
            c=min(corner,(o-i)*.32,(hi-lo)*i*.28)
            tc=c/((i+o)*.5)
            points=[]
            for j in range(n+1):
                points.append(_p(x,o,lo+tc+(hi-lo-2*tc)*j/n))
            points.extend([_p(x,o-.29*c,hi-.29*tc),_p(x,o-c,hi),
                           _p(x,i+c,hi),_p(x,i+.29*c,hi-.29*tc)])
            for j in range(n+1):
                points.append(_p(x,i,hi-tc-(hi-lo-2*tc)*j/n))
            points.extend([_p(x,i+.29*c,lo+.29*tc),_p(x,i+c,lo),
                           _p(x,o-c,lo),_p(x,o-.29*c,lo+.29*tc)])
            return points
        b=min(b,(ro-ri)*.215,(x1-x0)*.38,(a1-a0)*ri*.135)
        rows=[(x0,b),(x0+b,0),(x1-b,0),(x1,b)]
        if self.d.high and b>=1.55:
            rows=[(x0,b),(x0+b*.24,b*.27),(x0+b,0),(x1-b,0),(x1-b*.24,b*.27),(x1,b)]
        self.grid([outline(x,k) for x,k in rows],key,True,cap=True)

    def screw(self,x,r,a,size=4.4,tone="steel",socket=True):
        y,z=_p(0,r,a)[1:]
        high=self.d.high
        if high:
            self.lathe([(x-.18,1.34*size),(x+.37,1.34*size),(x+.45,.80*size)],
                       "ink",16,(y,z))
        if socket:
            self.lathe([(x+.08,size),(x+1.42,size),(x+1.84,.83*size),(x+1.84,.55*size)],
                       tone,16 if high else 8,(y,z))
            self.lathe([(x+1.83,.60*size),(x+.51,.44*size)],"black",6,(y,z),a,False)
            self.quad([(x+.49,y+size*.485*cos(a+tau*j/6),z+size*.485*sin(a+tau*j/6))
                       for j in range(6)],"well")
        else:
            self.rod((x-.25,y,z),(x+1.83,y,z),size,tone,6)

    def mesh(self,name):
        s=self.d.side
        mesh=bpy.data.meshes.new("R2 | "+name)
        faces=self.faces if s>0 else [f[::-1] for f in self.faces]
        mesh.from_pydata([(s*x*.001,y*.001,z*.001) for x,y,z in self.verts],[],faces)
        for mat in self.mats:mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index",self.indices)
        mesh.polygons.foreach_set("use_smooth",self.smooth)
        mesh.update()
        return mesh


def _track(F):
    d=F.d
    R=d.R;front=d.face;rear=front-d.thickness
    ri=R*.574 if not d.old else R*.564
    n=128 if d.macro else 80 if d.high else 52
    # The two friction rings enclose open, swept impeller passages.
    if d.old:
        F.annulus(rear,front,ri,R,"iron",n,1.08)
    else:
        web=6.1 if d.front else 5.4
        F.annulus(front-web,front,ri,R,"rotor",n,.84)
        F.annulus(rear,rear+web,ri,R,"rotor",n,.84)
        count=96 if d.macro else 54 if d.high else 36
        for j in range(count):
            a=tau*j/count
            path=[]
            for v,r in ((0,ri+2),(.48,(ri+R)*.5),(1,R-.29)):
                phi=a+d.side*(.119*v-.032*v*v)
                dh=(1.30 if d.macro else 1.87)/r
                path.append([_p(x,r,phi+off*dh) for x,off in
                    ((rear+web,-1),(rear+web,1),(front-web,1),(front-web,-1))])
            F.grid(path,"edge",True,smooth=False,cap=True)
        if d.high:
            for offset in ((-.28,.0,.28) if d.macro else (0.,)):
                q=d.center+offset*(d.thickness-2*web)
                F.lathe([(q-.66,ri+2),(q-.66,R-.35),(q+.66,R-.35),(q+.66,ri+2)],"edge",n)
    # Two polished lips mark the actual extent of each pad sweep.
    for radius in (ri+2.4,R-2.25):
        F.lathe([(front+.06,radius+.57),(front+.08,radius-.57)],"mg",n)
    if d.high:
        for offset in (.10,.19,.25,.59,.84,.89,.93):
            r=ri+offset*(R-ri)
            F.lathe([(front+.12,r+.18),(front+.13,r-.18)],"edge",n)
    # A dark bell and machined bushes secure the carbon to the shaft.
    bell=front+6.2
    F.lathe([(rear-4,ri*.87),(rear,ri+.65),(front-1,ri+.65),
             (front+1.6,ri-2),(front+1.6,ri-10),(bell,ri-15),
             (bell,ri*.61),(bell+2,ri*.58),(bell+2,32.)],"black",n)
    F.lathe([(front+1.83,ri-3),(front+1.9,ri-5.2)],"titanium",n)
    count=8 if d.old or d.classic else 10 if d.style=="GPT-5" else 12
    for j in range(count):
        a=(j+.53)*tau/count
        r=ri-4.6
        if d.high:
            F.segment(front+.72,front+3.45,ri-12,ri+4.3,a-.091,a+.091,"nickel",.57,2.1,2)
        F.screw(front+(3.42 if d.high else 1.76),r,a,4.25 if not d.old else 3.4,
                "steel" if j%2 or not d.high else "gold",d.high)
    # Greased axle and hub. This is attached to the rolling rotor, never the upright.
    hub=d.half*.79
    F.lathe([(72-d.half,32.),(bell+1,32.),(bell+5,38.),(hub-8,38.),
             (hub-2,44.),(hub+1,44.),(hub+1,20.)],"titanium",40)


def _forging(F):
    """Coined ribs and machined edge rolls on the original ten-spoke face."""
    d=F.d
    if d.style!="GPT-5":return
    a=d.half
    # Same vertices as the OEM forged rim. Loft a relief above the exterior
    # planes only; the valve, original tyre lettering and gaps remain clear.
    for j in range(10):
        phi=tau*j/10
        p,q,r,s=(_p(.895*a+radius*.036,radius,phi+angle*.78)
                 for radius,angle in ((42,-.26),(224,.006),(224,.157),(42,.22)))
        def pt(u,v,dx):
            return tuple((1-u)*((1-v)*p[k]+v*s[k])+u*((1-v)*q[k]+v*r[k])+
                         (dx if not k else 0.) for k in range(3))
        section=((.008,.0),(.025,.84),(.063,1.48),(.118,1.92),
                 (.193,1.94),(.245,1.72),(.298,.82),(.377,.51),
                 (.623,.51),(.702,.82),(.755,1.72),(.807,1.94),
                 (.882,1.92),(.937,1.48),(.975,.84),(.992,.0))
        slices=((.013,0),(.029,.65),(.049,1.),(.104,1.),
                (.16,1.),(.83,1.),(.953,1.),(.975,.85),(.992,0.))
        rows=[]
        for u,z in slices:
            end=max(0.,1.-min((u-.03)*8.,(.977-u)*7.,1.))
            rows.append([pt(u,v,.08+z*(dx+end*(1.9-dx)*max(0.,1.-abs(.5-v)*3.)))
                         for v,dx in section])
        start=len(F.faces)
        F.grid(rows,"gold",reverse=True,smooth=True)
        shoulder=F.slot("polish")
        valley=F.slot("honey")
        for k in range(start,len(F.faces)):
            edge=(k-start)%(len(section)-1)
            if edge in (2,3,11,12):F.indices[k]=shoulder
            elif 6<=edge<=8:F.indices[k]=valley
    # A polished wheel register, with the original rim studs still exposed.
    F.lathe([(.931*a,206.5),(.944*a,205.),(.946*a,203.4),(.934*a,202.4)],
            "polish",112 if d.macro else 72)


def _lock(F):
    d=F.d;a=d.half
    if d.old:return  # the original three-eared knock-off nut is retained
    n=72 if d.high else 36
    F.lathe([(a-6,35.),(a-2,47.1),(a+.6,47.1),(a+2.15,45.9),
             (a+2.15,38.9),(a+3.22,38.2),(a+3.22,31.9)],"black",n)
    F.lathe([(a+2.24,44.4),(a+2.28,42.6)],"register",n)
    tone="red_nut" if d.side<0 else "blue"
    F.lathe([(a+1.9,39.),(a+4.5,39.),(a+5.31,37.6),(a+5.31,30.2)],tone,n)
    # Scalloped twelve-point socket, turned retaining sleeve and hollow bore.
    rows=[]
    for x,r in ((4.6,34.),(6.5,35.6),(14.3,35.6),(16.4,33.3)):
        rows.append([_p(a+x,r-(0 if j%4 in (0,1) else 3.6),tau*j/48.) for j in range(48)])
    rows.append([_p(a+16.4,24.5,tau*j/48.) for j in range(48)])
    F.grid(rows,"nickel",True,smooth=False)
    F.lathe([(a+16.42,26.),(a+17.66,25.1),(a+17.66,22.),
             (a+16.08,20.),(a+4,20.)],"steel",n)
    F.lathe([(a+13,20.2),(a+13,16.7),(a+5,16.7)],tone,n)
    F.lathe([(a+4,21.4),(a+4,1.),(a-3,1.)],"well",n)
    for j in range(3):
        a0=(j+.15)*tau/3
        F.segment(a+13.,a+15.,15.7,19.9,a0-.13,a0+.13,"steel",.4,.9,2)
    if d.high:
        for j in range(10 if d.macro else 14):
            a0=(j+.55)*tau/(10 if d.macro else 14)
            F.screw(a-1.28,51.7,a0,3.68,"steel")


def _number14(F,q,y,z,S):
    # Closed outlines keep the blend self-contained, even on a render host
    # without the title font. The open triangle is cut into the 4 itself.
    outlines=(
        ((-20.7,9.5),(-16.3,11.8),(-12.4,16),(-6.35,16),(-6.35,-16),
         (-13.2,-16),(-13.2,6.15),(-17.5,3.3),(-20.7,2.3)),
        ((-2.2,-2.4),(9.9,16),(16.9,16),(16.9,-2.4),(10.1,-2.4),
         (10.1,6.1),(4.55,-2.4)),
        ((-2.2,-2.4),(-2.2,-8.75),(10.1,-8.75),(10.1,-16),(16.9,-16),
         (16.9,-8.75),(20.7,-8.75),(20.7,-2.4)))
    for points in outlines:
        area=sum(x*v-w*t for (x,t),(w,v) in zip(points,points[1:]+points[:1]))
        F.quad([(q,y+F.d.side*(x+.073*v)*S,z+v*S) for x,v in points],
               "mark14",reverse=area<0)


def _caliper(F):
    d=F.d;R=d.R;S=R/164.5;D=.64 if d.old else .89 if d.classic else 1.
    out=d.face;inside=out-d.thickness;t=d.angle
    span=radians(34 if not d.old else 27)
    a=t-span;b=t+span
    key=d.paint
    # Opposed pad pairs, backing plates, dual piston banks and an open view
    # through the bridge into the rotor. All clearances refer to the swept faces.
    for face,sign in ((out,1),(inside,-1)):
        def shell(x1,x2,r1,r2,u,v,mat,bevel=1.2,c=4.,n=8):
            x,y=sorted([face+sign*x1*D,face+sign*x2*D])
            F.segment(x,y,r1*S,r2*S,u,v,mat,bevel*D,c*S,n)
        shell(.52,6.1,99,160,a+.065,b-.065,"pad",.7,6.)
        shell(6.,9.7,97,162,a+.033,b-.033,"black",.93,4.)
        shell(9.56,22.7,100,187,a,b,key,2.38,10.,13)
        shell(18.,26.6,108,180,a+.029,b-.029,key,2.9,12.,13)
        shell(20.,27.5,168,190,a+.12,b-.12,key,2.0,6.,10)
    # Outboard ridges are individually rounded, leaving inspection windows.
    for k in (-1,0,1):
        u=t+k*span*.756
        h=.091 if k else .081
        F.segment(inside-D*19.,out+D*19.,R+3.8*S,R+26.4*S,
                  u-h,u+h,key,2.3*D,5.*S,4)
    if not d.old:
        for k in (-1,1):
            u=t+k*span*.386
            F.rod(_p(inside-15.,R+10.,u),_p(out+15.,R+10.,u),3.1,"steel",8)
            F.screw(out+27.65*D,176.*S,u,4.1*S,"steel")
    # Three paired piston bulges on the open-wheel cars, two on the sixties car.
    pistons=(-.425,.425) if d.old else (-.627,0,.627)
    for k in pistons:
        u=t+k*span; r=142*S
        y,z=_p(0,r,u)[1:]
        radius=(31.4 if not k else 27.8)*S
        F.lathe([(out+21*D,radius+4*S),(out+27*D,radius),(out+30*D,radius-2*S),
                 (out+31*D,radius-5*S),(out+31*D,.5)],key,32 if d.high else 18,(y,z))
        if k:
            F.lathe([(out+31.2*D,radius-7*S),(out+31.25*D,radius-9*S)],
                    "black" if key=="cast" else key,20,(y,z))
    # Raised plaque between the spokes. The factory mark reads correctly on
    # both sides. Only OpenAI cars receive the blossom.
    if not d.old:
        F.segment(out+25.6*D,out+33.35*D,118*S,168*S,t-.218,t+.218,
                  key,2.3*S,10*S,6)
        if d.style in ("GPT-5","GPT-6.3","GPT-4","MiniMax"):
            q=out+33.55*D
            y,z=_p(0,145.*S,t)[1:]
            start=len(F.faces)
            if d.model=="MiniMax":_number14(F,q,y,z,S)
            else:F.word("@blossom",(q,y,z),37.*S,37.*S,
                        "ivory" if key=="red" else "ink",dx=(0,d.side,0),slant=0)
            if d.side<0:
                for i in range(start,len(F.faces)): F.faces[i]=F.faces[i][::-1]
        else:
            for k in (-1,0,1):
                u=t+k*.062
                F.segment(out+33.*D,out+33.73*D,130*S,156*S,u-.015,u+.015,
                          "black",.19,.4,2)
    for k in (-1,1):
        for r in (115.,168.):
            F.screw(out+26.74*D,r*S,t+k*.822*span,5.7*S,"steel")
        if d.high:
            u=t+k*span*.607
            for v in (-1,0,1):
                F.segment(out+31.12*D,out+31.65*D,(134.+v*6.2)*S,(136.4+v*6.2)*S,
                          u-.078,u+.078,"black",.19,.54,2)
    if not d.old:
        F.segment(out+27.55*D,out+28.6*D,174*S,183.*S,t-.162,t+.162,
                  "ink",.21,.68,4)
        for k in (-1,0,1):
            F.segment(out+28.63*D,out+29.2*D,175.*S,181.6*S,t+k*.037-.009,
                      t+k*.037+.009,"gold" if k==-1 else "steel",.18,.44,2)
    _fluid_line(F)


def _fluid_line(F):
    d=F.d;t=d.angle;S=d.R/164.5
    sign=-1 if d.front else 1
    v=t+sign*radians(22)
    rear=d.face-d.thickness
    R=d.R+(11 if d.classic else 21)*S
    M=rear-15
    # Top bleed nipple and a short external steel crossover pipe.
    for a,b,r,k,n in ((-4,5,7,"nickel",6),(5,11,5,"blue",8),(11,17,3.2,"steel",8)):
        F.rod(_p(M,R+a*S,v),_p(M,R+b*S,v),r*S,k,n)
    if not d.old:
        controls=[_p(M,R+3*S,v),_p(M,R+10*S,v-.03*sign),
                  _p(M-3,R+13*S,t+.17*sign),_p(M-4,R+9*S,t),
                  _p(M-3,R+12*S,t-.18*sign),_p(M,R+5*S,t-.30*sign)]
        F.tube(catmull(controls,3 if d.high else 2),2.4*S,"steel",8)
    # The flexible portion stays behind the rotor, joining the hub-side duct.
    u=t-sign*.38
    end=78-d.half
    x=rear-(17.5 if d.old else 26.)
    controls=[_p(x,d.R*.89,u),_p(x-10,d.R*.92,u),
              _p((x+end)*.5,d.R*.985,u+.23*sign),
              _p(end+7.,d.R*.78,u+.41*sign),_p(end-3,d.R*.65,u+.48*sign)]
    F.tube(catmull(controls,3),4.15*S,"hose",8)
    y,z=controls[0][1:]
    F.rod((x+4,y,z),(x-5.,y,z),7.6*S,"nickel",6)
    F.rod((x-5.,y,z),(x-11.,y,z),5.9*S,"blue",10)
    # Inboard air scoop, flared into the existing knuckle. It clears the
    # suspension's two forward arms and stays inside the original rim barrel.
    if d.old:return
    x=end+5.
    u=.082
    F.segment(x, min(rear-14.,x+31),d.R*.677,d.R*.95,u-.22,u+.22,"carbon",1.8,6.,4)
    for k in (-1,0,1):
        F.segment(min(rear-14.,x+31),min(rear-14.,x+31)+.53,
                  d.R*.71,d.R*.922,u+k*.109-.025,u+k*.109+.025,"well",.12,.6,2)


def _incandescent(base):
    """MiniMax's rotor track itself heats and cools. No overlay or extra disc.

    Rotor-space angular mottling turns with the wheel. A wider warm band and
    two narrower radial hot spots model the contact patch of the carbon pads.
    Timing is in editorial frames, including the 3x slow-motion entry.
    """
    name="63 GP | Brake / M4 front under load"
    exists=bpy.data.materials.get(name)
    if exists:return exists
    m=base.copy();m.name=name
    tree=m.node_tree;n=tree.nodes;link=tree.links.new
    shader=n.get("Principled BSDF")
    def node(kind,x,y):
        ob=n.new("ShaderNode"+kind);ob.location=(x,y);return ob
    def mathop(op,x,y,a,b):
        ob=node("Math",x,y);ob.operation=op
        link(a,ob.inputs[0])
        if isinstance(b,(int,float)):ob.inputs[1].default_value=b
        else:link(b,ob.inputs[1])
        return ob.outputs[0]
    def ramp(x,y,source,stops):
        ob=node("ValToRGB",x,y);cr=ob.color_ramp
        cr.interpolation="EASE"
        c=cr.elements
        for i,(t,col) in enumerate(stops):
            e=c[i] if i<2 else c.new(t)
            e.position=t
            e.color=(*(lin(col) if isinstance(col,str) else (col,col,col)),1.)
        link(source,ob.inputs[0])
        return ob.outputs["Color"]
    v=node("VectorMath",-1650,-516);v.operation="MULTIPLY"
    link(next(q for q in n if q.type=="TEX_COORD").outputs["Object"],v.inputs[0])
    v.inputs[1].default_value=(0.,1.,1.)
    radius=node("VectorMath",-1440,-440);radius.operation="LENGTH"
    link(v.outputs[0],radius.inputs[0])
    u=mathop("MULTIPLY",-1100,-455,mathop("SUBTRACT",-1280,-455,radius.outputs["Value"],.094),1./.071)
    band=ramp(-925,-455,u,[(0.,0.),(1.,.04),(.078,.13),(.18,.58),
                            (.26,.43),(.48,.84),(.57,1.),(.68,.86),(.82,.61),(.95,.26)])
    tex=node("TexNoise",-1400,-760)
    tex.inputs["Scale"].default_value=5.26
    tex.inputs["Detail"].default_value=3.
    tex.inputs["Roughness"].default_value=.51
    link(v.outputs[0],tex.inputs["Vector"])
    cloud=ramp(-941,-741,tex.outputs["Fac"],[(.21,.51),(.77,1.)])
    tint=mathop("MULTIPLY",-640,-465,cloud,band)
    temp=node("Value",-680,-805)
    temp.name="M4 thermal load";temp.label="Contact heat · MiniMax front pair"
    # Braking begins in the portrait's high-speed exposure. Minimax slows
    # through the lateral pass. Heat lingers briefly before fresh air cools it.
    for frame,load in HEAT_KEYS:
        temp.outputs[0].default_value=load
        temp.outputs[0].keyframe_insert("default_value",frame=frame)
    for curve in tree.animation_data.action.fcurves:
        for pt in curve.keyframe_points:
            pt.interpolation="BEZIER"
            pt.handle_left_type=pt.handle_right_type="AUTO_CLAMPED"
        curve.update()
    power=mathop("MULTIPLY",-440,-514,tint,temp.outputs[0])
    col=ramp(-197,-433,power,[(0.,"#410603"),(1.,"#ff9a22"),(.22,"#8f0801"),
                               (.46,"#ec2104"),(.72,"#ff4f05")])
    link(col,shader.inputs["Emission Color"])
    link(mathop("MULTIPLY",42,-644,power,3.75),shader.inputs["Emission Strength"])
    m.cycles.emission_sampling="NONE"
    return m


HEAT_KEYS=((1,0.),(2096,0.),(2125,.035),(2221,.145),(2228,.32),(2240,.76),
           (2257,.99),(2275,1.08),(2290,.98),(2306,.60),(2325,.19),(2346,.0),(3091,.0))


def _swap_mesh(ob,tag,edit):
    """Copy the wheel mesh before opening the original cosmetic inner panels."""
    if ob.data.get("brake_insert"):return 0
    source=ob.data
    temp=bmesh.new()
    try:
        temp.from_mesh(source)
        gone=edit(temp)
        bmesh.ops.delete(temp,geom=gone,context="VERTS")
        count=len(source.polygons)-len(temp.faces)
        if count<=0:raise ValueError("No inner inserts found in "+ob.name)
        mesh=source.copy()
        mesh.name="R2 | "+tag
        mesh["brake_insert"]=VERSION;mesh["source_mesh"]=source.name
        temp.to_mesh(mesh)
        mesh.update()
        ob.data=mesh
        return count
    finally:temp.free()


def _rim(w,d):
    """Only retire matched vertices on the flat fake disc, aero blank and
    simple centre cap. Keep all spokes, rims, rubber and printed geometry.
    Retain the coloured circular reveal by seating it around the smaller hub.
    """
    a=d.half
    r=170 if d.old else 177 if d.classic else 235
    blank=not (d.classic or d.old or d.model=="GPT-5")
    def key(u,r):return round(u+.0001,2),round(r+.0001,2)
    drop={key(.38*a,r-5),key(.38*a,1),key(.413*a,.78*r),key(.414*a,.2*r)}
    if not d.old:
        drop.update([key(.98*a,37),key(a+8,36),key(a+12,28),
                     key(a+11,19),key(a+11,20),key(a+10,1)])
    if d.model=="GPT-5":
        drop.update([key(.51*a,r*.782),key(.61*a,r*.746),key(.61*a,r*.47)])
    if blank:
        drop.update([key(.806*a,r-14),key(.82*a,r-30),key(.725*a,99),key(.75*a,60)])
    cap={key(.919*a,136),key(.929*a,129),key(.95*a,73),
         key(.94*a,121),key(.946*a,116)} if blank else set()
    def change(temp):
        gone=[]
        for v in temp.verts:
            x,y,z=v.co
            k=key(d.side*x*1000,hypot(y,z)*1000)
            if k in drop:gone.append(v)
            elif k in cap:
                v.co.y*=.57; v.co.z*=.57
        return gone
    count=_swap_mesh(w,w.name,change)
    expected=96+(0 if d.old else 56)+(264 if blank else 176 if d.model=="GPT-5" else 0)
    if count not in (0,expected):raise ValueError(f"Unexpected rim {w.name}: {count} / {expected} faces")
    return count


def _clear_macro(scene):
    # These studs were attached to the chassis rather than the rolling tyre.
    # Keep the outer gold rim and stencilled tyre marks with their old visibility.
    old=scene.objects.get(MACRO)
    if old is None:return 0
    p=scene.objects["GPT-5 | LF slick"].location
    def keep_rim(bm):
        return [v for v in bm.verts if hypot(v.co.y-p.y,v.co.z-p.z)<.215]
    return _swap_mesh(old,"GPT-5 | rim glints",keep_rim)


def _mesh_key(d,role):
    if role=="rotor":
        kind="cast" if d.old else "compact" if d.classic else "gold" if d.style=="GPT-5" else "vented" if d.high else "field"
    else:
        kind=d.style
    return role,kind,d.station


def _part(scene,cache,pal,w,d,i,role):
    key=_mesh_key(d,role)
    if key not in cache:
        F=_Metal(pal,d)
        if role=="rotor":
            _track(F);_lock(F);_forging(F)
        else:_caliper(F)
        cache[key]=F.mesh(" ".join(key))
    mesh=cache[key]
    name=d.model+" | "+d.station+" "+role
    ob=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    ob.pass_index=i+1
    ob["brake_kit"]=VERSION
    ob["brake_part"]=role;ob["brake_station"]=d.station
    ob["wheel"]=w.name
    ob.rotation_mode="XYZ"
    if role=="rotor":
        ob.parent=w
        ob.cycles.motion_steps=w.cycles.motion_steps
        ob["outside_diameter_mm"]=d.R*2
        ob["disc_width_mm"]=d.thickness
        ob["face_outboard_mm"]=d.face
        for j,m in enumerate(mesh.materials):
            if m==pal["register"]:
                repl=next((k for k in w.data.materials if " | Stripe " in k.name),pal["register"])
            elif m==pal["rotor"] and d.model=="MiniMax" and d.front:
                repl=_incandescent(m)
            else:continue
            ob.material_slots[j].link="OBJECT"
            ob.material_slots[j].material=repl
    else:
        ob.parent=w.parent
        ob.location=w.location
        # A single RNA property, not an Euler decomposition of a multi-turn
        # transform. This follows the steering rack even during subframe blur.
        # Averaging one input is a native Blender driver, no Python execution.
        drv=ob.driver_add("rotation_euler",2).driver
        drv.type="AVERAGE"
        var=drv.variables.new();var.name="steering";var.type="SINGLE_PROP"
        v=var.targets[0];v.id=w;v.data_path="rotation_euler[2]"
        ob["piston_pairs"]=2 if d.old else 3
        ob["logo_local_m"]=tuple(p*.001 for p in _p(d.side*(d.face+33.55),145*d.R/164.5,d.angle))
    return ob


def _report(scene):
    parts=[o for o in scene.objects if o.get("brake_kit")==VERSION]
    meshes=set(o.data for o in parts)
    anchors={}
    for car,station in (("GPT-5","LF"),("MiniMax","RF"),("MiniMax","LF"),("GPT-6.3","LF")):
        prefix=car+" | "+station+" "
        ob=scene.objects[prefix+"caliper"]
        anchors[prefix.strip()]={"wheel_center_m":list(ob.location),
              "caliper_mark_m":[round(x+y,6) for x,y in zip(ob.location,ob["logo_local_m"])],
              "rotor_diameter_mm":scene.objects[prefix+"rotor"]["outside_diameter_mm"]}
    return dict(version=VERSION,cars=len(CARS),wheels=len(parts)//2,
                calipers=sum(o.get("brake_part")=="caliper" for o in parts),
                rotors=sum(o.get("brake_part")=="rotor" for o in parts),
                objects=len(parts),shared_meshes=len(meshes),
                unique_faces=sum(len(m.polygons) for m in meshes),
                instance_faces=sum(len(o.data.polygons) for o in parts),
                camera_anchors=anchors,thermal_frames=dict((str(f),v) for f,v in HEAT_KEYS))


def install(scene):
    """Fit the complete field to an already loaded release scene. Idempotent."""
    count=sum(o.get("brake_kit")==VERSION for o in scene.objects)
    if count:
        if count!=8*len(CARS):raise ValueError("Partial brake mount found")
        return _report(scene)
    order=[]
    for i,c in enumerate(CARS):
        model=c["name"]
        for label in SIDES:
            key=model+" | "+label
            w=scene.objects[key+" slick"]
            if w.rotation_mode!="XYZ" or w.pass_index!=i+1:raise ValueError("Wheel contract: "+key)
            if scene.objects.get(key+" rotor") or scene.objects.get(key+" caliper"):
                raise ValueError("Existing brake component: "+key)
            order.append((w,_Dims(model,label,round(500*w["width"],5)),i))
    pal=_materials();cache={}
    _clear_macro(scene)
    for w,d,i in order:
        _rim(w,d)
        for role in ("caliper","rotor"):_part(scene,cache,pal,w,d,i,role)
    return _report(scene)
