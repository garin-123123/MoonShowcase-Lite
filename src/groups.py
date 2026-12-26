# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve visible mesh units without editing hierarchies or joining data."""
from collections import defaultdict


def roots(objects):
    groups = defaultdict(list)
    for obj in objects:
        top = obj
        while top.parent:
            top = top.parent
        groups[top].append(obj)
    return [(key.name, members) for key,members in groups.items()]


def collections(ctx, objects, auto):
    # Peel a single organizational wrapper, e.g. Scene > Food > Pizza.
    node = ctx.view_layer.layer_collection
    visible = set(objects)
    while True:
        split = []
        for child in node.children:
            if child.exclude or not child.is_visible:
                continue
            members = visible.intersection(child.collection.all_objects)
            if members:
                split.append((child,members))
        if len(split)!=1 or split[0][1]!=visible:
            break
        if not any(c.is_visible and not c.exclude and visible.intersection(c.collection.all_objects)
                   for c in split[0][0].children):
            if auto:
                return None
            break
        node=split[0][0]
    if not split:
        return None
    # Prefer the first visible branch for multiply linked data.
    assigned=set()
    result=[]
    for child,found in split:
        members=sorted(found-assigned,key=lambda o:o.name)
        if members:
            result.append((child.name,members))
            assigned.update(members)
    result.extend(roots([o for o in objects if o not in assigned]))
    return result


def filtered_message(names):
    from .locale15 import Display,tr
    return Display(tr('已排除渲染或相机不可见的网格')+' × '+str(len(names))+' · '+
                   '、'.join(names[:4])+(' …' if len(names)>4 else ''))


def excluded(ob):
    # 切割体必须留给修改器求值。这里只改排版清单，不碰源网格和集合。
    return ob.hide_render or not ob.visible_camera


def plan(ctx,filter_selected=True,*,settings=None,filtered=None):
    p=settings if settings is not None else ctx.scene.moonshowcase_free
    objects=sorted((o for o in ctx.visible_objects if o.type=='MESH'), key=lambda o:o.name)
    if not p.include_hidden_meshes:
        if filtered is not None:
            filtered.extend(o.name for o in objects if excluded(o))
        objects=[o for o in objects if not excluded(o)]
    groups=None
    if p.grouping in {'AUTO','COLLECTION'}:
        groups=collections(ctx,objects,p.grouping=='AUTO')
    if groups:
        rule='按集合'
    elif p.grouping=='PART':
        groups=[(o.name,[o]) for o in objects]
        rule='按零件'
    else:
        groups=roots(objects)
        rule='按父级' if len(groups)<len(objects) else '独立物体'
    if filter_selected and p.subset:
        selection=set(ctx.selected_objects)
        groups=[(name,members) for name,members in groups if not selection.isdisjoint(members)]
    return groups,rule
