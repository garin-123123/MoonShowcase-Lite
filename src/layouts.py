# SPDX-License-Identifier: GPL-3.0-or-later
"""Stable slots in camera coordinates. No mesh or camera edits here."""
from math import ceil, sin, cos, pi, hypot
from mathutils import Vector


def order(scene, items, exchange):
    count = len(items)
    by_id = {i['id']: i for i in items}
    if set(by_id) != set(range(count)):
        raise ValueError('展示结构有变化，请从原场景重新排版')
    if 'msf_ids' in scene:
        ids = list(scene['msf_ids'])
    elif scene.get('msf_live'):
        # Old files already have stable unit indices, but no slot metadata.
        ids = list(range(count))
    else:
        ids = [i['id'] for i in sorted(items, key=lambda i: (-i['h'], -i['w'], i['name'], i['id']))]
    current = list(scene.get('msf_order', ids))
    if sorted(ids) != list(range(count)) or sorted(current) != sorted(ids):
        raise ValueError('展示结构有变化，请从原场景重新排版')
    if exchange:
        a, b = exchange
        if not (1 <= a <= count and 1 <= b <= count and a != b):
            raise ValueError('请选两个不同的有效编号')
        i, j = current.index(ids[a-1]), current.index(ids[b-1])
        current[i], current[j] = current[j], current[i]
    return ids, current, [by_id[i] for i in current]


def rows(count, mode, value, cell_x, cell_y, aspect, wave):
    value = min(count, value)
    if mode == 'rows':
        q, r = divmod(count, value)
        return [q + (j < r) for j in range(value)]
    def fit(n):
        height = ceil(count/n) + (0.44 if wave and n > 1 else 0)
        return max(n*cell_x, height*cell_y*aspect), n*ceil(count/n)-count, n
    cols = value if mode == 'cols' else min(range(1,count+1), key=fit)
    return [min(cols,count-i) for i in range(0,count,cols)]


def circles(n, pitch):
    if n == 1:
        return [(0.,0.)]
    # For large catalogs distribute items across rings rather than shrinking
    # a single circumference. Adjacent radii are at least one diagonal apart.
    layers = 1
    while n > 16 and 4*layers*(layers+1) < n:
        layers += 1
    weights = layers*(layers+1)//2
    parts = [n*j//weights for j in range(1,layers+1)]
    for j in range(n-sum(parts)):
        parts[-1-j] += 1
    step = max(pitch, max(pitch/(2*j*sin(pi/m)) for j,m in enumerate(parts,1) if m > 1))
    points = []
    for j,m in reversed(list(enumerate(parts,1))):
        for k in range(m):
            angle = (k + (0.5 if j%2 != layers%2 else 0))*2*pi/m
            points.append((j*step*sin(angle),j*step*cos(angle)))
    return points


def place(items, p, gap, aspect):
    # All destinations must fit the widest and tallest product. Switching
    # two products therefore cannot change scale or move a third one.
    w = max(i['w'] for i in items)
    h = max(i['h'] for i in items)
    count = len(items)
    dx, dy = w+gap, h+gap
    if p.style == 'RING':
        points = circles(count, hypot(w,h)+gap)
        dims = (0,0)
    else:
        wave = p.style == 'WAVE'
        sizes = rows(count, p.axis, p.lines, dx, dy, aspect, wave)
        dims = len(sizes),max(sizes)
        points = []
        top = 0.
        for j,n in enumerate(sizes):
            if j:
                top -= 1. + (.17 if wave and (sizes[j-1]-n)%2 else 0.)
            for k in range(n):
                x = k-(n-1)*.5
                y = top
                # Apply the same offset at equal x for every row, including
                # a centered short row. Avoid touching across adjacent rows.
                if wave and dims[1] > 1:
                    y += .22*sin(pi*x/2)
                elif wave:
                    x += .22*sin(pi*(j-(len(sizes)-1)*.5)/2)
                points.append((x*dx,y*dy))
    xs, ys = zip(*points)
    mx,my = (min(xs)+max(xs))/2,(min(ys)+max(ys))/2
    for item,(x,y) in zip(items,points):
        item['pos'] = Vector((x-mx,y-my,0.))
    span = max(max(xs)-min(xs)+w, (max(ys)-min(ys)+h)*aspect)
    return span,dims
