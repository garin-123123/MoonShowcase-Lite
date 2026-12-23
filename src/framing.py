# SPDX-License-Identifier: GPL-3.0-or-later

"""Read-only crop checks for all renderable display copies."""
from mathutils import Vector


def _outside(ob, view, limits, world=None):
    # The native display rig and copies have no parents or constraints.
    # matrix_basis also reflects changes before the next depsgraph update.
    if world is None:
        world = ob.matrix_world if ob.parent or ob.constraints else ob.matrix_basis
    transform = view @ world
    points = [transform @ Vector(v) for v in ob.bound_box]
    uncertain = []
    for axis, (lo, hi) in enumerate(limits):
        coords = [pt[axis] for pt in points]
        if max(coords) < lo or min(coords) > hi:
            return True
        if min(coords) < lo or max(coords) > hi:
            uncertain.append((axis, lo, hi))
    if not uncertain:
        return False
    # Project real mesh vertices only when a rotated box straddles a plane.
    # A box corner in empty space should never trigger a crop warning.
    import numpy as np
    vertices = ob.data.vertices
    xyz = np.empty(len(vertices) * 3, dtype=np.float32)
    vertices.foreach_get('co', xyz)
    x, y, z = xyz.reshape(-1, 3).T
    for axis, lo, hi in uncertain:
        a, b, c, d = transform[axis]
        coord = a*x + b*y + c*z + d
        if coord.min() < lo or coord.max() > hi:
            return True
    return False


def clipped(scene, status=None):
    """Return one name per affected unit in the current orthographic frame."""
    if not scene.get('msf_live'):
        return {}
    # Camera or render settings can crop a product without any product edits.
    cam = scene.camera
    if not cam or cam.type != 'CAMERA' or cam.data.type != 'ORTHO':
        return {}
    frame = cam.data.view_frame(scene=scene)
    eps = cam.data.ortho_scale * 1e-6
    limits = [(min(p[i] for p in frame)-eps, max(p[i] for p in frame)+eps)
              for i in (0, 1)]
    limits.append((-cam.data.clip_end-eps, -cam.data.clip_start+eps))
    world = cam.matrix_world if cam.parent or cam.constraints else cam.matrix_basis
    view = world.normalized().inverted_safe()
    result = {}
    for ob in scene.objects:
        uid = ob.get('msf_unit')
        if (uid is None or uid in result or ob.hide_render or ob.type != 'MESH'
                or ob.get('msf_owner') != scene.get('msf_owner') or not ob.data.vertices):
            continue
        if _outside(ob, view, limits):
            result[uid] = ob.get('msf_label') or ob.get('msf_original') or ob.name
    return result


