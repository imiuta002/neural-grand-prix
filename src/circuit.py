"""Neural Grand Prix | modular circuit, grandstands, pits, lighting and gantries.
Call build_track(road) once in an empty or existing Blender 4.5 scene.
road(distance_along_lap, lateral_offset_to_right, height) -> mathutils.Vector
All dimensions in metres. No global lights, compositing or timing are configured.
"""
from array import array
from functools import lru_cache
from math import pi, cos, sin, hypot, floor, ceil
from pathlib import Path
import random

import bpy
from mathutils import Vector

_HERE = Path(__file__).resolve().parent.parent/"assets"/"circuit"
_UP = Vector((0.,0.,1.))
_TAU = 2*pi
_ENTRIES = ('Claude','Gemini','MiniMax','Kimi','Muse','Qwen','GLM','Grok','DeepSeek','GPT-5','GPT-4','GPT-3','GPT-6.3')
_PARTNERS = ('NVIDIA','OpenAI','Anthropic','Google','CUDA','Meta')
_INFRA = "NGP | "
_ROAD_START = -310.
_ROAD_END = 2390.


def _lin(hexcode):
    rgb = [int(hexcode[j:j+2],16)/255. for j in (0,2,4)]
    return tuple(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4 for v in rgb)+(1.,)


def _mat(name,color,rough=.42,metal=.02,emit=0.,glow=None):
    m=bpy.data.materials.new(_INFRA+name)
    m.use_nodes=True
    base=_lin(color)
    m.diffuse_color=base
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=base
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    if emit or glow:
        p.inputs["Emission Color"].default_value=_lin(glow or color)
        p.inputs["Emission Strength"].default_value=emit
        # These thousands of tiny LED surfaces should be seen in reflections but
        # do not need to be sampled as direct light sources by Cycles.
        if hasattr(m,'cycles') and hasattr(m.cycles,'emission_sampling'):
            m.cycles.emission_sampling='NONE'
    return m


def _asphalt(name,color,grain,wear,paint=False):
    """Puddle transitions, rubber, stone chips and shallow aggregate normals.
    All paint shares road-local metre UVs with the film of water below it.
    """
    m=_mat(name,color,.32)
    nt=m.node_tree
    links=nt.links
    p=nt.nodes.get("Principled BSDF")
    p.location=(640,20)
    nt.nodes.get("Material Output").location=(960,0)
    def add(node,x,y):
        n=nt.nodes.new("ShaderNode"+node)
        n.location=(x,y)
        return n
    uv=add('TexCoord',-1620,0).outputs["UV"]
    def layer(img,scale,offset,y):
        node=add("VectorMath",-1410,y)
        node.operation='MULTIPLY_ADD'
        node.inputs[1].default_value=scale
        node.inputs[2].default_value=offset
        links.new(uv,node.inputs[0])
        image=add("TexImage",-1180,y)
        image.image=img
        image.extension='REPEAT'
        image.interpolation='Linear'
        links.new(node.outputs[0],image.inputs[0])
        sep=add('SeparateColor',-860,y)
        links.new(image.outputs[0],sep.inputs[0])
        return [sep.outputs[i] for i in range(3)]
    def math(op,a,b,c,x,y):
        n=add('Math',x,y)
        n.operation=op
        for k,val in enumerate((a,b,c)):
            if val is not None:
                if isinstance(val,(int,float)): n.inputs[k].default_value=val
                else: links.new(val,n.inputs[k])
        return n.outputs[0]
    albedo,chip,roughness=layer(grain,(1/14.4,1/18.,1.),(0,0,0),580)
    macro,stone,pores=layer(grain,(1/45.,1/54.,1.),(.337,.19,0),-550)
    wet,rubber,wearmask=layer(wear,(1/18,1/90,1.),(.5,0,0),-30)
    # Use a much lower specular level for the porous, dry stone. Areas of standing
    # water have their own smoother dielectric layer on top.
    def madd(value,mul,plus,x,y):
        return math('MULTIPLY_ADD',value,mul,plus,x,y)
    a=madd(albedo,.77 if paint else 1.91,.56 if paint else .044,-640,580)
    b=madd(rubber,.84 if paint else 1.49,.261 if paint else .024,-640,360)
    c=madd(macro,.39 if paint else 1.09,.77 if paint else .48,-640,811)
    ab=math('MULTIPLY',a,b,None,-430,480)
    abc=math('MULTIPLY',ab,c,None,-211,480)
    color_scale=add('VectorMath',0,480)
    color_scale.operation='SCALE'
    color_scale.inputs[0].default_value=_lin(color)[:3]
    links.new(abc,color_scale.inputs[3])
    links.new(color_scale.outputs[0],p.inputs['Base Color'])
    detail=madd(pores,.19,.374,-443,132)
    rough=madd(roughness,.167,detail,-233,92)
    wet_rough=madd(wet,-.43,rough,-22,85)
    links.new(wet_rough,p.inputs['Roughness'])
    spec=madd(wet,.32,.097,-444,-137)
    links.new(spec,p.inputs['Specular IOR Level'])
    p.inputs['IOR'].default_value=1.315
    coated=madd(wet,.725,.017,-229,-145)
    coatgloss=madd(wet,-.134,.192,-27,-160)
    p.inputs['Coat Tint'].default_value=(.67,.82,.85,1.)
    p.inputs['Coat IOR'].default_value=1.33
    links.new(coated,p.inputs['Coat Weight'])
    links.new(coatgloss,p.inputs['Coat Roughness'])
    chips=madd(chip,.82,stone,-640,-407)
    relief=madd(wet,-.00545 if not paint else -.00318,.00646 if not paint else .00357,-415,-410)
    bump=add('Bump',120,-473)
    links.new(relief,bump.inputs['Distance'])
    bump.inputs["Strength"].default_value=.90
    links.new(chips,bump.inputs["Height"])
    links.new(bump.outputs[0],p.inputs["Normal"])
    links.new(bump.outputs[0],p.inputs["Coat Normal"])
    return m



def _materials():
    def image(filename):
        image=bpy.data.images.load(str(_HERE/filename),check_existing=True)
        image.colorspace_settings.name="Non-Color"
        return image
    grain=image("aggregate.png")
    wear=image("patina.png")
    mats={name:_asphalt(name,c,grain,wear,paint=name not in ("tarmac","apron")) for name,c in (
        ("tarmac","252d30"),("apron","4d565a"),("line","e6e9dc"),
        ("kerb","c62130"),("cyan","067e7e"),("edge","20272c"),
        ("pitline","f7bd32"))}
    for args in [
        ("slab","8b9191",.68,.01),("slab2","a5a6a1",.64),
        ("bolt","89939c",.29,.82),("steel","566067",.34,.76),
        ("rebar","252f38",.35,.62),("soot","141b21",.59),
        ("ink","0a1720",.4,.18),("rubber","17191e",.58),
        ("snow","e7efe7",.3,.19),("arch","bbc6c7",.26,.62),
        ("silk","ebe5d9",.46,.06),("teal","017e78",.32,.2),
        ("aqua","1cf5c0",.25,.17,.76),("flame","fc5538",.29,.17,.58),
        ("chalk","f6fcf2",.37,.13,.61),("paper","e1dfcb",.41,.06,.14),
        ("gold","eaa147",.31,.5),("bronze","b37445",.35,.35),
        ("compute","06170f",.43,.09),("leaf","8ddd10",.31,.11,.58),
        ("logo","c4d0d2",.41,.09,.25),("wallblue","163349",.45),("wallred","a6262d",.41),
        ("barrierRed","d83234",.45),("barrierWhite","dde0df",.48),
        ("window","2b464e",.10,.76),("window2","23363d",.14,.82),
        ("window3","465458",.13,.73),("shade","253a3f",.3,.49),
        ("curtain","a18f77",.27,.37,.3,"ffd8a7"),
        ("glasslit","4b5154",.23,.61,.65,"ffd7a4"),
        ("paddock","282f34",.23,.15),("pitglow","ccddcf",.32,.32,1.35,"fff6e9"),
        ("warm","fff3cd",.23,.26,6.5),("cool","d9f3ff",.25,.11,7.4),
        ("radiant","ffefdc",.14,.1,21.),("cyanlamp","66ffe3",.23,.2,5.1),
        ("redlamp","ff3925",.26,.13,4.),("amber","ff963e",.21,.1,6.7),
        ("wheelwhite","ffe2a8",.26,.14,3.3),("tangerine","fe653a",.28,.21,2.9),
        ("flagRed","e0303a",.47),("flagCyan","1cb5ab",.49),("flagGold","eaae3f",.41),
        ("offgrey","60666a",.65),("stair","495359",.59),
        ("marble","191d22",.78),("gravel","937e69",.62),
        ("lawn","485c39",.77),("grass","354a2d",.86),("hedge","253d26",.84)]:
        mats[args[0]]=_mat(*args)
    for i,col in enumerate(('293848','263748','364354','4a5969','25292e','30333a','1e242d','43515d','747f86',
        'e2d6c9','d8ccad','bc261c','93241e','e54526','267699','477aa3','cb8735','ede664','376955','007168',
        '4c3331','9a662d','e2af80','fac8a6','6d4136','1c1a1a')):
        mats[f'crowd{i}']=_mat(f'Stand {i:02}',col,.72)
    for i in range(5):
        key=f'Lights {i+1}'
        mats['red'+str(i)]=_mat(key,"481214",.18,.31,12.,"ff0810")
    return mats


def set_lights(count,frame=None):
    """0…5 columns lit, starting from camera left. Optional constant keyframe."""
    for i in range(5):
        nt=bpy.data.materials[_INFRA+f'Lights {i+1}'].node_tree
        socket=nt.nodes.get('Principled BSDF').inputs['Emission Strength']
        socket.default_value=13.5 if i<count else 0.
        if frame is not None:
            socket.keyframe_insert('default_value',frame=frame)
            action=nt.animation_data.action
            for curve in action.fcurves:
                for key in curve.keyframe_points: key.interpolation='CONSTANT'


_BOX_FACES=((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
@lru_cache(maxsize=16)
def _circle(n): return tuple((cos(_TAU*i/n),sin(_TAU*i/n)) for i in range(n))


class _Batch:
    """Only one mesh per logical section. UVs are in metres along and across the road."""
    def __init__(self,track,name,uv=False):
        self.t=track
        self.name=name
        self.v=[]
        self.f=[]
        self.mi=array('i')
        self.slot={}
        self.uv=[] if uv else None

    def index(self,m):
        if m not in self.slot: self.slot[m]=len(self.slot)
        return self.slot[m]

    def add(self,vertices,faces,m):
        n=len(self.v)
        self.v.extend(vertices)
        idx=self.index(m)
        for face in faces:
            self.f.append(tuple(n+i for i in face))
            self.mi.append(idx)

    def panel(self,xyz,m):
        n=len(self.v)
        self.v.extend(xyz)
        self.f.append(tuple(range(n,len(self.v))))
        self.mi.append(self.index(m))

    def patch(self,sxz,m):
        """Road-coordinate polygon, optionally receive shared layer of weathering."""
        if self.uv is not None: self.uv.extend((x,s) for s,x,z in sxz)
        self.panel([self.t.p(s,x,z) for s,x,z in sxz],m)

    def paint(self,s,x,w,l,z,m):
        a,b=x-w*.5,x+w*.5
        c,d=s-l*.5,s+l*.5
        self.patch([(c,a,z),(c,b,z),(d,b,z),(d,a,z)],m)

    def band(self,s0,s1,x0,x1,z,m,step=2.,z1=None):
        n=ceil((s1-s0)/step)
        i=len(self.v)
        idx=self.index(m)
        if z1 is None:z1=z
        for j in range(n+1):
            s=s0+(s1-s0)*j/n
            self.v.extend((self.t.p(s,x0,z),self.t.p(s,x1,z1)))
            if self.uv is not None:self.uv.extend(((x0,s),(x1,s)))
            if j:
                self.f.append((i-2,i-1,i+1,i))
                self.mi.append(idx)
            i+=2

    def box(self,s,x,z,w,l,h,m):
        off=len(self.v)
        a,b=x-w*.5,x+w*.5
        c,d=s-l*.5,s+l*.5
        za,zb=z-h*.5,z+h*.5
        p=self.t.p
        self.v.extend((p(c,a,za),p(c,b,za),p(d,b,za),p(d,a,za),
                       p(c,a,zb),p(c,b,zb),p(d,b,zb),p(d,a,zb)))
        self.f.extend([(off+a,off+b,off+c,off+d) for a,b,c,d in _BOX_FACES])
        self.mi.extend([self.index(m)]*6)

    def beam(self,a,b,r,m,n=5,end=True,r2=None):
        p,q=Vector(a),Vector(b)
        axis=q-p
        if axis.length_squared<1e-12:return
        axis.normalize()
        u=axis.cross(_UP) if abs(axis.z)<.999 else axis.cross(Vector((0.,1.,0.)))
        u.normalize()
        v=axis.cross(u)
        ring=[u*c+v*s for c,s in _circle(n)]
        if r2 is None:r2=r
        first=len(self.v)
        self.v.extend([p+e*r for e in ring])
        self.v.extend([q+e*r2 for e in ring])
        idx=self.index(m)
        for k in range(n):
            a=first+k
            b=first+(k+1)%n
            self.f.append((a,b,b+n,a+n))
            self.mi.append(idx)
        if end:
            self.f.extend([tuple(range(first+n-1,first-1,-1)),tuple(range(first+n,first+2*n))])
            self.mi.extend([idx,idx])

    def rod(self,a,b,r,m,n=5,end=False,r2=None):
        self.beam(self.t.p(*a),self.t.p(*b),r,m,n,end,r2)

    def label(self,text,s,x,z,w,h,m,face='-y',slant=0.):
        """Legible signage on either face, with the baseline following the track."""
        vertices,faces=self.t.type[text]
        P=self.t.p
        if face=='-y':
            pts=[P(s,x+w*(u+slant*v),z+h*v) for u,v in vertices]
        elif face=='+y':
            pts=[P(s,x-w*(u+slant*v),z+h*v) for u,v in vertices]
        elif face=='-x':
            pts=[P(s-w*(u+slant*v),x,z+h*v) for u,v in vertices]
        elif face=='+x':
            pts=[P(s+w*(u+slant*v),x,z+h*v) for u,v in vertices]
        else:
            pts=[P(s+h*v,x+w*(u+slant*v),z) for u,v in vertices]
        self.add(pts,faces,m)

    def commit(self):
        if not self.v:return
        me=bpy.data.meshes.new(_INFRA+self.name)
        me.from_pydata(self.v,[],self.f,shade_flat=True)
        for m in self.slot:me.materials.append(self.t.mat[m])
        me.polygons.foreach_set('material_index',self.mi)
        if self.uv is not None:
            if len(self.uv)!=len(self.v): raise ValueError('Mixed UV vertices in '+self.name)
            layer=me.uv_layers.new(name="Road metres")
            coords=array('f')
            for face in self.f:
                for i in face:coords.extend(self.uv[i])
            layer.data.foreach_set('uv',coords)
        me.update()
        obj=bpy.data.objects.new(me.name,me)
        self.t.collection.objects.link(obj)
        self.t.faces+=len(self.f)
        self.t.tris+=sum(len(f)-2 for f in self.f)
        self.t.objects+=1
        return obj


def _letterforms(words,collection):
    font=next((Path(p) for p in [
        '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        'C:/Windows/Fonts/arialbd.ttf'] if Path(p).is_file()),None)
    font=bpy.data.fonts.load(str(font),check_existing=True) if font else bpy.data.fonts.get('Bfont')
    letters={}
    for text in sorted(set(words)):
        cu=bpy.data.curves.new('GP Type','FONT')
        if font:cu.font=font
        cu.resolution_u=4
        cu.body=text
        cu.align_x='CENTER'
        cu.align_y='CENTER'
        cu.fill_mode='FRONT'
        obj=bpy.data.objects.new('GP Type',cu)
        collection.objects.link(obj)
        letters[text]=obj
    dg=bpy.context.evaluated_depsgraph_get()
    result={}
    for text,obj in letters.items():
        ev=obj.evaluated_get(dg)
        mesh=ev.to_mesh()
        pts=[(v.co.x,v.co.y) for v in mesh.vertices]
        faces=[tuple(f.vertices) for f in mesh.polygons]
        ev.to_mesh_clear()
        xmin,xmax=min(i[0] for i in pts),max(i[0] for i in pts)
        ymin,ymax=min(i[1] for i in pts),max(i[1] for i in pts)
        result[text]=([((x-xmin)/(xmax-xmin)-.5,(y-ymin)/(ymax-ymin)-.5) for x,y in pts],faces)
    curves=[obj.data for obj in letters.values()]
    bpy.data.batch_remove(ids=[*letters.values(),*curves])
    return result


class _Circuit:
    def __init__(self,road):
        self.collection=bpy.data.collections.new('NGP | Circuit')
        bpy.context.scene.collection.children.link(self.collection)
        self.mat=_materials()
        self.type=_letterforms([*_ENTRIES,*_PARTNERS,'NEURAL','GRAND PRIX','NEURAL GRAND PRIX','INFERENCE','F O R M U L A   A I',
        'GRID','NEURAL GP','PIT LANE','PIT','AI','LAP 01','LATENCY','COMPUTE','S1','S2','S3','150','100','50',
        '01','02','03','04','05','06','07','08','09','10','11','12','13','13 / 13'],self.collection)
        self.rng=random.Random(6363)
        self.faces=self.tris=self.objects=0
        # Reuse horizontal axes for the thousands of members at each station.
        @lru_cache(maxsize=48000)
        def frame(s):
            c=road(s)
            x=road(s,1.)-c
            return c.x,c.y,x.x,x.y
        def p(s,x,z):
            cx,cy,dx,dy=frame(s)
            return (cx+x*dx,cy+x*dy,z)
        self.p=p
        self.road=road


def _bend(s):
    t=s%1350.
    if 241<t<371:return 1
    if 373<t<519:return -1
    if 521<t<1038:return 1
    return 0


def _extra(s,side):
    u=s%1350.
    def ramp(start,end,n):
        if u<start or u>end:return 0.
        edge=min((u-start)/n,(end-u)/n,1.)
        return .5-.5*cos(pi*edge)
    if side==-1:
        return 4.5*ramp(210,410,70)+6.5*ramp(490,1083,66)
    return 4.8*ramp(341,548,68)


def _ground(t):
    B=_Batch(t,'01 | Rain circuit',True)
    start,end=_ROAD_START,_ROAD_END
    B.band(start,end,-8.12,8.12,0.,'tarmac',1.25)
    for side in (-1,1):
        a,b=sorted((side*8.12,side*23.))
        B.band(start,end,a,b,-.002,'apron',1.25)
        a,b=sorted((side*7.85,side*8.06))
        B.band(start,end,a,b,.004,'line',1.25)
        # Subtle painted verge and continuous braking lane.
        a,b=sorted((side*8.09,side*9.50))
        B.band(start,end,a,b,.001,'cyan',1.25)
        a,b=sorted((side*9.54,side*9.71))
        B.band(start,end,a,b,.002,'line',1.25)
        # A concrete drainage channel just beyond the edge strip.
        a,b=sorted((side*9.85,side*10.10))
        B.band(start,end,a,b,.001,'edge',1.25)
        for j in range(-310,2390,2):
            if _bend(j+.5):
                # Six-facet raised kerbs with a worn chamfer on both sides.
                kerb='line' if (j//2)%2 else 'kerb'
                a=8.09
                for x,z in [(8.32,.049),(9.21,.061),(9.51,.002)]:
                    za=.003 if a==8.09 else .049 if a==8.32 else .061
                    if side<0:
                        B.band(j,j+2,-x,-a,z,kerb,1.,za)
                    else:
                        B.band(j,j+2,a,x,za,kerb,1.,z)
                    a=x
                if _extra(j,side)>2.5 and (j//2)%2:
                    d=min(3.8,_extra(j,side)-.55)
                    B.patch([(j,side*10.34,.002),(j+1.12,side*10.34,.002),
                             (j+d+1.12,side*(10.34+d),.002),(j+d,side*(10.34+d),.002)],'cyan')
            elif j%4==0:
                B.paint(j,side*8.83,.08,1.64,.004,'line')
        # Open pit lane with a yellow service limit.
        if side==1:
            for x,mat,w in [(12.,'line',.15),(15.35,'line',.16),(17.,'pitline',.15),(19.6,'cyan',.64)]:
                B.band(-221,154,x-w*.5,x+w*.5,.004,mat,2.)
            for j in range(-206,151,8):
                B.paint(j,13.97,.12,3.79,.005,'line')
        for s in range(-285,2366,40):
            for k in range(7):
                B.paint(s+k*.24,side*9.98,.19,.085,.007,'apron')
    # Timing loops and transponders embedded on either side of the finish line.
    for j in (-5.4,-5.38,5.38,5.4):
        B.paint(j,0,15.66,.012,.003,'edge')
    for j in (-.64,.64):B.paint(j,0,15.7,.085,.004,'line')
    size=15.70/40
    for j in range(3):
        for k in range(40):B.paint((j-1)*size,(k-19.5)*size,size,size,.006,'line' if (j+k)%2==0 else 'edge')
    for i in range(13):
        s=-8-i*8
        x=-3 if i%2==0 else 3
        B.paint(s+2.91,x,3.11,.14,.004,'line')
        B.paint(s+1.72,x,2.50,.075,.004,'pitline')
        for sign in (-1,1):
            B.paint(s+2.37,x+sign*1.50,.11,1.14,.004,'line')
            B.paint(s-2.23,x+sign*1.50,.11,1.31,.004,'line')
        B.paint(s-2.83,x,3.1,.12,.004,'line')
        # Directional mark behind the grid box.
        B.patch([(s-4.10,x-.70,.004),(s-3.21,x,.004),(s-4.10,x+.70,.004),
                 (s-4.10,x+.45,.004),(s-3.57,x,.004),(s-4.10,x-.45,.004)],'line')
    for s in (-225.,-128.,122.,1110.,1380.,1560.):
        for d in (-1,1):
            B.paint(s,d*6.8,2.1,.11,.004,'line')
    B.commit()
    C=_Batch(t,'02 | Grid IDs')
    for i in range(13):
        s=-8-i*8
        x=-3 if i%2==0 else 3
        C.label('%02d'%(i+1),s+1.93,x+(-2.15 if i%2==0 else 2.15),.005,.81,1.13,'paper','z',.07)
    # Painted bridge shadows should fall on a rough surface beyond the barriers.
    # Marbles build up off-line in the bends.
    rng=t.rng
    for j in range(2850):
        s=rng.uniform(start,end)
        side=rng.choice((-1,1))
        x=side*rng.uniform(6.05,7.81)
        if _bend(s)==-side:
            d=rng.uniform(.012,.038)
            C.patch([(s,x,.003),(s+.4*d,x-.4*d,.009),(s+1.4*d,x+.2*d,.002),
                    (s+.85*d,x+.69*d,.004)],'marble')
    C.commit()


def _terrain(t):
    B=_Batch(t,'03 | Verges')
    for d in (-1,1):
        a,b=sorted((d*22.4,d*64.))
        B.band(-310,2390,a,b,-.04,'lawn',2.)
        for s in range(-310,2390,2):
            w0=11.3+_extra(s,d)
            w1=11.3+_extra(s+2,d)
            if d>0 and -232<s<169:continue
            B.patch([(s,d*(w0+.78),.001),(s,d*23.25,.001),
                     (s+2,d*23.25,.001),(s+2,d*(w1+.78),.001)],'grass' if (s//12)%2 else 'lawn')
            if _extra(s,d)>4.1:
                B.patch([(s,d*14.32,.007),(s,d*(w0-.17),.007),
                         (s+2,d*(w1-.17),.007),(s+2,d*14.32,.007)],'gravel')
    B.commit()


def _wall(t,d):
    # Reinforced fair-faced concrete, expansion joints and an uninterrupted
    # upper ribbon of wire mesh. Posts lean toward the circuit at their tips.
    B=_Batch(t,'04 | Catch fencing '+('left' if d<0 else 'right'))
    for j in range(750):
        s=-310.+j*3.6
        u=s+3.6
        a=11.3+_extra(s,d)
        b=11.3+_extra(u,d)
        c=.5*(a+b)
        pitwall=d==1 and -198<s<145
        # Gaps at either end of the pit lane.
        if d==1 and (-221<s<-198 or 145<s<168):continue
        def sidepanel(x,z0,z1,m,y0=s,y1=u):
            p=a+(b-a)*(y0-s)/3.6
            q=a+(b-a)*(y1-s)/3.6
            B.patch([(y0,d*(p+x),z0),(y1,d*(q+x),z0),
                     (y1,d*(q+x),z1),(y0,d*(p+x),z1)],m)
        sidepanel(0.,-.04,1.18,'slab' if j%5 else 'slab2')
        sidepanel(.62,-.04,1.18,'slab')
        B.patch([(s,d*a,1.18),(u,d*b,1.18),(u,d*(b+.62),1.18),(s,d*(a+.62),1.18)],'slab2')
        sidepanel(-.008,-.02,.105,'steel')
        sidepanel(-.016,.10,1.135,'wallblue' if j//10%3 else 'ink',s+.006,u-.006)
        sidepanel(-.021,1.067,1.124,'aqua' if j//10%3 else 'flame')
        sidepanel(-.02,.102,.15,'steel')
        if j%4==0:
            sidepanel(-.025,.19,1.,'aqua' if j//10%3 else 'flame',s+.083,s+.182)
        if j%2==0:
            entry = _ENTRIES[(j//2+(0 if d<0 else 3))%len(_ENTRIES)]
            word = 'NEURAL GP' if j%6==0 else entry
            if j%12==4:
                word=_PARTNERS[(j//12+(2 if d>0 else 0))%len(_PARTNERS)]
            if d>0:
                word={4:'Anthropic',28:'NVIDIA',54:'OpenAI',56:'NEURAL GP',58:'GPT-3',
                      60:'GPT-4',62:'GPT-5',64:'OpenAI',66:'GPT-6.3',68:'NVIDIA',70:'NEURAL GP',
                      364:'Meta',384:'OpenAI',538:'Google',572:'CUDA',584:'Google'}.get(j,word)
            else:
                word={86:'OpenAI',94:'NEURAL GP',96:'NVIDIA',98:'NEURAL GP',
                      100:'INFERENCE',102:'GPT-6.3',104:'NEURAL GP',106:'OpenAI',108:'GPT-6.3',
                      110:'NVIDIA',136:'CUDA',154:'Meta',428:'NVIDIA',456:'CUDA',468:'NVIDIA'}.get(j,word)
            if word=='NVIDIA':
                sidepanel(-.029,.111,1.130,'compute',s+.007,u-.007)
                sidepanel(-.034,1.064,1.125,'leaf',s+.011,u-.011)
            elif word in _PARTNERS:
                sidepanel(-.029,.116,1.065,'ink',s+.008,u-.008)
            w = min(3.14,.465*len(word)+.18)
            # A planar logo follows the wall's local lateral gradient.
            pts,faces=t.type[word]
            verts=[]
            for lx,lz in pts:
                ss=s+1.8-d*w*(lx+.027*lz)
                xx=a+(b-a)*(ss-s)/3.6
                verts.append(t.p(ss,d*(xx-.066),.61+.54*lz))
            B.add(verts,faces,'leaf' if word=='NVIDIA' else ('logo' if d>0 and 52<=j<=62 else 'chalk'))
        high=2.32 if pitwall else 3.84
        # The posts live on the outside of the concrete coping.
        B.box(s,d*(a+.22),(1.18+high)*.5,.095,.093,high-1.16,'rebar')
        if not pitwall:
            B.rod((s,d*(a+.22),high),(s,d*(a-.38),high+.58),.052,'steel',4)
            B.rod((s,d*(a-.38),high+.58),(u,d*(b-.38),high+.58),.026,'rebar',4)
            B.rod((s,d*(a+.11),high+.12),(u,d*(b+.11),high+.12),.015,'steel',4)
        for row in range(1,8 if not pitwall else 4):
            z=1.18+(high-1.18)*row/(7 if not pitwall else 3)
            sidepanel(.18,z-.009,z+.009,'rebar' if row%3 else 'steel')
        # Fine wire silhouettes, double-sided and opaque for clean denoising.
        for col in range(1,21):
            ss=s+col*3.6/21.
            x=d*(a+.18+col/21.*(b-a))
            B.patch([(ss-.004,x,1.18),(ss+.004,x,1.18),(ss+.004,x,high),(ss-.004,x,high)],'rebar')
        if j%3==0 and not pitwall:
            B.rod((s,d*(a+.22),high-.22),(s,d*(a+1.53),.04),.04,'steel',4)
        if j%5==0:
            B.box(s,d*(a+.12),1.175,.35,.14,.095,'steel')
            B.box(s,d*(a-.02),1.22,.071,.15,.075,'warm' if j%10 else 'amber')
        # Delineator modules at turn-in.
        if _extra(s,d)>3.51:
            for k in range(3):
                x=d*(a+(b-a)*(k+.5)/3.-.63)
                B.box(s+.6+k*1.2,x,.42,.88,1.17,.84,'barrierRed' if j%2 else 'barrierWhite')
                B.box(s+.6+k*1.2,x,.86,.80,1.10,.024,'rebar')
    B.commit()


def _braking(t):
    B=_Batch(t,'05 | Brake points and tyre buffers')
    for corner,d in [(256,-1),(551,-1),(1606,-1),(1901,-1)]:
        for distance in (150,100,50):
            s=corner-distance
            x=d*(11.3+_extra(s,d)-.81)
            B.box(s,x,3.15,1.9,.13,1.07,'snow')
            B.box(s+.09,x,3.15,1.97,.09,1.15,'ink')
            B.label(str(distance),s-.082,x,3.15,1.31 if distance>50 else 1.02,.66,'ink')
            B.rod((s,x+.87*d,2.28),(s,x+.87*d,4.03),.047,'steel')
    for center,d in [(336,-1),(461,1),(648,-1),(929,-1),(1686,-1),(1811,1),(1998,-1),(2279,-1)]:
        for row in range(19):
            s=center+(row-9)*.674
            x=d*(11.3+_extra(s,d)-1.61)
            for k in range(4):
                z=.245*k
                m='rubber' if (row//5)%2 else 'soot'
                B.rod((s,x,z),(s,x,z+.24),.332,m,9,False)
                if k==3:B.rod((s,x,z+.236),(s,x,z+.248),.212,'ink',9,True)
            if row%4==0:B.box(s,x,.47,.68,.044,.93,'offgrey')
    B.commit()


def _bridge(t,s=12,main=False):
    B=_Batch(t,'06 | Timing '+str(s))
    half=12.61 if main else 12.86+max(_extra(s,-1),_extra(s,1))
    z=7.63 if main else 7.27
    depth=1.94
    center=s+depth*.5+.43
    front=s+.37
    back=s+depth+.50
    for d in (-1,1):
        x=d*half
        B.box(center,x,.29,1.14,2.75,.65,'slab2')
        for delta in (-.74,.74):
            for side in (-.34,.34):
                B.box(center+delta,x+side,4.52,.16,.18,8.75,'steel')
        for k in range(6):
            for dx in (-.34,.34):
                B.rod((center-.74,x+dx,.49+k*1.37),(center+.74,x+dx,1.86+k*1.37),.061,'arch',4)
                B.rod((center+.74,x+dx,.49+k*1.37),(center-.74,x+dx,1.86+k*1.37),.061,'arch',4)
            B.box(center,x,.48+k*1.37,.86,1.6,.069,'rebar')
        for side in (-1,1):
            B.rod((center+.75*side,x,4.55),(center+.75*side,x-d*2.16,z-.85),.127,'steel',6)
        B.box(center,x-.5*d,3.72,.12,1.64,5.90,'ink')
        B.box(center,x-.579*d,3.73,.039,.158,5.88,'aqua')
        B.box(center,x+1.14*d,z+1.50,.089,.13,2.97,'steel')
        B.box(center,x+1.14*d,z+3.,.128,.17,.15,'redlamp')
    B.box(center,0,z-.88,half*2+.81,depth,.15,'steel')
    B.box(center,0,z+.85,half*2+.81,depth,.13,'arch')
    for y in (-.81,.81):
        SS=center+y
        for k in range(25):
            x=(k-12.5)*(half/12.5)
            B.rod((SS,x,z-.82),(SS,x+half/12.5,z+.82),.073,'steel',4)
            B.rod((SS,x+half/12.5,z-.82),(SS,x,z+.82),.073,'steel',4)
            B.rod((SS,x,z+.9),(SS,x,z+1.69),.024,'arch',4)
        for up in (1.21,1.68): B.rod((SS,-half,z+up),(SS,half,z+up),.025,'arch',5)
    for side in (-1,1):
        y=front if side<0 else back
        face='-y' if side<0 else '+y'
        B.box(y,0,z,2*half+.5,.09,1.76,'ink')
        B.box(y+side*.06,0,z-.824,2*half+.49,.025,.047,'aqua')
        B.box(y+side*.055,0,z+.822,2*half+.49,.015,.036,'arch')
        if main:
            B.label('NEURAL GRAND PRIX',y+side*.068,0,z+.042,13.34,.965,'chalk',face,.013)
        else:
            if s==500:
                B.box(y+side*.063,0,z,2*half+.49,.027,1.69,'compute')
                B.label('NVIDIA',y+side*.083,0,z+.038,6.24,1.19,'leaf',face)
            else:
                B.label('COMPUTE',y+side*.068,0,z+.04,8.34,.94,'chalk',face,.018)
        for d in (-1,1):
            for k in range(7):
                x=d*(half*.575+(half*.196)*k/7.)
                u=d*(.235 if k<6 else .299)
                yy=y+side*.091
                B.patch([(yy,x-.075,z-.727),(yy,x-.075+u,z-.727),(yy,x+.43+u,z+.71),(yy,x+.43,z+.71)],
                        ('leaf' if not main and s==500 else 'aqua') if k<5 else 'teal')
            if not main:
                B.label("S2" if s==500 else "S3",y+side*.098,d*(half-1.17),z+.08,1.52,.91,'chalk',face,.02)
            else:
                for i in range(4):
                    for j in range(6):
                        if (i+j)%2==0:
                            B.box(y+side*.072,d*(half-2.18+j*.35),z-.524+i*.35,.349,.02,.349,'paper')
    # Cameras, suspension cables and white service strips under the bridge.
    for d in (-1,1):
        B.box(center,d*7.92,z-.976,6.42,.125,.038,'warm')
        B.box(center-.40,d*4.13,z-1.08,.374,.47,.251,'offgrey')
        B.rod((center-.55,d*4.13,z-1.08),(center-.87,d*4.13,z-1.114),.08,'ink',12,True)
    if main:
        for x in (-1.42,1.42):
            B.box(s+.22,x,6.76,.066,.14,.49,'rebar')
        B.box(s+.26,0,6.103,3.955,.32,1.367,'ink')
        B.box(s+.28,0,5.434,4.01,.45,.063,'steel')
        for j in range(5):
            x=(j-2)*.74
            B.box(s+.055,x,6.1,.702,.1,1.23,'soot')
            for row in (0,1):
                zz=5.85+row*.514
                for y1,y2,r,m in ((.053,-.019,.245,'steel'),(-.020,-.057,.230,'ink'),
                                  (-.058,-.079,.198,'red'+str(j) if not row else 'rubber')):
                    B.rod((s+y1,x,zz),(s+y2,x,zz),r,m,32,True)
                for k in range(20):
                    a=k*pi/20.
                    b=(k+1)*pi/20.
                    B.patch([(s-.057,x+.232*cos(a),zz+.232*sin(a)),(s-.057,x+.232*cos(b),zz+.232*sin(b)),
                             (s-.18,x+.228*cos(b),zz+.228*sin(b)),(s-.18,x+.228*cos(a),zz+.228*sin(a))],'soot')
                if row==0:
                    # Dark punched screen of the LED arrays. The emissive surface
                    # remains continuous enough to survive a long lens shot.
                    for k in range(-7,8):
                        r=.0245*k
                        length=(.198**2-r*r)**.5*2
                        B.patch([(s-.080,x-r-.00195,zz-length*.5),(s-.080,x-r+.00195,zz-length*.5),
                                 (s-.080,x-r+.00195,zz+length*.5),(s-.080,x-r-.00195,zz+length*.5)],'rubber')
                        B.patch([(s-.081,x-length*.5,zz-r-.00195),(s-.081,x+length*.5,zz-r-.00195),
                                 (s-.081,x+length*.5,zz-r+.00195),(s-.081,x-length*.5,zz-r+.00195)],'rubber')
        for x in (-1.946,1.946):
            B.box(s+.068,x,6.1,.027,.04,1.231,'steel')
    B.commit()


def build_track(road):
    """Construct a complete lap and return its collection. No scene reset."""
    t=_Circuit(road)
    _ground(t)
    _terrain(t)
    _wall(t,-1)
    _wall(t,1)
    _braking(t)
    _bridge(t,12,True)
    _bridge(t,500)
    _bridge(t,2112)
    _lights(t)
    _stands(t)
    _pits(t)
    _landmarks(t)
    print(f'NGP track total: {t.objects} meshes, {t.tris:,} triangles',flush=True)
    return t.collection


def _flood(t,B,s,x,h,large=False):
    d=-1 if x<0 else 1
    # Stadium-light mast, hexagonal cross section, a plate, inspection platform
    # and guardrails. Lamp silhouette includes each recessed light.
    B.box(s,x,.28,.79,.79,.65,'slab2')
    if large:
        for a in (-1,1):
            for b in (-1,1):
                B.rod((s+.48*a,x+.48*b,.08),(s+.34*a,x+.34*b,h-.9),.083,'steel',5)
        for row in range(9):
            f0=row/9
            f1=(row+1)/9
            a=.48-.14*f0
            b=.48-.14*f1
            z0=.12+f0*(h-1.04)
            z1=.12+f1*(h-1.04)
            for k in (-1,1):
                B.rod((s-a,x+k*a,z0),(s+b,x+k*b,z1),.048,'steel',4)
                B.rod((s+a,x+k*a,z0),(s-b,x+k*b,z1),.048,'steel',4)
                B.rod((s+k*a,x-a,z0),(s+k*b,x+b,z1),.048,'steel',4)
                B.rod((s+k*a,x+a,z0),(s+k*b,x-b,z1),.048,'steel',4)
    else:
        B.rod((s,x,.52),(s,x,h-.16),.158,'steel',7,True,.085)
    B.box(s,x,h-.92,1.31,2.41,.108,'rebar')
    for k in (-1,1):
        B.rod((s,x,h-2.09),(s+k*1.07,x,h-.91),.043,'steel')
        B.rod((s+k*1.1,x+.58*d,h-.91),(s+k*1.1,x+.58*d,h+.77),.033,'steel')
        B.rod((s+k*.66,x+.58*d,h-.91),(s+k*.66,x+.58*d,h+.77),.031,'steel')
    for y in (h+.04,h+.765):B.rod((s-1.12,x+.58*d,y),(s+1.12,x+.58*d,y),.029,'steel')
    mid=t.road(s,x,h+.34)
    forward=(t.road(s+.5)-t.road(s-.5)).normalized()
    inward=(t.road(s,0,h+.34)-mid).normalized()
    n=(inward-forward*.59-_UP*.58).normalized()
    horiz=_UP.cross(n).normalized()
    vert=n.cross(horiz).normalized()
    cols,rows=(5,3) if large else (4,2)
    pitch=.55 if large else .49
    size=cols*pitch
    height=rows*pitch
    center=mid+inward*.52
    def face(mid,u,v,m):
        B.panel([mid-u-v,mid+u-v,mid+u+v,mid-u+v],m)
    face(center,horiz*(size*.5+.072),vert*(height*.5+.09),'ink')
    for k in (-1,1):
        face(center+k*vert*(height*.5+.066)+n*.042,horiz*(size*.5+.087),vert*.048,'arch')
        face(center+k*horiz*(size*.5+.052)+n*.042,horiz*.047,vert*(height*.5+.08),'steel')
    for i in range(cols):
        for j in range(rows):
            lamp=center+horiz*((i-(cols-1)/2)*pitch)+vert*((j-(rows-1)/2)*pitch)
            B.beam(lamp,lamp+n*.098,pitch*.443,'arch',8,True)
            B.beam(lamp+n*.099,lamp+n*.123,pitch*.381,'radiant' if large or (i+j)%4 else 'cool',8,True)
    if large:
        B.box(s,x,h+1.56,.1,.13,.22,'redlamp')


def _lights(t):
    B=_Batch(t,'07 | Stadium lights')
    for d in (-1,1):
        for i in range(60):
            s=i*45.-306.+(0. if d<0 else 12.)
            if 1225<s<1334:continue
            x=13.62+_extra(s,d)
            grid=-221<s<148
            stadium=grid or 508<s<750 or 1370<s<1580 or 2009<s<2175
            if d==1 and grid:
                x=18.44
            h=(17.9 if i%2 else 19.6) if stadium else (12.62 if i%3 else 14.9)
            _flood(t,B,s,d*x,h,stadium)
    B.commit()
    B=_Batch(t,'08 | Kinetic light viaduct')
    # A succession of open truss arches. No occluding roof so chase and aerial
    # cameras can move above it. Thin staggered luminaires read in side reflections.
    for i in range(17):
        s=1230.+i*6.25
        beam='amber' if i in (0,1,15,16) else ('cyanlamp' if i%4==0 else 'cool')
        for d in (-1,1):
            for a in (-.28,.28):
                B.rod((s+a,13.25*d,.55),(s+a,11.05*d,7.67),.173,'steel',6)
                B.rod((s+a,11.05*d,7.67),(s+a,7.69*d,10.56),.173,'arch',6)
                B.rod((s+a,7.69*d,10.56),(s+a,.03*d,10.56),.178,'steel',6)
                B.rod((s+a,12.4*d,3.39),(s+a,9.82*d,8.63),.07,'steel',5)
            B.box(s,d*13.17,.64,.97,.94,1.30,'slab2')
            B.rod((s,12.23*d,2.36),(s,10.65*d,7.41),.109,beam,5)
            B.rod((s,10.65*d,7.41),(s,7.37*d,10.13),.109,beam,5)
            B.rod((s,7.37*d,10.13),(s,2.43*d,10.13),.113,beam,5)
            if i<16:
                B.rod((s,7.72*d,10.76),(s+6.26,7.72*d,10.76),.062,'steel',5)
                B.rod((s,11.22*d,7.82),(s+6.26,11.22*d,7.82),.102,'steel',5)
                B.rod((s,10.99*d,7.65),(s+6.26,10.99*d,7.65),.057,'cyanlamp',5)
    B.commit()


def _flag(B,s,x,z,rng,scale=1.):
    B.rod((s,x,z),(s,x,z+4.38*scale),.029*scale,'steel',5)
    B.rod((s,x,z+4.34*scale),(s,x,z+4.43*scale),.055*scale,'gold',5,True)
    phase=rng.uniform(0.,6.28)
    cloth=rng.choice(('flagRed','flagCyan','flagGold','snow','wallblue','flagRed','silk','wallblue'))
    stripe='snow' if cloth not in ('silk','snow') else 'flagCyan'
    def point(u,v):
        return (s+u*2.31*scale,x+.21*u*scale*sin(phase+u*7.2-v*.63),
                z+(4.27-u*.69-v*1.10+.12*u*sin(phase+u*6.1+v*1.32))*scale)
    for k in range(9):
        u=k/9.
        u1=(k+1)/9.
        for lo,hi,color in [(0.,.65,cloth),(.65,.81,stripe),(.81,1.,cloth)]:
            B.patch([point(u,lo),point(u1,lo),point(u1,hi),point(u,hi)],color)


def _fan(B,s,x,z,rng,far=False):
    # Shoulder and face silhouettes with a mix of seated and standing shapes.
    # Nearby spectators have caps, raised phones, hands, and jackets.
    q=rng.random()
    m='crowd'+str(rng.randrange(9) if q<.62 else rng.randint(9,19))
    face='crowd'+str(rng.choice((21,22,22,22,23,23,24,24)))
    scl=rng.uniform(.88,1.10)
    w=.215*scl
    height=(1.27 if rng.random()<.14 else .87)*scl
    if far:height*=.99
    bottom=z+.31
    top=z+height
    P=B.t.p
    B.add([P(s-w*.86,x-.11,bottom),P(s+w*.86,x-.11,bottom),
           P(s+w*.86,x+.11,bottom),P(s-w*.86,x+.11,bottom),
           P(s-w,x-.135,top-.113),P(s+w,x-.135,top-.113),
           P(s+w,x+.135,top-.113),P(s-w,x+.135,top-.113),
           P(s-w*.65,x,top+.012),P(s+w*.65,x,top+.012)],
          ((0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,9,8),(6,7,8,9),(4,8,7),(5,6,9)),m)
    hs=s+rng.uniform(-.034,.034)
    hx=x+rng.uniform(.011,.081)
    hz=top+.104
    r=.123*scl
    B.add([P(hs-r,hx,hz),P(hs,hx+r,hz),P(hs+r,hx,hz),P(hs,hx-r,hz),
            P(hs,hx,hz-.154*scl),P(hs,hx,hz+.147*scl)],
          ((1,0,5),(2,1,5),(3,2,5),(0,3,5),(0,1,4),(1,2,4),(2,3,4),(3,0,4)),face)
    if not far or rng.random()<.31:
        cap='crowd'+str(rng.choice((1,4,7,9,12,20,25,25,25)))
        B.patch([(hs-.137,hx-.127,hz+.031),(hs+.133,hx-.123,hz+.03),
                 (hs+.123,hx+.167,hz+.047),(hs-.128,hx+.164,hz+.052)],cap)
        B.patch([(hs-.137,hx-.127,hz+.031),(hs+.133,hx-.123,hz+.03),(hs,hx,hz+.155*scl)],cap)
        B.patch([(hs-.128,hx+.164,hz+.052),(hs+.123,hx+.167,hz+.047),(hs,hx,hz+.155*scl)],cap)
    if rng.random()<(.09 if far else .17):
        k=rng.choice((-1,1))
        hand=(hs+k*.28,hx+.122,hz+rng.uniform(.17,.39))
        B.rod((s+k*.15,x,top-.13),hand,.059,m,4)
        B.rod(hand,(hand[0]-.025*k,hand[1]+.05,hand[2]+.104),.045,face,4)
        if rng.random()<.16:B.box(hand[0],hand[1]+.03,hand[2]+.113,.036,.086,.13,'cool' if rng.random()<.22 else 'window')


def _stand(t,start,units,x,rows,roof=1,main=False):
    # A real stepped rake with separate gangways and treads, grouped in bays.
    C=_Batch(t,'10 | Terrace '+str(start))
    R=_Batch(t,'11 | Canopy '+str(start))
    F=_Batch(t,'12 | Spectators '+str(start))
    r=t.rng
    width=12.
    depth=.805
    rise=.402 if main else .398
    z0=2.02 if main else 1.72
    back=x+rows*depth+.91
    top=z0+rows*rise
    for j in range(units):
        a=start+j*width
        b=a+width
        s=(a+b)*.5
        C.box(s,-x,z0*.5,.48,11.96,z0,'slab')
        C.box(s,-x+.29,z0*.56,.23,11.92,z0*.75,'ink' if j%4 else 'wallred')
        C.box(s,-x+.41,z0*.268,.032,11.96,.083,'aqua' if j%4 else 'flame')
        if j%3:
            word=_PARTNERS[(j//2)%len(_PARTNERS)] if j%5==1 else _ENTRIES[(j+3)%13]
            C.label(word,s,-x+.46,z0*.61,4.42,.67,'leaf' if word=='NVIDIA' else 'paper','+x',.012)
        else:
            C.label('NEURAL GRAND PRIX',s,-x+.46,z0*.61,8.68,.65,'chalk','+x',.012)
        for k in range(7):
            C.box(a+k*2,-x+.116,z0+.51,.039,.044,1.11,'steel')
        for y in (.61,1.04):
            C.rod((a,-x+.116,z0+y),(b,-x+.116,z0+y),.028,'arch',5)
        for row in range(rows):
            rx=-(x+.36+depth*row)
            rz=z0+row*rise
            C.box(s,rx,rz-.177,depth+.025,11.987,.378,'stair' if row%3 else 'steel')
            C.box(s,rx-.245,rz+.265,.34,10.74,.35,'wallblue' if (row//4)%2 else 'offgrey')
            C.box(s,rx-.186,rz+.45,.067,10.76,.141,'stair')
            C.box(a,rx+.027,rz+.043,.75,1.15,.094,'slab')
            C.box(a,rx-.179,rz+.17,.39,1.15,.188,'slab2')
            if row%4==0:
                C.box(a,rx-.29,rz+.291,.073,.91,.023,'warm' if j%2 else 'paper')
            if row%6==0:
                C.box(a,rx,rz+.402,.048,.048,.91,'steel')
            count=18 if main else 16
            for k in range(count):
                if r.random()<.047:continue
                seat=s+((k+.5)/count-.5)*10.78+r.uniform(-.058,.058)
                _fan(F,seat,rx+r.uniform(-.039,.104),rz,r,not main)
        C.rod((a,-x-.05,z0+.97),(a,-back+.70,top+.92),.029,'steel',5)
        C.box(s,-back,top*.5,.22,11.98,top+.13,'slab')
        C.box(s,-back+.22,top+.48,.29,11.95,1.06,'steel')
        for dy in (-5.8,0.,5.8):
            C.rod((s+dy,-x-1.,.12),(s+dy,-back+1.27,top-1.),.136,'steel',4)
            C.box(s+dy,-back+1.,top*.43,.22,.27,top*.84,'slab2')
            C.box(s+dy,-x-5.,1.47,.19,.23,2.99,'steel')
        # Exposed straight steel end fascia and access stair enclosures.
        if j in (0,units-1):
            Y=a if j==0 else b
            C.patch([(Y,-x,.01),(Y,-back,.01),(Y,-back,top-.32),(Y,-x,z0-.24)],'stair')
            C.rod((Y,-x,z0+.84),(Y,-back,top+1.),.049,'arch',5)
            for row in range(0,rows,2):
                C.box(Y,-x-.36-depth*row,z0+.39+row*rise,.05,.07,1.02,'arch')
        if roof:
            # Fan-folded tensile roof panels supported by a triangulated steel
            # cantilever. The two corners of every span ride at different heights.
            lead=x-1.13
            rear=back+.72
            eave=top+5.44 if main else top+4.33
            heel=top+3.29
            for k in range(4):
                u=k/4; v=(k+1)/4
                s0=a+12*u; s1=a+12*v
                q0=.46*sin(pi*u); q1=.46*sin(pi*v)
                R.patch([(s0,-lead,eave+q0),(s0,-rear,heel-q0*.24),(s1,-rear,heel-q1*.24),(s1,-lead,eave+q1)],
                        'silk' if k%2 else 'arch')
                R.patch([(s0,-lead,eave+q0),(s1,-lead,eave+q1),
                         (s1,-lead,eave+q1-.319),(s0,-lead,eave+q0-.319)],'steel')
                R.rod((s0,-lead+.061,eave+q0-.31),(s1,-lead+.061,eave+q1-.31),.033,'paper',4)
            R.rod((a,-back,.18),(a,-back,eave+.59),.193,'arch',7)
            R.rod((a,-back,heel-2.97),(a,-x-5.45,eave-.895),.124,'steel',6)
            R.rod((a,-back,heel-1.26),(a,-lead,eave-.57),.102,'arch',6)
            R.rod((a,-rear,heel-.06),(a,-lead,eave-.082),.094,'arch',6)
            R.rod((a,-back,eave+.49),(a,-lead-.28,eave+.02),.037,'steel',5)
            R.rod((a,-back,eave+.56),(a,-rear-.68,heel-.11),.061,'steel',5)
            for k in range(8):
                j0=k/8; j1=(k+1)/8
                X0=-lead-j0*(rear-lead)
                X1=-lead-j1*(rear-lead)
                Z0=eave+j0*(heel-eave)
                Z1=eave+j1*(heel-eave)
                R.rod((a,X0,Z0-.12),(a,X1,Z1-.541-j1*.54),.047,'steel',4)
                R.rod((a,X1,Z1-.12),(a,X0,Z0-.541-j0*.54),.047,'steel',4)
            for k in range(3):
                u=.148+.316*k
                X=-lead-(rear-lead)*u
                Z=eave+(heel-eave)*u
                R.box(s,X,Z-.86,.084,11.99,.162,'steel')
                for m in range(3):
                    R.box(s+(m-1)*3.85,X+.06,Z-.956,.143,2.23,.061,'warm' if (k+j)%3 else 'cool')
            for u in (.17,.5,.83):
                R.box(a+u*12,-lead-.59,eave-.713,.49,.68,.194,'rebar')
                R.box(a+u*12,-lead-.391,eave-.82,.169,.57,.058,'radiant' if main else 'warm')
            if j%2==0 or main:_flag(R,a,-lead-.96,eave,r,.91 if main else .77)
        else:_flag(R,a,-back,top+1.,r,.86)
        if j%6==5 or j==units-1:
            F.commit()
            F=_Batch(t,'12 | Spectators '+str(start)+' / '+str(j+1))
    C.commit()
    R.commit()


def _stands(t):
    _stand(t,-162,24,16.12,29,True,True)
    _stand(t,540,16,22.3,14,False)
    _stand(t,1400,13,16.73,17,True)
    _stand(t,2010,13,22.3,14,True)


def _pits(t):
    B=_Batch(t,'13 | Pit garages and timing wall')
    G=_Batch(t,'14 | Paddock club and race control')
    r=t.rng
    paint=('f07832','315de0','ec294b','9ec5ec','267dc4','7145c1','b8cf3e','9ca1a4','2465da',
           'b09e6b','b92e24','156048','34c99d')
    for k,name in enumerate(_ENTRIES):
        s=-146.+20.*k
        livery='crew'+str(k)
        t.mat[livery]=_mat('Garage / '+name,paint[k],.38,.21,.31)
        # Open service boxes. A raked top slab projects beyond the garage face.
        B.box(s,33.,2.5,20.4,19.94,5.1,'stair')
        B.box(s,22.70,2.08,.16,19.90,4.08,'paddock')
        B.box(s,22.49,3.07,.21,18.85,.071,'pitglow')
        B.box(s,22.34,1.37,.21,18.85,.81,'window')
        B.box(s,22.20,1.38,.22,18.85,.078,livery)
        B.box(s,30.93,4.88,22.32,19.951,.68,'steel')
        B.box(s,19.72,4.88,.17,19.952,.86,'ink')
        B.box(s,19.587,4.511,.107,19.95,.085,livery)
        B.box(s,19.61,5.31,.194,19.96,.078,'arch')
        B.label(name,s,19.596,4.916,min(6.4,.59*len(name)+.98),.555,'chalk','-x',.022)
        for sign in (-1,1):
            j=s+9.69*sign
            B.box(j,21.18,2.3,2.43,.46,4.57,'slab2')
            B.box(j,19.91,2.23,.14,.42,4.32,'steel')
            B.box(j,19.822,2.98,.049,.326,2.71,livery)
            B.box(s+sign*7.18,19.599,4.92,.092,3.86,.634,livery)
            B.label('%02d'%(k+1),s+sign*7.18,19.54,4.925,.87,.491,'chalk','-x')
            B.box(s+sign*5.3,20.63,4.437,.27,6.52,.078,'cool' if k%3 else 'warm')
            B.box(s+sign*4.11,21.52,1.165,.96,1.61,2.29,'ink')
            B.box(s+sign*4.11,21.,1.72,.06,1.49,.061,livery)
            for y in range(4):
                B.box(s+sign*4.11,21.,.48+.29*y,.07,1.36,.042,'steel')
            # Unmanned pneumatic service gantry.
            u=s+sign*3.55
            B.rod((u,20.42,.08),(u,20.42,3.26),.076,'arch',7)
            B.rod((u,20.42,3.21),(u,17.82,3.21),.064,'steel',6)
            B.rod((u,20.42,2.65),(u,18.76,3.19),.061,'arch',5)
            B.rod((u,17.84,3.15),(u,17.77,1.98),.031,'rebar',5)
            B.box(u,17.75,1.93,.137,.17,.34,livery)
            B.box(s+sign*5.94,18.55,.02,2.69,.113,.021,'paper')
        B.box(s,18.73,.014,.116,11.98,.019,livery)
        for k1 in range(4):
            B.box(s-7.5+k1*5.,21.78,4.46,.18,4.11,.058,'cool')
        # Pit wall data console.
        B.box(s,12.58,1.37,1.1,5.4,2.75,'ink')
        B.box(s,12.09,1.75,.32,5.27,.97,'window2')
        B.box(s,12.41,2.74,1.98,5.69,.124,'steel')
        B.box(s,11.42,2.72,.047,5.59,.092,livery)
        B.box(s,12.31,2.83,1.53,5.55,.063,'offgrey')
        for location in (-2.49,-.83,.83,2.49):
            B.box(s+location,11.69,2.,.041,.044,1.43,'steel')
        for l in (-1,0,1):
            B.box(s+l*1.63,11.85,1.83,.09,1.177,.66,'glasslit' if l else 'window')
            B.box(s+l*1.63,11.795,1.91,.04,.90,.075,livery)
        # Recessed, warm hospitality galleries behind reflective blue glass.
        for level in (0,1):
            z=5.58+4.03*level
            face=21.76+level*1.13
            G.box(s,32.92+level,z+1.48,20.41-level*1.12,19.96,3.98,'shade')
            G.box(s,31.83,z-.14,23.52,19.981,.283,'slab2')
            G.box(s,20.03,z+.23,.23,19.987,.475,'arch')
            G.box(s,19.90,z+.46,.026,19.982,.071,'steel')
            G.box(s,19.90,z+.077,.034,19.98,.051,'teal' if k%2 else 'bronze')
            for j in range(10):
                pos=s-9+j*2
                m=r.choices(['window','window2','window3','curtain','glasslit'],[4,2,2,1.4,.6])[0]
                G.box(pos,face,z+1.86,.13,1.956,3.64,m)
                G.box(pos-.993,face-.064,z+1.862,.212,.083,3.782,'rebar' if level else 'steel')
                if r.random()<.83:
                    G.box(pos,face-.097,z+3.058,.047,1.68,.034,'pitglow' if m=='glasslit' else 'arch')
                G.box(pos-.974,20.015,z+.93,.052,.052,1.04,'arch')
                if r.random()<.57 and level==0:
                    _fan(G,pos+r.uniform(-.46,.46),20.68,z+.46,r,True)
            for y in (z+.81,z+1.39):
                G.box(s,20.016,y,.053,19.977,.057,'arch')
            G.box(s,face-.063,z+2.41,.14,19.936,.081,'steel')
            if level==0:
                # Satin aluminium V braces and warm unbroken ceiling lines.
                for sign in (-1,1):
                    G.rod((s+sign*1.1,20.34,z+.19),(s+sign*8.57,20.34,z+3.79),.123,'arch',6)
                G.box(s,20.73,z+3.748,.086,19.09,.061,'warm')
        # Curved sawtooth roof skin and under-eave lights.
        G.box(s,30.71,13.737,23.14,19.961,.48,'steel')
        G.box(s,19.09,13.735,.13,19.982,.33,'arch')
        G.box(s,19.034,13.528,.025,19.972,.066,'warm')
        for j in range(4):
            pos=s-7.5+j*5.
            E=14.44+.79*sin(pi*(k+1.6)/4.5)
            G.patch([(pos-2.513,18.019,E),(pos+2.517,18.019,E),
                     (pos+2.517,33.72,13.996),(pos-2.513,33.72,13.996)],'arch' if j%2 else 'silk')
            G.rod((pos-2.37,18.074,E-.13),(pos+2.37,18.074,E-.13),.085,'rebar',4)
            G.rod((pos-2.37,18.019,E-.219),(pos+2.37,18.019,E-.219),.031,'cool',4)
            G.rod((pos,19.69,13.74),(pos,18.23,E-.09),.073,'arch',5)
        for row in range(5):
            G.box(s,40.73+row*.31,14.02,.159,18.6,.079,'arch')
        if k%2 or k==12:
            _flag(G,s,20.68,14.28,r,1.13)
            _flag(G,s+3.,20.63,14.28,r,.91)
    # A glass race-control drum extends above the end of the paddock.
    s=87.
    x=30.13
    G.rod((s,x,.04),(s,x,20.10),8.14,'slab',28,True)
    for tier in range(3):
        z=15.0+3.524*tier
        radius=9.48+.69*tier
        G.rod((s,x,z),(s,x,z+.31),radius+.69,'snow',32,True)
        G.rod((s,x,z+.33),(s,x,z+.58),radius+.53,'ink',32,True)
        G.rod((s,x,z+.59),(s,x,z+.647),radius+.58,'warm' if tier<2 else 'cyanlamp',32,True)
        for k in range(36):
            a=_TAU*k/36;b=_TAU*(k+1)/36
            def pt(angle,h,extra=0):
                d=radius+.17*h+extra
                return (s+d*cos(angle),x+d*sin(angle),z+h)
            G.patch([pt(a,.61),pt(b,.61),pt(b,3.54),pt(a,3.54)],
                    r.choice(('window','window','glasslit','window3','window2')))
            G.rod(pt(a,.62,.031),pt(a,3.59,.032),.052,'arch',4)
    G.rod((s,x,25.62),(s,x,26.16),12.17,'steel',36,True)
    G.rod((s,x,26.17),(s,x,26.25),12.26,'aqua',36,True)
    G.rod((s,x,26.12),(s,x,27.46),11.63,'arch',36,True,1.68)
    for x2 in (-2.7,0.,2.7):
        G.rod((s,x+x2,26.42),(s,x+x2,32.7-abs(x2)),.105,'steel',6,True,.035)
        G.box(s,x+x2,32.71-abs(x2),.164,.21,.158,'redlamp')
    for y in (-156.17,104.16):
        G.box(y,31.95,6.87,21.9,.59,13.74,'steel')
        for tier in (0,1,2):
            G.box(y+(-.32 if y<0 else .32),31.97,2.24+tier*4.15,20.51,.063,3.61,'window')
        G.label('PIT LANE',y+(-.39 if y<0 else .39),31.97,10.714,10.30,1.44,'chalk','-y' if y<0 else '+y',.023)
    B.commit()
    G.commit()


def _landmarks(t):
    # The wheel is set beyond the stands in the style of Suzuka at twilight.
    W=_Batch(t,'15 | Horizon wheel')
    c=t.road(190.,-85.,55.)
    u=Vector((.926,.377,0.)).normalized()
    v=_UP
    N=Vector((u.y,-u.x,0.))
    def Q(x,y,z):
        return c+u*x+N*y+v*z
    def P(theta,r=47.,y=0.):
        return Q(cos(theta)*r,y,sin(theta)*r)
    for side in (-1,1):
        for d in (-1,1):
            W.beam(Q(d*20.,side*9.,-54.96),Q(0,side*4.5,0),1.076,'arch',8,True,.65)
            W.beam(Q(d*20.18,side*9.59,-54.96),Q(0,side*5.2,0),.098,'wheelwhite',5)
            W.beam(Q(d*20.,side*9.,-55.18),Q(d*20.,side*9.,-52.68),2.316,'slab',8)
        W.beam(Q(-14.2,side*7.53,-38.),Q(14.2,side*7.53,-38.),.57,'steel',8)
    W.beam(Q(0,-6.,0),Q(0,6.,0),2.474,'arch',24,True)
    W.beam(Q(0,6.,0),Q(0,6.23,0),1.937,'wheelwhite',24,True)
    for k in range(144):
        a=k*_TAU/144.
        b=(k+1)*_TAU/144.
        for d in (-1,1):
            for R in (45.38,47.):
                W.beam(P(a,R,d*1.4),P(b,R,d*1.4),.127,'steel',5,False)
                W.beam(P(a,R,d*1.55),P(b,R,d*1.55),.079,'wheelwhite' if R==47. else 'tangerine',4,False)
            W.beam(P(a,45.38,d*1.4),P(b,47.,d*1.4),.095,'bronze',4,False)
            W.beam(P(a,47.,d*1.4),P(b,45.38,d*1.4),.079,'arch',4,False)
            if k%3==0:
                W.beam(Q(0,2.47*d,0),P(a,45.38,d*1.4),.055,'arch',4,False)
                W.beam(Q(0,2.55*d,0),P(a,27.5,d*1.4),.039,'wheelwhite' if k%6 else 'tangerine',4,False)
                W.beam(P(a-.06,45.38,d*1.4),P(a+.06,37.,d*1.4),.041,'steel',4,False)
        if k%4==0:
            W.beam(P(a,47.,-1.6),P(a,47.,1.6),.194,'arch',7,True)
            mid=P(a)-_UP*1.93
            W.beam(mid+_UP*.83,mid+_UP*1.89,.21,'steel',6)
            W.beam(mid-_UP*.83,mid+_UP*.83,1.13,'glasslit' if k%3==0 else 'window',9,True)
            W.beam(mid-_UP*1.21,mid-_UP*.784,1.148,'bronze' if k%3 else 'teal',9,True)
            W.beam(mid+_UP*.818,mid+_UP*1.04,1.224,'wheelwhite',9,True)
            for l in (-1,1):
                W.beam(mid+u*l*.76+N*.75-_UP*.86,mid+u*l*.76+N*.75+_UP*.86,.068,'arch',4)
    W.box(189.,-85.,2.2,53.1,19.22,4.63,'window2')
    W.box(189.,-85.,4.57,55.03,20.17,.54,'slab2')
    W.box(189.,-85.,4.87,55.03,20.31,.16,'warm')
    W.commit()
    T=_Batch(t,'16 | Hospitality and paddock')
    r=t.rng
    for start,n,d in [(-141,24,1),(206,12,-1),(774,15,-1),(1079,13,1),(1563,12,-1),
                    (1918,7,-1),(2201,8,-1),(-284,8,-1)]:
        for i in range(n):
            s=start+10*i
            x=d*(50.2 if start==-141 else 23.+_extra(s,d)+r.uniform(0.,6.))
            eave=3.46+r.uniform(-.21,.17)
            height=eave+r.uniform(2.,4.)
            T.box(s,x,1.64,8.16,9.24,3.48,'silk' if i%3 else 'slab2')
            T.box(s,x-d*4.134,2.21,.131,8.98,1.49,r.choice(('window3','glasslit','curtain','window')))
            T.box(s,x-d*4.26,3.09,.132,9.15,.162,'warm' if i%2 else 'paper')
            corners=[(s-4.88,x-4.82,eave),(s-4.88,x+4.82,eave),
                     (s+4.88,x+4.82,eave),(s+4.88,x-4.82,eave)]
            for j in range(4):
                T.patch([corners[j],corners[(j+1)%4],(s,x,height)],'silk')
                T.rod(corners[j],(s,x,height),.024,'arch',4)
            if i%4==0:_flag(T,s,x,height,r,.61)
    T.commit()
