# Soft game mesh from hard parts (library): detail stays in the build, the game mesh is one soft surface, the bake carries
# the detail across. This is what makes script-built armour stop looking boxy.
#   sb = lib('soft_bake')
#   high = sb['fuse'](parts, 'Knight')                 one soft high-poly surface (normal and AO source)
#   low = sb['retopo'](high, 'Knight', faces=16000)    even, all-quad, watertight game mesh
#   then surface: uv_tools.unwrap([low, ...]) + texture_bake.bake([low, ...], high=[high], color_from=parts)
# Never for parts that bend: retopo() makes even quads that ignore joints and are too coarse for fingers and faces.
# Leave parts that must move on their own (capes) out of fuse(), and keep them as separate game meshes.
# QuadriFlow is deliberately not used: Blender 5.2 rejects voxel-remeshed meshes that pass every manifold check.
import math
import bpy, bmesh


class shown:
    """Keep objects selectable while baking: a collection hidden in the outliner makes them invalid bake sources. Restores it."""
    def __init__(self, objs):
        self.names = {c.name for o in objs for c in o.users_collection}

    def _walk(self, lc):
        yield lc
        for c in lc.children:
            yield from self._walk(c)

    def __enter__(self):
        self.hidden = [lc for lc in self._walk(bpy.context.view_layer.layer_collection)
                       if lc.name in self.names and lc.hide_viewport]
        for lc in self.hidden:
            lc.hide_viewport = False

    def __exit__(self, *a):
        for lc in self.hidden:
            lc.hide_viewport = True


def _coll(asset):
    name = '%s_Soft' % asset
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _replace(name, mesh, asset):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old)
    ob = bpy.data.objects.new(name, mesh)
    _coll(asset).objects.link(ob)
    return ob


def _evaluated(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def _soften(ob, voxel, factor, iterations):
    r = ob.modifiers.new('GM_Voxel', 'REMESH')
    r.mode = 'VOXEL'
    r.voxel_size = voxel
    r.adaptivity = 0
    if iterations:
        s = ob.modifiers.new('GM_Smooth', 'SMOOTH')
        s.factor = factor
        s.iterations = iterations
    _evaluated(ob)
    ob.data.shade_smooth()


def fuse(objs, asset, voxel=0.0034, factor=0.5, iterations=4):
    """Join parts as evaluated into one surface <asset>_High, then voxel remesh and lightly smooth. voxel in metres: finer
    than the thinnest plate, or plates melt (0.3-0.4% of height works for a 2 m character)."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new('%s_High' % asset)
    bm.to_mesh(me)
    bm.free()
    ob = _replace('%s_High' % asset, me, asset)
    _soften(ob, voxel, factor, iterations)
    return ob


def retopo(high, asset, faces=16000, factor=0.35, iterations=2, name=None):
    """Even all-quad game mesh <asset>_Low from the fused surface. Voxel size is searched to land near `faces`."""
    voxel = math.sqrt(sum(p.area for p in high.data.polygons) / max(faces, 1))
    ob = None
    for _ in range(3):
        ob = _replace(name or '%s_Low' % asset, high.data.copy(), asset)
        _soften(ob, voxel, factor, iterations)
        got = len(ob.data.polygons)
        if abs(got - faces) < faces * 0.08:
            break
        voxel *= math.sqrt(got / faces)
    ob['gm_game_mesh'], ob['gm_part'] = asset, 'Body'      # the finished mesh: handoff.py sends these, not the hard parts
    ob['gm_voxel'] = voxel
    return ob


def game_copy(part, asset, name):
    """Evaluated, world-space copy of a part kept out of fuse() (a cape): its game mesh. The original stays the colour source."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(part.evaluated_get(dg))
    me.transform(part.matrix_world)
    ob = _replace(name, me, asset)
    ob['gm_game_mesh'], ob['gm_part'] = asset, part.get('gm_part', part.name)
    ob.data.shade_smooth()
    return ob


def bake_material(asset, objs):
    """Single placeholder material on the game meshes, the target of the bake."""
    m = bpy.data.materials.get('M_%s_SoftTarget' % asset) or bpy.data.materials.new('M_%s_SoftTarget' % asset)
    m.use_nodes = True
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(m)
    return m
