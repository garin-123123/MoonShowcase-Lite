# SPDX-License-Identifier: GPL-3.0-or-later
"""Viewport-only item numbers. No helpers, objects or compositor nodes."""
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from .locale15 import tr

_handle = None
_keys = []


def enabled(c):
    s = c.scene
    return bool(s and s.get('msf_live') and not s.library and 'msf_ids' in s
                and s.moonshowcase_free.numbers and c.mode == 'OBJECT'
                and c.area and c.area.type == 'VIEW_3D'
                and c.region and c.region.type == 'WINDOW' and c.region_data)


def refresh(p, c):
    p.first_pick = 0
    if not bpy.app.background and c and c.window_manager:
        for window in c.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()


def positions(c):
    s, region, view = c.scene, c.region, c.region_data
    ids = {uid: n for n,uid in enumerate(s['msf_ids'],1)}
    # Combine every part in view space, including objects with offset origins.
    boxes = {}
    for ob in s.objects:
        n = ids.get(ob.get('msf_unit'))
        if not n or ob.get('msf_owner') != s['msf_owner'] or not ob.visible_get(viewport=c.space_data):
            continue
        mx = view.view_matrix @ ob.matrix_world
        lo, hi = boxes.setdefault(n, ([float('inf')]*3, [-float('inf')]*3))
        for vertex in ob.bound_box:
            pt = mx @ Vector(vertex)
            for axis in range(3):
                if pt[axis] < lo[axis]:lo[axis] = pt[axis]
                if pt[axis] > hi[axis]:hi[axis] = pt[axis]
    inv = view.view_matrix.inverted_safe()
    scale = c.preferences.system.ui_scale
    for n,(lo,hi) in boxes.items():
        mid = (Vector(lo)+Vector(hi))*.5
        pt = location_3d_to_region_2d(region,view,inv @ mid)
        if pt is None:continue
        if not (0 < pt.x < region.width and 0 < pt.y < region.height):continue
        corner = location_3d_to_region_2d(region,view,inv @ Vector(hi))
        size = min(9*scale,max(7,(corner-pt).length*.32)) if corner else 9*scale
        # Keep the middle of a product visible even when the sidebar is wide.
        offset = min(abs(corner.y-pt.y)*.84,3*size) if corner else 0
        yield n,round(pt.x),round(max(size+1,pt.y-offset)),round(size)


def draw():
    c = bpy.context
    if not enabled(c):return
    import blf,gpu
    from gpu_extras.batch import batch_for_shader
    selected = c.scene.moonshowcase_free.first_pick
    verts,colors,texts = [],[],[]
    for n,x,y,h in positions(c):
        w = round(h*(1.42 if n>=100 else 1.12))
        color = (.99,.56,.12,.99) if n==selected else (.04,.13,.23,.92)
        poly = [(-w+3,-h),(w-3,-h),(w,-h+3),(w,h-3),(w-3,h),(-w+3,h),(-w,h-3),(-w,-h+3)]
        for i in range(1,7):
            verts.extend((x+px,y+py) for px,py in (poly[0],poly[i],poly[i+1]))
            colors.extend([color]*3)
        texts.append((n,x,y,h))
    if not verts:return
    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
    batch = batch_for_shader(shader,'TRIS',{'pos':verts,'color':colors})
    old = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        batch.draw(shader)
        for n,x,y,h in texts:
            label = str(n)
            blf.size(0,round(h*1.15))
            tw,th = blf.dimensions(0,label)
            blf.color(0,*((.04,.08,.12,1) if n==selected else (1,1,1,1)))
            blf.position(0,round(x-tw/2),round(y-th/2),0)
            blf.draw(0,label)
    finally:
        gpu.state.blend_set(old)


class MSF_OT_pick(bpy.types.Operator):
    bl_idname='moonshowcase_free.pick'
    bl_label='点选编号'
    bl_options={'INTERNAL','UNDO'}

    @classmethod
    def poll(cls,c):
        return enabled(c) and not bpy.app.is_job_running('RENDER')

    def invoke(self,c,event):
        x,y=event.mouse_region_x,event.mouse_region_y
        hits=[((x-u)**2+(y-v)**2,n) for n,u,v,h in positions(c)
              if abs(x-u)<=h*(1.42 if n>=100 else 1.12) and abs(y-v)<=h]
        if not hits:return {'PASS_THROUGH'}
        p=c.scene.moonshowcase_free
        n=min(hits)[1]
        first=p.first_pick
        p.first_pick=0
        if not first:
            p.previous_left=p.left_no
            p.left_no=n
            p.first_pick=n
        elif first==n:
            p.left_no=p.previous_left
        else:
            p.left_no=first
            p.right_no=n
            result=bpy.ops.moonshowcase_free.swap()
            c.area.tag_redraw()
            return result
        c.area.tag_redraw()
        # Selection and cancellation alone must not enter Blender's undo history.
        return {'CANCELLED'}


def register():
    global _handle
    if bpy.app.background:return
    _handle=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        km=kc.keymaps.new(name='3D View',space_type='VIEW_3D')
        _keys.append((km,km.keymap_items.new('moonshowcase_free.pick','LEFTMOUSE','PRESS',head=True)))


def unregister():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle,'WINDOW')
        _handle=None
    while _keys:
        km,key=_keys.pop()
        km.keymap_items.remove(key)
