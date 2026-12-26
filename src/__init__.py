# SPDX-License-Identifier: GPL-3.0-or-later
"""MoonShowcase Lite: three layouts, whole-item swaps and PNG export."""
import bpy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from bpy.props import BoolProperty, IntProperty, FloatProperty, PointerProperty, StringProperty
from bpy_extras.io_utils import ExportHelper
from . import locale15, studio, frame, groups, safety, output, framing, badges, preview
from .locale15 import Layout, tr, Display, translated_enum

def lines(ui,c,text,icon,*,width=None):
    import unicodedata
    # Queue messages may arrive as ordinary strings, even in Chinese.
    # Wrapping must be lossless for names, whitespace and separators.
    text=tr(text)
    if width is None:width=getattr(c.region,"width",320)/(c.preferences.system.ui_scale or 1.)
    cap=max(10,min(72,int(width/7)-10))
    def size(ch):
        return 2 if unicodedata.east_asian_width(ch) in 'WFA' else 1
    while text:
        n=end=0
        for ch in text:
            n+=size(ch)
            if n>cap:break
            end+=1
        if end<len(text):
            # Prefer clause boundaries; avoid orphan punctuation or a single
            # final character in short notices.
            stop=max((i+1 for i in range(end) if text[i] in '，。、 ·；'),default=0)
            if stop>=end*.62:end=stop
            if len(text)-end==1 and end>2:end-=1
            while end>2 and text[end] in '，。、；」）':end-=1
        ui.label(text=Display(text[:end]),icon=icon,translate=False)
        text=text[end:]
        icon='BLANK1'




def editable(c):
    return c.scene and c.mode=='OBJECT' and not c.scene.library and not bpy.app.is_job_running('RENDER')


def display(c):
    return bool(editable(c) and c.scene.get('msf_live') and c.scene.get('msf_owner'))


def remember(scene):
    p=scene.moonshowcase_free
    scene['msf_applied']={k:getattr(p,k) for k in studio.FIELDS}


_busy=set()
def update(p,c):
    scene=p.id_data
    key=scene.as_pointer()
    if key in _busy or not scene.get('msf_live'):return
    _busy.add(key)
    p.result=''
    p.first_pick=0
    try:
        if not c or c.scene!=scene or not editable(c):
            raise ValueError('请在物体模式下操作，等待渲染结束')
        frame.apply(scene)
        remember(scene)
        p.notice=''
    except Exception as exc:
        previous=dict(style='GRID',axis='auto',lines=3)
        previous.update(scene.get('msf_applied',{}))
        for field,v in previous.items():
            if field in studio.FIELDS and getattr(p,field)!=v:setattr(p,field,v)
        p.notice=str(exc)
    finally:
        _busy.discard(key)


class MSF_Settings(bpy.types.PropertyGroup):
    source:PointerProperty(type=bpy.types.Scene)
    include_hidden_meshes:BoolProperty(name='包含渲染或相机不可见的网格',default=False)
    subset:BoolProperty(name='Selection only',default=False)
    grouping:translated_enum(name='分组',items=[('AUTO','自动分组',''),('PART','逐个网格','')])
    uniform:BoolProperty(name='Match sizes',default=True,update=update)
    spacing:FloatProperty(name='间距',min=.01,max=2,soft_max=.65,default=.19,precision=2,update=update)
    style:translated_enum(name='排版',items=[('GRID','网格',''),('WAVE','律动',''),('RING','圆环','')],update=update)
    axis:translated_enum(name='行列',items=[('auto','自动',''),('rows','按行',''),('cols','按列','')],update=update)
    lines:IntProperty(name='数量',min=1,max=500,soft_max=20,default=3,update=update)
    numbers:BoolProperty(name='编号换位',default=False,update=badges.refresh)
    first_pick:IntProperty(default=0,options={'HIDDEN','SKIP_SAVE'})
    previous_left:IntProperty(default=1,options={'HIDDEN','SKIP_SAVE'})
    left_no:IntProperty(name='A',default=1,min=1,max=500,update=badges.refresh)
    right_no:IntProperty(name='B',default=2,min=1,max=500,update=badges.refresh)
    ratio:translated_enum(name='画幅',items=[('wide','横图 3:2',''),('sq','方图 1:1',''),('tall','竖图 4:5','')],update=update)
    back:translated_enum(name='背景',items=[('ice','冰蓝',''),('white','纯白',''),('clear','透明','')],update=update)
    notice:StringProperty(options={'SKIP_SAVE'})
    result:StringProperty(options={'SKIP_SAVE'})


class MSF_OT_make(bpy.types.Operator):
    bl_idname='moonshowcase_free.make'
    bl_label='一键排版'
    bl_description='复制可见网格，自动排列到新场景，保留原场景'
    bl_options={'UNDO'}
    @classmethod
    def poll(cls,c):
        return editable(c) and not c.scene.get('msf_owner') and not c.scene.get('moon_owner')
    @classmethod
    def description(cls,c,props):
        return preview.hint(c,'MAKE',tr(cls.bl_description))
    def execute(self,c):
        preview.clear()
        p=c.scene.moonshowcase_free
        p.notice=''
        try:
            filtered=[]
            selected,_=groups.plan(c,filtered=filtered)
            if filtered and not selected:raise ValueError('没有可排的网格，请检查渲染可见性和选中范围')
            if p.subset and not selected:raise ValueError('请先选中模型')
            scene=studio.build(c,selected)
            remember(scene)
        except Exception as exc:
            p.notice=str(exc)
            self.report({'WARNING'},tr(p.notice))
            return {'CANCELLED'}
        studio.enter_display(c,scene)
        if filtered:self.report({'WARNING'},groups.filtered_message(filtered))
        return {'FINISHED'}


class MSF_OT_discard(bpy.types.Operator):
    bl_idname='moonshowcase_free.discard'
    bl_label='丢弃展示'
    bl_description='仅删除当前展示场景，保留原场景和已导出的图片'
    bl_options={'UNDO'}
    @classmethod
    def poll(cls,c):return display(c)
    def invoke(self,c,event):
        return c.window_manager.invoke_confirm(self,event,title=tr('丢弃展示？'),
            message=tr('展示副本及手动调整将删除，原场景和图片保留。'),confirm_text=tr('丢弃展示'))
    def execute(self,c):
        scene=c.scene
        reason=safety.discard_check(scene,c)
        if reason:
            self.report({'WARNING'},tr(reason))
            return {'CANCELLED'}
        if 'FINISHED' not in bpy.ops.moonshowcase_free.back():return {'CANCELLED'}
        safety.discard(scene)
        return {'FINISHED'}


def preflight(s):
    alert=output.single_warning(s)
    if alert:return tr(alert)
    if not s.camera or s.camera.get('msf_role6')!='camera' or s.camera.data.type!='ORTHO':
        return tr('请检查展示相机')
    if s.render.use_multiview or (s.render.use_sequencer and s.sequence_editor and len(s.sequence_editor.strips)):
        return tr('请关闭多视图或序列渲染')
    if output.visibility(s)[0]:return tr('展品缺失或不可渲染，请检查展示')
    missing=safety.missing(s)
    if missing:return tr('缺失贴图 ·')+' '+missing[0]
    from .visibility import invisible
    hidden=invisible(s)
    if hidden:return hidden
    crop=framing.clipped(s)
    if crop:return tr('超出画框')+' · '+next(iter(crop.values()))
    return ''


class MSF_OT_confirm_format(bpy.types.Operator):
    bl_idname='moonshowcase_free.confirm_format'
    bl_label='导出前请检查'
    bl_options={'INTERNAL'}
    accept_format:BoolProperty(name='仅本次按实际尺寸导出',default=False,options={'SKIP_SAVE'})

    @classmethod
    def poll(cls,c):return display(c)

    def invoke(self,c,event):
        self.message,self.approval=output.format_check(c.scene)
        if not self.approval:return {'CANCELLED'}
        self.accept_format=False
        return c.window_manager.invoke_props_dialog(self,title=tr(self.bl_label),width=480,confirm_text=tr('仍然导出'))

    def draw(self,c):
        ui=Layout(self.layout)
        ui.label(text=self.message,icon='ERROR')
        lines(ui,c,'要按月展画幅出图，请取消，关闭相机独立分辨率后重新切换画幅','INFO',width=460)
        ui.prop(self,'accept_format',text='仅本次按实际尺寸导出')

    def execute(self,c):
        approval=getattr(self,'approval','')
        if not approval or not self.accept_format or approval!=output.format_check(c.scene)[1]:
            self.report({'WARNING'},tr('请核对画幅和实际输出尺寸后再导出'))
            return {'CANCELLED'}
        result=bpy.ops.moonshowcase_free.export('INVOKE_DEFAULT',approved_format=approval)
        return {'CANCELLED'} if 'CANCELLED' in result else {'FINISHED'}


class MSF_OT_export(bpy.types.Operator,ExportHelper):
    bl_idname='moonshowcase_free.export'
    bl_label='导出 PNG'
    bl_description='在当前窗口渲染单张图片，请等待渲染结束'
    filename_ext='.png'
    filter_glob:StringProperty(default='*.png',options={'HIDDEN'})
    approved_format:StringProperty(options={'SKIP_SAVE','HIDDEN'})
    origin:StringProperty(options={'SKIP_SAVE','HIDDEN'})
    @classmethod
    def poll(cls,c):return display(c)
    def stop(self,c,msg):
        c.scene.moonshowcase_free.result=''
        self.report({'WARNING'},msg)
        return {'CANCELLED'}
    def invoke(self,c,event):
        warning=preflight(c.scene)
        if warning:return self.stop(c,warning)
        if output.format_check(c.scene)[1]!=self.approved_format:
            c.scene.moonshowcase_free.result=''
            bpy.ops.moonshowcase_free.confirm_format('INVOKE_DEFAULT')
            return {'CANCELLED'}
        self.origin=str(c.scene.session_uid)
        folder=Path(bpy.data.filepath).parent if bpy.data.filepath else Path.home()
        i=1
        while (folder/f'MoonShowcase-{i:02}.png').exists():i+=1
        self.filepath=str(folder/f'MoonShowcase-{i:02}.png')
        return ExportHelper.invoke(self,c,event)
    def execute(self,c):
        s=c.scene
        p=s.moonshowcase_free
        p.result=''
        if self.origin and self.origin!=str(s.session_uid):
            return self.stop(c,tr('展示场景已切换，请重新选择导出'))
        try:
            warning=preflight(s)
            if warning:return self.stop(c,warning)
            # 导出对话框可能开着很久。再核对一次，防止期间被相机插件改掉。
            mismatch,key=output.format_check(s)
            if key!=self.approved_format:
                return self.stop(c,mismatch or tr('请核对画幅和实际输出尺寸后再导出'))
            if not self.filepath or not Path(self.filepath).name:
                return self.stop(c,tr('请选择 PNG 文件'))
            dest=bpy.path.ensure_ext(bpy.path.abspath(self.filepath),'.png')
            target=output.Target(dest,s)
            if target.before:return self.stop(c,tr('文件已存在，请换个文件名'))
            with TemporaryDirectory(prefix='.msf-',dir=target.folder) as root:
                tmp=os.path.join(root,'render.png')
                transparent=p.back=='clear'
                with output.png_output(s.render,tmp,transparent):
                    s.render.image_settings.color_mode='RGBA' if transparent else 'RGB'
                    if 'FINISHED' not in bpy.ops.render.render(write_still=True,scene=s.name):
                        return self.stop(c,tr('渲染已取消，未完成导出'))
                target.publish(tmp)
        except Exception as exc:
            return self.stop(c,tr(str(exc)))
        p.notice=''
        p.result=target.path.name
        self.report({'INFO'},tr('已导出 ·')+' '+p.result)
        return {'FINISHED'}


class MSF_OT_swap(bpy.types.Operator):
    bl_idname='moonshowcase_free.swap'
    bl_label='交换位置'
    bl_description='交换两件商品的位置，保留大小和朝向'
    bl_options={'UNDO'}
    @classmethod
    def poll(cls,c):return display(c) and 'msf_ids' in c.scene
    def execute(self,c):
        p=c.scene.moonshowcase_free
        a,b=p.left_no,p.right_no
        p.first_pick=0
        try:
            frame.apply(c.scene,exchange=(a,b))
        except (ValueError,RuntimeError) as ex:
            p.notice=str(ex)
            self.report({'WARNING'},tr(p.notice))
            return {'CANCELLED'}
        p.result=p.notice=''
        self.report({'INFO'},tr('已交换 {} 和 {}').format(a,b))
        return {'FINISHED'}


class MSF_OT_upgrade_grid(bpy.types.Operator):
    bl_idname='moonshowcase_free.upgrade_grid'
    bl_label='按新版排版'
    bl_description='重新生成换位所需的间距，可能改变排版'
    bl_options={'UNDO'}
    @classmethod
    def poll(cls,c):return display(c) and 'msf_ids' not in c.scene
    def execute(self,c):
        try:frame.apply(c.scene)
        except (ValueError,RuntimeError) as ex:
            self.report({'WARNING'},tr(str(ex)))
            return {'CANCELLED'}
        remember(c.scene)
        p=c.scene.moonshowcase_free
        p.notice=p.result=''
        return {'FINISHED'}


class Sidebar:
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_label=''
    @classmethod
    def poll(cls,c):return cls.bl_category==locale15.sidebar()
    def draw_header(self,c):
        if c.region.width/c.preferences.system.ui_scale>=165:
            self.layout.label(text='Lite',translate=False)
    def draw_header_preset(self,c):
        self.layout.popover(panel='MSF_PT_language',text='',icon='WORLD')
    def draw(self,c):
        s=c.scene
        p=s.moonshowcase_free
        ui=Layout(self.layout)
        narrow=c.region.width/c.preferences.system.ui_scale<195
        if s.get('moon_owner'):
            lines(ui,c,'请回到原场景使用月展 Lite','INFO')
            return
        if not editable(c):
            lines(ui,c,'请在物体模式下操作，等待渲染结束','INFO')
            return
        live=s.get('msf_live')
        def choice(key,options):
            if key in {'grouping','style'} or (key=='ratio' and c.region.width/c.preferences.system.ui_scale>=255):
                cell=self.layout.column(align=True) if narrow else self.layout.row(align=True)
                for ident,title in options:
                    preview.button(cell,ident,title,getattr(p,key)==ident)
                return
            if narrow or (len(options)==3 and c.region.width/c.preferences.system.ui_scale<255):
                ui.prop(p,key,text='')
                return
            row=self.layout.row(align=True)
            for ident,title in options:
                row.prop_enum(p,key,ident,text=tr(title),translate=False)
        if live:
            rx,ry=s.render.resolution_x,s.render.resolution_y
            percent=s.render.resolution_percentage
            ui.label(text=Display(tr('共 {} 件').format(s.get('msf_total',0))),icon='MESH_CUBE')
            width,height=max(1,rx*percent//100),max(1,ry*percent//100)
            if narrow:ui.label(text=f'{width}×{height}')
            else:ui.label(text=f'{width} × {height} px',icon='IMAGE_DATA')
            mismatch,_=output.format_check(s)
            if mismatch:
                lines(ui,c,mismatch,'ERROR')
                lines(ui,c,'请核对画幅和实际输出尺寸后再导出','INFO')
        else:
            lines(ui,c,'在新场景排版，保留原模型。','INFO')
            choice('grouping',[('AUTO','自动分组'),('PART','逐个网格')])
            filtered=[] if p.include_hidden_meshes else sorted(ob.name for ob in c.visible_objects
                         if ob.type=='MESH' and groups.excluded(ob))
            if p.include_hidden_meshes or filtered:
                ui.prop(p,'include_hidden_meshes',text='包含渲染或相机不可见的网格')
                if filtered:lines(ui,c,groups.filtered_message(filtered),'INFO')
            preview.button(self.layout,'SUBSET','仅选中' if narrow else '只排选中项',p.subset)
        ui.separator(factor=.65)
        choice('style',[('GRID','网格'),('WAVE','律动'),('RING','圆环')])
        if p.style!='RING':
            row=ui.row(align=True)
            if p.axis=='auto':
                if live and 'msf_dims' in s:
                    row.prop(p,'axis',text='')
                    row.label(text=Display('{} × {}'.format(*s['msf_dims'])) if narrow else Display(tr('{} 行 · {} 列').format(*s['msf_dims'])))
                else:row.prop(p,'axis',text='' if narrow else '行列')
            else:
                if narrow:row=ui.column(align=True)
                row.prop(p,'axis',text='')
                row.prop(p,'lines',text='行数' if p.axis=='rows' else '列数')
                if live and p.lines>s['msf_total']:
                    ui.label(text=Display(tr('实际使用 {}').format(s['msf_total'])),icon='INFO')
        choice('ratio',[('wide','横图 3:2'),('sq','方图 1:1'),('tall','竖图 4:5')])
        choice('back',[('ice','冰蓝'),('white','纯白'),('clear','透明')])
        if narrow:
            ui.label(text='间距')
            ui.prop(p,'spacing',text='',slider=True)
        else:ui.prop(p,'spacing',slider=True)
        preview.button(self.layout,'UNIFORM','等尺寸' if narrow else '统一尺寸',p.uniform)
        ui.separator(factor=.6)
        if live and s.get('msf_total',0)>1:
            if 'msf_ids' not in s:
                lines(ui,c,'旧展示换位前需要重排','INFO')
                ui.operator('moonshowcase_free.upgrade_grid',icon='FILE_REFRESH')
            else:
                ui.prop(p,'numbers',text='点选编号' if narrow else '编号换位',icon='SORT_ASC',toggle=True)
                if p.numbers:
                    if p.first_pick:
                        lines(ui,c,Display(tr('已选 {}，再点另一编号').format(p.first_pick)),'RESTRICT_SELECT_OFF')
                    else:lines(ui,c,'点或填两个编号' if narrow else '依次点两个编号，或输入编号','INFO')
                    row=ui.column(align=True) if narrow else ui.row(align=True)
                    row.prop(p,'left_no',text='A')
                    row.prop(p,'right_no',text='B')
                    row=ui.row()
                    row.enabled=p.left_no!=p.right_no and max(p.left_no,p.right_no)<=s['msf_total']
                    row.operator('moonshowcase_free.swap',icon='ARROW_LEFTRIGHT')
                    if not row.enabled and not p.first_pick:lines(ui,c,'请选两个不同的有效编号','ERROR')
            ui.separator(factor=.45)
        if live:ui.operator('moonshowcase_free.preview',text='预览' if narrow else '预览光影',icon='SHADING_RENDERED')
        main=ui.row()
        main.scale_y=1.42
        if live:
            main.operator('moonshowcase_free.export',icon='EXPORT')
            if p.result and not p.notice:lines(ui,c,Display(tr('上次导出 ·')+' '+p.result),'INFO')
            ui.separator()
            if p.source:
                ui.operator('moonshowcase_free.back',text='返回' if narrow else '回到原场景',icon='LOOP_BACK')
                row=ui.row()
                row.operator('moonshowcase_free.discard',text='丢弃' if narrow else '丢弃展示',icon='TRASH',emboss=False)
            else:lines(ui,c,'未找到原场景','INFO')
        else:
            main.context_string_set('msf_preview_button','MAKE')
            main.operator('moonshowcase_free.make',icon='CAMERA_DATA')
        if p.notice:lines(ui,c,Display(tr(p.notice)),'ERROR')


class MSF_PT_panel(Sidebar,bpy.types.Panel):
    bl_category='月展 Lite'
class MSF_PT_panel_en(Sidebar,bpy.types.Panel):
    bl_category='MoonShowcase Lite'


classes=(locale15.MSF_Preferences15,locale15.MSF_PT_language,MSF_Settings,
         MSF_OT_make,studio.MSF_OT_preview,studio.MSF_OT_back,MSF_OT_discard,MSF_OT_confirm_format,MSF_OT_export,
         MSF_OT_swap,MSF_OT_upgrade_grid,badges.MSF_OT_pick,preview.MSF_OT_option,preview.MSF_OT_motion,MSF_PT_panel,MSF_PT_panel_en)

@bpy.app.handlers.persistent
def clear_feedback():
    for scene in bpy.data.scenes:
        if scene.library:continue
        p=scene.moonshowcase_free
        for field in ('result','notice','first_pick'):
            if p.is_property_set(field):p.property_unset(field)


@bpy.app.handlers.persistent
def loaded(*args):
    clear_feedback()
    locale15.watch_sidebar()

def register():
    locale15.prepare(classes)
    for cls in classes:bpy.utils.register_class(cls)
    bpy.types.Scene.moonshowcase_free=PointerProperty(type=MSF_Settings)
    bpy.app.handlers.load_post.append(loaded)
    bpy.app.timers.register(clear_feedback)
    locale15.watch_sidebar()
    badges.register()
    preview.register()

def unregister():
    preview.unregister()
    badges.unregister()
    locale15.unwatch_sidebar()
    bpy.app.handlers.load_post.remove(loaded)
    if bpy.app.timers.is_registered(clear_feedback):bpy.app.timers.unregister(clear_feedback)
    del bpy.types.Scene.moonshowcase_free
    for cls in reversed(classes):bpy.utils.unregister_class(cls)

