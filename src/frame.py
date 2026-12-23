# SPDX-License-Identifier: GPL-3.0-or-later
from . import safety, layouts
import bpy
from mathutils import Matrix,Vector
from statistics import median
VIEWS={'classic':(.54,-.86,.57),'low':(.54,-.86,.20),'high':(.54,-.86,1.7)}
SIZES={'wide':(1500,1000),'sq':(1200,1200),'tall':(1000,1250)}
COLORS={'ice':(.65,.73,.86),'blue':(.023,.04,.10),'white':(1.,1.,1.)}
def flatten(m):
    return [float(v) for row in m for v in row]

def unpack(m):
    return Matrix([m[j:j+4] for j in range(0,16,4)])

def check_rig(scene,ob,role):
    types={'panel':'MESH','camera':'CAMERA','main':'LIGHT','fill':'LIGHT'}
    if (scene.library or ob.library or ob.type!=types.get(role) or not ob.data or ob.data.library
            or ob.data.get('msf_owner')!=scene['msf_owner'] or ob.data.users!=1
            or ob.data.animation_data or len(ob.users_scene)!=1 or len(ob.users_collection)!=1
            or (role=='camera' and ob.data.type!='ORTHO')
            or (role in {'main','fill'} and ob.data.type!='AREA')):
        raise ValueError('相机、背景板或灯光已共享或更改，请检查展示场景')


def background_material(scene,panel):
    mat=panel.data.materials[0] if panel.data.materials else None
    error='背景材质已改动，请检查展示场景'
    if (not mat or mat.library or not mat.node_tree or mat.get('msf_owner')!=scene['msf_owner']
            or panel.material_slots[0].link!='DATA'):
        raise ValueError(error)
    nodes=mat.node_tree.nodes
    shader=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    output=next((n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
    mix=nodes.get('MoonWhiteMix')
    if not shader or not output:raise ValueError(error)
    if mix:
        ray=nodes.get(mix.get('msf_ray',''))
        if mix.type!='MIX_SHADER' or not ray or ray.type!='LIGHT_PATH':raise ValueError(error)
    return mat


def paint_background(scene,panel,mat):
    # Full Copy and unrelated objects may both reuse the generated material.
    # Detach it only after validation, before editing colors or node links.
    if mat.users>1:
        mat=mat.copy()
        panel.data.materials[0]=mat
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    back=scene.moonshowcase_free.back
    col=(*COLORS.get(back,COLORS['ice']),1)
    mat.diffuse_color=col
    shader.inputs['Base Color'].default_value=col
    white_backdrop(mat,shader,back=='white')
    panel.hide_render=panel.hide_viewport=back=='clear'
    r=scene.render
    r.film_transparent=back=='clear'
    if back=='white':
        if 'msf_prev_dither' not in scene:scene['msf_prev_dither']=r.dither_intensity
        r.dither_intensity=0
    elif 'msf_prev_dither' in scene:
        r.dither_intensity=scene['msf_prev_dither']
        del scene['msf_prev_dither']


def measure(idx,name,pairs,inv,uniform):
    points=[inv@(mat@Vector(v)) for ob,mat in pairs for v in ob.bound_box]
    lo=Vector([min(v[i] for v in points) for i in range(3)])
    hi=Vector([max(v[i] for v in points) for i in range(3)])
    # Normalize the complete projected silhouette, never each hamburger layer.
    size=max(hi.x-lo.x,hi.y-lo.y)
    if size<=1e-9:raise ValueError('存在尺寸为零的模型，无法排版')
    k=1.0/size if uniform else 1.0
    return dict(name=name,pairs=pairs,k=k,id=idx,native=size,
        center=(hi+lo)*.5,w=(hi.x-lo.x)*k,h=(hi.y-lo.y)*k,
        z=lo.z,depth=(hi.z-lo.z)*k)


def plan(scene,items,p,exchange=None):
    # The viewport preview and final camera use exactly the same slots and margins.
    rx,ry=SIZES[p.ratio]
    unit=median(max(i['w'],i['h']) for i in items)
    ids,order,items=layouts.order(scene,items,exchange)
    width,dims=layouts.place(items,p,unit*p.spacing,rx/ry)
    return ids,order,items,width*1.15,dims,unit


def apply(scene, *, exchange=None):
    p=scene.moonshowcase_free
    groups={}
    rig={}
    live=scene.get('msf_live')
    shared=safety.shared_display_objects(scene) if live and scene.get('msf_parts',0)>32 else None
    for ob in scene.objects:
        if ob.get('msf_owner')!=scene['msf_owner']:continue
        if ob.library or (live and (ob in shared if shared is not None else
                                   len(ob.users_scene)!=1 or len(ob.users_collection)!=1)):
            raise ValueError('展示物体已共享，已暂停重排')
        if safety.moved(ob):raise ValueError('检测到手动移动，已暂停重排')
        if ob.parent or ob.constraints or ob.animation_data:
            raise ValueError('展示物体已手动编辑，暂停重排')
        if 'msf_unit' in ob:groups.setdefault(ob['msf_unit'],[]).append(ob)
        elif 'msf_role6' in ob:
            role=ob['msf_role6']
            if role in rig:raise ValueError('展示相机、背景或灯光重复，请检查展示场景')
            check_rig(scene,ob,role)
            rig[role]=ob
    if (len(groups)!=scene['msf_total'] or sum(map(len,groups.values()))!=scene['msf_parts'] or
        set(rig)!={'camera','panel','main','fill'} or rig['camera']!=scene.camera):
        raise ValueError('展示结构有变化，请从原场景重新排版')
    panel=rig['panel']
    mat=background_material(scene,panel)

    rot=Vector(VIEWS['classic']).to_track_quat('Z','Y')
    inv=rot.inverted()
    items=[]
    for idx,obs in groups.items():
        pairs=[(ob,unpack(ob['msf_rest'])) for ob in obs]
        name=obs[0].get('msf_label',obs[0]['msf_original'])
        items.append(measure(idx,name,pairs,inv,p.uniform))
    rx,ry=SIZES[p.ratio]

    ids,order,items,width,dims,unit=plan(scene,items,p,exchange)
    # AUTO sensor fit uses the longer edge for portrait renders.
    span=width*max(1.,ry/rx)
    distance=span*2+max(i['depth'] for i in items)
    for item in items:
        k=item['k']
        center=item['center']
        offset=Vector((item['pos'].x-k*center.x,item['pos'].y-k*center.y,unit*.05-k*item['z']))
        delta=Matrix.Translation(rot@offset)@Matrix.Scale(k,4)
        for ob,m in item['pairs']:
            ob.matrix_world=delta@m
            ob['msf_basis']=flatten(ob.matrix_basis)
    cam=rig['camera']
    cam.data.ortho_scale=span
    cam.data.clip_start=max(.00001,span*.001)
    cam.data.clip_end=distance*5
    cam.rotation_euler=rot.to_euler()
    cam.location=rot@Vector((0,0,distance))
    panel.rotation_euler=rot.to_euler()
    panel.scale=(span,)*3
    paint_background(scene,panel,mat)
    for role,vec,power,soft in [('main',(-.55,.85,1.12),33,.63),('fill',(.72,.18,.85),9,.85)]:
        light=rig[role]
        light.location=rot@(Vector(vec)*span)
        light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
        light.data.size=soft*span
        light.data.energy=power*span**2
    for ob in rig.values():ob['msf_basis']=flatten(ob.matrix_basis)
    r=scene.render
    r.resolution_x,r.resolution_y=rx,ry
    scene['msf_ids']=ids
    scene['msf_order']=order
    scene['msf_dims']=list(dims)

def white_backdrop(mat,shader,white):
    # An unlit camera-only backdrop clips to white in AgX, while secondary
    # rays see the ordinary matte surface. Nothing illuminates the subjects.
    tree=mat.node_tree
    nodes=tree.nodes
    mix=nodes.get('MoonWhiteMix')
    if not white and not mix:return
    if not mix:
        out=next(n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        path=nodes.new('ShaderNodeLightPath')
        path.location=(-180,490)
        bright=nodes.new('ShaderNodeEmission')
        bright.inputs['Strength'].default_value=128
        bright.location=(120,300)
        mix=nodes.new('ShaderNodeMixShader')
        mix.name='MoonWhiteMix'
        mix.location=(380,150)
        out.location=(650,150)
        tree.links.new(shader.outputs[0],mix.inputs[1])
        tree.links.new(bright.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],out.inputs['Surface'])
        mix['msf_ray']=path.name
    if white and not mix.inputs[0].is_linked:
        tree.links.new(nodes[mix['msf_ray']].outputs['Is Camera Ray'],mix.inputs[0])
    elif not white:
        for edge in list(mix.inputs[0].links):tree.links.remove(edge)
        mix.inputs[0].default_value=0

