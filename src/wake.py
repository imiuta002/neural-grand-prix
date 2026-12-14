"""Moving 3D tyre spray & hot titanium shower with deterministic, time-varying materials."""
import bpy,random,math
from math import sin,cos,pi,sqrt
from mathutils import Vector
from environment import mesh
from race import CARS,H,clock,FPS,ramp,leader,SECONDS
def heat(label,colour):
    mat=bpy.data.materials.new(label);mat.use_nodes=True
    nt=mat.node_tree;nt.nodes.clear();new=nt.nodes.new;link=nt.links.new
    # Additive glints through the mist. Samples are transparent to direct light.
    t=new('ShaderNodeBsdfTransparent')
    z=new('ShaderNodeEmission');z.inputs[0].default_value=(*colour,1.)
    both=new('ShaderNodeAddShader');link(t.outputs[0],both.inputs[0]);link(z.outputs[0],both.inputs[1]);out=new('ShaderNodeOutputMaterial')
    link(both.outputs[0],out.inputs[0])
    attr=new('ShaderNodeAttribute');attr.attribute_name='weight'
    phase=new('ShaderNodeAttribute');phase.attribute_name='delay'
    tm=new('ShaderNodeValue');tm.label='Shutter time';tm.name='Clock'
    for f in range(1,1443,3):
        t0=clock((f-1)/FPS)
        tm.outputs[0].default_value=t0
        tm.outputs[0].keyframe_insert('default_value',frame=f)
    fade=new('ShaderNodeValue');fade.name='Wake'
    keys=[(0,0),(10,0),(10.5,.16),(12,.58),(15,.92),(17,.84),(21,.61),(24,.67),(31,1.),(36,.96),(40,.66),(45,.83),(49,.84),(51,1.),(53,.92),(56,.85),(60,.82)]
    if label.startswith('Spark'):
        keys=[(0,0),(13.1,0),(13.4,.6),(13.8,0),(15.2,0),(15.45,.6),(16,0),(20,0),(20.15,.65),(20.4,0),(24.9,0),(25.9,.65),(26.26,.9),(26.5,0),(29.2,0),(29.41,.47),(29.65,0),(31.5,0),(32,.82),(32.6,0),(33.8,0),(34.3,.35),(35,.79),(35.5,.1),(35.9,0),(37.6,0),(38,.45),(38.4,0),(42.7,0),(43.4,.8),(44,0),(47.4,0),(47.8,.68),(48,.05),(49.5,0),(50,.66),(50.42,1.),(51.2,.92),(51.6,.3),(52,.95),(52.55,.28),(53,.02),(54.4,0),(55,1.),(55.5,.45),(56.4,1.),(57,1.),(57.6,.46),(58.6,.62),(60,.8)]
    for k,v in keys:
        fade.outputs[0].default_value=v;fade.outputs[0].keyframe_insert('default_value',frame=k*FPS+1)
    def calc(op,a,b=None):
        node=new('ShaderNodeMath');node.operation=op
        for i,y in enumerate((a,b)):
            if y is None:continue
            if isinstance(y,(int,float)):node.inputs[i].default_value=y
            else:link(y,node.inputs[i])
        return node.outputs[0]
    t=calc('MULTIPLY',tm.outputs[0],52.7 if label.startswith('Spark') else 77.4)
    st=calc('ADD',t,phase.outputs['Fac'])
    pulse=calc('MAXIMUM',calc('SINE',st),0.)
    power=calc('MULTIPLY',calc('POWER',pulse,1.9),fade.outputs[0])
    link(calc('MULTIPLY',attr.outputs['Fac'],power),z.inputs[1])
    mat.cycles.emission_sampling='NONE'
    return mat
def trails(i,parent,material,seed,kind):
    rng=random.Random(seed)
    V=[];F=[];A=[];P=[]
    def add(p,cr,l,x,h,w=1.):
        j=len(V)
        V.extend([p-cr,p+x*.5+l*.5,p+l,p-x*.5+l*.5])
        F.append((j,j+1,j+2,j+3));A.extend([0,h*w,.018*h,h*w*.4]);P.extend([rng.uniform(.1,6.2)]*4)
    def mist(p,axis,z,h):
        x=len(V);v=Vector((axis*.11,-axis*1.2,z*.1));up=Vector((.038,z*.43,z));l=Vector((z,.2*z,.16*z))
        ph=rng.random()*6.283
        for a,b in [(v,up),(v,l)]:
            x=len(V);V.extend([p,p+a,p+b,p-a,p-b]);P.extend([ph]*5);A.extend([h,0,0,0,0])
            for j in range(4):F.append((x,x+1+j,x+1+(j+1)%4))
    count=(840 if i==H else 225) if kind==0 else (185 if i==H else 72)
    for j in range(count):
        side=rng.choice((-1,1))
        u=rng.random()
        dist=.15+(9.8 if kind==0 else 6.2)*u**1.5
        if kind==0:
            x=side*(.85+rng.uniform(-.17,.17)+dist*rng.uniform(-.035,.133))
            y=-(1.9 if i!=11 else 1.46)-dist
            z=.075+rng.uniform(.015,.13)+dist*rng.uniform(.013,.135)
            d=Vector((rng.uniform(-.07,.07),-1,rng.uniform(-.11,.19)))*rng.uniform(.033,.26)
            th=rng.uniform(.001,.009)
            col=rng.uniform(.8,4.6)*(1-u*.65)
            p=Vector((x,y,z))
            if j%7==1 and u>.055:mist(p,.122+.114*dist,.059+.051*dist,rng.uniform(.085,.33)*(1.-u*.53))
        else:
            x=side*(rng.uniform(.055,.67)+dist*rng.uniform(-.065,.25))
            y=-1.65-dist
            z=max(.016,.023+dist*rng.uniform(.01,.23)-dist*dist*.014)
            d=Vector((x*.12,-1,.11-z*.085))*rng.uniform(.12,.94)
            th=rng.uniform(.003,.012)
            col=rng.uniform(18,84)*(1.-.68*u)
            p=Vector((x,y,z))
        add(p,d*.1,d,Vector((th*1.52,0,th*1.4)),col)
    ob=mesh('Spray | '+CARS[i]['name'] if kind==0 else 'Ti | '+CARS[i]['name'],V,F,[material])
    for label,v in [('weight',A),('delay',P)]:
        attr=ob.data.attributes.new(label,'FLOAT','POINT')
        attr.data.foreach_set('value',v)
    ob.parent=parent;ob.visible_diffuse=False;ob.visible_shadow=False;ob.visible_transmission=False
    for f,v in [(1,True),(240,True),(241,False)]:
        ob.hide_render=v;ob.keyframe_insert('hide_render',frame=f)
def build_fx(sc,rigs,frames):
    spray=heat('Condensate',(.77,.88,.99))
    spark=heat('Spark | floor',(1.,.32,.042))
    for i,(parent,ws) in enumerate(rigs):
        trails(i,parent,spray,183+i,0)
        if i in [H,0,1,3,5]:trails(i,parent,spark,244+i,1)
