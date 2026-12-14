"""POLE 63. Original procedural open-wheel chassis, baked into 5 moving meshes per car.

Call build_car(dict(name='GPT-6.3', number='63', color='#f3faf8', accent='#00ffba',
                    era='hero', brand='OpenAI')) -> rig, [LF, RF, LR, RR].
Metres, track +Y, right +X, ground z=0. Rig origin is between both axles.
Animate the wheels around local -X by distance / wheel['radius'].
"""
import os
import json
import math
from pathlib import Path
from math import sqrt, sin, cos, pi
from bisect import bisect_right
from functools import lru_cache
from array import array

import bpy
from mathutils import Vector

TAU = 2*pi
_MARKS=json.loads((Path(__file__).resolve().parent.parent/'assets'/'cars'/'marks.json').read_text())
# Secondary marks on the front monocoque and wing endplates.
_PARTNERS={
    'Claude':('AWS','Trainium'), 'Gemini':('TPU','Google AI'), 'MiniMax':('DGX','TensorRT'),
    'Kimi':('H100','Moonshot'), 'Muse':('Llama','PyTorch'), 'Qwen':('Alibaba','Qwen'),
    'GLM':('Z.ai','GLM'), 'Grok':('xAI','Colossus'), 'DeepSeek':('DeepSeek','TensorRT'),
    'GPT-5':('Codex','OpenAI'), 'GPT-4':('Azure','OpenAI'), 'GPT-6.3':('Codex','ChatGPT')
}
_BOLD = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
_SMALL = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
_SERIF = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"


def lin(hexstr):
    if not isinstance(hexstr, str):
        return tuple(hexstr[:3])
    s = hexstr.lstrip('#')
    if len(s)==3: s = ''.join(a*2 for a in s)
    return tuple(((v+0.055)/1.055)**2.4 if v>0.04045 else v/12.92
                 for v in (int(s[i:i+2],16)/255 for i in (0,2,4)))

def luminance(rgb):
    return sum(i*j for i,j in zip(lin(rgb),(.23,.67,.10)))

def material(name, rgb, metal=0, rough=.36, coat=0, lum=0, tex=None):
    name='63 GP | '+name
    mat=bpy.data.materials.get(name)
    if mat: return mat
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree; n=nt.nodes; link=nt.links.new
    b=n.get("Principled BSDF")
    col=(*lin(rgb),1.)
    mat.diffuse_color=col
    b.inputs['Base Color'].default_value=col
    b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough
    b.inputs['Coat Weight'].default_value=coat
    b.inputs['Coat Roughness'].default_value=.145
    if name.endswith(('Ink','Front glare panel')):
        b.inputs['Specular IOR Level'].default_value=.125
    if lum:
        # Tiny decals and indicator cells are visible to reflections without
        # burdening the direct-light sampling tree with thousands of triangles.
        if hasattr(mat,'cycles') and hasattr(mat.cycles,'emission_sampling'):
            mat.cycles.emission_sampling='NONE'
        b.inputs['Emission Color'].default_value=col
        b.inputs['Emission Strength'].default_value=lum
    if tex:
        coord=n.new('ShaderNodeTexCoord')
        coord.location=(-930,30)
        if tex=='carbon':
            t=n.new('ShaderNodeTexChecker')
            t.inputs['Scale'].default_value=190
            t.inputs['Color1'].default_value=(*lin('#141a21'),1.)
            t.inputs['Color2'].default_value=(*lin('#2a3036'),1.)
            rot=n.new('ShaderNodeVectorRotate')
            rot.inputs['Axis'].default_value=(.82,.22,.47)
            rot.inputs['Angle'].default_value=.65
            rot.location=(-710,50)
            link(coord.outputs['Object'],rot.inputs['Vector'])
            link(rot.outputs['Vector'],t.inputs['Vector'])
            link(t.outputs['Color'],b.inputs['Base Color'])
        else:
            t=n.new('ShaderNodeTexNoise')
            t.inputs['Scale'].default_value=122
            t.inputs['Detail'].default_value=2
            t.inputs['Roughness'].default_value=.68
            link(coord.outputs['Object'],t.inputs['Vector'])
            if tex=='slick':
                # The moulded surface wears along the rolling direction.
                stretch=n.new('ShaderNodeVectorMath'); stretch.location=(-740,270)
                stretch.operation='MULTIPLY'
                stretch.inputs[1].default_value=(4.5,.35,.35)
                link(coord.outputs['Object'],stretch.inputs[0])
                marks=n.new('ShaderNodeTexNoise'); marks.location=(-515,340)
                marks.inputs['Scale'].default_value=23.
                marks.inputs['Detail'].default_value=2.15
                marks.inputs['Roughness'].default_value=.64
                link(stretch.outputs[0],marks.inputs['Vector'])
                color=n.new('ShaderNodeValToRGB'); color.location=(-285,460)
                for stop,pos,rgb in zip(color.color_ramp.elements,(.24,.84),('#18181b','#494649')):
                    stop.position=pos; stop.color=(*lin(rgb),1.)
                link(marks.outputs['Fac'],color.inputs[0])
                link(color.outputs[0],b.inputs['Base Color'])
                sheen=n.new('ShaderNodeMath'); sheen.location=(-295,240)
                sheen.operation='MULTIPLY_ADD'
                sheen.inputs[1].default_value=.47; sheen.inputs[2].default_value=.235
                link(marks.outputs['Fac'],sheen.inputs[0])
                link(sheen.outputs[0],b.inputs['Roughness'])
        t.location=(-480,30)
        bump=n.new('ShaderNodeBump'); bump.location=(-225,20)
        bump.inputs['Strength'].default_value=.23 if tex!='carbon' else .075
        bump.inputs['Distance'].default_value=.00085 if tex!='carbon' else .00028
        link(t.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],b.inputs['Normal'])
    return mat

def palette(spec):
    p=spec['color']; a=spec['accent']; hero=spec['era']=='hero'
    d=dict(
        paint=material('Pearl '+p,p,.265,.224,.68,.025),
        hi=material('Stripe '+a+(' EL' if hero else ''),a,.18,.21,.5,.30 if hero else .078),
        glow=material('Diode '+a,a,.18,.21,.4,2.55 if hero else .72),
        carbon=material('2x2 twill','#171c21',.32,.335,.38,tex='carbon'),
        dark=material('Satin graphite','#10171f',.46,.29,.16),
        black=material('Ink','#080e15',.021,.468,.00),
        panel=material('Front glare panel','#0e141b',.089,.517,.0),
        matte=material('Panel '+p,p,.12,.42,.035,.033),
        zero=material('Inside duct','#030408',0,.86),
        nvidia=material('NVIDIA Green','#76b900',.025,.39,.06,.29),
        sponsor=material('Screen printed white','#f6f8f8',.03,.405,.04,.247),
        white=material('Porcelain','#f4f8f8',.066,.28,.24,.105),
        silver=material('Magnesium','#8f9aa9',.89,.26,.12),
        chrome=material('Stainless','#d3d8df',.94,.18,.25),
        bronze=material('Hot titanium','#9a7954',.81,.32,.22),
        gold=material('Machined brass','#e8ac4e',.75,.28,.24),
        red=material('Rain light','#ff2910',.05,.18,.24,3.8),
        ruby=material('Dichroic','#760807',.21,.23,.7),
        glass=material('Sensor glass','#102630',.68,.095,.9),
        side=material('Vulcanised sidewall','#252629',.015,.455,.016,tex='rubber'),
        tyre=material('Slick compound','#252526',0,.479,.015,tex='slick'),
        bead=material('Mould ridge','#17181a',0,.61),
        stamp=material('Tyre paint','#e4e2d5',0,.51,.0,.023),
        leather=material('Seat padding','#42231c',.05,.50,.08,tex='rubber')
    )
    d['ink']=d['black' if luminance(p)>.27 else 'white']
    # A few shared finishes let each team spec a different endplate and
    # wheel trim without adding texture atlases to the animation file.
    d['fin']=d['hi' if spec['name'] in ('GPT-5','DeepSeek','Gemini','Kimi','GLM','MiniMax') else 'paint']
    d['fin_ink']=d['black' if luminance(a)>.27 else 'white'] if d['fin']==d['hi'] else d['ink']
    d['blade']=d['carbon' if spec['name'] in ('GPT-5','Grok','Kimi','Gemini','GLM','GPT-6.3') else 'paint']
    d['band']=d['stamp' if luminance(a)<.15 else 'hi']
    d['note']=d['black' if luminance(a)>.365 else 'white']
    return d

@lru_cache(maxsize=256)
def lettering(text, small=False):
    """Blender's own text tessellator; write no external font dependencies."""
    if text in _MARKS: return _MARKS[text]
    c=bpy.data.curves.new('GP temporary text','FONT')
    font=_SMALL if small else _SERIF if text=='Claude' else _BOLD
    if os.path.exists(font):
        c.font=bpy.data.fonts.load(font,check_existing=True)
    c.body=text; c.size=1; c.resolution_u=3 if small else 4
    c.fill_mode='FRONT'
    o=bpy.data.objects.new('GP temporary text',c)
    bpy.context.scene.collection.objects.link(o)
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=e.to_mesh()
    pts=[(v.co.x,v.co.y) for v in mesh.vertices]
    faces=[tuple(f.vertices) for f in mesh.polygons]
    e.to_mesh_clear()
    bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.curves.remove(c)
    if not pts: return (),(),1.
    x,y=zip(*pts)
    w=max(x)-min(x); h=max(y)-min(y)
    x0=(min(x)+max(x))*.5; y0=(min(y)+max(y))*.5
    return [((u-x0)/w,(v-y0)/h) for u,v in pts], faces,w/h

class Fabricate:
    def __init__(self,pal):
        self.pal=pal; self.verts=[]; self.faces=[]; self.mats=[]
        self.slots={}; self.indices=array('i'); self.smooth=array('b')
    def slot(self,key):
        m=self.pal[key]
        code=self.slots.get(m)
        if code is None:
            code=len(self.mats)
            self.slots[m]=code
            self.mats.append(m)
        return code
    def face(self,f,slot,smooth=False):
        self.faces.append(f); self.indices.append(slot); self.smooth.append(smooth)
    def quad(self,pts,key,reverse=False):
        start=len(self.verts)
        self.verts.extend(pts)
        f=tuple(range(start,len(self.verts)))
        self.face(f[::-1] if reverse else f,self.slot(key))
    def grid(self,rows,key,wrap=False,reverse=False,smooth=True,cap=False):
        rows=list(rows)
        st=len(self.verts); nx=len(rows[0]); ny=len(rows)
        self.verts.extend(v for row in rows for v in row)
        slot=self.slot(key)
        for j in range(ny-1):
            a=st+j*nx
            for i in range(nx if wrap else nx-1):
                u=a+i; v=a+(i+1)%nx
                self.face((u,u+nx,v+nx,v) if reverse else (u,v,v+nx,u+nx),slot,smooth)
        if cap and wrap:
            for top in (False,True):
                lo=st+(ny-1)*nx*int(top)
                f=tuple(range(lo,lo+nx))
                self.face(f if top!=reverse else f[::-1],slot)
    def label(self,text,w,h,mapper,key,slant=.10,small=False,wide=1.44,step=None):
        v,f,ratio=lettering(str(text),small)
        if not v: return
        w=min(w,h*ratio*wide)
        st=len(self.verts); slot=self.slot(key)
        pts=[(u*w+slant*v0*h,v0*h) for u,v0 in v]
        if step:
            # Subdivide only long glyph edges. Every printed letter then hugs
            # a compound curve, with no chords cutting through the bodywork.
            cache={}
            def subdivide(i,j,k):
                x,y=pts[i]; u,v=pts[j]; m,n=pts[k]
                ij=((x-u)/step[0])**2+((y-v)/step[1])**2
                jk=((m-u)/step[0])**2+((n-v)/step[1])**2
                ki=((x-m)/step[0])**2+((y-n)/step[1])**2
                if max(ij,jk,ki)<=1:
                    self.face((st+i,st+j,st+k),slot); return
                if ij<jk and ki<jk: i,j,k=j,k,i
                elif ij<ki: i,j,k=k,i,j
                edge=(min(i,j),max(i,j))
                if edge not in cache:
                    cache[edge]=len(pts)
                    pts.append(((pts[i][0]+pts[j][0])*.5,(pts[i][1]+pts[j][1])*.5))
                q=cache[edge]
                subdivide(i,q,k)
                subdivide(q,j,k)
            for f0 in f: subdivide(*f0)
        else:
            for face in f:
                self.face(tuple(st+q for q in face),slot)
        self.verts.extend(mapper(u,v0) for u,v0 in pts)
    def nv(self,w,mapper,ink='sponsor',step=(.07,.044)):
        # Both pieces share one set of drawing bounds so the eye, spelling,
        # and negative spaces remain in register over the curved surfaces.
        for label,color in (('@eye','nvidia'),('@nv',ink)):
            self.label(label,w,w/_MARKS[label][2],mapper,color,slant=0,step=step)
    def word(self,txt,c,w,h,key,dx=(1,0,0),dz=(0,0,1),**kw):
        self.label(txt,w,h,lambda u,v:(c[0]+dx[0]*u+dz[0]*v,c[1]+dx[1]*u+dz[1]*v,c[2]+dx[2]*u+dz[2]*v),key,**kw)
    def tube(self,points,r,key,n=8,flat=1.,normal=None,cap=True):
        pts=[Vector(q) for q in points]
        rows=[]; u=Vector(normal) if normal else None
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if u is None or abs(t.dot(u))>.996: u=t.orthogonal()
            u=(u-t.dot(u)*t).normalized(); v=t.cross(u)
            rad=r[i] if isinstance(r,(tuple,list)) else r
            rows.append([tuple(p+u*(rad*cos(TAU*j/n))+v*(flat*rad*sin(TAU*j/n))) for j in range(n)])
        self.grid(rows,key,True,cap=cap)
    def rod(self,p,q,r,key,n=8,**kwargs):
        self.tube((p,q),r,key,n,**kwargs)
    def box(self,c,d,key):
        x,y,z=c; a,b,h=(u/2 for u in d)
        rows=[[(x+s*a,y+t*b,q) for s,t in ((1,1),(-1,1),(-1,-1),(1,-1))] for q in (z-h,z+h)]
        self.grid(rows,key,True,smooth=False,cap=True)
    def prism(self,outline,vec,key):
        self.grid([outline,[(x+vec[0],y+vec[1],z+vec[2]) for x,y,z in outline]],key,True,smooth=False,cap=True)
    def bake(self,name,parent,at=(0,0,0)):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        for m in self.mats: mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.indices)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=parent; obj.location=at
        return obj

def signed(v,p):
    return math.copysign(abs(v)**p,v)

def catmull(keys,steps):
    pts=[keys[0]]+list(keys)+[keys[-1]]
    return [tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)
                  for a,b,c,d in zip(pts[i],pts[i+1],pts[i+2],pts[i+3]))
            for i in range(len(keys)-1) for t in [j/steps for j in range(steps)]]+[keys[-1]]

class Loft:
    """Smooth longitudinal superelliptical coachwork; same surface evaluates the livery."""
    def __init__(self,F,keys,key,p=3,side=1,n=36,steps=4):
        self.p=p; self.s=side; self.F=F
        self.ks=catmull([tuple(row)+(0,)*(5-len(row)) for row in keys],steps)
        self.yy=[r[0] for r in self.ks]
        ang=[(signed(sin(TAU*i/n),2/p),signed(cos(TAU*i/n),2/p)) for i in range(n)]
        F.grid([[(side*(x+w*u),y,(t+b)*.5+(t-b)*.5*v) for u,v in ang]
                for y,w,b,t,x in self.ks],key,True,reverse=side<0,cap=True)
    def at(self,y):
        k=max(1,min(len(self.ks)-1,bisect_right(self.yy,y)))
        a,b=self.ks[k-1:k+1]
        t=min(1,max(0,(y-a[0])/(b[0]-a[0])))
        return tuple(x+(z-x)*t for x,z in zip(a[1:],b[1:]))
    def side(self,y,z,d=.002,s=1):
        w,b,t,x=self.at(y)
        return (self.s*(x+s*(w*max(0,1-abs((2*z-t-b)/(t-b))**self.p)**(1/self.p)+d)),y,z)
    def top(self,y,u,d=.002):
        w,b,t,x=self.at(y)
        return (self.s*(x+w*u),y,(t+b)/2+(t-b)/2*max(0,1-abs(u)**self.p)**(1/self.p)+d)
    def stripe(self,y0,y1,a,b,key,steps=32,d=.002,splits=4):
        rows=[]
        for i in range(steps+1):
            t=i/steps; y=y0+(y1-y0)*t
            u=a(t) if callable(a) else a
            v=b(t) if callable(b) else b
            rows.append([self.top(y,u+(v-u)*j/splits,d) for j in range(splits+1)])
        self.F.grid(rows,key,reverse=self.s*(y1-y0)*(v-u)<0)
    def sideword(self,text,y,z,w,h,key,s=1,dist=.003,step=(.09,.067),**kw):
        self.F.label(text,w,h,lambda u,v:self.side(y+u*s*self.s,z+v,dist,s),key,step=step,**kw)
    def topword(self,text,y,w,h,key,d=.0035,**kw):
        self.F.label(text,w,h,lambda u,v:self.top(y-v,-u/self.at(y-v)[0],d),key,step=(.032,.060),**kw)

def rotate_x(F,rings,key,n=64,side=1):
    # Cross section goes from inner to outer along X.
    trig=[(cos(TAU*i/n),sin(TAU*i/n)) for i in range(n)]
    F.grid([[(side*x,r*c,r*s) for c,s in trig] for x,r in rings],key,True,reverse=side<0)

def disc_x(F,s,x,y,z,r,key,n=24):
    F.quad([(x,s*r*cos(TAU*i/n)+y,r*sin(TAU*i/n)+z) for i in range(n)],key)

def wheel(F,era,s,R,W,front,model=''):
    vintage=era=='vintage'; classic=era=='classic'; hero=era=='hero'; hybrid=model=='GPT-5'
    r=.17 if vintage else .177 if classic else .235
    a=W/2
    n=72 if vintage else 88
    for sign in (-1,1):
        x=sign*s
        rotate_x(F,[(a*.70,R),(a*.831,R*.997),(a*.933,R*.981),(a*.995,R*.94),(a*1.006,R*.89),
                    (a*.993,r+.026),(a*.971,r+.005),(a*.928,r-.008)],'side',n,x)
        for xx,rr in ((1.,R*.93),(.993,r+.021)):
            rotate_x(F,[(a*(xx-.007),rr+.002),(a*(xx+.007),rr),(a*(xx-.007),rr-.002)],'bead',n,x)
        if vintage:
            rotate_x(F,[(a*.973,r+.013),(a*.996,r+.011),(a*1.008,r+.002),(a*1.004,r-.008),(a*.57,r-.016)],'chrome',n,x)
        else:
            rotate_x(F,[(a*.955,r+.01),(a*.987,r+.005),(a*.997,r-.006),(a*.87,r-.017),(a*.535,r-.017)],'dark',n,x)
    rotate_x(F,[(-.702*a,R),(.702*a,R)],'tyre',n)
    if vintage:
        for j in range(-3,4):
            t=j*.023
            rotate_x(F,[(t-.002,R+.00049),(t+.002,R+.00049)],'bead',n)
    else:
        for k in (-.65,.65):
            t=a*k
            rotate_x(F,[(t-.00066,R+.00048),(t+.00066,R+.00048)],'side',n)
    rotate_x(F,[(-a*.66,r-.017),(a*.64,r-.017)],'black',n,s)
    rotate_x(F,[(a*.38,r-.005),(a*.38,.001)],'dark',48,s)
    rotate_x(F,[(a*.413,r*.78),(a*.414,r*.2)],'silver' if vintage else 'carbon',48,s)
    if vintage:
        for i in range(30):
            t=TAU*i/30
            for k in (-1,1):
                F.rod((s*a*.92,.045*cos(t),.045*sin(t)),(s*a*.69,.159*cos(t+.38*k),.159*sin(t+.38*k)),.0026,'chrome',5)
    else:
        count=6 if classic else 14 if hero else 10 if hybrid else 12
        if hybrid:
            rotate_x(F,[(a*.51,r*.782),(a*.61,r*.746),(a*.61,r*.47)],'bronze',n,s)
            rotate_x(F,[(a*.78,r-.017),(a*.94,r-.026),(a*.916,r-.03)],'gold',n,s)
        if not classic and not hybrid:
            rotate_x(F,[(a*.806,r-.014),(a*.82,r-.030),(a*.725,.099),(a*.75,.060)],'dark',n,s)
        for j in range(count):
            t=TAU*j/count
            pts=[]
            for rad,q in ((.042,-.26),(r-.011,.006),(r-.011,.157),(.042,.22)):
                if classic: q*=1.64
                if hybrid: q*=.78
                pts.append((s*(a*.895+rad*.036),rad*cos(t+q),rad*sin(t+q)))
            if s<0: pts.reverse()
            F.prism(pts,(-s*.027,0,0),'silver' if classic else 'gold' if hybrid else 'carbon')
            if hero:
                F.rod((s*a*.939,.157*cos(t),.157*sin(t)),(s*a*.94,.202*cos(t+.043),.202*sin(t+.043)),.002,'silver',5)
        if not classic and not hybrid:
            rotate_x(F,[(a*.919,.136),(a*.929,.129),(a*.95,.073)],'carbon',56,s)
            rotate_x(F,[(a*.94,.121),(a*.946,.116)],'hi',56,s)
        rotate_x(F,[(a*.994,r+.004),(a*1.002,r-.003)],'hi' if hero else 'silver',n,s)
    rotate_x(F,[(a*.72,.063),(a*.979,.058),(a*1.008,.045),(a*1.016,.026),(a*.98,.021)],'chrome' if vintage else 'dark',36,s)
    rotate_x(F,[(a*.98,.037),(a+.008,.036),(a+.012,.028),(a+.011,.019)],'gold' if vintage else 'hi',12,s)
    rotate_x(F,[(a+.011,.02),(a+.01,.001)],'black',20,s)
    if vintage:
        for i in range(3):
            t=i*TAU/3
            F.rod((s*(a+.008),.020*cos(t),.020*sin(t)),(s*(a+.023),.077*cos(t+.32),.077*sin(t+.32)),.009,'chrome')
    # Printed compound band and curved sidewall typography are part of the rolling mesh.
    rr=(R*.924+r+.023)/2
    H=min(.038,(R*.918-r-.023)*.565)
    if not vintage:
        rotate_x(F,[(a*1.009,R*.936),(a*1.014,R*.918)],'band',n,s)
        rotate_x(F,[(a*1.007,r+.030),(a*1.008,r+.026)],'band',n,s)
    for i,word in enumerate(('NEURAL','TENSOR')):
        def stamp(u,v):
            t=i*pi+u/rr
            return (s*(a*1.013+.0013),s*(rr+v)*sin(t),(rr+v)*cos(t))
        F.label(word,.308 if not vintage else .225,H,stamp,'stamp' if vintage else 'band',slant=.14,small=True,wide=1.9)
        for j in range(3):
            t=i*pi+pi*.47+j*.048
            F.quad([(s*(a*1.013+.001),s*(rr+v)*sin(t+u),(rr+v)*cos(t+u)) for u,v in
                    ((-.018,-.012),(.013,-.012),(.05,.012),(.019,.012))],'stamp')

def plate_yz(F,s,x,poly,thick,key):
    p=[(s*x,y,z) for y,z in poly]
    area=sum(y*v-z*u for (y,z),(u,v) in zip(poly,poly[1:]+poly[:1]))
    if s*area>0: p.reverse()
    F.prism(p,(s*thick,0,0),key)

def suspension(F,ax,front,s,era,W,R):
    old=era=='vintage'; classic=era=='classic'
    x=s*((.77 if old else .935 if classic else .996)-W)
    y=ax if front else -ax
    base=.164 if old else .23 if front else .212
    # Independent upper and lower wishbones, steering links and pushrods.
    for i,(z0,z1,spread) in enumerate(((.178,.188,.332),(.399,.442,.302))):
        if old: z0*=.845; z1*=.832; spread*=.795
        for k in (-1,1):
            p=(s*base*.70,y+k*spread,z0)
            q=(x+s*.071,y+.021*k,z1)
            if old: F.rod(p,q,.012,'chrome',8)
            else:
                F.rod(p,q,.014 if i else .017,'carbon',8,flat=2.82,normal=(0,0,1))
                F.rod((p[0],p[1],p[2]+.014), (q[0],q[1],q[2]+.014),.0026,'silver',5)
    p=(s*.172,y-.089,.448 if not old else .344)
    q=(x+s*.025,y+.014,.162)
    r=tuple((m+n)*.5 for m,n in zip(p,q))
    F.rod(p,r,.018 if old else .015,'silver' if old else 'dark',8)
    F.rod(r,q,.011,'chrome',8)
    F.rod((s*.161,y+.165,.305),(x+s*.055,y+.122,R*.946),.009,'silver' if old else 'carbon')
    F.rod((x-s*.034,y,R),(x+s*.082,y,R),.102 if old else .148,'dark',24)
    F.rod((x-s*.039,y,R),(x-s*.034,y,R),.067 if old else .115,'silver',20)
    F.rod((x-s*.049,y,R),(x-s*.039,y,R),.044,'carbon',16)
    if not old:
        F.rod((x-s*.024,y+.009,R+.028),(x-s*.024,y+.114,R+.028),.065,'carbon',10,flat=.56,normal=(0,0,1))
        F.rod((x-s*.024,y+.114,R+.028),(x-s*.024,y+.116,R+.028),.053,'zero',10,flat=.54,normal=(0,0,1))
    else:
        F.tube([(s*(base+.108+.029*cos(i*.57)),y-.124+.029*sin(i*.57),.152+i*.0041)
                for i in range(51)],.005,'bronze',5)

def wing(F,l,r,edge,key,n=20,thickness=.021,underside='carbon'):
    # Spanwise sculpted sections. edge returns trailing y/z then leading y/z.
    def surface(x,u,ofs=0):
        a,b,c,d=edge(x)
        return (x,a+(c-a)*u,b+(d-b)*u-(c-a)*.05*sin(pi*u)+ofs)
    rows=[[surface(l+(r-l)*i/n,j/5) for i in range(n+1)] for j in range(6)]
    F.grid(rows,key)
    low=[[(x,y,z-thickness*(1-.65*(1-j/5)**3)) for x,y,z in row] for j,row in enumerate(rows)]
    F.grid(low,underside,reverse=True)
    for j in (0,-1): F.grid([low[j],rows[j]],key,reverse=j==-1,smooth=False)
    for j in (0,-1): F.grid([[row[j] for row in low],[row[j] for row in rows]],key,reverse=j==0,smooth=False)
    return surface

def front_wing(F,N,num,era,brand):
    classic=era=='classic'; hero=era=='hero'
    wide=.781 if classic else .985
    lead=2.54 if classic else 2.948
    def edge(x):
        t=abs(x)/wide
        a=lead-(.172 if classic else .217)*t**1.74
        return (a-.243,.135+.053*t**3,a,.085+.044*t**4)
    main=wing(F,-wide,wide,edge,'blade',n=52,thickness=.028)
    for s in (-1,1):
        sign=[s*.198,s*wide]; A,B=min(sign),max(sign)
        F.tube([main(s*wide*i/24,.938,.002) for i in range(25)],.006,'hi',6)
        for i in range(2 if classic else 3):
            def flap(x):
                t=abs(x)/wide
                y,z,_,_=edge(x)
                start=y+.04-.101*i
                last=(i==1 if classic else i==2)
                b=z+(.016,.069,.128)[i]
                rise=(.079 if last else .035)*(.93+t*.14)
                return (start-.120,b+rise,start,b-.005)
            last=(i==1 if classic else i==2)
            shade='panel' if last else ('carbon' if i==0 else 'hi') if hero else ('hi' if i==0 else 'paint')
            suf=wing(F,A,B,flap,shade,n=22,thickness=.014)
            if i==(1 if classic else 2):
                F.label(N,.421 if classic else .536,.078,lambda u,v:suf(s*wide*.60-u,.473-v/.119,.002),'white',slant=.104,step=(.063,.059))
                F.tube([suf(s*(.226+(wide-.226)*j/18),.028,.001) for j in range(19)],.0038,'hi' if hero else 'paint',6)
            if hero and i==1:
                # The mint blade carries secondary sponsorship beneath the model.
                logo='@openai' if s>0 else 'Codex'
                F.label(logo,.355,.085,lambda u,v:suf(s*wide*.608-u,.481-v/.118,.0028),'black',slant=0,step=(.04,.046))
            if not classic and i<2:
                for u in (.34,.66,.9):
                    pt=suf(s*wide*u,.48)
                    F.rod((pt[0],pt[1],pt[2]-.042),(pt[0],pt[1]+.026,pt[2]+.008),.006,'silver',6)
        rear_y=edge(wide)[0]-(.218 if classic else .308)
        at=edge(wide)[2]
        pts=[(at+.029,.123),(at+.011,.203),(at-.056,.257),(at-.164,.312),
             (rear_y+.114,.414 if not classic else .332),(rear_y+.02,.431 if not classic else .338),
             (rear_y-.01,.396 if not classic else .301),(rear_y+.006,.153),(rear_y+.069,.096),(at-.064,.097)]
        plate_yz(F,s,wide-.009,pts,.017,'fin')
        F.tube([(s*(wide+.009),y,z) for y,z in pts[2:6]],.009,'hi',8)
        F.word(num,(s*(wide+.0118),at-(.305 if classic else .358),.24 if classic else .256),.193 if classic else .249,.096 if classic else .113,'fin_ink',(0,s,0))
        F.nv(.292 if classic else .346,lambda u,v:(s*(wide+.013),at-(.248 if classic else .281)+s*u,.147+v),'fin_ink',step=None)
        if hero:
            F.word('@blossom',(s*(wide+.014),at-.129,.222),.069,.069,'fin_ink',(0,s,0),slant=0)
        else:
            F.word('AI',(s*(wide+.012),at-.116,.224),.078,.036,'fin_ink',(0,s,0),small=True)
        F.rod((s*.094,lead-.26,.117),(s*.099,lead-.278,.195),.02,'carbon',8,flat=2.,normal=(1,0,0))
        # Carbon strake on inner edge of split front wing.
        plate_yz(F,s,.195,[(lead-.475,.286 if not classic else .223),(lead-.329,.162),
                           (lead-.123,.097),(lead-.241,.089),(lead-.475,.245 if not classic else .19)],.012,'carbon')
        for delta in (.052,.301):
            disc_x(F,s,s*(wide+.013),at-delta,.137,.0065,'silver',8)
        F.rod((s*(wide+.011),at-.064,.113),(s*(wide+.011),rear_y+.073,.114),.005,'carbon',6)
        if hero:
            # Short outwash canard.
            F.prism([(s*.723,2.584,.166),(s*.795,2.499,.22),(s*.894,2.353,.267),(s*.826,2.459,.178)],(.011*s,0,0),'carbon')

def rear_wing(F,N,num,era,brand,ax):
    old=era=='classic'; hero=era=='hero'; w=.548 if old else .612
    y=-ax-(.613 if old else .681)
    top=.981 if old else 1.014
    def e1(x):
        t=abs(x)/w
        return(y+.069,top-.172+.035*t**4,y+.462,top-.294+.134*t**6)
    def e2(x):
        t=abs(x)/w
        return(y+.015*t**4,top-.017*t**6,y+.092+.021*t**4,top-.157+.012*t**6)
    rearbase=wing(F,-w,w,e1,'paint',n=32,thickness=.036)
    flap=wing(F,-w,w,e2,'carbon' if hero else 'paint',32,.025,'panel' if hero else 'matte')
    # DRS flap doubles as primary identification under chase cameras.
    def lettering_back(u,v):
        a=.423-v/.157
        x0,y0,z0=flap(u,a)
        return x0,y0-.0025,z0-.025*(1-.65*(1-a)**3)-.003
    F.label(N,2*w-.121,.106,lettering_back,'white' if hero else 'ink',slant=.13,wide=1.97,step=(.12,.048))
    F.tube([flap(-w+2*w*j/32,0,.002) for j in range(33)],.006,'hi',8)
    F.tube([flap(-w+2*w*j/32,.967,-.025) for j in range(33)],.004,'hi',6)
    # The secondary flap remains legible in a low chase shot, above the
    # exhaust and clear of the twin pylons.
    def lower(x):
        return (y+.069,top-.169,y+.215,top-.289+.006*(x/w)**2)
    low=wing(F,-w+.016,w-.016,lower,'carbon',26,.015,'panel')
    def panel(x,v):
        a=.477-v/.122
        x,y0,z=low(x,a)
        return x,y0-.0018,z-.015*(1-.65*(1-a)**3)-.0017
    F.nv(.427 if old else .459,lambda u,v:panel(u-.181,v),step=(.085,.043))
    F.label('CUDA',.264,.061,lambda u,v:panel(u+.268,v),'sponsor',slant=.069,step=(.125,.05))
    F.tube([panel(.102,.032-i*.016) for i in range(5)],.0017,'nvidia',6)
    # Wing seen from the grid.
    F.label(brand,.643,.093,lambda u,v:rearbase(-u,.754-v/.393,.0026),'ink',slant=.082,step=(.093,.057))
    for s in (-1,1):
        # Swan-neck pylons, DRS brackets, carbon endplates.
        x=.121*s
        F.tube([(x,-ax-.064,.286),(x,y+.251,.471),(x,y+.261,.70),(x,y+.246,.736),
                (x,y+.229,top-.253)],.022,'carbon',8,flat=1.89,normal=(1,0,0))
        p=[(y+.007,top+.012),(y+.323,top-.044),(y+.442,top-.106),(y+.477,top-.173),
           (y+.455,top-.28),(y+.346,top-.423),(y+.116,top-.549),(y+.028,top-.533),
           (y+.006,top-.42),(y-.009,top-.134)]
        if old: p=[(y-.007,top+.014),(y+.449,top+.014),(y+.449,top-.354),(y+.055,top-.506),(y-.007,top-.484)]
        plate_yz(F,s,w-.009,p,.021,'fin' if not hero else 'carbon')
        F.tube([(s*(w+.014),k,z) for k,z in p[:3]],.007,'hi',7)
        F.word(num,(s*(w+.015),y+.208,top-.191),.327,.158,'white' if hero else 'fin_ink',(0,s,0))
        F.word(_PARTNERS.get(N,('AI','DGX'))[1],(s*(w+.015),y+.18,top-.32),.267,.049,'hi' if hero else 'fin_ink',(0,s,0),small=True,slant=.03)
        for j in range(3):
            F.rod((s*(w+.015),y+.035+j*.053,top-.39),(s*(w+.015),y+.112+j*.053,top-.363),.005,'hi',6)
        for j in (.022,.309):
            disc_x(F,s,s*(w+.016),y+j,top-.087,.008,'chrome',10)
    F.rod((0,y+.237,top-.238),(0,y+.13,top-.076),.016,'dark')
    F.rod((0,y+.127,top-.075),(0,y+.054,top-.061),.011,'silver')
    for j in range(2):
        wing(F,-.496,.496,lambda x:(y+.086,.354+j*.061+.058*x*x,y+.302,.283+j*.055+.021*x*x),'carbon',12,.019)

def tail(F,ax,era,N,num):
    hero=era=='hero'; old=era=='classic'; ry=-ax-.446
    # Gearbox with flush warning light and compact, model-branded number plate.
    F.box((0,ry+.23,.265),(.365,.446,.326),'carbon')
    for s in (-1,1):
        F.rod((s*.145,-ax+.058,.29),(s*.649,-ax,.313),.035,'dark',12)
        F.rod((s*.145,-ax+.058,.29),(s*.568,-ax-.019,.34),.019,'silver',8)
    ry=ry-.144 if not old else ry-.084
    F.box((0,ry+.068,.281),(.264,.164,.103),'carbon')
    F.box((0,ry-.004,.286),(.31,.019,.102),'silver')
    F.box((0,ry-.015,.286),(.298,.007,.09),'black')
    F.word(N,(0,ry-.020,.286),.262,.052,'white',slant=.035,small=True)
    F.box((0,ry-.024,.179),(.136,.038,.094),'ruby')
    for i in range(7):
        for j in range(5):
            F.box(((i-3)*.017,ry-.045,.179+(j-2)*.017),(.013,.004,.012),'red')
    ry=-ax-.446
    for x,r,z in ((0,.064,.515),(-.084,.021,.48),(.084,.021,.48)):
        F.rod((x,ry+.49,z-.085),(x,ry-.009,z),r,'bronze',20)
        F.rod((x,ry+.015,z-.001),(x,ry-.014,z),r*.94,'chrome',20)
        F.rod((x,ry-.014,z),(x,ry-.016,z),r*.842,'zero',20)

def floor(F,ax,era):
    old=era=='classic'; hero=era=='hero'; wide=.806 if old else .917
    y=-ax-.467
    F.box((0,-.156,.054),(.32,2.42,.024),'dark')
    for s in (-1,1):
        v=[(.0,y),(.547,y),(.558,-ax+.149),(.538,-ax+.454),(.659,-ax+.509),
           (wide,-ax+.568),(wide,.713),(wide-.096,.879),(.391,.94),(.238,1.086),(.0,1.086)]
        p=[(s*x,k,.058) for x,k in (v[::-1] if s>0 else v)]
        F.prism(p,(0,0,.047),'carbon')
        F.rod((s*(wide-.002),-ax+.587,.102),(s*(wide-.002),.709,.102),.009,'glow' if hero else 'hi',7)
        F.rod((s*(wide-.002),-ax+.607,.067),(s*(wide-.002),.649,.067),.005,'hi',7)
        if not old:
            for j in range(4):
                x=.412+j*.113
                F.tube([(s*x,.648,.092),(s*(x+.05),.746,.178),(s*(x+.122),.892,.226)],.009,'carbon',7,flat=2.41,normal=(1,0,0))
            for j in range(3):
                plate_yz(F,s,wide-.047-j*.064,[(-1.11,.096),(-1.006,.178),(-.82,.124),(-.782,.092)],.011,'carbon')
        F.prism([(s*.09,y,.201),(s*.575,y,.198),(s*.491,y+.868,.113),(s*.049,y+.811,.093)],(0,0,.024),'carbon')
        for x in (.165,.304,.456,.548):
            plate_yz(F,s,x,[(y,.066),(y,.236),(y+.251,.211),(y+.595,.099)],.012,'carbon')
        F.rod((s*.116,y,.217),(s*.55,y,.217),.005,'hi',6)

def sidepods(F,N,brand,era):
    classic=era=='classic'; hero=era=='hero'
    for s in (-1,1):
        if classic:
            keys=[(-1.31,.073,.159,.348,.29),(-1.124,.229,.128,.423,.395),
                  (-.971,.284,.11,.476,.456),(-.69,.285,.106,.492,.475),
                  (.285,.282,.11,.491,.475),(.531,.258,.128,.471,.466),(.605,.226,.15,.455,.47)]
        else:
            keys=[(-1.566,.067,.117,.285,.285),(-1.331,.197,.131,.373,.365),
                  (-1.13,.262,.145,.49,.462),(-.91,.286,.165,.548,.503),
                  (-.382,.299,.198,.598,.515),(.168,.304,.214,.611,.515),
                  (.358,.302,.241,.595,.508),(.535,.278,.307,.567,.489),(.608,.247,.341,.563,.483)]
        pod=Loft(F,keys,'carbon' if hero else 'paint',p=4.7 if classic else 4.25,side=s,n=48)
        y,z=(-.263,.312) if classic else (-.302,.404)
        pod.sideword(N,y,z,1.208 if classic else 1.266,.194 if classic else .191,'white' if hero else 'ink',dist=.005,slant=.122)
        if classic:
            box=Loft(F,[(-.928,.075,.109,.193,.653),(-.841,.116,.106,.208,.648),
                       (-.557,.125,.105,.207,.654),(.168,.124,.107,.208,.653),
                       (.375,.113,.11,.201,.646),(.414,.094,.116,.194,.633)],'panel',5.7,s,24,2)
            centre=-.249; a=.159; size=.437; delta=.153; sw=.249; sh=.049
            letter='sponsor'
        else:
            # A sculpted carbon sill follows each sidepod undercut. Its broad,
            # nearly vertical face remains readable from a trackside camera.
            box=Loft(F,[(-1.125,.098,.117,.238,.495),(-.996,.127,.109,.238,.604),
                       (-.846,.147,.105,.246,.641),(-.535,.154,.105,.249,.647),
                       (-.05,.154,.105,.263,.655),(.231,.156,.106,.266,.649),
                       (.366,.131,.109,.262,.632),(.466,.087,.113,.25,.548),
                       (.529,.049,.134,.212,.426)],'panel',5.7,s,32,3)
            centre=-.305; a=.179; size=.624; delta=.198; sw=.329; sh=.071
            letter='sponsor'
        F.nv(size,lambda u,v:box.side(centre+s*(u-delta),a+v,.0034),letter,step=(.051,.033))
        sep=centre+s*(size*.5-delta+.046)
        box.sideword('CUDA',sep+s*(sw*.5+.05),a,sw,sh,letter,dist=.00345,slant=.048,step=(.067,.033))
        F.tube([box.side(sep,a+(.5-i*.25)*sh,.003) for i in range(5)],.0027,'nvidia',7)
        lo=keys[0][0]+.036; hi=keys[-1][0]-.034
        pod.stripe(lo,hi,lambda t:.6-.838*t,lambda t:.76-.462*t,'hi',d=.003)
        pod.stripe(lo,hi,lambda t:.558-.838*t,lambda t:.576-.838*t,'carbon',d=.003)
        pod.stripe(lo,hi,lambda t:.767-.39*t,lambda t:.821-.391*t,'carbon',d=.003)
        # Air intake lip and recessed grille.
        fy=keys[-1][0]; fz=.304 if classic else .443
        xf=.467 if classic else .489
        for i,(w,h,k) in enumerate(((.208,.131 if classic else .099,'carbon'),(.192,.112 if classic else .086,'zero'))):
            F.quad([(s*(xf+w*signed(cos(j*TAU/32),.59)),fy+.002+i*.002,fz+h*signed(sin(j*TAU/32),.61)) for j in range(32)],k,reverse=s>0)
        for j in range(-4,5):
            x=s*(xf+.036*j)
            F.rod((x,fy+.008,fz-.066),(x,fy+.008,fz+.066),.003,'dark',5)
        F.tube([(s*(xf+.22*cos(t*pi/20)),fy+.012,fz+.095*sin(t*pi/20)) for t in range(21)],.008,'hi',8)
        if not classic:
            for j in range(8):
                yj=-.495-j*.062
                F.tube([pod.top(yj+u*.092,u,.004) for u in (-.62,-.45,-.28,-.1,.08,.23)],.009,'carbon',7,flat=.42,normal=(0,1,0))
            if N=='GPT-5':
                # Transitional generation. Short vertical vanes and a stepped
                # bargeboard lead into a larger, pre-ground-effect sidepod.
                for j in range(3):
                    x=.605+.066*j
                    plate_yz(F,s,x,[(.535,.109),(.708,.152),(.796,.226+.051*j),
                                   (.741,.247+.051*j),(.542,.194)],.01,'carbon')
                    F.rod((s*(x+.006),.796,.226+.051*j),(s*(x+.006),.741,.247+.051*j),.006,'hi',6)
                plate_yz(F,s,.816,[(.364,.104),(.581,.104),(.549,.299),
                                   (.461,.329),(.388,.304)],.011,'carbon')
                F.rod((s*.827,.364,.108),(s*.827,.388,.304),.008,'hi',7)
            # Cut away undertray guides the airflow into the diffuser.
            Loft(F,[(-1.305,.062,.107,.215,.318),(-.77,.186,.101,.287,.448),
                    (-.165,.19,.105,.361,.476),(.29,.143,.106,.39,.434),(.565,.086,.124,.392,.351)],'carbon',3,s,24,3)
            F.tube([pod.side(k,.264+(k+.92)*.018,.004) for k in (-.92,-.71,-.45,-.12,.19,.308)],.0053,'hi',7)

def cockpit(F,era,mid,z,halfwidth,halflength):
    old=era=='vintage'; classic=era=='classic'
    hh=.145 if old else .153 if classic else .197
    # The cockpit is deliberately empty. Nested dark coamings sit on the tub.
    def rim(u,w=0,k=0):
        return ((halfwidth+w)*signed(sin(u),.78),mid+(halflength+w)*signed(cos(u),.85),z+k+.019*cos(2*u))
    outline=[rim(i*TAU/48) for i in range(49)]
    F.grid([[rim(i*TAU/48,w,k) for i in range(48)] for w,k in
            ((.067 if not old else .043,-.202),(.052 if not old else .037,-.113),(.031,-.062),(.026,-.007),(.017,.003),(-.013,.009),(-.02,-.003),(-.022,-.092))],
            'paint' if old or classic else 'carbon',True,reverse=True)
    # Concave floor with a recessed, unoccupied seating bay. Keep highlights
    # off its centre so there is never a silhouette resembling a driver's head.
    F.grid([[rim(i*TAU/48,w,k) for i in range(48)] for w,k in
            ((-.020,-.010),(-.031,-.078),(-.059,-.107))],'zero',True,reverse=True)
    F.quad([rim(i*TAU/48,-.055,-.103) for i in range(48)],'zero',reverse=True)
    for s in (-1,1):
        F.tube([rim(s*(.73+i*.107),-.033,-.034) for i in range(14)],.012,'leather' if old else 'dark',7)
    F.tube(outline,.013 if old else .017,'chrome' if old else 'dark',9)
    for s in (-1,1):
        F.tube([rim((1.93+.96*j/10)*s,-.026,-.012) for j in range(11)],.023,'leather' if old else 'black',8,flat=1.27)
    if old:
        # Polished single roll bar and a low brow.
        pts=[(.138,mid-halflength-.055,z-.138)]
        pts+=[(.138*cos(i*pi/19),mid-halflength-.055,z+.124+.147*sin(i*pi/19)) for i in range(20)]
        pts+=[(-.138,mid-halflength-.055,z-.138)]
        F.tube(pts,.019,'chrome',12)
        F.tube([rim((i-10)*.118,.005,.065*cos((i-10)*.135)) for i in range(21)],.009,'chrome',8)
        F.grid([[rim((i-10)*.118,.003,.064*cos((i-10)*.135)*k) for i in range(21)] for k in (0,1)],'glass',reverse=True)
        for s in (-1,1):
            F.rod((s*.12,mid-halflength-.065,z+.138),(s*.155,mid-halflength-.404,z-.105),.014,'chrome')
        return
    # Small, inboard dash with AI telemetry. No steering wheel or helmet.
    fy=mid+halflength-.061
    F.box((0,fy,z-.014),(.205,.032,.062),'carbon')
    F.box((0,fy-.017,z-.016),(.137,.004,.04),'glass')
    for j in range(11):
        F.box(((j-5)*.015,fy-.019,z+.007),(.009,.004,.006),'glow' if j<7 else 'red')
    if classic: return
    y=mid+halflength+.028
    for s in (-1,1):
        pts=[(0,y+.013,z+hh-.045),(.083*s,y+.008,z+hh-.04),(.188*s,y-.065,z+hh-.027),
             (.244*s,y-.206,z+hh-.007),(.255*s,y-.398,z+hh),(.251*s,y-.625,z+hh-.017),
             (.226*s,y-.772,z+hh-.056),(.196*s,y-.833,z+.051),(.171*s,y-.852,z-.011)]
        F.tube(catmull(pts,4),.033,'paint' if era=='hero' else 'carbon',12,flat=.87,normal=(0,0,1))
        F.tube([(x+s*.003,k,u+.029) for x,k,u in catmull(pts[:6],4)],.0042,'hi',6)
    F.tube([(0,y+.029,z-.028),(0,y+.038,z+.043),(0,y+.018,z+hh-.05)],(.022,.015,.022),'carbon',10,flat=1.5,normal=(1,0,0))

def modern(F,spec,ax):
    era=spec['era']; N=spec['name']; num=str(spec['number']); brand=spec.get('brand','AI')
    hero=era=='hero'; classic=era=='classic'
    if N=='Kimi': brand='Moonshot AI'
    floor(F,ax,era)
    sidepods(F,N,brand,era)
    rear_wing(F,N,num,era,brand,ax)
    front_wing(F,N,num,era,brand)
    tail(F,ax,era,N,num)
    if classic:
        keys=[(-2.011,.084,.245,.423),(-1.665,.194,.189,.501),(-1.144,.246,.122,.518),
              (-.433,.265,.092,.574),(-.164,.286,.098,.536),(.31,.264,.11,.471),
              (.674,.246,.128,.532),(1.184,.221,.152,.501),(1.566,.186,.204,.432),
              (2.126,.131,.166,.334),(2.372,.111,.135,.256),(2.481,.082,.129,.219),
              (2.514,.047,.141,.196)]
    else:
        keys=[(-2.121,.082,.237,.483),(-1.732,.186,.149,.518),(-1.202,.235,.106,.607),
              (-.723,.279,.092,.643),(-.305,.311,.089,.651),(-.144,.311,.089,.524),
              (.314,.309,.109,.476),(.689,.284,.131,.592),(.921,.253,.156,.607),
              (1.36,.242,.221,.574),(1.762,.209,.244,.529),(2.086,.179,.218,.449),
              (2.496,.143,.154,.323),(2.773,.113,.124,.234),(2.849,.097,.133,.201),
              (2.899,.061,.141,.189),(2.917,.026,.152,.180)]
    tub=Loft(F,keys,'paint',p=3.64 if classic else 3.08,n=48)
    if classic:
        cover=Loft(F,[(-1.802,.059,.34,.583),(-1.356,.121,.357,.713),
                      (-.831,.192,.365,.87),(-.484,.166,.465,.997),
                      (-.362,.143,.493,1.014),(-.258,.128,.54,.942)],'paint',2.76,n=36)
    else:
        cover=Loft(F,[(-2.016,.054,.36,.568),(-1.806,.091,.349,.633),
                      (-1.298,.168,.342,.761),(-.921,.215,.357,.879),
                      (-.659,.215,.418,.96),(-.475,.179,.426,1.009),
                      (-.379,.163,.566,1.016),(-.266,.144,.641,.959)],'paint',2.77,n=40)
    for s in (-1,1):
        # Long tapering graphic band over both shoulders of the power unit.
        cover.stripe(cover.yy[0]+.046,-.415,lambda t:s*(.195+.46*t),lambda t:s*(.43+.335*t),'hi',d=.003)
        cover.stripe(cover.yy[0]+.049,-.412,lambda t:s*(.04+.46*t),lambda t:s*(.173+.46*t),'carbon',d=.0025)
        if brand=='OpenAI':
            cover.sideword('@openai',-.825,.675,.554,.554/_MARKS['@openai'][2],'ink',s,.0037,slant=0,step=(.068,.042))
        else:
            cover.sideword(brand,-.827,.661,.686,.11,'ink',s,.0045,slant=.07,step=(.072,.052))
        if not classic:
            plate_yz(F,s,.0,[(-1.926,.581),(-1.756,.766),(-1.288,.832),(-.787,.925),(-.679,.811),(-1.606,.574)],.009,'carbon' if hero else 'paint')
            F.tube([(s*.007,-1.743,.761),(s*.008,-1.363,.818),(s*.008,-.79,.919)],.006,'hi',6)
        # Carbon lower nose rails and the fine line that meets the wing.
        ny=2.461 if classic else 2.86
        tub.stripe(.657,ny,lambda t:s*(.787+.068*t),lambda t:s*(.927+.04*t),'carbon' if hero else 'hi',d=.0026)
        tub.stripe(.693,ny,lambda t:s*(.736+.066*t),lambda t:s*(.779+.068*t),'hi' if hero else 'ink',d=.003)
        for q in (.806,1.233,1.867,2.259):
            p=tub.top(q,s*.534,.002)
            F.rod(p,(p[0],p[1],p[2]+.003),.0075,'silver',9)
        tub.sideword(_PARTNERS.get(N,('AI','DGX'))[0],.876 if classic else 1.014,.395 if classic else .407,.314 if classic else .406,.075 if classic else .093,'ink',s,.003,slant=.035,step=(.061,.045))
        if not classic:
            # Upright mirrors, booms, reflective inner inserts.
            F.tube([(s*.278,.656,.491),(s*.374,.626,.598),(s*.61,.558,.654)],.013,'carbon',8,flat=1.61,normal=(0,0,1))
            F.rod((s*.415,.514,.534),(s*.571,.543,.663),.013,'paint',8)
            Loft(F,[(.518,.111,.628,.702,.62),(.573,.128,.619,.704,.62),(.612,.094,.642,.687,.623)],'paint' if not hero else 'carbon',3,s,20,2)
            F.box((s*.621,.515,.665),(.19,.005,.052),'glass')
            F.rod((s*.525,.608,.668),(s*.719,.608,.669),.005,'hi',6)
        else:
            F.rod((s*.234,.499,.407),(s*.483,.441,.593),.016,'carbon')
            Loft(F,[(.414,.099,.575,.651,.494),(.456,.114,.57,.658,.494),(.506,.084,.586,.642,.494)],'paint',3.85,s,22,2)
            F.box((s*.494,.411,.612),(.148,.006,.054),'glass')
    if N=='GPT-5':
        cover.stripe(-1.736,-.473,-.13,.13,'hi',d=.004)
        for s in (-1,1):
            y=-1.306
            cover.sideword('05',y,.626,.178,.102,'hi',s,.004,slant=.16)
            # The retained shark fin and camera blister identify this generation.
            plate_yz(F,s,.009,[(-1.788,.713),(-1.687,.842),(-.824,.92),(-.577,.925),
                                (-1.18,.746)],.005,'hi')
    elif N in ('Claude','Gemini','Muse','Qwen','Grok'):
        cover.stripe(-1.776,-.489,-.125,.125,'hi' if N!='Claude' else 'carbon',d=.0036)
    # Quick-release nose seam. The centre line and fasteners follow the tub.
    for q in (1.308,2.341):
        F.tube([tub.top(q,u,.0011) for u in ((i-18)*.0525 for i in range(37))],.00146,'dark',6)
    for s in (-1,1):
        for q in (1.291,2.326):
            x0,y0,z0=tub.top(q,s*.585,.0016)
            F.rod((x0,y0,z0-.003),(x0,y0,z0+.0016),.009,'silver',10)
            F.rod((x0,y0,z0+.0016),(x0,y0,z0+.0023),.0047,'black',6)
        # Rounded pitot details at the inboard nose.
        if not classic:
            y0=.744
            x0,y0,z0=tub.top(y0,s*.57,.002)
            F.rod((x0,y0,z0),(x0,y0-.019,z0+.045),.003,'silver',6)
            F.rod((x0,y0-.022,z0+.045),(x0,y0+.021,z0+.045),.002,'chrome',6)
    # Intake, sensor pod and timing antenna.
    for i,k in enumerate(('carbon','zero')):
        F.quad([((.143-i*.016)*signed(cos(j*TAU/32),.81),-.254+i*.003,
                .868+(.098-i*.016)*signed(sin(j*TAU/32),.83)) for j in range(32)],k,reverse=True)
    F.rod((0,-.246,.79),(0,-.247,.952),.007,'dark')
    F.rod((0,-.399,.989),(0,-.399,1.065),.026,'carbon',10,flat=1.48,normal=(1,0,0))
    F.box((0,-.411,1.069),(.282,.085,.035),'carbon')
    F.box((0,-.404,1.089),(.239,.073,.009),'hi')
    for s in (-1,1):
        F.rod((s*.097,-.368,1.068),(s*.097,-.356,1.068),.012,'glass',10)
    cockpit(F,era,.195,.575 if classic else .63,.202 if classic else .226,.41 if classic else .414)
    tub.topword(num,1.662,.239 if classic else .298,.313 if classic else .369,'ink',d=.0023,slant=.077)
    if brand=='OpenAI':
        tub.topword('@blossom',1.111,.194,.194,'ink',d=.0035,slant=0)
    else:
        tub.topword(N,1.146,.309,.119,'ink',d=.004,slant=.115)
    tub.topword(brand,2.132,.218,.073,'ink',d=.004,small=True)
    # Fine timing aerials.
    if not classic:
        for s in (-1,1):
            p=tub.top(.893,s*.323,.006)
            F.rod(p,(p[0],p[1]-.051,p[2]+.102),.0041,'dark',6)
        F.box((0,.904,.607),(.094,.087,.028),'carbon')
        F.rod((0,.936,.619),(0,.958,.619),.012,'glass',10)

def roundel(F,fn,r,key='hi',steps=48):
    F.grid([[fn((2*j/12-1)*sqrt(max(0,r*r-t*t)),t) for j in range(13)] for t in
            [r*sin((i/steps-.5)*pi) for i in range(steps+1)]],key)

def trumpet(F,x,y,z,s):
    R=(.024,.022,.022,.026,.041,.042,.037)
    H=(0,.051,.121,.139,.159,.164,.163)
    rows=[[(x+r*cos(t)+s*h*.18,y+r*sin(t),z+h-s*.18*r*cos(t))
            for t in (i*TAU/16 for i in range(16))] for r,h in zip(R,H)]
    F.grid(rows,'chrome',True)
    F.quad(rows[-1],'zero')
    F.rod((x,y,z-.014),(x+.005*s,y,z+.011),.04,'bronze',12)

def vintage(F,spec,ax):
    N=spec['name']; num=str(spec['number']); brand=spec.get('brand','AI')
    if num.isdigit(): num=str(int(num))
    # Riveted monocoque, low ovoid radiator opening and cream-coloured nose.
    keys=[(-1.571,.136,.173,.331),(-1.232,.21,.12,.388),(-.818,.266,.093,.469),
          (-.562,.302,.084,.558),(-.241,.332,.082,.596),(.231,.337,.084,.542),
          (.635,.309,.089,.568),(.934,.291,.098,.577),(1.233,.267,.098,.524),
          (1.587,.242,.103,.441),(1.832,.208,.119,.343),(2.011,.164,.132,.284),
          (2.064,.136,.151,.254)]
    tub=Loft(F,keys,'paint',p=2.46,n=52,steps=5)
    # Nose cap occupies the whole circumference.
    capkeys=[]
    for y in (1.766,1.808,1.858,1.912,1.971,2.025,2.067):
        w,b,t,x=tub.at(y)
        capkeys.append((y,w+.004,b-.004,t+.004))
    Loft(F,capkeys,'hi',p=2.46,n=36,steps=3)
    F.quad([(.112*cos(i*TAU/36),2.07,.204+.043*sin(i*TAU/36)) for i in range(36)],'zero',reverse=True)
    for j in range(9):
        F.rod(((j-4)*.024,2.071,.18),((j-4)*.024,2.071,.226),.0018,'dark',5)
    tub.stripe(.755,1.779,-.102,.102,'hi',d=.002)
    cockpit(F,'vintage',.203,.575,.234,.421)
    for s in (-1,1):
        tub.stripe(.778,1.749,s*.142,s*.164,'hi',d=.002)
        # Side signwriting, painted roundel and the polished lower rail.
        tub.sideword(N,.21,.353,.869,.171,'hi',s,.0036,slant=.108,step=(.069,.041))
        roundel(F,lambda u,v:tub.side(-.433+s*u,.331+v,.004,s),.167)
        tub.sideword(num,-.433,.331,.184,.197,'note',s,.007,slant=.04,step=(.052,.034))
        F.tube([tub.side(-.799+i*.085,.171,.003,s) for i in range(23)],.015,'chrome',8)
        F.tube([tub.side(-.304+i*.078,.452,.003,s) for i in range(16)],.004,'hi',6)
        for i in range(16):
            if -.19<-.793+i*.107<.625: continue
            p=tub.side(-.793+i*.107,.207,.004,s)
            disc_x(F,s,p[0],p[1],p[2],.0045,'chrome',8)
        F.rod((s*.229,.632,.467),(s*.431,.554,.603),.009,'chrome')
        F.rod((s*.441,.537,.611),(s*.441,.592,.611),.052,'chrome',16)
        F.rod((s*.441,.532,.611),(s*.441,.536,.611),.044,'glass',16)
    roundel(F,lambda u,v:tub.top(1.315-v,-u/tub.at(1.315-v)[0],.004),.207)
    tub.topword(num,1.313,.222,.258,'note',d=.011,slant=.01)
    tub.topword(brand,.947,.266,.082,'hi',d=.004,slant=.03,small=True)
    # Exposed eight-cylinder engine, machined stacks, ignition wires and exhaust.
    F.box((0,-.991,.396),(.409,.797,.297),'dark')
    for s in (-1,1):
        F.box((s*.167,-.931,.532),(.198,.677,.158),'silver')
        F.box((s*.194,-.931,.603),(.147,.693,.074),'dark')
        F.box((s*.268,-.931,.601),(.009,.702,.113),'panel')
        F.nv(.441,lambda u,v:(s*.274,-.852+s*u,.601+v),step=None)
        tub.sideword('@openai',.21-s*.16,.226,.232,.232/_MARKS['@openai'][2],'hi',s,.0034,slant=0,step=(.032,.021))
        tub.sideword('CUDA',.21+s*.16,.226,.183,.043,'hi',s,.0034,slant=.054,step=(.041,.023))
        for j in range(5):
            F.rod((s*(.142+j*.026),-.601,.638),(s*(.142+j*.026),-1.26,.638),.006,'chrome',6)
        for j in range(4):
            y=-.702-.145*j
            trumpet(F,s*.101,y,.592,s)
            for k in (-1,1):
                F.rod((s*.202,y+.051*k,.636),(s*.202,y+.051*k,.651),.011,'bronze',6)
            F.tube(catmull([(s*.235,y,.563),(s*.301,y,.52),(s*.348,y-.034,.466),
                            (s*(.352-.012*j),y-.121,.382),(s*(.311-.018*j),-1.397,.341),
                            (s*.288,-1.58,.335)],3),.024,'chrome' if j%2 else 'bronze',8)
            F.tube(catmull([(s*.04,y,.626),(s*.025,y+.021,.679),
                            (s*.033,-.681,.66),(s*.012,-.646,.559)],3),.006,'ruby',6)
        F.rod((s*.288,-1.486,.336),(s*.261,-1.987,.356),.056,'chrome',20)
        F.rod((s*.261,-1.987,.356),(s*.26,-1.989,.356),.045,'zero',20)
        F.rod((s*.075,-1.213,.372),(s*.14,-1.82,.271),.028,'silver')
        F.rod((s*.081,-1.159,.248),(s*.131,-1.823,.271),.021,'chrome')
    F.rod((0,-1.281,.291),(0,-1.794,.278),.145,'bronze',16)
    F.box((0,-1.832,.283),(.32,.055,.134),'chrome')
    F.box((0,-1.863,.283),(.304,.015,.117),'black')
    F.word(N,(0,-1.872,.286),.267,.056,'hi',slant=.028)
    F.rod((0,-1.628,.422),(0,-1.672,.422),.044,'red',18)

def build_car(spec):
    spec=dict(spec)
    spec.setdefault('era','modern'); spec.setdefault('brand','AI')
    spec.setdefault('name','GPT-6.3'); spec.setdefault('number','63')
    spec.setdefault('color','#ecf7f8'); spec.setdefault('accent','#00ffc4')
    era=spec['era']; N=spec['name']; pal=palette(spec)
    old=era=='vintage'; classic=era=='classic'
    ax=1.235 if old else 1.474 if classic else 1.762
    front,rear=(2.073,2.009) if old else (2.54,2.094) if classic else (2.948,2.452)
    rig=bpy.data.objects.new(N+' | chassis rig',None)
    bpy.context.scene.collection.objects.link(rig)
    rig.empty_display_type='PLAIN_AXES'; rig.empty_display_size=.217
    for k,v in dict(car_length=front+rear,front=front,rear=rear,wheelbase=ax*2,
                    width=1.604 if old else 1.894 if classic else 2.016,model=N,era=era).items():
        rig[k]=v
    F=Fabricate(pal)
    if old: vintage(F,spec,ax)
    else: modern(F,spec,ax)
    parts=[]
    for isfront in (True,False):
        R=(.295 if isfront else .335) if old else .33 if classic else .36
        W=(.191 if isfront else .259) if old else (.305 if isfront else .381) if classic else (.313 if isfront else .401)
        centre=(.77 if old else .935 if classic else .996)-W*.5
        for s in (-1,1):
            suspension(F,ax,isfront,s,era,W,R)
            G=Fabricate(pal)
            wheel(G,era,s,R,W,isfront,N)
            obj=G.bake(N+' | '+('L' if s<0 else 'R')+('F' if isfront else 'R')+' slick',rig,(s*centre,ax if isfront else -ax,R))
            obj['radius']=R; obj['width']=W
            obj.rotation_mode='XYZ'
            parts.append(obj)
    F.bake(N+' | body and aero',rig)
    return rig,parts
