"""Dusk after a rain shower. Layered ridges, grand prix grounds and light rig."""
import bpy,os,math,random
from mathutils import Vector,noise
from math import pi,cos,sin,radians,exp
from route import road
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob
def lamp(name,kind,location,target,energy,col,w=4,h=6):
    d=bpy.data.lights.new(name,kind);ob=link(bpy.data.objects.new(name,d))
    ob.location=location
    ob.rotation_euler=(Vector(target)-Vector(location)).to_track_quat('-Z','Y').to_euler()
    d.energy=energy;d.color=col
    if kind=='SUN':d.angle=radians(w)
    if kind=='AREA':
        d.shape='RECTANGLE';d.size=w;d.size_y=h
    return ob
def shader(name,col,em=0.,metal=.0,rough=.7):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*col,1);mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if em:
        p.inputs['Emission Color'].default_value=(*col,1);p.inputs['Emission Strength'].default_value=em
        mat.cycles.emission_sampling='NONE'
    return mat
def mesh(label,vs,fs,materials,ix=None):
    m=bpy.data.meshes.new(label)
    m.from_pydata(vs,[],fs)
    for mt in materials:m.materials.append(mt)
    if ix is not None:m.polygons.foreach_set('material_index',ix)
    m.update()
    return link(bpy.data.objects.new(label,m))
def backdrop(scene):
    W=bpy.data.worlds.new('Copper & ice | Belfast Sunset');scene.world=W;W.use_nodes=True
    nt=W.node_tree;n=nt.nodes;connect=nt.links.new
    sky=n.new('ShaderNodeTexEnvironment')
    sky.image=bpy.data.images.load(str(HOME/'assets/sky.hdr'),check_existing=True)
    coord=n.new('ShaderNodeTexCoord');turn=n.new('ShaderNodeMapping')
    turn.inputs['Rotation'].default_value[2]=radians(18)
    turn.inputs['Scale'].default_value[2]=1.38
    connect(coord.outputs['Generated'],turn.inputs[0]);connect(turn.outputs[0],sky.inputs[0])
    hsv=n.new('ShaderNodeHueSaturation');hsv.inputs['Saturation'].default_value=1.34
    connect(sky.outputs[0],hsv.inputs['Color'])
    g=n.new('ShaderNodeGamma');g.inputs[1].default_value=1.19
    connect(hsv.outputs[0],g.inputs[0])
    b=nt.nodes.get('Background');b.inputs[1].default_value=float(os.getenv('SKY','.32'))
    connect(g.outputs[0],b.inputs[0])
    W.cycles.sampling_method='MANUAL';W.cycles.sample_map_resolution=512
    lamp('Last light','SUN',(-.55,-.99,.255),(0,0,0),float(os.getenv('SUN','3.15')),(1.,.535,.225),3.7)
    lamp('Overcast','SUN',(.62,1.,1.2),(0,0,0),.66,(.45,.65,1.),41)
    for s in [-138,-91,-47,0,45,90,132,1250,1300,1340]:
        for sig in (-1,1):
            lamp('Trackside softbox','AREA',road(s,11.*sig,12.5),road(s-3,-1.*sig,.5),1650,(.695,.815,1.) if sig==-1 else (1.,.86,.69),4.1,18.)
    # Moving reflections of the camera car. The large sources represent bounce cards on a tracking vehicle.
    rigs=[]
    for dx,ds,z,w,h,c,e in [(4.2,-3.2,4.,1.3,7.1,(.64,.83,1),480),(-4.8,1.8,4.8,1.2,6.5,(1.,.85,.66),520),(.5,6,5.5,6.,1.08,(.85,.94,1.),480)]:
        rig=lamp('Pursuit | bounce','AREA',(dx,ds,z),(0,0,.4),e,c,w,h)
        rig.data.diffuse_factor=.47
        rigs.append((rig,dx,ds,z))
    return rigs
def hills(scene):
    rng=random.Random(63)
    land=shader('Moss / wet earth',(.036,.074,.063),0.,.035,.89)
    mesh('Floodplain',[(-3500,-3000,-.13),(3500,-3000,-.13),(3500,3000,-.13),(-3500,3000,-.13)],[(0,1,2,3)],[land])
    for k,(R,H,v) in enumerate([(1400,166,.046),(2230,390,.102),(3360,780,.218)]):
        mat=shader('Ridge %d'%k,(v*.46,v*.82,v*1.29),.39,.018,.985)
        vs=[];fs=[];N=1360;D=29
        for i in range(N):
            a=i*2*pi/N;c=cos(a);s=sin(a)
            az=.7+.16*cos(6*a+k*2)+.1*cos(11*a+k)+.12*sin(9*a+k*3)
            if s<0:az*=1.-.49*exp(-((c+.49)**2)/.051)
            for j in range(D):
                d=(j/(D-1));r=R*(.63+d*.482)
                x=r*c;y=r*s
                n=noise.ridged_multi_fractal(Vector((x*.0027,y*.0027,k+1.75)),1.,2.12,7,.94,2.2,noise_basis='PERLIN_ORIGINAL')
                z=H*(az*.72+n*.32-.12)*max(0.,1-abs(d-.795)*1.28)-27.
                vs.append((x+170,y+145,z if 0<j<D-1 else -10.))
                if j:
                    l=D*i+j;m=D*((i+1)%N)+j
                    fs.append((l-1,l,m,m-1))
        topo=mesh('Reservoir peaks %d'%k,vs,fs,[mat])
        topo.data.polygons.foreach_set('use_smooth',[True]*len(fs))
    # Ribbon of tree-line in the gaps between structures at different depths.
    trees=[shader('Spruce %d'%k,(.013+i*.014,.032+i*.027,.036+i*.029),.035) for k,i in enumerate((0.,.4,.75,1.12))]
    vs=[];fs=[];ix=[]
    for i in range(5100):
        a=rng.random()*2*pi
        radius=1/math.hypot(cos(a)/332,sin(a)/749)+rng.uniform(0,222)
        x=180+cos(a)*radius;y=100+sin(a)*radius
        h=rng.uniform(4.1,11.6);c=rng.randrange(4)
        for j in range(3):
            r=h*(.32-j*.042)*rng.uniform(.81,1.24)
            p=len(vs)
            dx=rng.uniform(-r*.42,r*.42);dy=rng.uniform(-r*.42,r*.42)
            for u in range(6):
                t=u*pi/3.+a*12
                vs.append((x+dx+cos(t)*r*rng.uniform(.68,1.23),y+dy+sin(t)*r*rng.uniform(.61,1.21),h*(j*.22-.04+rng.uniform(-.04,.062))))
            vs.append((x+dx,y+dy,h*(.51+.24*j)))
            for u in range(6):
                fs.append((p+u,p+(u+1)%6,p+6));ix.append(c)
    mesh('Cypress horizon',vs,fs,trees,ix)
def lens(scene):
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=float(os.getenv('EXP','-.51'))
    scene.view_settings.gamma=1.
    scene.use_nodes=True
    v=bpy.context.view_layer;v.use_pass_mist=True
    scene.world.mist_settings.start=14;scene.world.mist_settings.depth=620
    scene.world.mist_settings.falloff='LINEAR'
    nt=scene.node_tree;n=nt.nodes;link=nt.links.new;n.clear()
    src=n.new('CompositorNodeRLayers');image=src.outputs['Image']
    mist=n.new('CompositorNodeMath');mist.operation='POWER';mist.inputs[1].default_value=.70
    link(src.outputs['Mist'],mist.inputs[0])
    p=n.new('CompositorNodeMath');p.operation='MULTIPLY';p.inputs[1].default_value=.57
    link(mist.outputs[0],p.inputs[0])
    haze=n.new('CompositorNodeMixRGB');haze.inputs[2].default_value=(.205,.33,.49,1.)
    link(p.outputs[0],haze.inputs[0]);link(image,haze.inputs[1])
    gl=n.new('CompositorNodeGlare');gl.glare_type='FOG_GLOW';gl.quality='MEDIUM'
    for name,val in [('Threshold',1.55),('Strength',.3),('Size',.52),('Saturation',1.21)]:
        if gl.inputs.get(name):gl.inputs[name].default_value=val
    link(haze.outputs[0],gl.inputs[0]);img=gl.outputs[0]
    out=n.new('CompositorNodeComposite');link(img,out.inputs['Image'])
    for ix,node in enumerate(n):node.location=(260*ix,0)
