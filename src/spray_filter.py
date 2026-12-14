"""Onboard lenses only. Resolve the forward car's spray as it passes
through the shallow, defocused foreground of the camera. Far spray and hot
sparks use the original shader, and all four chassis tracks remain shared."""
import bpy
def fit(scene):
    src=scene.objects['Spray | Claude']
    base=src.material_slots[0].material
    if base.get('fitted_near_spray'):return
    assert base.name.startswith('Condensate')
    if len(bpy.data.scenes)>1:
        assert src.name in scene.collection.objects
        new=src.copy()
        scene.collection.objects.unlink(src)
        scene.collection.objects.link(new)
        new.name='Spray | Claude | on-board'
        src=new
    mat=base.copy()
    mat.name='Condensate | lens falloff'
    mat['fitted_near_spray']=True
    src.material_slots[0].link='OBJECT'
    src.material_slots[0].material=mat
    nt=mat.node_tree
    emit=next(n for n in nt.nodes if n.type=='EMISSION')
    old=emit.inputs['Strength'].links[0].from_socket
    view=nt.nodes.new('ShaderNodeCameraData')
    view.location=(-840,-490)
    distance=nt.nodes.new('ShaderNodeMapRange')
    distance.location=(-610,-540)
    distance.name='Clear foreground'
    distance.label='Defocused spray near the lens'
    distance.interpolation_type='SMOOTHERSTEP'
    distance.clamp=True
    for n,v in (('From Min',.6),('From Max',5.7),('To Min',.025),('To Max',1.)):
        distance.inputs[n].default_value=v
    nt.links.new(view.outputs['View Distance'],distance.inputs['Value'])
    multi=nt.nodes.new('ShaderNodeMath');multi.operation='MULTIPLY';multi.location=(-310,-400)
    nt.links.new(old,multi.inputs[0])
    nt.links.new(distance.outputs[0],multi.inputs[1])
    nt.links.new(multi.outputs[0],emit.inputs['Strength'])
    assert src.parent.name.startswith('Claude') and src.material_slots[0].material==mat
    print('ONBOARD',src.name,mat.name,flush=True)
