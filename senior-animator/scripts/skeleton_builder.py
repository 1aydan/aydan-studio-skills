# Skeletons (library): from the modeler's handoff to a deform skeleton in the bind pose. Weights are in skin_weights.py,
# the face in face_rig.py, controls in rig_builder.py.
#   sk = {'__file__': p := os.path.join(SKILL, 'scripts', 'skeleton_builder.py')}; exec(open(p, encoding='utf-8').read(), sk)
#   HO = sk['read_handoff'](HERE); sk['load_parts'](HO)      modeler's json, its parts appended to this file
# Custom skeleton (metres, bones point down the limb, L_ / R_ prefixes)
#   sk['build_skeleton'](NAME, sk['biped'](HO['landmarks'], extra=[...]))                   -> <Name>_SK
# Existing engine skeleton (Unreal names; the engine's own axes and hierarchy, joints moved to this body)
#   sk['round_trip'](ENGINE_FBX, out_fbx)                    prove the way through Blender first: 0.00 cm, 0.00 deg
#   src = sk['read_fbx'](ENGINE_FBX)['bones']
#   bones = sk['fit_engine'](src, HO['landmarks']); bones.update(sk['extra_bones']([...]))
#   sk['build_fitted'](NAME, bones)                          -> <Name>_SK, 1 unit = 1 cm
#   sk['check_engine'](sk['bones_of'](NAME + '_SK'), src)    names, parents, axes, mirrored sides
#   sk['creature'](HO)                                       no biped: bones from the handoff's chains, loose parts and pivots
#   sk['extra_rows'](HO, bones)                              the same lists as extra bones of a biped or an engine skeleton
# Again after the mesh changed, with controls on the skeleton: build with stand_in=True, skin that, finish_skeleton() hands the
#   new skin to the rigged skeleton and leaves the controls alone. finish_skeleton() also gives the engine's names.
# After the rig:  drive_twists(ARM). For the engine:  strip_list(ARM, level), unreal_socket(...), send_back(...)
#
# Landmarks: metres, facing -Y, Z up, the character's LEFT side (+X) and the middle. Middle: pelvis, spine, chest, neck, head,
# head_top. Left: clavicle, shoulder, elbow, wrist, hand_tip, hip, knee, ankle, ball, toe. Fingers (optional): thumb, index,
# middle, ring, pinky with _1 _2 _3 _tip, and _0 for the joint in the palm. A joint of the right side that is not the mirror
# image gets its own entry with the ending _r.
import bpy, os, re, math, json, fnmatch
import numpy as np
from mathutils import Vector, Matrix, Euler

V = Vector
MODELER_NAME = 'senior-modeler'
try:                                   # libraries are exec'd with {'__file__': path} (SKILL.md "Running scripts")
    _here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    raise RuntimeError("exec this library with g = {'__file__': path_to_this_file}")
FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')
RIG_PREFIXES = ('CTRL_', 'MCH_', 'SNAP_')


def _lib(name):
    """Load a sibling library into a fresh namespace."""
    p = os.path.join(_here, name + '.py')
    g = {'__file__': p}
    exec(open(p, encoding='utf-8').read(), g)
    return g


def _coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


# ---------------------------------------------------------------- handoff from and to the modeler
def modeler_dir():
    """Folder of the Senior Modeler skill next to this one, or None."""
    parent = os.path.dirname(os.path.dirname(_here))
    for d in sorted(os.listdir(parent)):
        sk = os.path.join(parent, d, 'SKILL.md')
        if os.path.isfile(sk) and 'name: %s' % MODELER_NAME in open(sk, encoding='utf-8').read(600):
            return os.path.join(parent, d)
    return None


def read_handoff(folder):
    """The modeler's handoff_from_modeler.json in this character's folder (or the path of a json file)."""
    p = folder if folder.endswith('.json') else os.path.join(folder, 'handoff_from_modeler.json')
    if not os.path.isfile(p):
        raise FileNotFoundError('no %s - run handoff.py of the modeler, or write the landmarks into skeleton.py yourself' % p)
    with open(p, encoding='utf-8') as fh:
        return json.load(fh)


def load_parts(handoff):
    """Append the modeler's parts to the open file, so the modeler's .blend stays untouched. All parts of this asset from an earlier
    run go away first, also those the model no longer has, and so do their materials and pictures (drop_old() after skinning)."""
    names, asset = handoff['meshes'], handoff['asset']
    if os.path.normcase(os.path.abspath(bpy.data.filepath or '')) == os.path.normcase(os.path.abspath(handoff['blend'])):
        raise RuntimeError("this is the modeler's own file: open or save a new .blend for the rig first (assets/<slug>/<Char>_anim.blend)")
    old = [o for o in bpy.data.objects if o.type == 'MESH' and (o.get('gm_asset') == asset or o.name in names)]
    mats = {m for o in old for m in o.data.materials if m} | {m for m in bpy.data.materials if m.name == 'M_%s' % asset}
    pics = {n.image for m in mats if m.node_tree for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}
    for d in mats | pics:                                  # the new ones need the names
        d['gm_old'], d.name = d.name, 'OLD_' + d.name
    for o in old:
        me = o.data
        bpy.data.objects.remove(o)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    with bpy.data.libraries.load(handoff['blend']) as (src, dst):
        missing = sorted(set(names) - set(src.objects))
        if missing:
            raise RuntimeError('%s has no %s' % (handoff['blend'], missing))
        dst.objects = list(names)
    coll = _coll('%s_Model' % handoff['asset'])
    for o in dst.objects:
        coll.objects.link(o)
        o['gm_asset'] = asset                              # soft game meshes come without the tag
        if not o.get('gm_part'):
            o['gm_part'] = o.name[len(asset) + 1:] or o.name
    drop_old()
    bpy.context.view_layer.update()
    return [o.name for o in dst.objects]


def drop_old():
    """Remove replaced materials and pictures nobody uses any more. What something else still uses stays."""
    for kind in (bpy.data.materials, bpy.data.images):
        for d in [d for d in kind if d.get('gm_old')]:
            if d.users - d.use_fake_user <= 0:
                kind.remove(d)


def send_back(slug, problems, folder=None):
    """The mesh cannot bend: writes the list into the modeler's asset folder (or into `folder`) and returns the path."""
    m = modeler_dir()
    folder = folder or (os.path.join(m, 'assets', slug) if m else os.path.join(os.path.dirname(_here), 'assets', slug))
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, 'from_animator.md')
    with open(p, 'w', encoding='utf-8') as fh:
        fh.write('# %s - the mesh needs changes before it can be rigged\n\n' % slug + ''.join('- [ ] %s\n' % x for x in problems))
    return p


# ---------------------------------------------------------------- custom skeleton
def biped(lm, arm_segments=2, leg_segments=2, fingers=False, extra=(), prebend=0.025, twist=0):
    """Bone list for a biped from landmarks. Left side is mirrored to R_.
    arm_segments/leg_segments=1 for rigid toys whose arm/leg is ONE piece (no elbow/knee bend inside a part).
    fingers: bones for every finger that has landmarks. twist: 0-2 twist bones for each upper and lower limb.
    extra: dicts (name, head, tail, parent) for hats, jaws, tails, props (left-side extras named L_ are mirrored).
    prebend: knees move FORWARD and elbows BACK by this fraction of the limb length. A perfectly straight 2-bone chain
    gives IK no bend direction (knees buckle sideways, the rig builder reports ~90 deg pole errors)."""
    def bent(lm):
        lm = dict(lm)
        if prebend and leg_segments == 2:
            lm['knee'] = tuple(V(lm['knee']) + V((0, -1, 0)) * prebend * (V(lm['hip']) - V(lm['ankle'])).length)
        if prebend and arm_segments == 2:
            lm['elbow'] = tuple(V(lm['elbow']) + V((0, 1, 0)) * prebend * (V(lm['shoulder']) - V(lm['wrist'])).length)
        return lm
    need = ['pelvis', 'spine', 'chest', 'neck', 'head', 'head_top', 'clavicle', 'shoulder', 'wrist', 'hand_tip', 'hip', 'ankle', 'ball', 'toe']
    need += ['elbow'] * (arm_segments == 2) + ['knee'] * (leg_segments == 2)
    gone = [k for k in need if k not in lm]
    if gone:
        raise ValueError('biped() needs landmarks for %s. Animals, machines and props: creature(handoff)' % gone)
    g = lambda k: V(lm[k])
    B = [dict(name='root', head=(0, 0, 0), tail=(0, -0.1 * g('head_top').z, 0), parent=None),
         dict(name='pelvis', head=g('pelvis'), tail=g('spine'), parent='root'),
         dict(name='spine', head=g('spine'), tail=g('chest'), parent='pelvis'),
         dict(name='chest', head=g('chest'), tail=g('neck'), parent='spine'),
         dict(name='neck', head=g('neck'), tail=g('head'), parent='chest'),
         dict(name='head', head=g('head'), tail=g('head_top'), parent='neck')]
    B += [dict(b) for b in extra if b['name'][:2] not in ('L_', 'R_')]
    own = {b['name'] for b in extra if b['name'].startswith('R_')}
    left = _limbs(bent(lm), arm_segments, leg_segments, fingers, twist)
    right = _limbs(bent(right_landmarks(lm)), arm_segments, leg_segments, fingers, twist)
    pairs = [dict(b) for b in extra if b['name'].startswith('L_')]
    return B + left + pairs + [_mirror(b) for b in right] + [m for b in pairs if (m := _mirror(b))['name'] not in own] + [dict(b) for b in extra if b['name'] in own]


def right_landmarks(lm):
    """The right side as if it were a left one: its own entries (name + '_r') mirrored, the left ones where it has none."""
    own = {k[:-2]: (-p[0], p[1], p[2]) for k, p in lm.items() if k.endswith('_r')}
    return dict(lm, **own)


def _limbs(lm, arm_segments, leg_segments, fingers, twist):
    """Arm, hand and leg bones of the left side."""
    g = lambda k: V(lm[k])
    side = [dict(name='L_clavicle', head=g('clavicle'), tail=g('shoulder'), parent='chest')]
    if arm_segments == 2:
        side += [dict(name='L_upperarm', head=g('shoulder'), tail=g('elbow'), parent='L_clavicle'),
                 dict(name='L_lowerarm', head=g('elbow'), tail=g('wrist'), parent='L_upperarm')]
        hand_parent = 'L_lowerarm'
    else:
        side += [dict(name='L_arm', head=g('shoulder'), tail=g('wrist'), parent='L_clavicle')]
        hand_parent = 'L_arm'
    side += [dict(name='L_hand', head=g('wrist'), tail=g('hand_tip'), parent=hand_parent)]
    if leg_segments == 2:
        side += [dict(name='L_thigh', head=g('hip'), tail=g('knee'), parent='pelvis'),
                 dict(name='L_calf', head=g('knee'), tail=g('ankle'), parent='L_thigh')]
        foot_parent = 'L_calf'
    else:
        side += [dict(name='L_leg', head=g('hip'), tail=g('ankle'), parent='pelvis')]
        foot_parent = 'L_leg'
    side += [dict(name='L_foot', head=g('ankle'), tail=g('ball'), parent=foot_parent),
             dict(name='L_ball', head=g('ball'), tail=g('toe'), parent='L_foot')]
    if fingers:
        for f in FINGERS:
            row = [f'{f}_{k}' for k in (1, 2, 3, 'tip') if f'{f}_{k}' in lm]
            for i, (a, b) in enumerate(zip(row, row[1:])):
                side.append(dict(name='L_%s_%02d' % (f, i + 1), head=g(a), tail=g(b),
                                 parent='L_%s_%02d' % (f, i) if i else 'L_hand'))
    limbs = [b for b in side if b['name'][2:] in ('upperarm', 'lowerarm', 'thigh', 'calf')]
    for b in limbs if twist else ():
        a, d = V(b['head']), V(b['tail']) - V(b['head'])
        for k in range(twist):                             # 01 is the one near the body (upper) or near the hand/foot (lower)
            t = k / twist if b['name'][2:] in ('upperarm', 'thigh') else 1 - (k + 1) / (twist + 1)
            side.append(dict(name='%s_twist_%02d' % (b['name'], k + 1), head=a + d * t, tail=a + d * (t + 0.2), parent=b['name']))
    return side


def _mirror(b):
    m = lambda p: (-p[0], p[1], p[2])
    return dict(b, name='R_' + b['name'][2:], head=m(tuple(b['head'])), tail=m(tuple(b['tail'])),
                parent=('R_' + b['parent'][2:]) if b.get('parent', '') and b['parent'].startswith('L_') else b.get('parent'))


def has_controls(name):
    """Does <Name>_SK carry an animator's control rig?"""
    ob = bpy.data.objects.get('%s_SK' % name)
    return ob is not None and any(b.name.startswith(RIG_PREFIXES) for b in ob.data.bones)


def armature_of(asset):
    """The skeleton that is being skinned: the stand-in of a re-skin when there is one, else <Name>_SK."""
    return next((o for o in bpy.data.objects if o.get('gm_stand_in') == asset), None) or bpy.data.objects['%s_SK' % asset]


def _new_armature(name, force, stand_in=False):
    """Fresh <Name>_SK, active and in edit mode. Refuses to throw away a skeleton that already has controls.
    stand_in: <Name>_SK_new next to the rigged one, until finish_skeleton()."""
    an = '%s_SK' % name
    for o in [o for o in bpy.data.objects if o.get('gm_stand_in') == name]:      # left over from a run that stopped
        data = o.data
        bpy.data.objects.remove(o)
        bpy.data.armatures.remove(data)
    ob = None if stand_in else bpy.data.objects.get(an)
    if stand_in:
        an += '_new'
    if ob is not None:
        if has_controls(name) and not force:
            raise RuntimeError("%s already has animator controls - stand_in=True re-skins and keeps them, force=True with the "
                               "user's OK deletes the animator's rig" % an)
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.armatures.remove(data)
    arm = bpy.data.armatures.new(an)
    ob = bpy.data.objects.new(an, arm)
    _coll('%s_Rig' % name).objects.link(ob)
    arm.display_type = 'STICK'
    ob.show_in_front = True
    ob['gm_asset_rig'] = name
    if stand_in:
        ob['gm_stand_in'] = name
    return ob


class _editing:
    """Edit mode on one armature, then the mode, selection and active object from before."""
    def __init__(self, ob):
        self.ob = ob

    def __enter__(self):
        vl = bpy.context.view_layer
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        self.keep = (vl.objects.active, [o for o in vl.objects if o.select_get()])
        for o in vl.objects:
            o.select_set(o == self.ob)
        vl.objects.active = self.ob
        bpy.ops.object.mode_set(mode='EDIT')
        return self.ob.data.edit_bones

    def __exit__(self, *a):
        vl = bpy.context.view_layer
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in vl.objects:
            o.select_set(o in self.keep[1])
        vl.objects.active = self.keep[0]


def build_skeleton(name, bones, force=False, stand_in=False):
    """Create/replace the deform armature <Name>_SK from a bone list (object at origin, scale 1, rest = bind pose)."""
    ob = _new_armature(name, force, stand_in)
    with _editing(ob) as edit:
        eb = {}
        for b in bones:
            e = edit.new(b['name'])
            e.head, e.tail = V(b['head']), V(b['tail'])
            if (e.tail - e.head).length < 1e-4:
                e.tail = e.head + V((0, 0, 0.02))
            e.use_deform = b.get('deform', True)
            eb[b['name']] = e
        for b in bones:
            if b.get('parent'):
                eb[b['name']].parent = eb[b['parent']]
                eb[b['name']].use_connect = False
        # roll: Z-up / forward-facing bone rolls so rotations read the same on both sides
        for e in edit:
            e.align_roll(V((0, -1, 0)) if abs((e.tail - e.head).normalized().z) > 0.7 else V((0, 0, 1)))
    return ob


# ---------------------------------------------------------------- existing engine skeleton
def read_fbx(path):
    """Bones straight out of a binary FBX file, so no importer can hide a mistake.
    {'bones': {name: {parent, local, world, scale}}, 'others': nodes that are no bones, 'meta': global settings}."""
    from io_scene_fbx import parse_fbx
    child = lambda e, n: next((c for c in e.elems if c.id == n), None)

    def props(e):
        p = child(e, b'Properties70')
        return {q.props[0].decode(): q.props[4:] for q in p.elems} if p else {}
    root, version = parse_fbx.parse(path)
    objects, links = child(root, b'Objects'), child(root, b'Connections')
    models = {e.props[0]: e for e in objects.elems if e.id == b'Model'}
    up = {c.props[1]: c.props[2] for c in links.elems if c.props[0] == b'OO' and c.props[1] in models and c.props[2] in models}
    nodes = {}
    for uid, e in models.items():
        p = props(e)
        rad = lambda k: [math.radians(a) for a in p.get(k, (0, 0, 0))]
        s = tuple(p.get('Lcl Scaling', (1, 1, 1)))
        turn = Euler(rad('PreRotation')).to_matrix() @ Euler(rad('Lcl Rotation')).to_matrix()
        nodes[uid] = dict(name=e.props[1].split(b'\0')[0].decode(), kind=e.props[2].decode(), scale=s,
                          local=Matrix.LocRotScale(V(p.get('Lcl Translation', (0, 0, 0))), turn, V(s)))

    def world(uid):
        return world(up[uid]) @ nodes[uid]['local'] if uid in up else nodes[uid]['local']
    out = dict(bones={}, others={}, version=version, meta={k: v[0] for k, v in props(child(root, b'GlobalSettings')).items() if v})
    for uid, n in nodes.items():
        item = dict(parent=nodes[up[uid]]['name'] if uid in up else None, local=n['local'], world=world(uid), scale=n['scale'], kind=n['kind'])
        out['bones' if n['kind'] in ('LimbNode', 'Root') else 'others'][n['name']] = item
    return out


def bones_of(armature):
    """The deform bones of an armature in the same form as read_fbx()['bones'] (armature units)."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    return {b.name: dict(parent=b.parent.name if b.parent else None, world=b.matrix_local.copy(), scale=(1, 1, 1),
                         local=b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy())
            for b in arm.data.bones if not b.name.startswith(RIG_PREFIXES)}


def turn_between(a, b):
    """Angle in degrees between two rotations. Exact for small angles too."""
    d = np.array(a.to_3x3().normalized()) - np.array(b.to_3x3().normalized())
    return math.degrees(2 * math.asin(min(1, np.linalg.norm(d) / math.sqrt(8))))


def compare_bones(a, b):
    """Largest differences of two skeletons that must be the same (LODs, the untouched engine skeleton)."""
    both = set(a) & set(b)
    r = dict(missing=sorted(set(a) - set(b)), extra=sorted(set(b) - set(a)),
             wrong_parents=sorted(n for n in both if a[n]['parent'] != b[n]['parent'] and a[n]['parent'] in a))
    r['move'] = round(max([(a[n][k].translation - b[n][k].translation).length for n in both for k in ('local', 'world')], default=0), 4)
    r['turn_deg'] = round(max([turn_between(a[n][k], b[n][k]) for n in both for k in ('local', 'world')], default=0), 4)
    r['scale'] = round(max([abs(x - y) for n in both for x, y in zip(a[n]['scale'], b[n]['scale'])], default=0), 5)
    r['ok'] = not (r['missing'] or r['extra'] or r['wrong_parents']) and r['move'] < 0.01 and r['turn_deg'] < 0.01 and r['scale'] < 1e-3
    return r


def round_trip(source_fbx, out_fbx):
    """First proof for an engine skeleton: the untouched bones go through Blender and the export settings of this skill, and
    must come out the same. Works in a temporary scene."""
    src = read_fbx(source_fbx)['bones']
    main = bpy.context.window.scene
    tmp = bpy.data.scenes.new('TMP_round_trip')
    bpy.context.window.scene = tmp
    ob = None
    try:
        bones = {n: (b['parent'] if b['parent'] in src else None, np.array(b['world'].translation), np.array(b['world'].to_3x3().normalized()))
                 for n, b in src.items()}
        ob = build_fitted('TMP_round_trip', bones, unit=1.0)
        fx = _lib('fbx_export')
        name = os.path.basename(out_fbx)
        fx['export'](ob.name, [], 'x', os.path.dirname(out_fbx), mesh_name=name, exporter='builtin', opts=fx['ENGINE_OPTS'], armature_node='Armature')
        return compare_bones(src, read_fbx(out_fbx)['bones'])
    finally:
        bpy.context.window.scene = main
        if ob is not None:
            data = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.armatures.remove(data)
        c = bpy.data.collections.get('TMP_round_trip_Rig')
        if c:
            bpy.data.collections.remove(c)
        bpy.data.scenes.remove(tmp)


SPINE = ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01')
JOINTS = {'clavicle': 'clavicle', 'upperarm': 'shoulder', 'lowerarm': 'elbow', 'hand': 'wrist', 'thigh': 'hip', 'calf': 'knee',
          'foot': 'ankle', 'ball': 'ball'}
LIMBS = (('clavicle', 'upperarm'), ('upperarm', 'lowerarm'), ('lowerarm', 'hand'), ('thigh', 'calf'), ('calf', 'foot'))
FOLLOW = {'ik_foot_l': 'foot_l', 'ik_foot_r': 'foot_r', 'ik_hand_gun': 'hand_r', 'ik_hand_l': 'hand_l', 'ik_hand_r': 'hand_r'}
FLIP = np.array([-1.0, 1, 1])


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _shortest(a, b):
    return np.array(V(a).rotation_difference(V(b)).to_matrix())


def _frame(x, side):
    x = _unit(x)
    y = _unit(np.asarray(side) - x * (np.asarray(side) @ x))
    return np.stack([x, y, np.cross(x, y)], 1)


def fit_engine(source, lm, source_unit=0.01):
    """Move an engine skeleton onto a body: {bone: (parent, place in metres, 3x3 rotation)}.
    source: read_fbx(...)['bones'] of the engine's own mesh (facing -Y, names of the UE4 or UE5 mannequin).
    Every bone is turned from its direction in the engine to the direction on this body by the shortest way, so the axis that
    runs along a limb stays the same one. Feet and toes keep the engine's axes exactly (they say how the sole lies on the
    ground). Bones without a landmark (twist, helper, missing fingers) keep their place on the bone above, scaled."""
    M = {n: (np.array(b['world'].translation) * source_unit, np.array(b['world'].to_3x3().normalized())) for n, b in source.items()}
    parent = {n: b['parent'] if b['parent'] in source else None for n, b in source.items()}
    place, turn, size = {}, {}, {}                         # turn: how far a bone is turned away from the engine's
    same = np.eye(3)
    length = np.linalg.norm

    def put(n, p, d, k):
        place[n], turn[n], size[n] = np.asarray(p, float), d, k

    def toward(n, to, p, q, start=same):
        """Turns bone n from its direction in the engine (to bone `to`) to p -> q."""
        if n in M and to in M:
            put(n, p, _shortest(start @ (M[to][0] - M[n][0]), np.asarray(q) - np.asarray(p)) @ start,
                length(np.asarray(q) - np.asarray(p)) / max(length(M[to][0] - M[n][0]), 1e-9))
    root = next(n for n in M if parent[n] is None)
    a, b = np.array(lm['pelvis'], float), np.array(lm['neck'], float)
    ma, mb = M['pelvis'][0], M['neck_01'][0]
    whole = length(b - a) / length(mb - ma)
    put(root, (0, 0, 0), same, whole)
    # Spine: the engine's own curve, scaled, on the line from our pelvis to our neck. The same for the neck up to the head
    row = [n for n in SPINE if n in M]
    lean = _shortest(mb - ma, b - a)
    chain = {n: a + lean @ (M[n][0] - ma) * whole for n in row}
    h, mh = np.array(lm['head'], float), M['head'][0]
    k = length(h - b) / length(mh - mb)
    if 'neck_02' in M:
        chain['neck_02'] = b + _shortest(mh - mb, h - b) @ (M['neck_02'][0] - mb) * k
        row.append('neck_02')
    chain['head'] = h
    row.append('head')
    for n, nxt in zip(row, row[1:]):
        toward(n, nxt, chain[n], chain[nxt])
    put('head', h, same, whole)
    for s in ('_l', '_r'):
        def P(key):
            if s == '_r' and key + '_r' in lm:
                return np.array(lm[key + '_r'], float)
            return np.array(lm[key], float) * (1 if s == '_l' else FLIP)
        for n, nxt in LIMBS:
            toward(n + s, nxt + s, P(JOINTS[n]), P(JOINTS[nxt]))
        # The hand has two directions that count: to the middle finger and across the knuckles. With only the first one the
        # fingers would curl sideways
        w, hand = P('wrist'), 'hand' + s
        if all(f + '_1' in lm for f in ('index', 'middle', 'pinky')):
            f0 = _frame(M['middle_01' + s][0] - M[hand][0], M['index_01' + s][0] - M['pinky_01' + s][0])
            f1 = _frame(P('middle_1') - w, P('index_1') - P('pinky_1'))
            put(hand, w, f1 @ f0.T, length(P('middle_1') - w) / length(M['middle_01' + s][0] - M[hand][0]))
        else:
            d, start = P('hand_tip') - w, turn['lowerarm' + s]
            put(hand, w, _shortest(start @ (M['middle_03' + s][0] - M[hand][0]), d) @ start,
                length(d) / max(length(M['middle_03' + s][0] - M[hand][0]) * 1.12, 1e-9))
        for f in FINGERS:
            if f + '_1' not in lm:
                continue
            row = [(n + s, key) for n, key in ((f + '_metacarpal', f + '_0'), (f + '_01', f + '_1'), (f + '_02', f + '_2'), (f + '_03', f + '_3'))
                   if n + s in M]
            at = [P(key) if key in lm else w + turn[hand] @ (M[n][0] - M[hand][0]) * size[hand] for n, key in row]
            for i in range(len(row) - 1):
                toward(row[i][0], row[i + 1][0], at[i], at[i + 1], turn[hand])
            # The last bone has no bone after it, but in the engine its X axis runs along the finger, on the right side against it
            n = row[-1][0]
            x = M[n][1][:, 0] * (1 if s == '_l' else -1)
            put(n, at[-1], _shortest(turn[hand] @ x, P(f + '_tip') - at[-1]) @ turn[hand], size[hand])
        put('foot' + s, P('ankle'), same, whole)
        if 'ball' + s in M:
            put('ball' + s, P('ball'), same, whole)
    for n, to in FOLLOW.items():
        if n in M and to in place and length(M[n][0] - M[to][0]) < 1e-3:
            put(n, place[to], turn[to] @ M[to][1] @ M[n][1].T, whole)

    def rest(n):
        """Everything else stays on the bone above as in the engine, scaled with it."""
        if n not in place:
            up = parent[n]
            rest(up)
            put(n, place[up] + turn[up] @ (M[n][0] - M[up][0]) * size[up], turn[up], size[up])
    for n in M:
        rest(n)
    return {n: (parent[n], place[n], turn[n] @ M[n][1]) for n in M}


def extra_bones(rows):
    """Own bones below an engine skeleton (face, ears, cloth, tail), in the form of fit_engine(). Each row:
    names (one for each piece), parent, points (metres, one more than names), hinge (the axis a bend turns around).
    X runs along the bone, Z is the hinge; on the right side all axes are turned round, as on the mannequin.
    Names ending in _l are mirrored to _r."""
    out = {}
    for r in rows:
        above = r['parent']
        for i, n in enumerate(r['names']):
            p, q = np.array(r['points'][i], float), np.array(r['points'][i + 1], float)
            x = _unit(q - p)
            z = np.array(r.get('hinge', (-1, 0, 0)), float)
            if abs(_unit(z) @ x) > 0.95:
                z = np.array([0.0, 0, 1]) if abs(x[2]) < 0.9 else np.array([0.0, -1, 0])
            z = _unit(z - x * (z @ x))
            m = np.stack([x, np.cross(z, x), z], 1)
            out[n] = (above, p, m)
            if n.endswith('_l') and not r.get('single'):
                up = above[:-2] + '_r' if above.endswith('_l') else above
                out[n[:-2] + '_r'] = (up, p * FLIP, -(FLIP[:, None] * m))
            above = n
    return out


def build_fitted(name, bones, unit=100.0, force=False, stand_in=False):
    """<Name>_SK from {bone: (parent, place in metres, rotation)}. unit 100: 1 Blender unit is 1 cm, as in Unreal, and the scene
    is set to it, so no node of the FBX needs a scale. The weights scale the mesh by arm['unit']."""
    ob = _new_armature(name, force, stand_in)
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = 'METRIC', 0.01
    ob['unit'] = unit
    reach = {}
    for n, (up, p, _) in bones.items():
        if up:
            reach.setdefault(up, []).append(np.linalg.norm(p - bones[up][1]))
    small = max(np.linalg.norm(p) for _, p, _ in bones.values()) * 0.006
    with _editing(ob) as edit:
        for n, (up, p, r) in bones.items():
            b = edit.new(n)
            size = max([d for d in reach.get(n, []) if d > small / 2], default=small * 2) * 0.4
            b.head, b.tail = (0, 0, 0), (0, max(size, small) * unit, 0)      # bones do not point down the limb: length is only for the eye
            m = Matrix(np.asarray(r).tolist()).to_4x4()
            m.translation = V((np.asarray(p) * unit).tolist())
            b.matrix = m
        for n, (up, _, _) in bones.items():
            if up:
                edit[n].parent = edit[up]
    return ob


NEXT = dict([('pelvis', 'spine_01'), ('spine_01', 'spine_02'), ('spine_02', 'spine_03'), ('spine_03', 'spine_04'), ('spine_04', 'spine_05')]
            + [(a + s, b + s) for s in ('_l', '_r') for a, b in LIMBS]
            + [('%s_%02d%s' % (f, k, s), '%s_%02d%s' % (f, k + 1, s)) for s in ('_l', '_r') for f in FINGERS for k in (1, 2)])


def check_engine(bones, source, own_ok=True):
    """Compare a fitted skeleton (bones_of an armature, or read_fbx of the export) with the engine's: every name and parent,
    the axis along each limb, sizes 1, and the right side as the mirror image of the left. errors must be []."""
    errors, warnings = [], []
    miss = sorted(set(source) - set(bones))
    own = sorted(set(bones) - set(source))
    if miss:
        errors.append('engine bones missing: %s' % miss)
    if own and not own_ok:
        errors.append('bones the engine does not know: %s' % own)
    both = [n for n in source if n in bones]
    wrong = [n for n in both if source[n]['parent'] in source and source[n]['parent'] != bones[n]['parent']]
    if wrong:
        errors.append('other parent than in the engine: %s' % wrong)
    inner = [n for n in both if bones[n]['parent'] in own]
    if inner:
        errors.append('own bones inside the engine chain above: %s' % inner)
    if any(max(abs(v - 1) for v in b['scale']) > 1e-4 for b in bones.values()):
        errors.append('bones with a scale')

    def along(t, n, m):
        return t[n]['world'].to_3x3().normalized().transposed() @ (t[m]['world'].translation - t[n]['world'].translation).normalized()
    off = {n: round(math.degrees(along(source, n, m).angle(along(bones, n, m))), 1) for n, m in NEXT.items() if n in both and m in both}
    bad = {n: a for n, a in off.items() if a > 1}
    if bad:
        errors.append('another axis runs along the limb than in the engine (deg): %s' % bad)
    turn = {}
    for n in bones:
        r = n[:-2] + '_r'
        if n.endswith('_l') and r in bones and not n.startswith('ik_') and (n not in source or r in source):
            want = Matrix(-(FLIP[:, None] * np.array(bones[n]['world'].to_3x3().normalized())))
            a = turn_between(want, bones[r]['world'])
            if a > 1:
                turn[n] = round(a, 1)
    if turn:
        warnings.append('right side is not the mirror image of the left (deg): %s' % turn)
    return dict(ok=not errors, errors=errors, warnings=warnings, bones=len(bones), own=own, largest_axis_deg=max(off.values(), default=0))


# ---------------------------------------------------------------- what a part belongs to, in words; bones for loose parts and props
# (words a modeler writes, bones that stand for them: the first one the skeleton has)
WORDS = (('upper eyelid|upper lid|eyelid|lid|lids', ('eyelid', 'head')), ('lower eyelid|lower lid', ('eyelid_low', 'head')), ('eyebrow|brow', ('brow', 'head')),
         ('mouth corner', ('mouth_corner', 'head')), ('upper teeth|skull|head|hair|face|helmet', ('head',)), ('jaw|chin|lower teeth', ('jaw', 'head')),
         ('tongue', ('tongue', 'jaw', 'head')), ('nose|snout', ('nose_01', 'head')), ('ear', ('ear_01', 'head')), ('eye|eyeball', ('eye', 'head')),
         ('neck|throat', ('neck', 'neck_01')), ('clavicle|collar bone|collarbone', ('clavicle',)),
         ('upper arm|upperarm|shoulder|biceps', ('upperarm', 'arm')), ('forearm|fore arm|lower arm|lowerarm|elbow', ('lowerarm', 'arm')),
         ('arm', ('arm', 'upperarm')), ('wrist|hand|palm|fist', ('hand',)), ('thumb', ('thumb_01', 'hand')), ('finger|fingers', ('hand',)),
         ('thigh|upper leg', ('thigh', 'leg')), ('calf|shin|lower leg|knee', ('calf', 'leg')), ('leg', ('leg', 'thigh')),
         ('ankle|foot|heel', ('foot',)), ('toe|toes|ball', ('ball', 'foot')), ('hip|hips|pelvis|belt|waist|buttocks', ('pelvis',)),
         ('chest|torso|ribs|ribcage|upper back|back', ('chest', 'spine_05', 'spine_04', 'spine_03', 'spine_02')),
         ('belly|stomach|spine|abdomen|lower back', ('spine', 'spine_02', 'spine_01')), ('root|ground', ('root',)))
WORDS = tuple((re.compile(r'\b(?:%s)\b' % w), bones) for w, bones in WORDS)


def owner(text, names, side=None):
    """The bone a handoff text means: a bone name, or words such as 'left forearm' and 'brow of its side'. `side` ('L' or 'R') helps when
    the text names none. None when nothing fits."""
    if text in names:
        return text
    t = re.sub(r'[_\s]+', ' ', text.lower())
    m = re.search(r'\b(left|right|l|r)\b', t)
    side = m.group(1)[0].upper() if m else side
    hits = sorted((h.start(), -len(h.group()), i) for i, (w, _) in enumerate(WORDS) if (h := w.search(t)))
    bones = list(WORDS[hits[0][2]][1]) if hits else []
    plain = '_'.join(w for w in t.split() if w not in ('left', 'right', 'l', 'r'))      # any other bone: 'wing_01 left'
    for b in [plain] + bones:
        n = b if b in names else side_name(names, b, side) if side else None
        if n:
            return n
    return None


def extra_rows(handoff, bones=(), engine=False):
    """Bones for `chains` (wings, tails, legs of an animal), `loose` (ears, hair, cloth) and `pivots` (visor, wheel) of a handoff.
    bones: the list from biped() or the dict from fit_engine(), to find what each one hangs on when the handoff has no `parent`.
    Returns (rows for biped(extra=) or extra_bones(), {part pattern: dict(points, bones, sided)} for skin_weights extra_rules(),
    {bone: parent that was guessed})."""
    if isinstance(bones, dict):
        have = [(n, np.array(p, float), np.array(p, float)) for n, (_, p, _) in bones.items() if not n.startswith('ik_') and '_twist_' not in n]
        if 'head' in bones and 'head_top' in handoff.get('landmarks', {}):
            have.append(('head', np.array(bones['head'][1], float), np.array(handoff['landmarks']['head_top'], float)))
    else:
        have = [(b['name'], np.array(b['head'], float), np.array(b['tail'], float)) for b in bones if '_twist_' not in b['name']]
    H = handoff.get('height') or 1.0
    rows, rules, guessed, taken = [], {}, {}, {n for n, _, _ in have}
    items = []
    for name, v in (handoff.get('chains') or {}).items():
        v = v if isinstance(v, dict) else dict(points=v)
        items.append((name, v['points'], v.get('parent'), v.get('part'), v))
    for pat, v in (handoff.get('loose') or {}).items():
        items.append((re.sub(r'[*?\[\]]+', '', pat), v['points'], v.get('parent'), pat, v))
    for name, v in (handoff.get('pivots') or {}).items():
        p, a = np.array(v['point'], float), np.array(v.get('axis') or (0, 0, 1), float)
        items.append((name, [p, p + a / np.linalg.norm(a) * 0.05 * H], v.get('parent'), v.get('part'), v))
    lone = {n.lower()[:-2] for n, *_ in items if n.lower().endswith('_l')} & {n.lower()[:-2] for n, *_ in items if n.lower().endswith('_r')}
    for name, points, up, pat, v in items:
        base = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', name.strip('_')).lower()
        side = base[-1].upper() if base[-2:] in ('_l', '_r') else None
        if side is None and pat and re.search(r'_(\?|\*|\[LR\]|\[RL\])$', pat) and abs(points[0][0]) > 0.02 * H:
            side = 'L' if points[0][0] > 0 else 'R'       # 'Ear_?': one entry for both
        base = re.sub(r'_[lr]$', '', base)
        P = [np.array(p, float) for p in points]
        if side == 'R' and base not in lone:              # measured on the right side only: the pair is built from the left one
            P, side = [p * (-1, 1, 1) for p in P], 'L'
        pair = side == 'L' and base not in lone
        n = len(P) - 1
        name_of = lambda b, s: b if not s else '%s_%s' % (b, s.lower()) if engine else '%s_%s' % (s, b)
        mine = [name_of(base if n == 1 else '%s_%02d' % (base, i + 1), side) for i in range(n)]
        clash = [b for b in mine if b in taken]
        if clash:
            raise ValueError('%s: the skeleton already has bones called %s, give it another name' % (name, clash))
        names = [b for b, _, _ in have]
        above = owner(up, names, side) if up else None
        if up and above is None:
            raise ValueError("%s: parent '%s' is no bone (%s)" % (name, up, ', '.join(names)))
        if above is None:
            near = [(_far(P[0], a, b), i, m) for i, (m, a, b) in enumerate(have) if m not in ('root', 'center_of_mass', 'interaction')]
            above = min(near)[2] if near else 'root'
            guessed[mine[0]] = above
        if engine:
            rows.append(dict(names=mine, parent=above, points=[tuple(p) for p in P], hinge=v.get('hinge', (-1, 0, 0)), single=not pair))
        else:
            rows += [dict(name=b, head=tuple(P[i]), tail=tuple(P[i + 1]), parent=mine[i - 1] if i else above) for i, b in enumerate(mine)]
        for i, b in enumerate(mine):
            have.append((b, P[i], P[i + 1]))
            taken.add(b)
            if pair:
                have.append((_other(b), P[i] * (-1, 1, 1), P[i + 1] * (-1, 1, 1)))
        for q in ([pat] if isinstance(pat, str) else pat or []):
            q = q[:-1] + '?' if pair and q[-2:] in ('_L', '_R') else q
            rules[q] = dict(points=[tuple(p) for p in P], bones=mine, sided=pair)
    return rows, rules, guessed


def _far(p, a, b):
    d = b - a
    t = np.clip((p - a) @ d / max(d @ d, 1e-12), 0, 1)
    return round(float(np.linalg.norm(p - a - d * t)), 5)


def _other(n):
    return 'R_' + n[2:] if n.startswith('L_') else n[:-2] + '_r' if n.endswith('_l') else n


def creature(handoff):
    """Bone list for anything that is no biped, from the handoff alone: root, then its chains in their order (put the spine first), loose parts
    and pivots. A chain hangs on its `parent`, or on the nearest bone before it. Returns (bones, rules, guessed) as extra_rows()."""
    H = handoff.get('height') or 1.0
    root = dict(name='root', head=(0, 0, 0), tail=(0, -0.1 * H, 0), parent=None)
    rows, rules, guessed = extra_rows(handoff, [root])
    return [root] + rows + [_mirror(b) for b in rows if b['name'].startswith('L_') and _other(b['name']) not in {r['name'] for r in rows}], rules, guessed


def finish_skeleton(name, engine='Generic'):
    """Last step of skeleton.py, after skinning and the checks: twist bones driven, the engine's names, and after a re-skin the new skin moves
    from the stand-in to the rigged skeleton, whose bones and controls stay as they are. Returns (armature, report)."""
    arm, kept = armature_of(name), bpy.data.objects.get('%s_SK' % name)
    rep = {}
    if engine and engine != 'Generic' and not arm.get('engine_fbx'):
        eng = _lib('engine_skeletons')
        rep['renamed'] = eng['rename'](arm.name, engine, extras=True)
    arm['engine'] = engine or 'Generic'
    drive_twists(arm)
    if arm is kept:
        return arm, rep
    skins = [o for o in bpy.data.objects if o.parent is arm]
    have = {b.name for b in kept.data.bones}
    used = {o.vertex_groups[g.group].name for o in skins for v in o.data.vertices for g in v.groups if g.weight > 0}
    if used - have:
        raise RuntimeError("the new skin needs bones the rigged skeleton has not: %s. A new skeleton (FORCE=True, the user's OK) needs rig_config.py "
                           'again' % sorted(used - have))
    ku, au = kept.get('unit', 1.0), arm.get('unit', 1.0)
    if ku != au:
        raise RuntimeError('the rigged skeleton has %s units a metre, the new one %s: not the same kind of skeleton' % (ku, au))
    size = max(b.head_local.length for b in arm.data.bones)
    moved = {b.name: round((b.head_local - kept.data.bones[b.name].head_local).length / au, 4) for b in arm.data.bones if b.name in have}
    moved = {n: d for n, d in moved.items() if d * au > 0.005 * size}
    for o in skins:
        m = o.matrix_world.copy()
        for md in o.modifiers:
            if md.type == 'ARMATURE':
                md.object = kept
        o.parent, o.matrix_parent_inverse, o.matrix_world = kept, kept.matrix_world.inverted(), m
    for k in ('engine', 'engine_fbx'):
        if k in arm and k not in kept:
            kept[k] = arm[k]
    data = arm.data
    bpy.data.objects.remove(arm)
    bpy.data.armatures.remove(data)
    rep['reskin'] = dict(ok=not moved, controls='kept', moved=moved)
    if moved:
        print("WARNING: these joints are at another place in the new model (m): %s. The skin follows the OLD joints. FORCE=True (the user's OK), "
              'then rig_config.py, puts the skeleton there' % moved)
    return kept, rep


# ---------------------------------------------------------------- twist bones, LODs, sockets
def side_name(names, base, side='L'):
    """The bone `base` ('upperarm') of one side, whatever the naming: L_upperarm, upperarm_l or LeftUpperArm. None when there is none."""
    s = side.upper()
    return next((n for n in ('%s_%s' % (s, base), '%s_%s' % (base, s.lower()), {'L': 'Left', 'R': 'Right'}[s] + _human(base)) if n in names), None)


def _human(base):
    """'lowerarm_twist_01' -> 'LowerArmTwist01', the way Unity and Godot name bones."""
    for a, b in (('upperarm', 'upper_arm'), ('lowerarm', 'lower_arm'), ('thigh', 'upper_leg'), ('calf', 'lower_leg')):
        base = base.replace(a, b)
    return ''.join(p[:1].upper() + p[1:] for p in base.split('_'))


_is_twist = lambda n: '_twist_' in n or 'Twist' in n


def drive_twists(armature):
    """Twist bones follow the roll of the hand and foot, and hold back the roll of the shoulder and hip. Run after build_rig
    (it clears constraints), and for pose tests. Returns the bones it drives."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    pb, done = arm.pose.bones, []
    for side in 'LR':
        for limb, end in (('upperarm', None), ('lowerarm', 'hand'), ('thigh', None), ('calf', 'foot')):
            base, tip = side_name(pb, limb, side), side_name(pb, end, side) if end else None
            if base is None:
                continue
            tw = [t for k in (1, 2) if (t := side_name(pb, '%s_twist_%02d' % (limb, k), side))]
            for k, n in enumerate(tw):
                p = pb[n]
                for c in [c for c in p.constraints if c.name == 'Twist']:
                    p.constraints.remove(c)
                con = p.constraints.new('COPY_ROTATION')
                con.name, con.target, con.subtarget = 'Twist', arm, tip or base
                con.target_space = con.owner_space = 'LOCAL'
                # the axis along the limb: Y on skeletons built here, X on Unreal's
                nxt = next(c for c in arm.data.bones[base].children if not _is_twist(c.name) and not c.name.startswith(RIG_PREFIXES))
                v = arm.data.bones[base].matrix_local.to_3x3().inverted() @ (nxt.head_local - arm.data.bones[base].head_local)
                ax = max(range(3), key=lambda i: abs(v[i]))
                con.use_x, con.use_y, con.use_z = (ax == i for i in range(3))
                con.euler_order = ('XYZ', 'YXZ', 'ZXY')[ax]
                if tip is None:
                    setattr(con, 'invert_' + 'xyz'[ax], True)
                con.influence = 1.0 - k / len(tw) if tip is None else (len(tw) - k) / (len(tw) + 1.0) + 0.15
                con.mix_mode = 'REPLACE'
                done.append(n)
    return done


# Whole names, not parts of names: an eyepatch, an earring or a hair clip is no face bone
_SIDES = r'(?:[LR]_|Left|Right)?(?:%s)(?:_[lr])?'
FACE = re.compile(_SIDES % (r'eye|eyelid|eyelid_low|brow|brow_out|mouth_corner|cheek|lip_up|lip_low|(?:nose|tongue)(?:_\d+)?|'
                            r'Eye|Eyelid|EyelidLow|Brow|BrowOut|MouthCorner|Cheek'))
FAR = re.compile(_SIDES % (r'jaw|Jaw|(?:thumb|index|middle|ring|pinky)_(?:\d+|metacarpal)|'
                           r'(?:Thumb|Index|Middle|Ring|Little)(?:Metacarpal|Proximal|Intermediate|Distal)|'
                           r'\w+_twist_\d+|\w+Twist\d+|\w+_twistCor_\d+|\w+_correctiveRoot'))


def strip_list(armature, level, loose=(), keep=()):
    """Bones a far LOD can lose: level 1 the face, from level 2 on also jaw, fingers, twist bones and `loose` (patterns for ears,
    hair, cloth, tail). `keep`: bones with a socket. A bone goes only when everything below it goes too, as in Unreal."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    if level < 1:
        return []
    bones = [b for b in arm.data.bones if not b.name.startswith(RIG_PREFIXES)]
    far = lambda n: FAR.fullmatch(n) or any(fnmatch.fnmatchcase(n, p) for p in loose)
    hit = {b.name for b in bones if FACE.fullmatch(b.name) or (level > 1 and far(b.name))} - set(keep)
    return [b.name for b in bones if b.name in hit and all(c.name in hit for c in b.children_recursive if not c.name.startswith(RIG_PREFIXES))]


def unreal_socket(armature, bone, matrix):
    """Socket for Unreal from a world matrix in the bind pose (armature units; X forward): place in cm and rotation (x, y, z, w)
    relative to the bone. SOCKET_ objects in the FBX only work on static meshes, so a script in the engine adds these.
    For skeletons in cm made by build_fitted()."""
    arm = bpy.data.objects[armature] if isinstance(armature, str) else armature
    m = arm.data.bones[bone].matrix_local.inverted() @ matrix
    t, q = m.translation, m.to_quaternion()
    return dict(bone=bone, location=[round(v, 4) for v in (t.x, -t.y, t.z)], rotation=[round(v, 7) for v in (-q.x, q.y, -q.z, q.w)])
