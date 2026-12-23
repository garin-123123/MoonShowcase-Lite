# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative checks on whole products in generated orthographic studios."""
from mathutils import Vector
from .locale15 import tr,Display

def world(o):
    return o.matrix_world if o.parent or o.constraints else o.matrix_basis

def shadow_plane(scene,camera):
    # Only infer occlusion for an intact generated, opaque, camera-facing panel.
    if scene.moonshowcase_free.back=='clear':return None
    panel=next((o for o in scene.objects if o.get('msf_role6')=='panel'
                and o.get('msf_owner')==scene['msf_owner']),None)
    if (not panel or panel.hide_render or panel.type!='MESH' or panel.modifiers
            or not panel.visible_camera or panel.is_holdout or panel.is_shadow_catcher
            or len(panel.data.polygons)!=1 or len(panel.data.vertices)!=4
            or tuple(panel.data.polygons[0].vertices)!=(0,1,2,3)
            or [tuple(v.co) for v in panel.data.vertices]!=[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)]
            or any(layer.material_override for layer in scene.view_layers if layer.use)):
        return None
    mat=panel.active_material
    if not mat or mat.get('msf_owner')!=scene['msf_owner'] or not mat.node_tree:return None
    tree=mat.node_tree
    active=next((n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
    if not active or not active.inputs['Surface'].links:return None
    node=active.inputs['Surface'].links[0].from_node
    if node.type=='MIX_SHADER' and node.name=='MoonWhiteMix':
        if not node.inputs[1].links or not node.inputs[2].links:return None
        if node.inputs[2].links[0].from_node.type!='EMISSION':return None
        node=node.inputs[1].links[0].from_node
    if node.type!='BSDF_PRINCIPLED' or node.mute:return None
    for name,value in (('Alpha',1.),('Transmission Weight',0.)):
        socket=node.inputs.get(name)
        if not socket or socket.is_linked or socket.default_value!=value:return None
    try:inv=world(panel).inverted()
    except ValueError:return None
    axis=inv.to_3x3() @ camera.col[2].xyz
    if abs(axis.z)<1e-12 or max(abs(axis.x),abs(axis.y))>abs(axis.z)*1e-5:return None
    if (inv@camera.translation).z*axis.z<=0:return None
    return inv, 1 if axis.z>0 else -1

def invisible(scene):
    if not scene.get('msf_live') or not scene.get('msf_owner'):return ''
    cam=scene.camera
    if not cam or cam.type!='CAMERA' or cam.data.type!='ORTHO':return ''
    camera=world(cam).normalized()
    view=camera.to_3x3().inverted_safe()
    plane=shadow_plane(scene,camera)
    hidden={}
    visible=set()
    for ob in scene.objects:
        uid=ob.get('msf_unit')
        if (uid is None or uid in visible or ob.get('msf_owner')!=scene['msf_owner']
                or ob.type!='MESH' or ob.hide_render):continue
        if ob.modifiers or ob.data.shape_keys:
            visible.add(uid)
            continue
        matrix=world(ob)
        bbox=ob.bound_box
        # Project the three axes of the box. A zero scale on one axis alone
        # does not make a flat but visible object disappear.
        rot=view @ matrix.to_3x3()
        axes=[rot.col[i] for i in range(3) if bbox[0][i]!=bbox[6][i]]
        area=any(a.x*b.y!=a.y*b.x for j,a in enumerate(axes) for b in axes[j+1:])
        if area and plane:
            inverse,sign=plane
            to_plane=inverse@matrix
            points=[to_plane@Vector(v) for v in bbox]
            if all(sign*v.z < -1e-6 and max(abs(v.x),abs(v.y))<.99999 for v in points):
                area=False
        if area:visible.add(uid)
        else:hidden[uid]=ob.get('msf_label') or ob.get('msf_original') or ob.name
    for uid,name in hidden.items():
        if uid not in visible:
            return Display(tr('整件不可见，请恢复缩放或移到背景板前')+' · '+str(name))
    return ''

