# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import os
from .locale15 import tr,Display


def missing(scene):
    """Trace inputs on used materials. A disconnected image cannot affect the render."""
    from .image_deps import _used_slots,_walk
    seen=set()
    problems=[]
    for ob in scene.objects:
        if ob.type!='MESH' or ob.hide_render:continue
        for slot in _used_slots(ob):
            tree=slot.material.node_tree if slot.material else None
            if not tree or tree in seen:continue
            seen.add(tree)
            for image in _walk([tree], scene.render.engine):
                if image.source!='FILE' or image.packed_file or not image.filepath:continue
                path=bpy.path.abspath(image.filepath,library=image.library)
                if not os.path.isfile(path):
                    label=ob.get('msf_original',ob.name)+' · '+os.path.basename(path)
                    if label not in problems:problems.append(label)
    return problems


def moved(ob):
    prev=ob.get('msf_basis')
    return bool(prev and any(abs(x-y)>1e-5*max(1,abs(x))
                for x,y in zip(prev,(v for row in ob.matrix_basis for v in row))))


def external_reference(scene,owned):
    # Object.users does not include weak links such as parents, constraints
    # and another scene's active camera. Detect them before unlinking any ID.
    allowed=owned|{scene,scene.collection}
    for data,users in bpy.data.user_map(subset=list(owned)).items():
        for user in users:
            if user not in allowed and not isinstance(user,(bpy.types.Screen,bpy.types.WindowManager,bpy.types.WorkSpace)):
                return Display(tr('「{}」仍被「{}」引用，已保留').format(data.name,user.name))
    return ''


def shared_display_objects(scene):
    # Evaluate membership once per reflow. Do not cache across edits.
    owner=scene['msf_owner']
    tracked={ob for ob in scene.objects if ob.get('msf_owner')==owner}
    shared=set()
    for other in bpy.data.scenes:
        if other!=scene:
            shared.update(tracked.intersection(other.objects))

    # Count direct links, including orphan/hidden collections and scene
    # masters. Two paths to the same child do not count as two memberships.
    def collections():
        yield from bpy.data.collections
        for other in bpy.data.scenes:
            yield other.collection
    seen=set()
    for collection in collections():
        for ob in collection.objects:
            if ob not in tracked:continue
            if ob in seen:shared.add(ob)
            seen.add(ob)
    # A missing link is invalid too; preserve the original != 1 guard.
    shared.update(tracked-seen)
    return shared


def membership_check(scene, count):
    # Use Blender's own per-ID query for a few targets and a single scan for many.
    if count <= 32:
        return lambda ob: len(ob.users_scene)!=1 or len(ob.users_collection)!=1
    shared=shared_display_objects(scene)
    token=scene['msf_owner']
    valid={o for o in scene.objects if o.get('msf_owner')==token} - shared
    return lambda ob: ob not in valid


def discard_check(scene,ctx):
    if ctx.mode!='OBJECT':return '请先切回物体模式'
    if bpy.app.is_job_running('RENDER'):return '请先等待渲染结束'
    token=scene.get('msf_owner')
    if not token or not scene.moonshowcase_free.source:return '没有可清理的本版展示'
    if scene.use_fake_user or scene.users>1:return '该场景有额外引用，已保留'
    if any(w!=ctx.window and w.scene==scene for w in ctx.window_manager.windows):
        return '其他窗口正在使用这张展示图'
    if any(s!=scene and (s.moonshowcase_free.source==scene)
            for s in bpy.data.scenes):return '有其他展示或拆件引用此场景'
    if len(scene.objects)!=scene['msf_parts']+4:return '展示内容已增删，已保留'
    shared=membership_check(scene,len(scene.objects))
    for ob in scene.objects:
        if ob.get('msf_owner')!=token or shared(ob):
            return '展示中有外部或共享物体，已保留'
    if any(coll.get('msf_owner')!=token or coll.users!=1 or coll.children
           for coll in scene.collection.children):return '集合已更改或共享，已保留'
    # Original materials may be shared with the source and are never purged.
    owned={scene,scene.collection,*scene.collection.children,*scene.objects}
    if scene.world and scene.world.get('msf_owner')==token:owned.add(scene.world)
    for ob in scene.objects:
        if ob.data and ob.data.get('msf_owner')==token:owned.add(ob.data)
        owned.update(slot.material for slot in ob.material_slots
                     if slot.material and slot.material.get('msf_owner')==token)
    return external_reference(scene,owned)


def discard(scene):
    # No global orphan purge. Remove only this studio's unreferenced generated data.
    token=scene['msf_owner']
    # Full Copy copies custom properties, including the UUID. Only reclaim this
    # scene's data, never sweep unrelated orphaned IDs with a matching token.
    pools=[(bpy.data.collections,list(scene.collection.children)),
           (bpy.data.objects,list(scene.objects))]
    for pool,kind in ((bpy.data.meshes,'MESH'),(bpy.data.cameras,'CAMERA'),(bpy.data.lights,'LIGHT')):
        pools.append((pool,{o.data for o in scene.objects if o.type==kind}))
    pools.extend([(bpy.data.worlds,[scene.world] if scene.world else []),
                  (bpy.data.materials,{slot.material for o in scene.objects
                                       for slot in o.material_slots if slot.material})])
    if not scene.get('msf_live'):
        # Only a failed build with a fresh UUID can leave unlinked intermediate data.
        pools=[(pool,list(pool)) for pool,_ in pools]
    bpy.data.scenes.remove(scene)
    for pool,candidates in pools:
        # Resolve each dependency tier only AFTER its owners are gone. Never
        # remove a referenced ID or infer ownership from the UUID alone.
        unused=[data for data in candidates if not data.library
                and data.get('msf_owner')==token and data.users==0]
        if len(unused)>32 and hasattr(bpy.data,'batch_remove'):
            bpy.data.batch_remove(ids=unused)
        else:
            for data in unused:pool.remove(data,do_unlink=True)
