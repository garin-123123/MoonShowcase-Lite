# SPDX-License-Identifier: GPL-3.0-or-later
import bpy,json,uuid
from mathutils import Matrix,Vector
from . import frame,safety
from .limits import MAX_ITEMS
from .locale15 import tr
FIELDS=('uniform','ratio','spacing','back','style','axis','lines')
def matte(name, color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*color,1)
    p.inputs['Roughness'].default_value = 0.52
    return m


def link(scene, name, data):
    obj = bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    return obj


def display_name(name):
    # Blender resolves collisions. Keep the searchable name at the left.
    return name+' · Lite'


def part_name(ob):
    # Only reverse "Product · Part" when the source collection confirms
    # the product. This also works in Per mesh mode. Never translate user IDs.
    product,sep,part=ob.name.partition(' · ')
    if product and sep and part:
        for parent in ob.users_collection:
            tokens=parent.name.split(maxsplit=1)
            if parent.name==product or (len(tokens)==2 and tokens[0].isdigit() and tokens[1]==product):
                return part+sep+product
    return ob.name


def copy_products(scene,units,graph,owned,start=0):
    for idx,(name,objects) in enumerate(units,start):
        label=part_name(objects[0]) if len(objects)==1 and name==objects[0].name else name
        collection=owned(bpy.data.collections.new(display_name(label)))
        scene.collection.children.link(collection)
        for ob in objects:
            ev=ob.evaluated_get(graph)
            mesh=owned(bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=graph))
            m=ev.matrix_world.copy()
            normal=Matrix.LocRotScale(*m.decompose())
            if max(abs(v) for row in m-normal for v in row)>1e-5:
                mesh.transform(m)
                if m.to_3x3().determinant()<0:mesh.flip_normals()
                mesh.update()
                m=Matrix.Identity(4)
            # Never persist evaluated (copy-on-write) IDs into the main database.
            for j,slot in enumerate(ev.material_slots):
                material=slot.material.original if slot.material else None
                if j<len(mesh.materials):
                    if mesh.materials[j]!=material:mesh.materials[j]=material
                else:mesh.materials.append(material)
            copy=owned(bpy.data.objects.new(display_name(part_name(ob)),mesh))
            collection.objects.link(copy)
            copy['msf_original']=ob.name
            copy['msf_unit']=idx
            copy['msf_label']=name

            copy['msf_rest']=frame.flatten(m)


def valid_units(groups,graph):
    units=[]
    for name,members in groups:
        valid=[o for o in members if len(o.evaluated_get(graph).data.polygons)
               and o.evaluated_get(graph).dimensions.length>1e-8]
        if valid:units.append((name,valid))

    if not units:raise ValueError('没有可展示的网格，请检查可见性和选择范围')
    if len(units)>MAX_ITEMS:raise ValueError('最多 500 件，请只排选中项')
    return units


def build(context,groups):
    src=context.scene
    p=src.moonshowcase_free
    graph=context.evaluated_depsgraph_get()
    units=valid_units(groups,graph)
    token=uuid.uuid4().hex
    scene=bpy.data.scenes.new(tr('月展 Lite')+' · '+tr('展示图'))
    scene['msf_owner']=token
    def owned(data):
        data['msf_owner']=token
        return data
    def rig(data,role):
        ob=owned(link(scene,data.name,owned(data)))
        ob['msf_role6']=role
        return ob
    try:
        scene.moonshowcase_free.source=src
        dest=scene.moonshowcase_free

        for field in FIELDS:setattr(dest,field,getattr(p,field))
        scene['msf_total']=len(units)
        scene['msf_parts']=sum(len(obs) for _,obs in units)
        copy_products(scene,units,graph,owned)
        cam=rig(bpy.data.cameras.new(display_name(tr('相机'))),'camera')
        cam.data.type='ORTHO'
        scene.camera=cam
        mesh=owned(bpy.data.meshes.new(display_name(tr('背景'))))
        mesh.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
        mesh.materials.append(owned(matte(display_name(tr('背景')),frame.COLORS['ice'])))
        panel=rig(mesh,'panel')
        panel.hide_select=True
        scene.world=owned(bpy.data.worlds.new(display_name(tr('环境'))))
        scene.world.color=(.42,.45,.54)
        for role,title in [('main','主灯'),('fill','补灯')]:
            light=rig(bpy.data.lights.new(display_name(tr(title)),'AREA'),role)
            light.data.shape='DISK'
        r=scene.render
        r.engine='CYCLES'
        scene.cycles.samples=12
        scene.cycles.preview_samples=4
        if hasattr(r,'preview_pixel_size'):r.preview_pixel_size='2'
        scene.cycles.max_bounces=3
        scene.cycles.use_denoising=True
        r.resolution_percentage=100
        r.image_settings.file_format='PNG'
        r.image_settings.color_mode='RGBA'
        scene.view_settings.view_transform='AgX'
        frame.apply(scene)
        scene['msf_live']=True
        scene['msf_missing']=len(safety.missing(scene))
        return scene
    except Exception:
        safety.discard(scene)
        raise


def viewport_bounds(area,r):
    left,right = 0,r.width
    for part in area.regions:
        if part.type not in {'TOOLS','UI'} or part.width <= 1:
            continue
        x = max(0,part.x-r.x)
        end = min(r.width,part.x-r.x+part.width)
        if end <= x:
            continue
        # A right sidebar may cover more than half a narrow viewport.
        if x+end <= r.width:
            left=max(left,end)
        else:
            right=min(right,x)
    return left,right


def viewport(context):
    a=context.area
    if a and a.type=='VIEW_3D':
        return a.spaces.active
    return next((x.spaces.active for x in context.screen.areas if x.type=='VIEW_3D'),None)


def fit_view(context,space):
    # Only adjust the preview. Leave the camera and saved image framing alone.
    area=next((a for a in context.screen.areas if a.spaces.active==space),None)
    if not area:return
    reg=next((r for r in area.regions if r.type=='WINDOW'),None)
    if not reg or not reg.width:return
    left,edge=viewport_bounds(area,reg)
    right=reg.width-edge
    target=max(.19,min(.52,.80*(reg.width-left-right)/reg.width,.82*reg.height/reg.width))
    space.region_3d.view_camera_zoom=50*((4*target)**.5-2**.5)
    space.region_3d.view_camera_offset=(min(.6,max(-.6,(right-left)/(4*target*reg.width))),0)


def view_state(sp):
    v=sp.region_3d
    return dict(mode=sp.shading.type,color=sp.shading.color_type,projection=v.view_perspective,
                loc=list(v.view_location),rot=list(v.view_rotation),dist=v.view_distance,
                zoom=v.view_camera_zoom,offset=list(v.view_camera_offset),
                local_cam=sp.use_local_camera,camera=sp.camera.name if sp.camera else '')


class MSF_OT_preview(bpy.types.Operator):
    bl_idname='moonshowcase_free.preview'
    bl_label='预览光影'
    bl_description='用当前机位和灯光低采样预览，再点一次返回。预览可能有噪点，不改变导出质量'
    def execute(self,c):
        sp=viewport(c)
        if not sp or not c.scene.get('msf_live') or bpy.app.is_job_running('RENDER'):
            return {'CANCELLED'}
        if sp.shading.type=='RENDERED':
            sp.shading.type=c.scene.get('msf_preview_return','SOLID')
        else:
            c.scene['msf_preview_return']=sp.shading.type
            if c.scene.render.engine=='CYCLES':
                c.scene.cycles.preview_samples=4
                if hasattr(c.scene.render,'preview_pixel_size'):c.scene.render.preview_pixel_size='2'
            sp.shading.type='RENDERED'
        return {'FINISHED'}


def enter_display(context,scene,remember=True):
    space=viewport(context)
    if space and remember:scene['msf_view_011']=json.dumps(view_state(space))
    context.window.scene=scene
    if space:
        space.camera=scene.camera
        space.region_3d.view_perspective='CAMERA'
        fit_view(context,space)
        if space.shading.type in {'SOLID','WIREFRAME','RENDERED'}:
            space.shading.type='SOLID'
            space.shading.color_type='TEXTURE'


class MSF_OT_back(bpy.types.Operator):
    bl_idname="moonshowcase_free.back"
    bl_label="回到原场景"
    bl_description="返回原场景，保留展示"
    def execute(self,context):
        src=context.scene.moonshowcase_free.source
        if not src:
            return {'CANCELLED'}
        state=json.loads(context.scene.get('msf_view_011','{}'))
        context.window.scene=src
        self.report({'INFO'},tr('已返回 · 展示场景仍保留'))
        s=viewport(context)
        if s:
            v=s.region_3d
            s.use_local_camera=state.get('local_cam',False)
            s.camera=(src.objects.get(state.get('camera','')) if s.use_local_camera else None) or src.camera
            if state:
                s.shading.type=state['mode']
                s.shading.color_type=state['color']
                v.view_location=state['loc']
                v.view_rotation=state['rot']
                v.view_distance=state['dist']
                v.view_camera_zoom=state['zoom']
                v.view_camera_offset=state['offset']
            elif s.shading.type=='SOLID':
                s.shading.color_type='TEXTURE'
            v.view_perspective=state.get('projection','PERSP')
        return {'FINISHED'}


