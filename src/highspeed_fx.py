"""In-camera relighting, beads of water and short hot flecks for high-speed takes."""
import bpy,random
from mathutils import Vector
from math import pi,sin,cos
from environment import lamp,mesh
from film import CARS,PORTRAITS,FPS,H,N
from race import kph
def window(ob,p):
    for n in ['hide_render','hide_viewport']:
        for k,off in [(1,True),(p.first+1,False),(p.first+p.length+1,True)]:
            setattr(ob,n,off);ob.keyframe_insert(n,frame=k)
    for c in ob.animation_data.action.fcurves:
        for v in c.keyframe_points:v.interpolation='CONSTANT'
def keylight(sc,p,side):
    # The soft strips travel with the film unit. Lower source power on silver paint.
    c=CARS[p.car];n=c['name'];parent=sc.objects[n+' | chassis rig']
    gain={'GPT-3':.62,'GPT-4':.15,'GPT-5':.71,'GPT-6.3':.18,'DeepSeek':.34,'Grok':.81,'GLM':.40,'Qwen':.47,'Muse':.58,'Kimi':.52,'MiniMax':.37,'Gemini':.39,'Claude':.63}[n]
    paint=tuple((int(c['color'][j:j+2],16)/255)**2 for j in (1,3,5))
    cool=tuple(.51+.49*x for x in paint)
    for j,(a,q,w,h,colour,energy) in enumerate([
       ((side*3.73,1.82,3.2),(0,.55,.38),5.1,1.09,(1.,.93,.82),790),
       ((-side*1.34,-2.85,2.95),(0,-.21,.59),4.61,.47,cool,920),
       ((side*1.32,-2.56,1.93),(0,.68,.41),.43,3.41,(.66,.85,1.),290)]):
        ob=lamp('Strip | '+n+' | '+str(j+1),'AREA',a,q,energy*gain,colour,w,h)
        ob.parent=parent;ob.data.diffuse_factor=.72
        window(ob,p)
def glint(name,col,power):
    m=bpy.data.materials.new(name);m.use_nodes=True
    tree=m.node_tree;tree.nodes.clear();add=tree.nodes.new;wire=tree.links.new
    z=add('ShaderNodeEmission');t=add('ShaderNodeBsdfTransparent');plus=add('ShaderNodeAddShader')
    wire(t.outputs[0],plus.inputs[0]);wire(z.outputs[0],plus.inputs[1]);wire(plus.outputs[0],add('ShaderNodeOutputMaterial').inputs[0])
    z.inputs[0].default_value=(*col,1.)
    attr=add('ShaderNodeAttribute');attr.attribute_name='shine'
    def op(key,a,b):
        x=add('ShaderNodeMath');x.operation=key
        for j,v in enumerate([a,b]):
            if isinstance(v,(int,float)):x.inputs[j].default_value=v
            else:wire(v,x.inputs[j])
        return x.outputs[0]
    # A common age clock and an offset per droplet. Nothing can light up before
    # emission at a contact patch, or after leaving the thin sheet of water.
    age=add('ShaderNodeAttribute');age.attribute_name='born'
    coords=add('ShaderNodeTexCoord')
    x=add('ShaderNodeSeparateXYZ');wire(coords.outputs['Object'],x.inputs[0])
    gain=op('MULTIPLY',attr.outputs['Fac'],power)
    behind=op('SUBTRACT',age.outputs['Fac'],x.outputs['Y'])
    foot=op('MAXIMUM',0,op('MINIMUM',1,op('MULTIPLY',behind,7.5)))
    end=op('MAXIMUM',0,op('SUBTRACT',1,op('MULTIPLY',behind,.16)))
    above=op('MAXIMUM',0,op('MINIMUM',1,op('MULTIPLY',x.outputs['Z'],28.)))
    out=op('MULTIPLY',op('MULTIPLY',foot,end),op('MULTIPLY',above,gain))
    wire(out,z.inputs[1]);m.cycles.emission_sampling='NONE'
    return m
def ejected(sc,p,m,is_hot):
    # Quadratic fall, continuous velocity and no cycling of screen-space sprites.
    i=p.car;spec=CARS[i];n=p.name
    rng=random.Random(5237+i*111+int(is_hot))
    r=rng.uniform
    root=sc.objects[n+' | chassis rig']
    ax=root['wheelbase']*.5;wd=root['width']*.5
    s=kph(p.start_original+.125)/3.6
    V=[];Q=[];F=[];br=[];born=[];A=[]
    count=1280 if not is_hot else (191 if i==H else 134)
    for j in range(count):
        side=rng.choice((-1,1));rear=is_hot or j%5!=0
        y=-ax-.16 if rear else ax-.16
        ox=side*r(.11,.55) if is_hot else side*(wd-r(.026,.27))
        if not rear:ox=side*(wd-r(.001,.049))
        yy=y
        pull=s*(r(.51,.98) if is_hot else r(.26,.67))
        birth=r(-4.5/max(2.,pull),.25)
        drift=r(.19,3.9)*side*(.79 if is_hot else 1.)
        lift=r(.33,3.91)*(1.1 if rear else .83)
        z=(.048 if is_hot else .073)+r(.0,.059)
        ky=r(.59,1.2)
        def point(u):
            t=u-birth
            return Vector((ox+t*drift,yy-pull*t-.56*ky*t*t,z+lift*t-4.905*t*t))
        rad=r(.0016,.0061) if is_hot else r(.00065,.0044)
        tail=r(.018,.064) if is_hot else r(.002,.014)
        bright=r(7.,36.) if is_hot else r(.18,2.38)*(3.67 if j%23==4 else 1.)
        local=[(0,-tail,.13*tail),(rad,0,0),(0,0,rad),(-rad,0,0),(0,0,-rad),(0,tail*.38,-rad)]
        o=len(V)
        for k,pt in enumerate(local):
            v=Vector(pt);V.append(point(0)+v);Q.append(point(.25)+v)
            br.append(bright*(.045 if k in (0,5) else 1.));born.append(yy)
        for k in range(4):
            a=o+1+k;b=o+1+(k+1)%4
            F.extend([(o,a,b),(o+5,b,a)])
    ob=mesh(('Hot | ' if is_hot else 'Beads | ')+n,V,F,[m]);ob.parent=root
    ob.visible_diffuse=False;ob.visible_shadow=False;ob.visible_transmission=False;ob.visible_glossy=False
    for key,arr in [('shine',br),('born',born)]:
        attr=ob.data.attributes.new(key,'FLOAT','POINT');attr.data.foreach_set('value',arr)
    ob.shape_key_add(name='Basis',from_mix=False)
    d=ob.shape_key_add(name='Motion',from_mix=False);d.data.foreach_set('co',[v for point in Q for v in point])
    g=ob.shape_key_add(name='Gravity',from_mix=False)
    g.data.foreach_set('co',[v for pt in V for v in (pt.x,pt.y,pt.z+4.905*.25**2/4)])
    for a in range(0,p.length+1):
        u=p.offset(a)/6.
        for sk,v in [(d,u),(g,4*u*(1-u))]:
            sk.value=v;sk.keyframe_insert('value',frame=p.first+a+1)
    for fc in ob.data.shape_keys.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    window(ob,p)
def make(sc,rigs,skip=False):
    water=glint('Water | sun hits',(.7,.847,1.),.96)
    lava=glint('Titanium | 864 fps',(1.,.342,.043),1.)
    for p in PORTRAITS:
        keylight(sc,p,1 if rigs[p.name][0]>0 else -1)
        if skip:continue
        ejected(sc,p,water,False)
        if p.name in ['GPT-5','GPT-6.3','GLM','Kimi','MiniMax','Claude']:ejected(sc,p,lava,True)
