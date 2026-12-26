# SPDX-License-Identifier: GPL-3.0-or-later
"""Preflight and temporary single-image output settings."""
from .limits import MAX_ITEMS
from .locale15 import tr,Display
import bpy
from contextlib import contextmanager
from hashlib import sha256
from typing import NamedTuple


def format_check(scene):
    # 画幅按钮记录用户的选择。相机插件可能在下一次依赖图更新才写回分辨率，
    # 所以不能只查切换按钮的那一刻。
    if not scene.get('msf_live'):
        return '', ''
    from .frame import SIZES
    p=scene.moonshowcase_free
    r=scene.render
    w,h=SIZES[p.ratio]
    x,y,scale=r.resolution_x,r.resolution_y,r.resolution_percentage
    if x*h==y*w:
        return '', ''
    def pixels(a,b):
        return f'{max(1,a*scale//100)} × {max(1,b*scale//100)}'
    message=Display(tr('画幅不符，预期')+' '+pixels(w,h)+' · '+tr('实际输出')+' '+pixels(x,y))
    # 仅认可这张展示和这组数值。文件选择器打开期间，第三方仍能修改尺寸。
    key=f'{scene.session_uid}/{p.ratio}/{x}/{y}/{scale}'
    return message,key


def frame_warning(scene):
    if scene.render.use_border:
        return '原展示启用了局部渲染，请关闭渲染边框后再出图'
    return ''


def _panel(scene):
    found=[o for o in scene.objects if o.get('msf_role6')=='panel']
    if len(found)==1 and scene.get('msf_owner') and found[0].get('msf_owner')==scene['msf_owner']:
        return found[0]


def background_check(scene):
    """An optional key is valid only for the explicit single-image choice."""
    if not scene.get('msf_live'):return '', ''
    panel=_panel(scene)
    if panel is None:return '背景板缺失或重复，请检查展示场景', ''
    back=scene.moonshowcase_free.back
    r=scene.render
    if back=='clear':
        if not r.film_transparent or not panel.hide_render:
            return '透明背景与渲染设置不一致，请恢复月展背景', ''
        return '', ''
    reason=_reason(panel,_render_members(scene),r.engine=='CYCLES')
    if reason and not panel.hide_render:return '背景板'+reason+'，请检查展示场景', ''
    if not reason and not r.film_transparent:return '', ''
    if panel.hide_render:
        result='透明' if r.film_transparent else '环境底色'
        message='背景板已关闭渲染，成品将使用'+result+'，与所选底色不同'
    else:message='已开启透明胶片，与所选底色设置不同'
    state=(scene.session_uid,scene['msf_owner'],panel.session_uid,back,
           panel.hide_render,r.film_transparent,r.engine,reason)
    return message,sha256(repr(state).encode('utf8')).hexdigest()


def single_warning(scene,approved=''):
    warning=frame_warning(scene)
    if warning:return warning
    message,key=background_check(scene)
    if approved:
        if key!=approved:return '背景状态已变化，请重新确认导出'
        return ''
    return message


@contextmanager
def png_output(render, path, transparent):
    image = render.image_settings
    # Setting a media type or format can silently reset dependent fields.
    # Restore parents first, and only write properties that actually changed.
    fields = ('media_type', 'file_format', 'color_mode', 'color_depth',
              'exr_codec', 'use_preview', 'views_format', 'quality', 'compression')
    # Older image settings expose file_format without a media_type selector.
    saved = [(image, k, getattr(image, k)) for k in fields if hasattr(image, k)]
    saved.extend((render, k, getattr(render, k)) for k in ('filepath', 'use_stamp_filename'))
    try:
        render.filepath = path
        render.use_stamp_filename = False
        if getattr(image, 'media_type', 'IMAGE') != 'IMAGE':
            image.media_type = 'IMAGE'
        if image.file_format != 'PNG':
            image.file_format = 'PNG'
        if transparent:
            image.color_mode = 'RGBA'
        yield
    finally:
        failures = []
        for obj, key, value in saved:
            try:
                if getattr(obj, key) != value:
                    setattr(obj, key, value)
            except Exception:
                failures.append(key)
        for obj, key, value in saved:
            if key not in failures and getattr(obj, key) != value:
                failures.append(key)
        if failures:
            raise RuntimeError(tr('未发布图片，请检查未恢复的输出设置')+' · '+', '.join(failures))


def _render_members(scene):
    # Hiding in the viewport (H, eye or monitor) does not hide a render.
    # Any enabled layer and any open collection path are enough.
    members = set()
    pending = [layer.layer_collection for layer in scene.view_layers if layer.use]
    while pending:
        branch = pending.pop()
        if (branch.exclude or branch.collection.hide_render or branch.holdout
                or branch.indirect_only):
            continue
        members.update(branch.collection.objects)
        pending.extend(branch.children)
    return members


def _reason(ob, members, cycles):
    if ob.hide_render:
        return '已关闭渲染'
    if ob not in members:
        return '集合或视图层不参与成图'
    if ob.type != 'MESH' or not ob.data or not ob.data.polygons:
        return '原网格缺少可渲染面'
    if ob.is_holdout or (cycles and (not ob.visible_camera or ob.is_shadow_catcher)):
        return '相机不可见或仅保留投影'
    return ''


class ItemWarning(str):
    """Keep a raw string for existing consumers and separate fields for redraw."""
    def __new__(cls, label, reason, name):
        item=str.__new__(cls, f'{label} · {reason} · {name}')
        item.label,item.reason,item.name=label,reason,name
        return item


def visibility(scene):
    # Cheap panel check only. Do not build the intersection BVH on redraw.
    if not scene.get('msf_live'):return [],[]
    owner = scene.get('msf_owner')
    total, parts = scene.get('msf_total'), scene.get('msf_parts')
    members = _render_members(scene)
    cycles = scene.render.engine == 'CYCLES'
    records, lines, units = [], [], set()
    for ob in scene.objects:
        if ob.get('msf_owner') != owner or 'msf_unit' not in ob:
            continue
        uid = ob.get('msf_unit')
        valid = type(uid) is int and 0 <= uid < MAX_ITEMS
        if valid:
            units.add(uid)
        reason = _reason(ob, members, cycles) if valid else '展品编号异常'
        records.append((ob.session_uid, uid if valid else -1, reason))
        if reason:
            label = f'{uid+1:02} 号' if valid else '未编号'
            name = str(ob.get('msf_original') or ob.name)
            lines.append(ItemWarning(label,reason,name))
    if type(total) is not int or not 1 <= total <= MAX_ITEMS or type(parts) is not int:
        lines.insert(0, '展示清单信息异常，请检查成图内容')
    else:
        expected = set(range(total))
        if expected != units or parts != len(records):
            missing = sorted(expected - units)
            if missing:
                ids = '、'.join(f'{i+1:02}' for i in missing[:5])
                lines.insert(0, '缺少 ' + ids + (' 等' if len(missing)>5 else '') + ' 号展品')
            lines.insert(0, f'原有 {total} 件 {parts} 个零件，现有 {len(units)} 件 {len(records)} 个零件')
    return lines, records



import os, shutil, stat, struct
from pathlib import Path
from tempfile import TemporaryDirectory
from . import pngclean

class Target:
    """Remember identities at file confirmation, before making the render copy."""
    def __init__(self, dest, scene):
        self.path = Path(os.path.abspath(dest))
        self.folder = self.path.parent
        self.folder.mkdir(parents=True, exist_ok=True)
        self.identity = self.folder.stat()
        try:
            self.before = self.path.lstat()
        except FileNotFoundError:
            self.before = None
        if self.before and not stat.S_ISREG(self.before.st_mode):
            raise ValueError('请选择普通 PNG 文件，不能替换目录或链接')
        r = scene.render
        self.transparent = r.film_transparent
        self.size = tuple(max(1, n * r.resolution_percentage // 100)
                          for n in (r.resolution_x, r.resolution_y))

    def check_folder(self):
        if not os.path.samestat(self.identity, self.folder.stat()):
            raise OSError('输出目录在渲染时已变化，请重新导出')

    def publish(self, image):
        self.check_folder()
        with TemporaryDirectory(dir=self.folder, prefix='.moon-', ignore_cleanup_errors=True) as tmp:
            staged = Path(tmp) / 'out.png'
            shutil.copyfile(image, staged)
            pngclean.strip_path(staged)
            with staged.open('rb') as f:
                header = f.read(26)
            if struct.unpack('>II', header[16:24]) != self.size:
                raise ValueError('成品尺寸与原取景不符，未发布图片')
            if self.transparent and header[25:] != b'\x06':
                raise ValueError('PNG 缺少透明通道，未发布图片')
            self.check_folder()
            if self.before is None:
                try:
                    if os.name == 'nt':
                        os.rename(staged, self.path)
                    else:
                        os.link(staged, self.path)
                except FileExistsError:
                    raise OSError('渲染期间出现同名文件，未覆盖，请另存') from None
            else:
                now = self.path.lstat()
                if (not os.path.samestat(self.before, now) or self.before.st_size != now.st_size
                        or self.before.st_mtime_ns != now.st_mtime_ns):
                    raise OSError('同名文件在渲染时已变化，请另存图片')
                os.replace(staged, self.path)


