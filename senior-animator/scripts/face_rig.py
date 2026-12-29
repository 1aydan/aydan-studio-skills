# Face rig (library): a small shared bone set, its weights, poses and checks. The mesh must allow it: round eyeballs of their own,
# lids with rings, lips with rings, closed mouth inside, teeth and tongue as own shapes (senior-modeler builds them).
#   fr = {'__file__': p := os.path.join(SKILL, 'scripts', 'face_rig.py')}; exec(open(p, encoding='utf-8').read(), fr)
#   F = HO['face']                                           measured by the modeler: metres, left side and middle
#   extra = fr['face_bones'](F, set_='small')                -> rows for biped(extra=...) on a custom skeleton (L_eye, ...)
#   bones.update(sk['extra_bones'](fr['face_bones'](F, engine=True)))      Unreal names (eye_l, ...)
#   rule = fr['face_rule'](F, NAMES)                         rule for the skin of the head, for skin_parts()
#   poses = fr['face_poses'](F); fr['check_face'](NAME, F)   blink closed, eyes, jaw
#   fr['face_sheet'](NAME, F, png)                           front, side and from below, one row for each pose
#   A.pose(f, P(fr['clip_pose'](F, 'angry')))                the same poses as keys for the face controls in clips.py
#
# Sets. small (crowd enemies, 9 bones): jaw, 2 eyes, 2 upper lids that close the whole eye, 2 brows, 2 mouth corners; the lower
# lip goes with the jaw. full (heroes, bosses seen close): + lower lids, outer brows, cheeks, lip_up, lip_low, tongue.
# Either one: nose_01 and nose_02 when F['nose'] is there. Ears are loose parts: rows of their own for extra / extra_bones.
# Same bone names for everyone of one kind, so blink, angry, hurt and dead are shared poses. Face bones exist in LOD0 only.
#
# F = dict(eye=dict(center=(x, y, z), radius=r), lids=dict(up=(x, y, z), low=(x, y, z)),      middle of each lid edge
#          brow=dict(inner=(...), outer=(...)), mouth=[(...), ..., (...)],                    lip line, middle -> left corner
#          jaw=dict(hinge=(0, y, z), chin=(0, y, z)), nose=dict(root=(...), tip=(...)),        nose, tongue, cheek optional
#          tongue=dict(root=..., tip=...), cheek=(x, y, z))
import bpy, os, math
import numpy as np
from mathutils import Vector

V = Vector
SMALL = ('jaw', 'eye', 'eyelid', 'brow', 'mouth_corner')
FULL = SMALL + ('eyelid_low', 'brow_out', 'cheek', 'lip_up', 'lip_low', 'tongue')
MIDDLE = ('jaw', 'lip_up', 'lip_low', 'tongue', 'nose_01', 'nose_02', 'head')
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


_sw = _lib('skin_weights')
step, blend, falloff, along, mirrored, side_name, pose, armature_of = (
    _sw[k] for k in ('step', 'blend', 'falloff', 'along', 'mirrored', 'side_name', 'pose', 'armature_of'))


NEEDS = {'eye': ('center', 'radius'), 'lids': ('up', 'low'), 'brow': ('inner', 'outer'), 'jaw': ('hinge', 'chin'), 'nose': ('root', 'tip'), 'tongue': ('root', 'tip')}


def face_gaps(F):
    """What a face description says only half: every entry needs all its points, the lip line at least the middle and the corner."""
    gaps = ['%s.%s' % (k, p) for k, ps in NEEDS.items() if F.get(k) for p in ps if F[k].get(p) is None]
    return gaps + (['mouth (2 points or more)'] if F.get('mouth') and len(F['mouth']) < 2 else [])


def _open_angle(F):
    """How far the upper lid turns to meet the lower one, in degrees around the middle of the eye."""
    c = np.array(F['eye']['center'], float)
    up, low = (np.array(F['lids'][k], float) - c for k in ('up', 'low'))
    return math.degrees(math.atan2(up[2], -up[1]) - math.atan2(low[2], -low[1]))


def face_bones(F, set_='small', engine=False, head='head'):
    """The bones of a face set. engine=False: rows (name, head, tail, parent) for biped(extra=...). engine=True: rows for
    extra_bones(). Bones without data in F are left out."""
    if face_gaps(F):
        raise ValueError('the face in the handoff is not complete: %s. Ask the modeler' % face_gaps(F))
    want = SMALL if set_ == 'small' else FULL
    at = lambda *k: np.array(F[k[0]] if len(k) == 1 else F[k[0]][k[1]], float)
    r = F['eye']['radius'] if F.get('eye') else 0.02
    ahead, side = np.array([0, -1.0, 0]) * r, (-1.0, 0, 0)
    rows = []

    def put(n, p, q, parent=head, hinge=side):
        rows.append((n, p, q, parent, hinge))
    if F.get('jaw'):
        put('jaw', at('jaw', 'hinge'), at('jaw', 'chin'))
    if F.get('eye'):
        c = at('eye', 'center')
        put('eye', c, c + ahead * 1.5)
        if F.get('lids'):
            put('eyelid', c, at('lids', 'up'))
            put('eyelid_low', c, at('lids', 'low'))
    if F.get('brow'):
        a, b = at('brow', 'inner'), at('brow', 'outer')
        m = (a + b) / 2
        put('brow', a, m, hinge=(0, -1.0, 0))
        put('brow_out', m, b, hinge=(0, -1.0, 0))
    if F.get('mouth'):
        m, c = np.array(F['mouth'][0], float), np.array(F['mouth'][-1], float)
        put('mouth_corner', c, c + ahead * 0.5)
        put('lip_up', m, m + ahead * 0.5)
        put('lip_low', m, m + ahead * 0.5, parent='jaw' if F.get('jaw') else head)
    if F.get('cheek'):
        put('cheek', at('cheek'), at('cheek') + ahead * 0.5)
    if F.get('tongue'):
        put('tongue', at('tongue', 'root'), at('tongue', 'tip'), parent='jaw' if F.get('jaw') else head)
    rows = [row for row in rows if row[0] in want]
    if F.get('nose'):
        a, b = at('nose', 'root'), at('nose', 'tip')
        put('nose_01', a, (a + b) / 2)
        put('nose_02', (a + b) / 2, b, parent='nose_01')
    if engine:
        return [dict(names=[n if n in MIDDLE else n + '_l'], parent=up, points=[tuple(p), tuple(q)], hinge=h) for n, p, q, up, h in rows]
    return [dict(name=n if n in MIDDLE else 'L_' + n, head=tuple(p), tail=tuple(q), parent=up) for n, p, q, up, h in rows]


def face_rule(F, names, neck=None, head='head'):
    """Weights for the skin of the head: head and jaw parted at the lip line, then lids, brows, mouth corners and nose on top.
    names: all bone names of the skeleton. neck: rule for the points below the chin line (else they stay on head and jaw).
    Eyeballs, teeth and tongue are own parts with one bone: eye, head (upper teeth), jaw (lower teeth, tongue)."""
    have = lambda base: base if base in names else side_name(names, base, 'L')
    r = F['eye']['radius'] if F.get('eye') else 0.02

    def rule(p):
        mix, lid = {head: np.ones(len(p))}, np.zeros(len(p))
        if F.get('jaw') and F.get('mouth') and have('jaw'):
            line = np.array(F['mouth'], float)
            hinge, chin = np.array(F['jaw']['hinge'], float), np.array(F['jaw']['chin'], float)
            corner = line[-1]
            line = line[np.argsort(line[:, 0])]
            # behind the corner of the mouth the border goes on to the hinge and gets wider, so the cheek stretches evenly
            behind = np.clip((p[:, 1] - corner[1]) / max(hinge[1] - corner[1], 1e-6), 0, 1)
            z = np.interp(p[:, 0], line[:, 0], line[:, 2]) * (1 - behind) + hinge[2] * behind
            wide = 0.04 * r + behind * 0.6 * abs(corner[2] - chin[2])
            low = step(wide, -wide, p[:, 2] - z) * step(hinge[1], hinge[1] + 0.5 * (corner[1] - hinge[1]), p[:, 1])
            mix = blend(mix, 'jaw', low)
        if F.get('eye') and F.get('lids'):
            c = np.array(F['eye']['center'], float)
            q = p - c
            a = np.arctan2(q[:, 2], -q[:, 1])
            up, lo = (np.array(F['lids'][k], float) - c for k in ('up', 'low'))
            a1, a0 = math.atan2(up[2], -up[1]), math.atan2(lo[2], -lo[1])
            near = falloff(p, c, 1.25 * r, 1.7 * r) * (q[:, 1] < 0.4 * r)
            # 0 at the edge of the lower lid, 1 at the edge of the upper one, so any point of the edge between them (the corners)
            # lands on the lower lid. Above the edge all the skin that has to cover the ball goes along whole: half a turn is a
            # shorter way through the ball, and the eye would poke out. The crease behind it takes the stretch
            f = np.where(a <= a1, np.clip((a - a0) / (a1 - a0), 0, 1), step(a1 + (a1 - a0) + 0.5, a1 + (a1 - a0), a)) * near
            if have('eyelid'):
                mix, lid = blend(mix, have('eyelid'), f), f
            if have('eyelid_low'):
                g = step(a0 - 1.0, a0 - 0.2, a) * (a < a0 + 0.02) * near
                mix = blend(mix, have('eyelid_low'), g)
        spots = []
        if F.get('brow'):
            a, b = (np.array(F['brow'][k], float) for k in ('inner', 'outer'))
            size = np.linalg.norm(b - a)
            t = along(p, a, b)
            d = _sw['to_line'](p, [a, b])[0]
            on = step(0.6 * size, 0.15 * size, d) * 0.9
            if have('brow_out'):
                spots += [('brow', on * step(0.75, 0.25, t)), ('brow_out', on * step(0.25, 0.75, t))]
            else:
                spots.append(('brow', on))
        if F.get('mouth'):
            m, c = np.array(F['mouth'][0], float), np.array(F['mouth'][-1], float)
            wide = max(np.linalg.norm(c - m), 1e-6)
            spots.append(('mouth_corner', falloff(p, c, 0.05 * wide, 0.55 * wide) * 0.8))
            above = p[:, 2] > np.interp(p[:, 0], [m[0], c[0]], [m[2], c[2]])
            on = falloff(p, m, 0.15 * wide, 0.8 * wide) * 0.9
            spots += [('lip_up', on * above), ('lip_low', on * ~above)]
        if F.get('cheek'):
            spots.append(('cheek', falloff(p, F['cheek'], 0.3 * r, 1.5 * r) * 0.8))
        for n, f in spots:
            if have(n):
                mix = blend(mix, have(n), f * (1 - lid))      # the lid keeps its skin, or the eye pokes through
        if F.get('nose') and have('nose_01'):
            a, b = (np.array(F['nose'][k], float) for k in ('root', 'tip'))
            size = np.linalg.norm(b - a)
            t = along(p, a, b)
            on = step(0.6 * size, 0.4 * size, _sw['to_line'](p, [a, b])[0]) * step(-0.1, 0.35, t)
            tip = step(0.4, 0.75, t) if have('nose_02') else 0 * t
            mix = blend(blend(mix, 'nose_01', on * (1 - tip)), have('nose_02') or 'nose_01', on * tip)
        if neck is not None and F.get('jaw'):
            hinge, chin = np.array(F['jaw']['hinge'], float), np.array(F['jaw']['chin'], float)
            under = chin[2] - 0.1 * abs(hinge[2] - chin[2])
            mix = blend(mix, neck(p), step(under + 0.1 * r, under - 0.8 * r, p[:, 2]))
        return mix
    return mirrored(rule)


def face_poses(F):
    """Shared poses for skin_weights pose(): turns in the character's own axes, moves in metres scaled by the eye."""
    r = F['eye']['radius'] if F.get('eye') else 0.02
    shut = _open_angle(F) if F.get('eye') and F.get('lids') else 0
    lid = lambda part: {'eyelid*': (shut * part, 0, 0)}
    corner = lambda out, up: {'mouth_corner*': dict(l=(out * r, 0, up * r))}
    brow = lambda up, tilt: {'brow*': dict(l=(0, 0, up * r), r=(0, tilt, 0)), 'brow_out*': dict(l=(0, 0, up * r * 0.6))}
    return {
        'blink': lid(1),
        'look left': {'eye_l': (0, 0, 28), 'eye_r': (0, 0, 28)},
        'look up': {'eye*': (-22, 0, 0), **lid(-0.2)},
        'jaw open': {'jaw': (24, 0, 0), **corner(-0.1, -0.35)},
        'grin': {**corner(0.45, 0.35), **lid(0.15), 'cheek*': dict(l=(0, 0, 0.2 * r))},
        'angry': {**brow(-0.35, -14), **lid(0.25), 'jaw': (6, 0, 0), **corner(0.1, -0.2), 'nose_01': (-6, 0, 0)},
        'hurt': {**brow(-0.2, 10), **lid(0.8), 'jaw': (12, 0, 0), **corner(0.35, -0.25)},
        'surprised': {**brow(0.6, 0), **lid(-0.3), 'jaw': (18, 0, 0), **corner(-0.2, -0.2)},
        'dead': {**lid(0.6), 'jaw': (14, 0, 0), 'eye*': (-10, 0, 0), **corner(0, -0.3)},
    }


def clip_pose(F, name, unit=1.0):
    """One of face_poses() for the controls of draft_rig_config(), to give to P() in clips.py: 'eyelid*' -> 'Eyelid_X'. unit: arm['unit'], 100 on a
    skeleton in centimetres."""
    out = {}
    for key, v in face_poses(F)[name].items():
        end = '_X' if key.endswith('*') else key[-2:].upper() if key[-2:] in ('_l', '_r') else ''
        base = key[:-1] if key.endswith('*') else key[:-2] if end else key
        v = v if isinstance(v, dict) else dict(r=v)
        out[''.join(w[:1].upper() + w[1:] for w in base.split('_')) + end] = {k: tuple(x * unit for x in a) if k == 'l' else tuple(a) for k, a in v.items()}
    return out


def _eye_seen(ob, eye_bone, F, side=1):
    """Share of the lid opening through which the eyeball can be seen from the front, by rays."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).data
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    g = ob.vertex_groups.get(eye_bone)
    ball = {v.index for v in ob.data.vertices if any(k.group == g.index and k.weight > 0.99 for k in v.groups)} if g else set()
    unit = ob.parent.get('unit', 1.0)
    c, r = np.array(F['eye']['center'], float) * (side, 1, 1), F['eye']['radius']
    lo, hi = (F['lids'][k][2] for k in ('low', 'up'))
    seen = n = 0
    for x in np.linspace(-0.7, 0.7, 15) * r:
        for z in np.linspace(lo, hi, 15)[1:-1]:
            n += 1
            hit = tree.ray_cast(V(((c[0] + x) * unit, (c[1] - 4 * r) * unit, z * unit)), V((0, 1, 0)))[2]
            seen += hit is not None and all(i in ball for i in me.polygons[hit].vertices)
    return seen / n


def check_face(asset, F, mesh_name=None, set_='small'):
    """Numbers for the face: bones there, eyeballs rigid on the eye bones and seen when open, hidden by the blink, jaw opens."""
    arm, ob = armature_of(asset), bpy.data.objects[mesh_name or asset]
    names, errors, rep = arm.data.bones, [], {}
    want = [r['name'].replace('L_', '', 1) for r in face_bones(F, set_)]
    rep['not_measured'] = [n for n in (SMALL if set_ == 'small' else FULL) if n not in want]      # the handoff has no numbers for these
    gone = [n for n in want if not (n in names or (side_name(names, n, 'L') and side_name(names, n, 'R')))]
    if gone:
        errors.append('no bones for %s' % gone)
    moves = {ob.vertex_groups[g.group].name for v in ob.data.vertices for g in v.groups if g.weight > 0.05}
    still = [n for n in names.keys() if n.removeprefix('L_').removeprefix('R_').removesuffix('_l').removesuffix('_r') in want and n not in moves]
    if still:
        errors.append('face bones that move nothing: %s' % still)
    P = face_poses(F)
    try:
        if F.get('eye') and F.get('lids') and side_name(names, 'eye'):
            for s, k in (('L', 1), ('R', -1)):
                bone = side_name(names, 'eye', s)
                pose(arm, {})
                rest = _eye_seen(ob, bone, F, k)
                pose(arm, P['blink'])
                shut = _eye_seen(ob, bone, F, k)
                rep['eye ' + s] = dict(seen_open=round(rest, 2), seen_in_blink=round(shut, 3))
                if rest < 0.2:
                    errors.append('%s: the open eye shows only %d%% of an eyeball (no own round eyeball, or the lids are closed)' % (bone, 100 * rest))
                if shut > 0.02:
                    errors.append('%s: %d%% of the eyeball is still seen in a blink' % (bone, 100 * shut))
        if F.get('jaw') and 'jaw' in names:
            g = ob.vertex_groups.get('jaw')
            n = sum(any(k.group == g.index and k.weight > 0.5 for k in v.groups) for v in ob.data.vertices) if g else 0
            rep['jaw points'] = n
            if not n:
                errors.append('nothing follows the jaw')
    finally:
        pose(arm, {})
    return dict(ok=not errors, errors=errors, **rep)


def face_sheet(asset, F, path, poses=None, views=('front', 'front3q', 'left', 'low'), mesh_name=None, width=None, colour='TEXTURE'):
    """Close pictures of the head, one row for each face pose (the bind pose first), with its textures: only the pupils show where the eyes look."""
    arm, ob = armature_of(asset), bpy.data.objects[mesh_name or asset]
    unit = arm.get('unit', 1.0)
    P = dict({'bind': {}}, **(poses or face_poses(F)))
    h = arm.data.bones['head'].head_local
    e = V(F['eye']['center']) * unit if F.get('eye') else h
    c = V((0, (h.y + e.y) / 2, e.z - 0.15 * abs(e.z - h.z)))
    frame = (c, width * unit if width else max(3.2 * abs(e.z - h.z), 6 * F.get('eye', {}).get('radius', 0) * unit))
    tiles = [((lambda s=spec: pose(arm, s)) if i == 0 else None, v, frame, '%s | %s' % (n, v)) for n, spec in P.items() for i, v in enumerate(views)]
    try:
        return dict(path=_sw['render_views']([ob], tiles, path, size=360, cols=len(views), colour=colour), rows=list(P), views=list(views))
    finally:
        pose(arm, {})
