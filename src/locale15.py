# SPDX-License-Identifier: GPL-3.0-or-later
"""Presentation only. Keep scene, preset, template and export identifiers stable."""
import bpy
import json
from functools import lru_cache
from pathlib import Path
import re

DATA = json.loads(Path(__file__).with_name('languages.json').read_text('utf8'))
LANGS = [('AUTO','跟随软件语言',''),('CN','简体中文',''),('TW','繁體中文',''),
         ('EN','English',''),('JA','日本語','')]
INDEX = {'CN':-1,'TW':0,'EN':1,'JA':2}
LABELS = {}
# Prefer complete literals to fragments, including punctuation in notices.
_WORDS = re.compile('|'.join(map(re.escape,sorted(DATA,key=len,reverse=True))))
_HAN = re.compile('[一-鿿]')

def resolve(code, locale):
    if code in INDEX:return code
    key = (locale or '').lower().replace('-','_')
    if key.startswith('zh'):
        return 'TW' if any(k in key for k in ('tw','hant','hk','mo')) else 'CN'
    return 'JA' if key.startswith('ja') else 'EN'

def language():
    try:
        pref = bpy.context.preferences
        addon = pref.addons.get(__package__)
        selected = getattr(addon.preferences,'language','AUTO') if addon else 'AUTO'
        if selected in INDEX:return selected
        # Blender can use a locale for tooltips while the interface stays English.
        if not pref.view.use_translate_interface:return 'EN'
        locale=pref.view.language
        return resolve('AUTO',bpy.app.translations.locale if locale=='DEFAULT' else locale)
    except (AttributeError,RuntimeError,ReferenceError):
        return 'CN'

def wide():
    return language()=='EN'

def literal(s, lang):
    return DATA[s][INDEX[lang]] if lang!='CN' and s in DATA else s

class Display(str):
    """Already localized string. Never feed its user-supplied parts back into the dictionary."""

def tr(s):
    if not s or isinstance(s,Display) or not isinstance(s,str) or not _HAN.search(s):return s
    return _render(language(),s)



def _render(lang,s):
    return literal(s,lang)

def translated_enum(*,items,default=None,**kwargs):
    # Blender stores numeric enum IDs. Retain the exact old order, including ID 0.
    choices = {lang:tuple((key,literal(title,lang),literal(tip,lang),i)
                          for i,(key,title,tip) in enumerate(items)) for lang in INDEX}
    def translated(self,context):
        return choices[language()]
    idx=next((i for i,row in enumerate(items) if row[0]==default),0)
    return bpy.props.EnumProperty(items=translated,default=idx,translation_context='MoonShowcase',**kwargs)

def tooltip(fn):
    def description(cls,context,properties):
        return tr(fn(cls,context,properties))
    return description

def prepare(classes):
    LABELS.clear()
    for cls in classes:
        if not issubclass(cls,bpy.types.Operator):continue
        LABELS[cls.bl_idname]=cls.bl_label
        if 'description' not in cls.__dict__ and 'bl_description' in cls.__dict__:
            cls.description=classmethod(tooltip(_description))

def _description(cls,context,props):
    return cls.bl_description


# Blender stores the sidebar category when each panel is registered.
# Poll two native panels so preference changes never re-register a live UI.
_SIDEBAR_OWNER=object()

def sidebar():
    return tr('月展 Lite')

_pending_tabs={}

def _sidebar_regions():
    wm=getattr(bpy.context,'window_manager',None)
    for w in wm.windows if wm else ():
        if not w.screen:continue
        for area in w.screen.areas:
            if area.type!='VIEW_3D':continue
            for region in area.regions:
                if region.type=='UI' and region.width>1 and hasattr(region,'active_panel_category'):
                    yield area,region

def _select_sidebar():
    # Blender builds the category enum on redraw. Do not retain RNA objects
    # across frames or select the add-on in an unrelated viewport.
    wanted=sidebar()
    for area,region in _sidebar_regions():
        key=region.as_pointer()
        retries=_pending_tabs.pop(key,0)
        if not retries or region.active_panel_category==wanted:continue
        try:region.active_panel_category=wanted
        except (TypeError,RuntimeError):
            if retries>1:_pending_tabs[key]=retries-1
        area.tag_redraw()
    if _pending_tabs and any(r.as_pointer() in _pending_tabs for _,r in _sidebar_regions()):
        return .05
    _pending_tabs.clear()

def sync_sidebar():
    if bpy.app.background:return
    target=sidebar()
    for area,region in _sidebar_regions():
        old=region.active_panel_category
        if old in {'月展 Lite','MoonShowcase Lite'} and old!=target:
            _pending_tabs[region.as_pointer()]=6
        area.tag_redraw()
    if _pending_tabs and not bpy.app.timers.is_registered(_select_sidebar):
        bpy.app.timers.register(_select_sidebar,first_interval=.05)

def watch_sidebar():
    if bpy.app.background:return
    unwatch_sidebar()
    for prop in ('language','use_translate_interface'):
        bpy.msgbus.subscribe_rna(key=(bpy.types.PreferencesView,prop),owner=_SIDEBAR_OWNER,
                                 args=(),notify=sync_sidebar)
    bpy.app.timers.register(sync_sidebar,first_interval=0.)

def unwatch_sidebar():
    _pending_tabs.clear()
    if bpy.app.timers.is_registered(_select_sidebar):bpy.app.timers.unregister(_select_sidebar)
    bpy.msgbus.clear_by_owner(_SIDEBAR_OWNER)
    if bpy.app.timers.is_registered(sync_sidebar):bpy.app.timers.unregister(sync_sidebar)

def redraw(self,c):
    sync_sidebar()
    if c and c.window_manager:
        for w in c.window_manager.windows:
            for a in w.screen.areas:
                if a.type in {'VIEW_3D','PROPERTIES','PREFERENCES'}:a.tag_redraw()

def draw_languages(ui,prefs):
    # Preserve saved enum values. Only the follow option is localized.
    group=ui.column()
    group.prop_enum(prefs,'language','AUTO',text=tr('跟随软件语言'),translate=False)
    group.separator(factor=.5)
    choices=group.column(align=True)
    for code,title,_ in LANGS[1:]:
        choices.prop_enum(prefs,'language',code,text=title,translate=False)

class MSF_Preferences15(bpy.types.AddonPreferences):
    bl_idname=__package__
    language:bpy.props.EnumProperty(name='Language',items=LANGS,default='AUTO',update=redraw)
    def draw(self,context):
        draw_languages(self.layout,self)

class MSF_PT_language(bpy.types.Panel):
    bl_idname='MSF_PT_language'
    bl_label='Language'
    bl_space_type='VIEW_3D'
    bl_region_type='HEADER'
    bl_ui_units_x=11
    def draw(self,c):
        addon=c.preferences.addons.get(__package__)
        if addon:draw_languages(self.layout,addon.preferences)

class Layout:
    """Small local adapter for labels, buttons and nested rows. No global UI patching."""
    __slots__=('_ui',)
    def __init__(self,ui):
        object.__setattr__(self,'_ui',ui)
    def __setattr__(self,key,value):
        setattr(self._ui,key,value)
    def __getattr__(self,key):
        if key=='context_string_set' and not hasattr(self._ui,key):return lambda *a:None
        f=getattr(self._ui,key)
        if key in ('box','row','column','split','grid_flow','column_flow'):
            return lambda *args,**kw: Layout(f(*args,**kw))
        if key in ('operator','prop','prop_search','label','popover','progress'):
            def show(*args,**kw):
                if 'text' not in kw:
                    if key=='operator' and args[0] in LABELS:kw['text']=LABELS[args[0]]
                    if key in ('prop','prop_search') and hasattr(args[0],'bl_rna'):
                        prop=args[0].bl_rna.properties.get(args[1])
                        if prop and prop.name:kw['text']=prop.name
                if 'text' in kw:
                    # Blender must not translate an already localized label a second time.
                    kw['text']=tr(kw['text'])
                    kw['translate']=False
                return f(*args,**kw)
            return show
        return f

