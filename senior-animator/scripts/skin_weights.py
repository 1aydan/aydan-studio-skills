# Skin weights and pose tests (library). Parts of the model -> one skinned mesh <Name> on <Name>_SK (skeleton_builder.py).
#   sw = {'__file__': p := os.path.join(SKILL, 'scripts', 'skin_weights.py')}; exec(open(p, encoding='utf-8').read(), sw)
#   sw['skin_rigid'](NAME, {'Hat*': 'hat', ...})     every part 100% on one bone (toys, robots, armour)
#   sw['skin_auto'](NAME)                            one soft closed mesh, Blender's heat weights
#   sw['skin_parts'](NAME, RULES)                    rules per part, for clothed and organic characters:
#       RULES = {'Helmet': 'head',                               a bone name = rigid
#                'Body': {'arm': arm, 'face': face, '*': body},  regions = vertex groups region_<name> on the modeler's part
#                'Sleeve*': arm}                                 fn(points in metres) -> {bone: weights}; clothes use the rule of
#                                                                the skin below them, so nothing pokes through
#     building blocks for rules: spine(), shoulders(), chain(), hand(), stops(), falloff(), blend(), step(), two_sided(), nearest()
#     whole tables: body_rules() (regions or part names), owner_rules() (the handoff's `rigid` in words), extra_rules() (ears, cloth, visor)
#   sw['check'](NAME, budget=110)                    every point has a bone, sums, at most 4 bones a point, budget
#   sw['pose_sheet'](NAME, png)                      TEST_POSES from front, back, side and below + how far edges stretch
#   sw['make_lod'](MESH, 0.5, gone_bones)            simpler copy, weights of stripped bones moved to the bone above
import bpy, bmesh, os, re, math, fnmatch
import numpy as np
from mathutils import Vector, Matrix, Euler

V = Vector
MOST = 4                                                   # bones for each point: what engines read by default
try:                                   # libraries are exec'd with {'__file__': path} (SKILL.md "Running scripts")
    _here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    raise RuntimeError("exec this library with g = {'__file__': path_to_this_file}")


def _lib(name):
    """Load a sibling library into a fresh namespace."""
    p = os.path.join(_here, name + '.py')
    g = {'__file__': p}
    exec(open(p, encoding='utf-8').read(), g)
    return g


_sk = _lib('skeleton_builder')
_coll, side_name, RIG_PREFIXES, armature_of = (_sk[k] for k in ('_coll', 'side_name', 'RIG_PREFIXES', 'armature_of'))
# the vertex groups region_<name> of a one-piece body, the same list as in senior-modeler scripts/handoff.py; the rest is trunk
REGIONS = ('arm', 'hand', 'leg', 'foot', 'head')


def _parts(asset):
    return [o for o in bpy.data.objects if o.get('gm_asset') == asset and o.type == 'MESH'
            and not o.get('gm_collision') and not o.get('gm_cutter')]


# ---------------------------------------------------------------- rules: {bone: weight for each point}
def step(a, b, x):
    """0 at a, 1 at b, soft in between (a may be larger than b)."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def scale(mix, f):
    return {b: w * f for b, w in mix.items()}


def add(*mixes):
    out = {}
    for m in mixes:
        for b, w in m.items():
            out[b] = out.get(b, 0) + w
    return out


def blend(a, b, f):
    """Rule result a where f is 0, b where f is 1. A bone name stands for all of that bone."""
    full = lambda m: {m: np.ones(len(f))} if isinstance(m, str) else m
    return add(scale(full(a), 1 - f), scale(full(b), f))


def stops(x, rows):
    """Soft change from bone to bone along x. rows: [(place, {bone: share}), ...] in rising order. For trunk and neck: x = height."""
    at = [r[0] for r in rows]
    out = {}
    for i, (_, mix) in enumerate(rows):
        w = np.interp(x, at, np.eye(len(rows))[i])
        for bone, share in mix.items():
            out[bone] = out.get(bone, 0) + w * share
    return out


def falloff(p, centre, inner, outer):
    """1 within `inner` metres of a point, 0 beyond `outer`."""
    return step(outer, inner, np.linalg.norm(p - np.asarray(centre, float), axis=1))


def along(p, a, b):
    """How far along the line a -> b each point is, 0 to 1 (goes on past both ends)."""
    d = np.asarray(b, float) - np.asarray(a, float)
    return (p - np.asarray(a, float)) @ d / (d @ d)


def to_line(p, line):
    """Distance to a line of points, and how far along it the nearest place is, in metres."""
    best, at, start = np.full(len(p), np.inf), np.zeros(len(p)), 0.0
    for a, b in zip(line, line[1:]):
        size = np.linalg.norm(b - a)
        t = np.clip((p - a) @ (b - a) / size, 0, size)
        far = np.linalg.norm(p - a - np.outer(t, (b - a) / size), axis=1)
        near = far < best
        best, at = np.where(near, far, best), np.where(near, start + t, at)
        start += size
    return best, at


def chain(p, joints, bones, width, names=()):
    """Tube along joints[0], joints[1], ... with bones[i] between joints i and i+1 (the last joint can be the tip). At each
    inner joint the change lies on the plane that halves the bend, `width` metres to each side: about the reach of the
    outer two of three rings. names: all bone names, so twist bones that exist take their share."""
    J = [np.asarray(j, float) for j in joints]
    ways = [(b - a) / np.linalg.norm(b - a) for a, b in zip(J, J[1:])]
    out = None
    for i, b in enumerate(bones):
        mix = _twisted(b, along(p, J[i], J[i + 1]), names)
        if out is None:
            out = mix
            continue
        cut = ways[i - 1] + ways[i]
        w = width[i - 1] if isinstance(width, (tuple, list)) else width
        out = blend(out, mix, step(-w, w, (p - J[i]) @ (cut / np.linalg.norm(cut))))
    return out


def _twisted(bone, t, names):
    """Shares of a limb bone and its twist bones. Twist 01 sits at the body end of upper limbs and at the far end of lower ones."""
    base = next((k for k in ('upperarm', 'lowerarm', 'thigh', 'calf') if k in bone), None)
    tw = [n for k in (1, 2) if base and (n := bone.replace(base, '%s_twist_%02d' % (base, k))) in names]
    if not tw:
        return {bone: np.ones(len(t))}
    row = [{n: 1} for n in tw] + [{bone: 1}]
    at = (0.10, 0.50, 0.85) if len(tw) == 2 else (0.15, 0.75)
    if base in ('lowerarm', 'calf'):
        row, at = row[::-1], [1 - a for a in at[::-1]]
    return stops(t, list(zip(at, row)))


def hand(p, lm, side_bone, names):
    """Fingers and palm of the left hand. lm: landmarks with fingers. side_bone('hand') -> bone name of that side.
    The palm gives a little with the finger behind it when the skeleton has metacarpals."""
    n, far, at, lines, fs = len(p), [], [], [], []
    for f in ('index', 'middle', 'ring', 'pinky', 'thumb'):
        line = [np.array(lm[k], float) for k in (f + '_1', f + '_2', f + '_3', f + '_tip') if k in lm]
        if len(line) > 1:
            d, t = to_line(p, line)
            # places behind the first joint count as negative, so the palm can start there
            back = along(p, line[0], line[1]) * np.linalg.norm(line[1] - line[0])
            far, at, lines, fs = far + [d], at + [np.where(back < 0, back, t)], lines + [line], fs + [f]
    palm = {side_bone('hand'): np.ones(n)}
    if not fs:
        return palm
    far = np.array(far)
    thin = float(np.median(far.min(0)))
    own = (far + 0.2 * thin) ** -9.0
    own /= own.sum(0)
    meta = [(i, m) for i, f in enumerate(fs) if (m := side_bone(f + '_metacarpal')) in names]
    if meta:
        w = np.array(lm['wrist'], float)
        reach = np.linalg.norm(lines[0][0] - w)
        give = step(0.35 * reach, reach, np.linalg.norm(p - w, axis=1)) * 0.55
        four = np.array([(far[i] + 0.4 * thin) ** -4.0 for i, _ in meta])
        four /= four.sum(0)
        palm = add(scale(palm, 1 - give), {m: give * four[k] for k, (_, m) in enumerate(meta)})
    out = {}
    for i, f in enumerate(fs):
        size = [np.linalg.norm(b - a) for a, b in zip(lines[i], lines[i][1:])]
        w = 0.35 * min(size)
        joint = np.cumsum(size)
        t = at[i]
        finger, before = {}, np.ones(n)
        for k in range(len(size)):
            nxt = step(joint[k] - w, joint[k] + w, t) if k < len(size) - 1 else np.zeros(n)
            finger[side_bone('%s_%02d' % (f, k + 1))] = before * (1 - nxt)
            before = before * nxt
        out = add(out, scale(blend(palm, finger, step(-0.2 * size[0], 0.5 * size[0], t)), own[i]))
    return out


def nearest(p, armature, skip=(), width=0.25):
    """Rough start for any body: each point goes to the nearest bones, softly. Smooth it (skin_parts smooth=...), then look."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    u = arm.get('unit', 1.0)
    far, names = [], []
    for b in arm.data.bones:
        if not b.use_deform or b.name.startswith(RIG_PREFIXES + ('ik_',)) or b.parent is None or any(fnmatch.fnmatchcase(b.name, k) for k in skip):
            continue
        kids = [c for c in b.children if '_twist_' not in c.name and not c.name.startswith('ik_')]
        end = kids[0].head_local if len(kids) == 1 else b.tail_local
        far.append(to_line(p, [np.array(b.head_local) / u, np.array(end) / u])[0])
        names.append(b.name)
    far = np.array(far)
    w = (far + 1e-4) ** (-1.0 / width)
    w /= w.sum(0)
    return {n: w[i] for i, n in enumerate(names)}


def swap(name):
    """The same bone on the other side: L_hand <-> R_hand, hand_l <-> hand_r."""
    if name[:2] in ('L_', 'R_'):
        return 'RL'['LR'.index(name[0])] + name[1:]
    return name[:-1] + 'rl'['lr'.index(name[-1])] if name[-2:] in ('_l', '_r') else name


def mirrored(rule, other=None):
    """A rule written for the left side (+X), made good for both. Points on the middle line get the mean of both sides.
    other: a rule of its own for the right side, for points already mirrored to +X and with the left bone names."""
    def both(p):
        right, mid = p[:, 0] < -1e-6, np.abs(p[:, 0]) <= 1e-6
        q = p * np.where(right[:, None], [-1.0, 1, 1], [1.0, 1, 1])
        mix = rule(q)
        if other is not None:
            alt = other(q)
            mix = {b: np.where(right, np.broadcast_to(alt.get(b, 0.0), len(p)), np.broadcast_to(mix.get(b, 0.0), len(p))) for b in {**mix, **alt}}
        out = {}
        for b, w in mix.items():
            w = np.broadcast_to(w, len(p)).astype(float)
            o = swap(b)
            if o == b:
                out[b] = out.get(b, 0) + w
                continue
            out[b] = out.get(b, 0) + np.where(right, 0, w) * np.where(mid, 0.5, 1)
            out[o] = out.get(o, 0) + np.where(right, w, 0) + np.where(mid, 0.5 * w, 0)
        return out
    return both


def two_sided(make, lm):
    """make(landmarks) -> rule for the left side. The right side gets its own when the handoff has landmarks ending in _r."""
    right = _sk['right_landmarks'](lm)
    return mirrored(make(lm), None if right == dict(lm) else make(right))


def spine(p, armature):
    """Trunk and neck: every bone from the pelvis to the head takes its share along the line between the two."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    u, B = arm.get('unit', 1.0), arm.data.bones
    trunk, neck = _trunk(arm)
    at = {n: np.array(B[n].head_local) / u for n in ['pelvis'] + trunk + neck}
    a, d = at['pelvis'], at['head'] - at['pelvis']
    d = d / np.linalg.norm(d)
    rows, last = [], -1e9
    for t, n in sorted(((q - a) @ d, n) for n, q in at.items()):
        last = max(t, last + 1e-5)
        rows.append((last, {n: 1}))
    return stops((p - a) @ d, rows)


def shoulders(p, mix, lm, bone, share=0.85):
    """Gives the skin between neck and shoulder joint (left side) its part of the clavicle, so a raised arm or a shrug moves it."""
    if bone is None:
        return mix
    a, b = (np.array(lm[k], float) for k in ('clavicle', 'shoulder'))
    size, t = np.linalg.norm(b - a), along(p, a, b)
    dz = (p[:, 2] - (a + (b - a) * np.clip(t, 0, 1)[:, None])[:, 2]) / size
    return blend(mix, bone, step(0.05, 0.9, t) * step(-1.1, -0.1, dz) * step(1.3, 0.6, dz) * share)


def _words(name):
    return [w.lower() for w in re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', name).split('_') if w]


NAMED = {'arm': ('arm', 'upperarm', 'forearm', 'lowerarm'), 'hand': ('hand', 'fingers'), 'leg': ('leg', 'thigh', 'shin', 'calf'), 'foot': ('foot', 'toes'),
         'head': ('head',), '*': ('torso', 'trunk', 'chest', 'belly', 'pelvis', 'hips', 'neck')}


def body_rules(asset, table, clothes=None):
    """{part: rule} for the skin and the clothes. table: a rule for each of REGIONS and '*' (the trunk). A one-piece body is told apart by its
    vertex groups region_<name>, a body in pieces by the names of the pieces (Arm_L, Hand_L, Leg_L, Foot_L, Head, Torso).
    clothes: {part pattern: region or 'trunk'} from the handoff. Parts it does not know are left out, skin_parts() names them.
    Second value: regions a one-piece body does not have (their skin follows the next one: hand -> arm, foot -> leg)."""
    rules, lost = {}, {}
    for o in _parts(asset):
        n = o.get('gm_part', o.name)
        on = next((r for pat, r in (clothes or {}).items() if fnmatch.fnmatch(n, pat)), None)
        have = {g.name[7:] for g in o.vertex_groups if g.name.startswith('region_')}
        if on:
            if on not in REGIONS + ('trunk',):
                raise ValueError("clothes: '%s' for %s is none of %s" % (on, n, REGIONS + ('trunk',)))
            rules[n] = table['*' if on == 'trunk' else on]
        elif have:
            strange = sorted(have - set(table))
            if strange:
                raise ValueError('%s has regions without a rule: %s (known: %s). Add them to the table' % (n, strange, ', '.join(table)))
            rules[n] = {r: table[r] for r in table if r in have or r == '*'}
            if missing := [r for r in REGIONS if r not in have]:
                lost[n] = missing
        else:
            r = next((r for r, words in NAMED.items() if _words(n)[0] in words), None)
            if r and _words(n)[1:] in ([], ['l'], ['r']):
                rules[n] = table[r]
    return rules, lost


def owner_rules(asset, rigid, names):
    """{part: bone} from the handoff's `rigid` list, whose values are bone names or words ('left forearm', 'brow of its side'). The side comes
    from the words, the part's name or its place. Words it does not understand are an error, never a guess."""
    out, bad = {}, []
    for o in _parts(asset):
        n = o.get('gm_part', o.name)
        text = next((b for pat, b in (rigid or {}).items() if fnmatch.fnmatch(n, pat)), None)
        if text is None:
            continue
        x = sum((o.matrix_world @ V(c)).x for c in o.bound_box) / 8
        side = _words(n)[-1].upper() if _words(n)[-1] in ('l', 'r') else 'L' if x > 0 else 'R'
        out[n] = _sk['owner'](text, names, side)
        if out[n] is None:
            bad.append("%s: '%s'" % (n, text))
    if bad:
        raise ValueError('rigid: no bone for %s. Write a bone name into skeleton.py RIGID; there are %s' % (bad, sorted(names)))
    return out


def extra_rules(extra, names, joint=0.2):
    """Rules for the bones of skeleton_builder extra_rows(): each part changes from bone to bone along its points."""
    out = {}
    for pat, r in extra.items():
        if len(r['bones']) == 1 and not r['sided']:
            out[pat] = r['bones'][0]
            continue
        P = r['points']
        wide = joint * min(np.linalg.norm(np.subtract(b, a)) for a, b in zip(P, P[1:]))
        rule = lambda p, P=P, r=r, wide=wide: chain(p, P, r['bones'], wide, names)
        out[pat] = mirrored(rule) if r['sided'] else rule
    return out


def limit(mix, n, most=MOST):
    """At most `most` bones for each point, sum 1."""
    names = sorted(mix)
    m = np.stack([np.broadcast_to(mix[b], n) for b in names], 1).astype(float)
    m[m < 0.004] = 0
    if m.shape[1] > most:
        np.put_along_axis(m, np.argsort(-m, axis=1)[:, most:], 0, 1)
    size = m.sum(1)
    if n and size.min() <= 0:
        raise ValueError('%d points get no bone from their rule' % (size <= 0).sum())
    m /= size[:, None]
    return {b: m[:, i] for i, b in enumerate(names) if n and m[:, i].max() > 0}


def _read(ob, names=None):
    """(weights as points x groups, group names) of an object."""
    names = names or [g.name for g in ob.vertex_groups]
    m = np.zeros((len(ob.data.vertices), len(names)))
    for v in ob.data.vertices:
        for g in v.groups:
            if g.group < len(names):
                m[v.index, g.group] = g.weight
    return m, names


def _write(ob, mix):
    ob.vertex_groups.clear()
    for b, w in mix.items():
        g = ob.vertex_groups.new(name=b)
        for i in np.nonzero(w)[0]:
            g.add([int(i)], float(w[i]), 'REPLACE')


def tidy(ob, most=MOST):
    """Existing weights: small ones go away, at most `most` bones a point, sum 1."""
    ob = bpy.data.objects[ob] if isinstance(ob, str) else ob
    m, names = _read(ob)
    _write(ob, limit({n: m[:, i] for i, n in enumerate(names)}, len(m), most))


def _smooth(mix, edges, n, rounds):
    """Softens weights along the edges of the mesh, so rings next to each other change evenly."""
    names = sorted(mix)
    m = np.stack([np.broadcast_to(mix[b], n) for b in names], 1).astype(float)
    count = np.maximum(np.bincount(edges.ravel(), minlength=n), 1)[:, None]
    for _ in range(rounds):
        s = np.zeros_like(m)
        np.add.at(s, edges[:, 0], m[edges[:, 1]])
        np.add.at(s, edges[:, 1], m[edges[:, 0]])
        m = 0.5 * m + 0.5 * np.where(count > 0, s / count, m)
    return {b: m[:, i] for i, b in enumerate(names)}


# ---------------------------------------------------------------- skinning
def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.dot(ab), 1e-12)))
    return (a + ab * t - p).length


def nearest_bone(arm_ob, point, skip=()):
    bs = [b for b in arm_ob.data.bones if b.use_deform and not b.name.startswith('ik_') and '_twist_' not in b.name and b.name not in skip]
    mw = arm_ob.matrix_world
    return min(bs, key=lambda b: _seg_dist(point, mw @ b.head_local, mw @ b.tail_local)).name


def part_map(asset, rules=None, arm=None, skip=()):
    """{part object name: bone}: fnmatch rules on the PART name (without the asset prefix) first, else the nearest
    deform bone to the part's centre (never one of `skip`). Print it, sanity-check it, then pass it to skin_rigid."""
    arm = arm or armature_of(asset)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    unit = arm.get('unit', 1.0)
    out = {}
    for o in _parts(asset):
        pn = o.get('gm_part', o.name)
        bone = next((b for pat, b in (rules or {}).items() if fnmatch.fnmatch(pn, pat)), None)
        if bone is None:
            ev = o.evaluated_get(dg)
            c = sum((ev.matrix_world @ V(x) for x in ev.bound_box), V()) / 8
            bone = nearest_bone(arm, c * unit, skip)
        out[o.name] = bone
    return out


def _joined_copy(asset, name, groups, smooth=None):
    """World-baked evaluated copies of the parts, each with its weights, joined into <Name>.
    groups: {part object: bone name | {bone: weights} rule | {region: rule}}."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    coll = _coll('%s_Rig' % asset)
    baked = bpy.data.materials.get('M_%s' % asset)
    copies = []
    for o in [o for o in bpy.data.objects if o.name.startswith('%s_tmp_' % name)]:      # left over from a run that stopped
        bpy.data.objects.remove(o)
    for o in _parts(asset):
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world)
        bm = bmesh.new()                                   # n-gons block tangent export (normal maps) in FBX
        bm.from_mesh(me)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons, quad_method='BEAUTY', ngon_method='BEAUTY')
            bm.to_mesh(me)
        bm.free()
        c = bpy.data.objects.new('%s_tmp_%s' % (name, o.name), me)
        coll.objects.link(c)
        g = groups.get(o.name)
        if isinstance(g, str):
            vg = c.vertex_groups.new(name=g)
            vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
        elif g is not None:
            _write(c, _ruled(o, c, g, (smooth or {}).get(o.name, 0)))
        copies.append(c)
    if not copies:
        raise RuntimeError('no parts tagged gm_asset=%s in this file (load_parts() first?)' % asset)
    old = bpy.data.objects.get(name)                       # only now: a rule that fails must not cost the old skin
    if old is not None:
        me = old.data
        bpy.data.objects.remove(old)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    with bpy.context.temp_override(active_object=copies[0], object=copies[0], selected_objects=copies,
                                   selected_editable_objects=copies):
        bpy.ops.object.join()
    ob = copies[0]
    ob.name = ob.data.name = name
    if baked is not None:                                        # one engine material (the baked texture set)
        ob.data.materials.clear()
        ob.data.materials.append(baked)
        for p in ob.data.polygons:
            p.material_index = 0
    ob['gm_skin_of'] = asset
    _sk['drop_old']()
    return ob


def _ruled(source, copy, rule, rounds):
    """Weights of one part from its rule. Regions blend where their vertex groups overlap; '*' takes what is left."""
    me = copy.data
    n = len(me.vertices)
    p = np.empty(n * 3, 'f')
    me.vertices.foreach_get('co', p)
    p = p.reshape(-1, 3).astype(float)
    if isinstance(rule, dict):
        m, names = _read(copy, [g.name for g in source.vertex_groups])
        share = {r: m[:, names.index('region_' + r)] if 'region_' + r in names else None for r in rule if r != '*'}
        gone = [r for r, w in share.items() if w is None]
        if gone:
            raise RuntimeError('%s has no vertex group %s' % (source.name, ['region_' + r for r in gone]))
        left = 1 - np.clip(sum(share.values(), np.zeros(n)), 0, 1)
        if '*' in rule:
            share['*'] = left
        elif left.max() > 0.5:
            raise RuntimeError("%s: %d points in no region (add a '*' rule)" % (source.name, (left > 0.5).sum()))
        mix = {}
        for r, w in share.items():
            on = w > 0
            if on.any():
                part = {rule[r]: np.ones(on.sum())} if isinstance(rule[r], str) else rule[r](p[on])
                for b, x in part.items():
                    mix.setdefault(b, np.zeros(n))[on] += x * w[on]
    else:
        mix = rule(p)
    if rounds:
        e = np.empty(len(me.edges) * 2, 'i')
        me.edges.foreach_get('vertices', e)
        mix = _smooth(mix, e.reshape(-1, 2), n, rounds)
    return limit(mix, n)


def _bind(ob, arm):
    unit = arm.get('unit', 1.0)
    if unit != 1.0:
        ob.data.transform(Matrix.Scale(unit, 4))
    md = ob.modifiers.get('Armature') or ob.modifiers.new('Armature', 'ARMATURE')
    md.object = arm
    ob.parent = arm
    ob.matrix_parent_inverse = arm.matrix_world.inverted()


def _hide_parts(asset, hide=True):
    """Source parts stay editable but hidden once the skinned mesh exists; tagged so model_export still finds them."""
    for o in _parts(asset):
        o.hide_set(hide)
        o.hide_render = hide
        o['gm_skin_hidden'] = hide


def skin_rigid(asset, rules=None, mesh_name=None):
    """Rigid skin: every part's vertices 100% on one bone (wooden toys, robots, armour). Source parts stay as the
    editable model (hidden); re-run after model changes."""
    arm = armature_of(asset)
    pm = part_map(asset, rules, arm)
    ob = _joined_copy(asset, mesh_name or asset, pm)
    _bind(ob, arm)
    _hide_parts(asset)
    return dict(mesh=ob.name, parts=len(pm), bones_used=sorted(set(pm.values())), map=pm)


def skin_auto(asset, mesh_name=None):
    """Soft skin: automatic (bone heat) weights on the joined mesh. Check the pose test - heat weighting fails on
    non-manifold or intersecting parts; use skin_parts() for those characters. Blender says nothing when it fails: `failed` does."""
    arm = armature_of(asset)
    ob = _joined_copy(asset, mesh_name or asset, {})
    if arm.get('unit', 1.0) != 1.0:
        ob.data.transform(Matrix.Scale(arm['unit'], 4))
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(o in (ob, arm))
    vl.objects.active = arm
    with bpy.context.temp_override(active_object=arm, object=arm, selected_objects=[ob, arm],
                                   selected_editable_objects=[ob, arm]):
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    _hide_parts(asset)
    bare = sum(not any(g.weight > 0.004 for g in v.groups) for v in ob.data.vertices)
    if not bare:
        tidy(ob)
    return dict(mesh=ob.name, failed=bare > 0, without_weights=bare)


def skin_parts(asset, rules, smooth=None, mesh_name=None):
    """Weights by rule for each part (see the head of this file). Patterns are matched on the part name, first one wins; a part
    without a rule is an error. smooth: {pattern: rounds} softens along the mesh edges where two rules meet."""
    arm = armature_of(asset)
    pick = lambda table, o, other=None: next((r for pat, r in table.items() if fnmatch.fnmatch(o.get('gm_part', o.name), pat)), other)
    found = {o.name: pick(rules, o) for o in _parts(asset)}
    none = [n for n, r in found.items() if r is None]
    if none:
        raise RuntimeError('no rule for the parts %s' % none)
    ob = _joined_copy(asset, mesh_name or asset, found, {o.name: pick(smooth or {}, o, 0) for o in _parts(asset)})
    unknown = [g.name for g in ob.vertex_groups if g.name not in arm.data.bones]
    if unknown:
        raise RuntimeError('rules name bones that do not exist: %s' % unknown)
    _bind(ob, arm)
    _hide_parts(asset)
    return dict(mesh=ob.name, parts=len(found), bones_used=sorted(g.name for g in ob.vertex_groups))


# ---------------------------------------------------------------- LODs
def lod_weights(ob, armature, gone):
    """Move the weights of stripped bones to the nearest bone above that stays."""
    ob = bpy.data.objects[ob] if isinstance(ob, str) else ob
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    m, names = _read(ob)
    mix = {}
    for i, n in enumerate(names):
        while n in gone:
            n = arm.data.bones[n].parent.name
        mix[n] = mix.get(n, 0) + m[:, i]
    _write(ob, limit(mix, len(m)))


def make_lod(mesh, ratio, gone=(), level=1):
    """Decimated copy <Mesh>_LOD<level> whose weights no longer use the bones in `gone` (skeleton_builder strip_list)."""
    src = bpy.data.objects[mesh]
    arm = src.parent
    name = '%s_LOD%d' % (src.name, level)
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name])
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = ob.data.name = name
    src.users_collection[0].objects.link(ob)
    md = ob.modifiers.new('LOD', 'DECIMATE')
    md.ratio, md.use_collapse_triangulate = ratio, True
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.modifier_move_to_index(modifier='LOD', index=0)
        bpy.ops.object.modifier_apply(modifier='LOD')
    lod_weights(ob, arm, set(gone))
    return ob


# ---------------------------------------------------------------- QA
BODY = re.compile(r'(?:[LR]_)?(?:pelvis|spine(?:_\d+)?|chest|neck(?:_\d+)?|head|clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball)(?:_[lr])?')


def check(asset, mesh_name=None, rigid=None, budget=None):
    """Weights, bones and transforms. budget: the agreed number of bones, above it is an error. rigid=False (skin that bends): weights that do
    not add up to 1, more than 4 bones a point and body or face bones that move nothing are errors too."""
    me_ob = bpy.data.objects[mesh_name or asset]
    arm = armature_of(asset)
    me = me_ob.data
    names = {g.index: g.name for g in me_ob.vertex_groups}
    deform = {b.name for b in arm.data.bones if b.use_deform}
    unweighted, multi, many, off, used = 0, 0, 0, 0, set()
    for v in me.vertices:
        ws = [(names[g.group], g.weight) for g in v.groups if g.weight > 1e-4 and names.get(g.group) in deform]
        if not ws:
            unweighted += 1
        elif abs(sum(w for _, w in ws) - 1) > 0.002:
            off += 1
        if len(ws) > 1:
            multi += 1
        many += len(ws) > MOST
        used |= {n for n, _ in ws}
    errors, warnings = [], []
    if unweighted:
        errors.append('%d vertices without deform weights' % unweighted)
    if rigid and multi:
        errors.append('%d vertices on more than one bone (rigid skin expected)' % multi)
    if any(abs(s - 1) > 1e-4 for s in list(arm.scale) + list(me_ob.scale)):
        errors.append('armature/mesh scale is not 1')
    if arm.matrix_world != Matrix.Identity(4):
        warnings.append('armature object is not at the origin with identity rotation')
    short = [b.name for b in arm.data.bones if b.length < 0.005 * arm.get('unit', 1.0)]
    if short:
        errors.append('near-zero-length bones %s' % short)
    unused = sorted(deform - used - {'root'})
    dead = [n for n in unused if BODY.fullmatch(n) or _sk['FACE'].fullmatch(n)] if rigid is False else []
    if dead:
        errors.append('bones that should move skin and move none, a rule is missing: %s' % dead)
    if set(unused) - set(dead):
        warnings.append('deform bones without vertices (fine for root/helpers): %s' % [n for n in unused if n not in dead])
    if many or off:
        (warnings if rigid else errors).append('%d vertices on more than %d bones, %d where the weights do not add up to 1 - run tidy()' % (many, MOST, off))
    bones = [b for b in arm.data.bones if b.use_deform and not b.name.startswith(RIG_PREFIXES)]
    if budget and len(bones) > budget:
        errors.append('%d bones, the budget is %d' % (len(bones), budget))
    lost = [b.name for b in bones if swap(b.name) != b.name and swap(b.name) not in deform]
    if lost:
        warnings.append('bones without a partner on the other side: %s' % lost)
    leaked = [b.name for b in arm.data.bones if b.name.startswith(RIG_PREFIXES)]
    tokens = sorted({b.name[:2] for b in arm.data.bones if b.name[:2] in ('L_', 'R_')})
    return dict(ok=not errors, errors=errors, warnings=warnings, bones=len(arm.data.bones), deform_bones=len(deform),
                verts=len(me.vertices), tris=sum(len(p.vertices) - 2 for p in me.polygons), side_tokens=tokens,
                animator_controls_present=bool(leaked))


# ---------------------------------------------------------------- poses
# Turns in degrees around the character's own axes, whatever way the bones point: x+ = nose down, y+ = top to its left,
# z+ = turn left. 'thigh*' = both sides, the right one mirrored (x, -y, -z). 'spine' and 'neck' share the turn between all bones
# of the trunk and of neck + head.
TEST_POSES = {
    'arms up': {'clavicle*': (0, -25, 0), 'upperarm*': (0, -90, 0)},
    'arms forward': {'clavicle*': (0, 0, -12), 'upperarm*': (-80, 0, 0), 'lowerarm*': (-25, 0, 0)},
    'squat': {'thigh*': (-95, 0, 0), 'calf*': (115, 0, 0), 'foot*': (-20, 0, 0), 'spine': (25, 0, 0)},
    'stride': {'thigh_l': (-45, 0, 0), 'calf_l': (30, 0, 0), 'thigh_r': (35, 0, 0), 'calf_r': (45, 0, 0), 'upperarm_l': (40, 0, 0), 'upperarm_r': (-40, 0, 0)},
    'twist': {'spine': (0, 0, 45), 'neck': (0, 0, -60)},
    'fist': {'fingers*': 1.0},
}


def _trunk(arm):
    """(bones between pelvis and neck, neck and head bones)."""
    up = arm.data.bones['head'].parent_recursive if 'head' in arm.data.bones else []
    names = [b.name for b in up if b.name.startswith(('spine', 'chest', 'neck'))]
    return [n for n in names if not n.startswith('neck')], [n for n in names if n.startswith('neck')] + ['head']


def _spread(arm, spec):
    """Pose spec -> {bone: (rotation, move)}."""
    out, names = {}, arm.data.bones
    spine, neck = _trunk(arm)
    for key, val in spec.items():
        rot, move = (val.get('r', (0, 0, 0)), val.get('l', (0, 0, 0))) if isinstance(val, dict) else (val, (0, 0, 0))
        if key in ('spine', 'neck'):
            row = [n for n in (spine if key == 'spine' else neck) if n in names]
            for n in row:
                out[n] = ([a / len(row) for a in rot], (0, 0, 0))
        elif key == 'fingers*':
            for s in 'LR':
                out.update({n: (t, (0, 0, 0)) for n, t in _curl(arm, s, val).items()})
        elif key.endswith('*') or key[-2:] in ('_l', '_r'):
            base = key[:-1] if key.endswith('*') else key[:-2]
            for s in ('LR' if key.endswith('*') else key[-1].upper()):
                n = side_name(names, base, s)
                if n:
                    k = -1 if s == 'R' and key.endswith('*') else 1
                    out[n] = ((rot[0], k * rot[1], k * rot[2]), (k * move[0], move[1], move[2]))
        elif key in names:
            out[key] = (rot, move)
    return out


def _curl(arm, side, amount):
    """Fingers closed to the palm: turn around the line across the knuckles, the palm looks to the body."""
    B = arm.data.bones
    at = lambda n: B[side_name(B, n, side)].head_local
    if not all(side_name(B, n, side) for n in ('hand', 'index_01', 'pinky_01')):
        return {}
    across = (at('index_01') - at('pinky_01')).normalized()
    out = {}
    for f, turns in (('index', (62, 78, 50)), ('middle', (62, 78, 50)), ('ring', (62, 78, 50)), ('pinky', (62, 78, 50)), ('thumb', (8, 38, 42))):
        row = [side_name(B, '%s_%02d' % (f, k), side) for k in (1, 2, 3)]
        if not all(row):
            continue
        way = B[row[2]].head_local - B[row[0]].head_local
        palm = V((-1 if side == 'L' else 1, 0, -0.6))
        axis = across if f != 'thumb' else way.cross(at('pinky_01') - B[row[0]].head_local).normalized()
        k = 1 if f == 'thumb' or axis.cross(way).dot(palm) > 0 else -1
        for n, d in zip(row, turns):
            out[n] = (axis * k, d * amount)
    return out


def pose(armature, spec):
    """Put a pose on (see TEST_POSES); {} is the bind pose. Each value is a turn (x, y, z) or dict(r=turn, l=move in metres)."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    if spec and any(b.name.startswith('CTRL_') for b in arm.data.bones):
        raise RuntimeError('%s has controls, they would hold the pose back: run skeleton.py again (it tests on a stand-in) or pose the controls' % arm.name)
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    unit = arm.get('unit', 1.0)
    for n, (rot, move) in _spread(arm, spec).items():
        rest = arm.data.bones[n].matrix_local.to_3x3()
        if isinstance(rot[0], Vector):
            r = Matrix.Rotation(math.radians(rot[1]), 3, rot[0])
        else:
            r = Euler([math.radians(a) for a in rot], 'XYZ').to_matrix()
        m = (rest.inverted() @ r @ rest).to_4x4()
        m.translation = rest.inverted() @ (V(move) * unit)
        arm.pose.bones[n].matrix_basis = m
    bpy.context.view_layer.update()


def _points(ob):
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    p = np.empty(len(me.vertices) * 3, 'f')
    me.vertices.foreach_get('co', p)
    return p.reshape(-1, 3)


def stretch(asset, poses=None, mesh_name=None):
    """How far each pose pulls the skin: the longest edge against the bind pose, where it is, and how many are over twice as long.
    Numbers for finding places to look at, not a pass or fail."""
    ob, arm = bpy.data.objects[mesh_name or asset], armature_of(asset)
    e = np.empty(len(ob.data.edges) * 2, 'i')
    ob.data.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    pose(arm, {})
    size = lambda p: np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
    p0 = _points(ob)
    d0 = np.maximum(size(p0), 0.0015 * np.ptp(p0[:, 2]))
    out = {}
    for name, spec in (poses or TEST_POSES).items():
        pose(arm, spec)
        p = _points(ob)
        grow = size(p) / d0
        k = int(grow.argmax())
        out[name] = dict(most=round(float(grow[k]), 2), at_bind=[round(float(v), 3) for v in p0[e[k]].mean(0)], over_2=int((grow > 2).sum()),
                         lowest=round(float(p[:, 2].min()), 3))
    pose(arm, {})
    return out


VIEWS = {'front': (0, 0), 'back': (180, 0), 'left': (90, 0), 'side': (90, 0), 'right': (-90, 0), 'front3q': (35, 14), 'back3q': (145, 18),
         'low': (25, -35), 'low back': (155, -35)}


def render_views(obs, tiles, path, size=420, cols=None, colour='OBJECT'):
    """Workbench pictures without a stage: tiles = [(before(), view name or (azimuth, elevation), (centre, width) or None, label)] put
    into one PNG, row by row. before() poses the character. Leaves scene, camera and visibility as they were."""
    sc = bpy.context.scene
    r, sh = sc.render, sc.display.shading
    kind = r.image_settings.file_format, getattr(r.image_settings, 'media_type', None)
    keep = (sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
            sh.light, sh.color_type, sh.show_cavity, sh.background_type, tuple(sh.background_color), sc.view_settings.view_transform)
    hidden = [o for o in sc.objects if o not in obs and not o.hide_render]
    shown = [(o, o.hide_render, tuple(o.color)) for o in obs]
    cd = bpy.data.cameras.new('TMP_views')
    cam = bpy.data.objects.new('TMP_views', cd)
    sc.collection.objects.link(cam)
    td = bpy.data.curves.new('TMP_views_text', 'FONT')
    text = bpy.data.objects.new('TMP_views_text', td)
    sc.collection.objects.link(text)
    text.parent, text.color = cam, (1, 1, 1, 1)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp, pics = path + '.tile.png', []
    try:
        for o in hidden:
            o.hide_render = True
        for o in obs:
            o.hide_render, o.color = False, (0.72, 0.71, 0.69, 1)
        sc.camera, r.engine, cd.type = cam, 'BLENDER_WORKBENCH', 'ORTHO'
        r.resolution_x = r.resolution_y = size
        r.resolution_percentage, r.filepath = 100, tmp
        if hasattr(r.image_settings, 'media_type'):
            r.image_settings.media_type = 'IMAGE'
        r.image_settings.file_format = 'PNG'
        sh.light, sh.color_type, sh.show_cavity, sh.background_type, sh.background_color = 'STUDIO', colour, True, 'VIEWPORT', (0.10, 0.11, 0.125)
        sc.view_settings.view_transform = 'Standard'
        for before, view, frame, *label in tiles:
            if before:
                before()
            if frame is None:
                p = np.concatenate([_points(o) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation) for o in obs])
                lo, hi = p.min(0), p.max(0)
                frame = ((lo + hi) / 2, 1.08 * float(np.linalg.norm((hi - lo)[[0, 2]])))
            az, el = (math.radians(a) for a in (VIEWS[view] if isinstance(view, str) else view))
            way = V((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            cd.ortho_scale, cd.clip_start, cd.clip_end = frame[1], frame[1] * 0.01, frame[1] * 20
            cam.location = V(frame[0]) + way * frame[1] * 5
            cam.rotation_euler = (-way).to_track_quat('-Z', 'Y').to_euler()
            td.body, td.size = label[0] if label else '', frame[1] * 0.055
            text.location = (-0.48 * frame[1], 0.44 * frame[1], -0.1 * frame[1])
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(tmp, check_existing=False)
            pics.append(np.array(im.pixels[:], 'f').reshape(size, size, 4))
            bpy.data.images.remove(im)
        cols = cols or len(pics)
        rows = -(-len(pics) // cols)
        sheet = np.zeros((rows * size, cols * size, 4), 'f')
        sheet[..., 3] = 1
        for i, a in enumerate(pics):
            y, x = rows - 1 - i // cols, i % cols           # Blender images are bottom-up
            sheet[y * size:(y + 1) * size, x * size:(x + 1) * size] = a
        im = bpy.data.images.new('TMP_views', cols * size, rows * size, alpha=True)
        im.pixels = sheet.ravel()
        im.filepath_raw, im.file_format = path, 'PNG'
        im.save()
        bpy.data.images.remove(im)
    finally:
        if kind[1]:                                        # a scene set to video only takes video formats, so this comes first
            r.image_settings.media_type = kind[1]
        r.image_settings.file_format = kind[0]
        (sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
         sh.light, sh.color_type, sh.show_cavity, sh.background_type, sh.background_color, sc.view_settings.view_transform) = keep
        for o in hidden:
            o.hide_render = False
        for o, h, c in shown:
            o.hide_render, o.color = h, c
        bpy.data.objects.remove(text)
        bpy.data.curves.remove(td)
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(cd)
        if os.path.exists(tmp):
            os.remove(tmp)
    return path


def pose_sheet(asset, path, poses=None, views=('front', 'back', 'left', 'low'), mesh_name=None, meshes=(), colour='OBJECT'):
    """One row for each pose, one column for each view, then the stretch numbers. Look at armpits, hips, the thumb, the back and
    the underside. Give `meshes` for more objects in the pictures (LODs, proxies)."""
    arm = armature_of(asset)
    obs = [bpy.data.objects[n] for n in (mesh_name or asset,) + tuple(meshes)]
    poses = {n: s for n, s in (poses or TEST_POSES).items() if not s or _spread(arm, s)}      # no fist without fingers
    tiles = [((lambda s=spec: pose(arm, s)) if i == 0 else None, v, None, '%s | %s' % (n, v)) for n, spec in poses.items() for i, v in enumerate(views)]
    try:
        render_views(obs, tiles, path, cols=len(views), colour=colour)
        return dict(path=path, rows=list(poses), views=list(views), stretch=stretch(asset, poses, mesh_name))
    finally:
        pose(arm, {})


def pose_test(asset, poses, path, views=('front', 'front3q', 'left', 'back'), mesh_name=None):
    """One pose from bone-local Euler degrees {bone: (x, y, z)}, rendered, then reset. pose_sheet() is the full test."""
    arm = armature_of(asset)

    def put():
        for bn, rot in poses.items():
            arm.pose.bones[bn].matrix_basis = Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()
        bpy.context.view_layer.update()
    try:
        render_views([bpy.data.objects[mesh_name or asset]], [(put if i == 0 else None, v, None) for i, v in enumerate(views)], path)
    finally:
        pose(arm, {})
    return dict(path=path, order=list(views), mode='clay')
