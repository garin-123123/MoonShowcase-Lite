# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only Lite previews. Never retain Blender scene data between events."""
import bpy
from bpy.app.handlers import persistent
from types import SimpleNamespace
from mathutils import Vector
from math import cos, sin, pi
from . import studio, frame, groups, safety, locale15
from .locale15 import tr
from .limits import MAX_ITEMS

_handle = _card = _mouse = None
_keys = []
OPTIONS = {
    'GRID':('style','网格','将商品排成整齐的行列'),
    'WAVE':('style','律动','让商品沿波浪错落排列'),
    'RING':('style','圆环','沿圆周排列，超过 16 件时分成多圈'),
    'wide':('ratio','横图 3:2','预览横图'),
    'sq':('ratio','方图 1:1','预览方图'),
    'tall':('ratio','竖图 4:5','预览竖图'),
    'AUTO':('grouping','自动分组','按集合或父级将零件组合成整件'),
    'PART':('grouping','逐个网格','将每个网格单独排版'),
    'SUBSET':('subset','只排选中项','自动分组时选中一个零件即可带上整件'),
    'UNIFORM':('uniform','统一尺寸','按整件等比缩放，仅影响副本'),
}
TOGGLES = {'SUBSET','UNIFORM'}


def proposed(p,key):
    field=OPTIONS[key][0]
    return field,not getattr(p,field) if key in TOGGLES else key


def sketch(c,key):
    scene=c.scene
    p=scene.moonshowcase_free
    opts=SimpleNamespace(**{k:getattr(p,k) for k in (*studio.FIELDS,'grouping','subset','include_hidden_meshes')})
    if key!='MAKE':
        field,value=proposed(p,key)
        setattr(opts,field,value)
    inv=Vector(frame.VIEWS['classic']).to_track_quat('Z','Y').inverted()
    items=[]
    if scene.get('msf_live'):
        units={}
        for ob in scene.objects:
            if 'msf_unit' not in ob or ob.get('msf_owner')!=scene['msf_owner']:continue
            if safety.moved(ob):raise ValueError('检测到手动移动，已暂停重排')
            units.setdefault(ob['msf_unit'],[]).append(ob)
        if not units or len(units)!=scene['msf_total'] or sum(map(len,units.values()))!=scene['msf_parts']:
            raise ValueError('展示结构有变化，请从原场景重新排版')
        if len(units)>MAX_ITEMS:raise ValueError('最多 500 件，请只排选中项')
        for uid,obs in units.items():
            pairs=[(o,frame.unpack(o['msf_rest'])) for o in obs]
            items.append(frame.measure(uid,obs[0]['msf_label'],pairs,inv,opts.uniform))
    else:
        selected=groups.plan(c,settings=opts)[0]
        if opts.subset and not selected:raise ValueError('请先选中模型')
        graph=c.evaluated_depsgraph_get()
        for uid,(name,obs) in enumerate(studio.valid_units(selected,graph)):
            evaluated=[o.evaluated_get(graph) for o in obs]
            pairs=[(o,o.matrix_world.copy()) for o in evaluated]
            items.append(frame.measure(uid,name,pairs,inv,opts.uniform))
    _,_,ordered,width,_,_=frame.plan(scene,items,opts)
    rx,ry=frame.SIZES[opts.ratio]
    budget=max(12,min(360,5200//sum(len(i['pairs']) for i in items)))
    shapes=[]
    # Small meshes can show actual shapes (including holes). Bound work on
    # dense models by switching to sampled silhouettes for the entire card.
    detailed=sum(len(o.data.loops) for i in ordered for o,_ in i['pairs'])<=30000
    for item in ordered:
        x,y=item['pos'][:2]
        faces=_faces(item,inv) if detailed else []
        if not faces:faces=[(1.,_shape(item,inv,budget))]
        shapes.append((item['id'],[(shade,tuple(((x+u)/width,(y+v)/width) for u,v in face))
                                  for shade,face in faces]))
    return tr(OPTIONS[opts.style][1]),ry/rx,shapes


def button(row,key,label,active):
    cell=row.row(align=True)
    if hasattr(cell,'context_string_set'):cell.context_string_set('msf_preview_button',key)
    opts={'depress':active}
    if key in TOGGLES:
        cell.alignment='LEFT'
        opts={'icon':'CHECKBOX_HLT' if active else 'CHECKBOX_DEHLT','emboss':False}
    cell.operator('moonshowcase_free.option',text=tr(label),translate=False,**opts).key=key


def hint(c,key,tip):
    global _card
    if (bpy.app.background or getattr(c,'msf_preview_button',None)!=key or not c.area or
        c.area.type!='VIEW_3D' or not c.region or c.region.type!='UI' or c.mode!='OBJECT'
        or bpy.app.is_job_running('RENDER')):return tip
    try:
        data=sketch(c,key)
    except ValueError as e:
        clear()
        return tip+'\n'+tr(str(e))
    except (AttributeError,KeyError,TypeError,RuntimeError,ReferenceError,IndexError,ArithmeticError):
        clear()
        return tip+'\n'+tr('预览不可用')
    _card=(_id(c),_mouse,data,_view(c.region))
    _redraw(c.area)
    return tip


class MSF_OT_option(bpy.types.Operator):
    bl_idname='moonshowcase_free.option'
    bl_label='Layout preview'
    bl_options={'INTERNAL','UNDO'}
    key:bpy.props.EnumProperty(items=[(k,k,'') for k in OPTIONS],options={'SKIP_SAVE'})

    @classmethod
    def description(cls,c,props):
        key=props.key
        tip=OPTIONS[key][2]
        if c and c.scene:
            p=c.scene.moonshowcase_free
            if key=='SUBSET':
                if p.subset:tip='关闭后排入所有可见网格'
                elif p.grouping=='PART':tip='仅排选中的网格'
            if key=='UNIFORM' and p.uniform:tip='关闭后保留商品间的相对大小'
        return hint(c,key,tr(tip))

    def execute(self,c):
        clear()
        s=c.scene
        if (not s or s.library or s.get('moon_owner') or c.mode!='OBJECT'
            or bpy.app.is_job_running('RENDER')):return {'CANCELLED'}
        p=s.moonshowcase_free
        field,value=proposed(p,self.key)
        if s.get('msf_live') and field in ('grouping','subset'):return {'CANCELLED'}
        if getattr(p,field)==value:return {'CANCELLED'}
        setattr(p,field,value)
        if getattr(p,field)!=value:
            if p.notice:self.report({'WARNING'},tr(p.notice))
            return {'CANCELLED'}
        return {'FINISHED'}


class MSF_OT_motion(bpy.types.Operator):
    bl_idname='moonshowcase_free.preview_motion'
    bl_label='Dismiss layout preview'
    bl_options={'INTERNAL'}
    @classmethod
    def poll(cls,c):
        return _card is not None or bool(c.area and c.area.type=='VIEW_3D' and c.region and
            c.region.type=='UI' and c.region.active_panel_category==locale15.sidebar())
    def invoke(self,c,event):
        motion(c,event)
        return {'PASS_THROUGH'}


def register():
    global _handle
    if bpy.app.background:return
    _handle=bpy.types.SpaceView3D.draw_handler_add(_draw,(),'WINDOW','POST_PIXEL')
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_pre,bpy.app.handlers.redo_pre):
        group.append(clear)
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        km=kc.keymaps.new(name='Window',space_type='EMPTY')
        _keys.append((km,km.keymap_items.new('moonshowcase_free.preview_motion','MOUSEMOVE','ANY',any=True)))


def unregister():
    global _handle,_mouse
    clear()
    _mouse=None
    while _keys:
        km,key=_keys.pop()
        km.keymap_items.remove(key)
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_pre,bpy.app.handlers.redo_pre):
        if clear in group:group.remove(clear)
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle,'WINDOW')
        _handle=None


def _faces(item,inv):
    # Orthographic sketch only. Project the triangles without copying meshes,
    # starting a render or writing anything to the current scene.
    faces=[]
    light=Vector((-.4,.65,.6)).normalized()
    for ob,mat in item['pairs']:
        verts=[(inv@(mat@v.co)-item['center'])*item['k'] for v in ob.data.vertices]
        for tri in ob.data.loop_triangles:
            a,b,c=(verts[i] for i in tri.vertices)
            n=(b-a).cross(c-a)
            if not n.z:continue
            n.normalize()
            if n.z<0:n.negate()
            shade=.64+.43*max(0.,n.dot(light))
            faces.append((a.z+b.z+c.z,shade,(a[:2],b[:2],c[:2])))
    faces.sort(key=lambda f:f[0])
    return [(shade,points) for _,shade,points in faces]


def _shape(item, inv, budget):
    from mathutils.geometry import convex_hull_2d
    points = []
    for ob, mat in item['pairs']:
        vertices = ob.data.vertices
        step = max(1, (len(vertices)+budget-1)//budget)
        for index in range(0,len(vertices),step):
            v = inv @ (mat @ vertices[index].co)
            v=(v-item['center'])*item['k']
            points.append(Vector((v.x,v.y)))
    if len(points) >= 3:
        hull = convex_hull_2d(points)
        if len(hull) >= 3:
            return [points[j] for j in hull]
    w,h = item['w']/2,item['h']/2
    return [(-w,-h),(w,-h),(w,h),(-w,h)]


def _id(c):
    return c.window.as_pointer(),c.area.as_pointer(),c.scene.session_uid


def _redraw(area):
    for r in area.regions:
        if r.type=='WINDOW':
            r.tag_redraw()


@persistent
def clear(*_):
    global _card
    if _card is None:
        return
    which = _card[0]
    _card = None
    wm = getattr(bpy.context,'window_manager',None)
    for win in wm.windows if wm else ():
        if win.as_pointer()==which[0] and win.screen:
            for area in win.screen.areas:
                if area.as_pointer()==which[1]:
                    _redraw(area)


def motion(c,event):
    global _mouse
    _mouse = event.mouse_x,event.mouse_y
    if _card is None:
        return
    origin = _card[1]
    if (not c.area or not c.region or c.region.type!='UI' or _id(c)!=_card[0]
            or origin is None or max(abs(a-b) for a,b in zip(origin,_mouse))>9*c.preferences.system.ui_scale):
        clear()


def _view(r):
    return (r.x,r.y,r.width,r.height,*r.view2d.region_to_view(0,0))


def _placement(c, aspect):
    # Prefer the gutter beside the controls. Shrink and try the other
    # corners before giving way to the text hint in a crowded view.
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    reg = c.region
    scale = c.preferences.system.ui_scale
    left,bottom,right,top = 0,0,reg.width,reg.height
    for r in c.area.regions:
        if r.width<2 or r.height<2:continue
        if r.type in {'UI','TOOLS'}:
            if r.x+r.width/2 >= reg.x+reg.width/2:right=min(right,r.x-reg.x)
            else:left=max(left,r.x+r.width-reg.x)
        if r.type in {'HEADER','TOOL_HEADER','ASSET_SHELF','ASSET_SHELF_HEADER'}:
            if r.y>=reg.y+reg.height/2:top=min(top,r.y-reg.y)
            else:bottom=max(bottom,r.y+r.height-reg.y)
    pad = 9*scale
    left,bottom,right,top = left+pad,bottom+pad,right-pad,top-pad
    occupied = []
    live = c.scene.get('msf_live')
    for ob in c.visible_objects:
        if ob.type!='MESH' or (live and 'msf_unit' not in ob):continue
        pts = [location_3d_to_region_2d(reg,c.region_data,ob.matrix_world @ Vector(v)) for v in ob.bound_box]
        pts = [p for p in pts if p is not None]
        if pts:
            xx,yy=zip(*pts)
            occupied.append((min(xx),min(yy),max(xx),max(yy)))
    for factor in (1.,.78,.6):
        s = scale*factor
        w = (145 if aspect<1 else 116)*s
        h = (w-16*s)*aspect+33*s
        if w>right-left or h>top-bottom:continue
        for x,y in ((right-w,bottom),(left,bottom),(left,top-h-50*scale),
                    (right-w,top-h-120*scale),(right-w,(bottom+top-h)*.5),
                    (left,(bottom+top-h)*.5)):
            if y<bottom or y+h>top:continue
            if all(x+w<=x0 or x>=x1 or y+h<=y0 or y>=y1 for x0,y0,x1,y1 in occupied):
                return x,y,w,h,s
    return None


def _clip(points,aspect):
    for axis,sign,edge in ((0,1,.5),(0,-1,.5),(1,1,aspect/2),(1,-1,aspect/2)):
        if not points:break
        cut=[]
        prev=points[-1]
        d=sign*prev[axis]-edge
        for pt in points:
            e=sign*pt[axis]-edge
            if (d>0)!=(e>0):
                t=d/(d-e)
                cut.append(tuple(a+t*(b-a) for a,b in zip(prev,pt)))
            if e<=0:cut.append(pt)
            prev,d=pt,e
        points=cut
    return points


def _draw():
    global _card
    if _card is None:return
    c = bpy.context
    if _id(c)[:2]!=_card[0][:2]:return
    if (_id(c)!=_card[0] or c.mode!='OBJECT' or not c.region_data or bpy.app.is_job_running('RENDER')
            or not any(r.type=='UI' and r.width>1 and r.active_panel_category==locale15.sidebar()
                       and _view(r)==_card[3] for r in c.area.regions)):
        _card = None
        return
    title,aspect,shapes = _card[2]
    place = _placement(c,aspect)
    if not place:return
    x,y,w,h,s = place
    import blf,gpu
    from gpu_extras.batch import batch_for_shader
    vertices,colors = [],[]
    def polygon(pts,color):
        for j in range(1,len(pts)-1):
            vertices.extend((pts[0],pts[j],pts[j+1]))
            colors.extend([color]*3)
    def rounded(a,b,width,height,radius,color):
        pts=[]
        for i,(u,v) in enumerate(((a+width-radius,b+height-radius),(a+radius,b+height-radius),
                                   (a+radius,b+radius),(a+width-radius,b+radius))):
            for k in range(6):
                angle = pi*(i+k/5)/2
                pts.append((u+radius*cos(angle),v+radius*sin(angle)))
        polygon(pts,color)
    rounded(x,y-2*s,w,h,8*s,(.01,.02,.04,.35))
    rounded(x,y,w,h,8*s,(.105,.13,.17,.98))
    rounded(x+6*s,y+6*s,w-12*s,h-30*s,4*s,(.175,.205,.25,1))
    width = w-16*s
    palette = ((.64,.84,.97,1),(.34,.65,.81,1),(.68,.78,.87,1),(.49,.79,.78,1))
    for uid,faces in shapes:
        r,g,b,_=palette[uid%len(palette)]
        for shade,points in faces:
            if any(abs(u)>.5 or abs(v)>aspect/2 for u,v in points):
                points=_clip(points,aspect)
            polygon([(x+w/2+u*width,y+8*s+(aspect/2+v)*width) for u,v in points],
                    (r*shade,g*shade,b*shade,1.))
    state = gpu.state
    blend,depth = state.blend_get(),state.depth_test_get()
    try:
        state.blend_set('ALPHA')
        state.depth_test_set('NONE')
        shader = gpu.shader.from_builtin('SMOOTH_COLOR')
        batch = batch_for_shader(shader,'TRIS',{'pos':[(u,v,0.) for u,v in vertices],'color':colors})
        shader.bind()
        batch.draw(shader)
        blf.size(0,max(8,round(10*s)))
        blf.color(0,.95,.97,1,1)
        blf.position(0,x+9*s,y+h-16*s,0)
        blf.draw(0,title)
        text=tr('1 件示意') if len(shapes)==1 else tr('{} 件示意').format(len(shapes))
        remaining = w-22*s-blf.dimensions(0,title)[0]
        blf.size(0,max(7,round(9*s)))
        if blf.dimensions(0,text)[0]>remaining:text=str(len(shapes))
        if blf.dimensions(0,text)[0]>remaining:return
        blf.color(0,.69,.8,.88,1)
        blf.position(0,x+w-9*s-blf.dimensions(0,text)[0],y+h-16*s,0)
        blf.draw(0,text)
    finally:
        state.blend_set(blend)
        state.depth_test_set(depth)



