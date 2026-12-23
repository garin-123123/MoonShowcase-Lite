# SPDX-License-Identifier: GPL-3.0-or-later
def _used_slots(obj):
    """Skip obsolete material slots on static display meshes, not on the live source."""
    slots = obj.material_slots
    if obj.type == 'MESH' and len(slots) > 1 and obj.data.polygons and not obj.modifiers:
        from array import array
        indices = array('i', [0]) * len(obj.data.polygons)
        try:
            obj.data.polygons.foreach_get('material_index', indices)
            used = set(indices)
        except (TypeError, RuntimeError):
            used = {face.material_index for face in obj.data.polygons}
        if min(used) >= 0 and max(used) < len(slots):
            return [slots[i] for i in sorted(used)]
    return slots


def _outputs(tree, engine):
    # The editor's active node can target a different renderer. Blender's
    # resolver also handles ALL fallback and no matching output.
    target = _TARGETS.get(engine)
    if target is not None:
        output = tree.get_output_node(target)
        if output is not None:
            yield output
        return

    # Preserve the existing behavior for third-party render engines.
    for node in tree.nodes:
        if node.type in {'OUTPUT_MATERIAL', 'OUTPUT_WORLD', 'OUTPUT_LIGHT'} and node.is_active_output:
            yield node


_TARGETS = {'CYCLES': 'CYCLES', 'BLENDER_EEVEE': 'EEVEE', 'BLENDER_EEVEE_NEXT': 'EEVEE'}


def _walk(roots, engine):
    seen, found, sources, pending = set(), set(), {}, []

    def follow(node, path, port=None):
        # Group socket names can repeat. Their identifiers match the interface.
        sockets = node.inputs
        if port is not None:
            matches = [s for s in sockets if s.identifier == port.identifier]
            if matches:
                sockets = matches
        tree = node.id_data
        if tree not in sources:
            links = sources[tree] = {}
            for link in tree.links:
                if link.is_valid and not getattr(link, 'is_muted', False):
                    links.setdefault(link.to_socket, []).append(link.from_socket)
        for sock in sockets:
            pending.extend((src, path) for src in sources[tree].get(sock, ()))

    for tree in roots:
        if tree:
            for node in _outputs(tree, engine):
                follow(node, ())
    while pending:
        port, path = pending.pop()
        key = (port, path)
        if key in seen:
            continue
        seen.add(key)
        node = port.node
        if node.type == 'GROUP' and node.node_tree and not node.mute and node not in path:
            for dest in node.node_tree.nodes:
                if dest.type == 'GROUP_OUTPUT' and getattr(dest, 'is_active_output', True):
                    follow(dest, path + (node,), port)
        elif node.type == 'GROUP_INPUT' and path:
            follow(path[-1], path[:-1], port)
        else:
            if not node.mute and node.type in {'TEX_IMAGE', 'TEX_ENVIRONMENT'} and node.image:
                if node.image not in found:
                    found.add(node.image)
                    yield node.image
            follow(node, path)


