# Handoff to the Senior Animator (library): the finished, checked mesh in its bind pose + everything the animator must know to
# rig it, as handoff.json (read by the animator's scripts) and handoff.md (read by people). The modeler makes no skeleton,
# weights, bone poses, face bones or clips.
#   ho = lib('handoff')
#   ho['posed'](point, part)                          landmark built in the concept pose -> where it is in the bind pose
#   ho['measure_eye']('<Name>_Eye_L')                 dict(center, radius, part) of a round eyeball
#   ho['write'](NAME, SLUG, DATA)                     checks DATA against the model, writes both files here and into
#                                                     <senior-animator>/assets/<slug>/ (sibling skill found by its SKILL.md name)
#   ho['check_handoff'](DATA)                         the check alone: dict(ok, errors, warnings)
#
# DATA (metres, facing -Y, Z up, the character's LEFT side = +X and the middle; patterns match part names without the asset name)
#   height, pose ('A' | 'T' | text), style, engine, deforming (True: skin that bends, False: rigid parts)
#   landmarks   {name: (x, y, z)} joints measured on the concept. Bipeds: BIPED below. Fingers: thumb, index, middle, ring, pinky
#               with _1 _2 _3 _tip (and _0 in the palm). A right side that is not the mirror image: name + '_r'
#   chains      {name: [(x, y, z), ...] or dict(points=[...], parent='spine_02', part='Wing_L')} joints of other limbs (legs of an animal,
#               wings): name with _l = mirrored. No biped: all of it, the spine first
#   rigid       {pattern: what it belongs to}, in the words of a body: 'head', 'left forearm', 'brow of its side'
#   clothes     {pattern: region} skin that follows the body below it: 'Sleeve_?': 'arm', 'Shirt': 'trunk'
#   loose       {pattern: dict(points=[root, ..., tip], parent='head', note='...')} hair, cloth, ears, tail: get bones that swing
#   pivots      {name: dict(point, axis, part, parent, note)} moving props: lids, wheels, triggers, hinges
#   face        None = no face that moves, on purpose. Else dict(eye=dict(center, radius, part), lids=dict(up, low) middle of each
#               lid edge, brow=dict(inner, outer), mouth=[middle, ..., left corner], jaw=dict(hinge, chin), nose=dict(root, tip),
#               tongue=dict(root, tip), cheek=(x, y, z), parts=dict(teeth_up=..., teeth_low=..., tongue=...)); nose, tongue, cheek optional
#   A body in one piece carries the vertex groups region_arm, region_hand, region_leg, region_foot, region_head (REGIONS, soft where they
#   meet, both sides in one group); the rest is trunk. A body in pieces is named Arm_L, Hand_L, Leg_L, Foot_L, Head, Torso.
#   notes       [text, ...]
#
# Older assets: biped(), build_skeleton(), skin_*(), check(), pose_test() moved to the animator. The end of this file forwards
# them, so every existing assets/<slug>/handoff.py keeps working.
import bpy, os, re, math, json, fnmatch
from mathutils import Vector, Matrix

V = Vector
VERSION = 1
ANIMATOR_NAME = 'senior-animator'     # sibling skill that receives the handoff (found next to this skill)
BIPED = ('pelvis', 'spine', 'chest', 'neck', 'head', 'head_top', 'clavicle', 'shoulder', 'elbow', 'wrist', 'hand_tip', 'hip', 'knee',
         'ankle', 'ball', 'toe')
MIDDLE = BIPED[:6]
REGIONS = ('arm', 'hand', 'leg', 'foot', 'head')       # the same list as in senior-animator scripts/skin_weights.py
PIECES = ('arm', 'upperarm', 'forearm', 'lowerarm', 'hand', 'fingers', 'leg', 'thigh', 'shin', 'calf', 'foot', 'toes', 'head', 'torso', 'trunk', 'chest',
          'belly', 'pelvis', 'hips', 'neck')
FACE_PIECES = ('*Eye*', '*Lid*', '*Brow*', '*Teeth*', '*Tongue*')
FACE_NEEDS = {'eye': ('center', 'radius'), 'lids': ('up', 'low'), 'brow': ('inner', 'outer'), 'jaw': ('hinge', 'chin'), 'nose': ('root', 'tip'),
              'tongue': ('root', 'tip')}
try:                                   # libraries are exec'd with {'__file__': path} (SKILL.md "Running scripts")
    _here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    raise RuntimeError("exec this library with g = {'__file__': path_to_this_file}")


def _load(path):
    g = {'__file__': path}
    exec(open(path, encoding='utf-8').read(), g)
    return g


def _lib(name):
    """Load a sibling library into a fresh namespace."""
    return _load(os.path.join(_here, name + '.py'))


def animator_dir():
    """Folder of the Senior Animator skill: a sibling of this skill whose SKILL.md says `name: senior-animator`
    (works for the repo layout and for ~/.claude/skills or <project>/.claude/skills installs). None if missing."""
    parent = os.path.dirname(os.path.dirname(_here))
    for d in sorted(os.listdir(parent)):
        sk = os.path.join(parent, d, 'SKILL.md')
        if os.path.isfile(sk):
            head = open(sk, encoding='utf-8').read(600)
            if 'name: %s' % ANIMATOR_NAME in head:
                return os.path.join(parent, d)
    return None


def _parts(asset):
    return [o for o in bpy.data.objects if o.get('gm_asset') == asset and o.type == 'MESH'
            and not o.get('gm_collision') and not o.get('gm_cutter')]


def finished(asset):
    """What the animator gets: the soft game meshes when soft.py made some, else the parts."""
    return [o for o in bpy.data.objects if o.get('gm_game_mesh') == asset] or _parts(asset)


# ---------------------------------------------------------------- measuring
def posed(point, group_part):
    """Where a point built in the rest/concept pose ends up after model_kit.set_pose/pose_group (uses the part's
    stored gm_rest). Lets landmarks measured in the concept pose follow the bind pose."""
    o = group_part if isinstance(group_part, bpy.types.Object) else bpy.data.objects[group_part]
    bpy.context.view_layer.update()
    if 'gm_rest' not in o:
        return V(point)
    rest = Matrix([o['gm_rest'][i * 4:i * 4 + 4] for i in range(4)])
    return (o.matrix_world @ rest.inverted()) @ V(point)


def measure_eye(part):
    """Middle and radius of an eyeball that is a part of its own."""
    o = bpy.data.objects[part]
    bpy.context.view_layer.update()
    p = [o.matrix_world @ v.co for v in o.data.vertices]
    lo, hi = (V([f(q[i] for q in p) for i in range(3)]) for f in (min, max))
    return dict(center=tuple((lo + hi) / 2), radius=max(hi - lo) / 2, part=o.get('gm_part', o.name))


# ---------------------------------------------------------------- check
def _plain(x):
    """Vectors, tuples and numpy numbers -> json."""
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, str) or x is None or isinstance(x, bool):
        return x
    if hasattr(x, '__iter__'):
        return [_plain(v) for v in x]
    return round(float(x), 6) if not isinstance(x, int) else x


def check_handoff(data):
    """Is the handoff complete, and do its numbers fit the model? errors: the animator cannot start. warnings: look again."""
    D, errors, warnings = _plain(data), [], []
    obs = [bpy.data.objects[n] for n in D.get('meshes', []) if n in bpy.data.objects]
    if not obs:
        return dict(ok=False, errors=['no mesh parts'], warnings=[])
    qa = _lib('mesh_qa')
    lo, hi = qa['_bounds'](obs, bpy.context.evaluated_depsgraph_get())
    H = hi.z - lo.z
    if not D.get('blend'):
        errors.append('save the .blend first: the animator loads the parts from it')
    for key in ('height', 'pose', 'style', 'engine'):
        if not D.get(key):
            errors.append('%s is missing' % key)
    if D.get('height') and abs(D['height'] - H) > 0.03 * H:
        warnings.append('height %.3f m, the mesh has %.3f m (fine when hair or a hat adds to it)' % (D['height'], H))
    lm, chains = D.get('landmarks') or {}, D.get('chains') or {}
    if not lm and not chains and not D.get('pivots'):
        errors.append('no landmarks, chains or pivots: nothing says where it moves')
    if lm:
        gone = [k for k in BIPED if k not in lm]
        if gone:
            errors.append('landmarks missing: %s (animals and machines use chains)' % gone)
        for k, p in lm.items():
            if k in MIDDLE and abs(p[0]) > 0.01 * H:
                warnings.append('%s is not on the middle line (x %.3f)' % (k, p[0]))
            elif k not in MIDDLE and not k.endswith('_r') and p[0] <= 0:
                errors.append("%s is not on the character's left side (+X)" % k)
        if 'shoulder' in lm and 'elbow' in lm:
            d = V(lm['elbow']) - V(lm['shoulder'])
            a = math.degrees(math.atan2(math.hypot(d.x, d.y), -d.z))
            D['arm_angle_deg'] = data['arm_angle_deg'] = round(a, 1)
            if D.get('pose') == 'A' and not 25 <= a <= 60:
                warnings.append('upper arm %.0f deg from vertical, an A-pose has about 40' % a)
            if D.get('pose') == 'T' and a < 75:
                warnings.append('upper arm %.0f deg from vertical, a T-pose has 90' % a)
    # joints must lie inside the body, else the skin shears
    points = dict({k: p for k, p in lm.items() if k not in ('head_top', 'toe', 'hand_tip', 'ball') and not k.endswith('_tip')},
                  **{'%s %d' % (n, i + 1): p for n, c in chains.items() for i, p in enumerate((c['points'] if isinstance(c, dict) else c)[:-1])})
    out = qa['outside'](obs, points, 0.01 * H)
    if out:
        warnings.append('joints outside the mesh (m from the surface): %s' % out)
    names = [o.get('gm_part', o.name) for o in obs]
    has = lambda pats: [n for n in names if any(fnmatch.fnmatch(n, q) for q in pats)]
    for key in ('rigid', 'loose', 'clothes'):
        for pat in D.get(key) or {}:
            if not has([pat]):
                errors.append('%s: no part is called %s' % (key, pat))
    moved = [q for v in list((D.get('pivots') or {}).values()) + [c for c in chains.values() if isinstance(c, dict)] if v.get('part')
             for q in ([v['part']] if isinstance(v['part'], str) else v['part'])]
    errors += ['pivots or chains: no part is called %s' % q for q in moved if not has([q])]
    errors += ['loose: %s needs points from root to tip' % k for k, v in (D.get('loose') or {}).items() if len((v or {}).get('points') or ()) < 2]
    errors += ["clothes: '%s' for %s is none of %s" % (r, k, REGIONS + ('trunk',)) for k, r in (D.get('clothes') or {}).items() if r not in REGIONS + ('trunk',)]
    a = animator_dir()
    words = os.path.join(a, 'scripts', 'skeleton_builder.py') if a else ''
    if os.path.isfile(words):                              # the animator reads these words, so ask its own dictionary
        known = _load(words)['owner']
        full = {s + b for b in ('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball', 'clavicle', 'eye', 'eyelid', 'brow') for s in ('L_', 'R_')}
        full |= {'root', 'pelvis', 'spine', 'chest', 'neck', 'head', 'jaw'} | {re.sub(r'_[lr]$', '', k.lower()) for k in chains}
        errors += ["rigid: '%s' for %s is no part of a body the animator knows (say 'left forearm', 'head', 'brow of its side')" % (t, k)
                   for k, t in (D.get('rigid') or {}).items() if lm and known(t, full, 'L') is None]
    # regions of a one-piece body, and parts nobody will know what to do with
    groups = {n: sorted(g.name[7:] for g in o.vertex_groups if g.name.startswith('region_')) for n, o in zip(names, obs)}
    want = sorted({r.replace('region_', '', 1) for r in D.get('regions') or []} - {r for g in groups.values() for r in g})
    if want:
        errors.append('regions: no part has the vertex group %s' % ['region_' + r for r in want])
    for n, g in groups.items():
        if set(g) - set(REGIONS):
            errors.append('%s: region names the animator does not know: %s (there are %s, the rest is trunk)' % (n, sorted(set(g) - set(REGIONS)), REGIONS))
        elif g and set(REGIONS) - set(g):
            warnings.append('%s has no region_%s' % (n, ', region_'.join(r for r in REGIONS if r not in g)))
    swing = list(D.get('loose') or {}) + moved             # named _L stands for both sides
    told = set(has(list(D.get('rigid') or {}) + list(D.get('clothes') or {}) + swing + [q[:-1] + 'R' for q in swing if q.endswith('_L')]))
    if D.get('face'):
        told |= set(has(FACE_PIECES))
    if D.get('deforming'):
        told |= {n for n in names if groups[n] or re.sub(r'_[LR]$', '', n).lower().replace('_', '') in PIECES}
    left = sorted(set(names) - told)
    if left and (lm or D.get('deforming')):
        warnings.append('parts nobody assigned (rigid, loose, clothes; a one-piece body needs region_ vertex groups): %s' % left)
    if any(o.get('gm_game_mesh') for o in obs) and lm:
        warnings.append('soft game mesh: all that was fused is one part and follows one bone. Keep what moves out of it (SEPARATE in soft.py)')
    F = D.get('face')
    eyes = has(['Eye_*', 'Eye', 'Eyeball*', '*_Eye_*'])
    if 'face' not in D or isinstance(F, str):
        errors.append('face is not answered: describe it, or say face=None when nothing in the face will ever move')
        F = None
    elif not F and D.get('face_wanted'):
        errors.append('the brief wants a face that moves, the handoff says face=None')
    elif not F and eyes:
        warnings.append('face=None, but there are eyes (%s): this character will never blink. Only with the user\'s yes' % eyes)
    if F:
        gaps = ['%s.%s' % (k, p) for k, ps in FACE_NEEDS.items() if F.get(k) for p in ps if F[k].get(p) is None]
        gaps += ['mouth (2 points or more, middle to corner)'] if F.get('mouth') and len(F['mouth']) < 2 else []
        if gaps:
            errors.append('face is only half described: %s' % gaps)
            F = {k: v for k, v in F.items() if not any(g.startswith(k) for g in gaps)}
        lost = [k for k in ('eye', 'lids', 'mouth', 'jaw') if not F.get(k)]
        if lost:
            warnings.append('face without %s: the animator cannot move that' % lost)
        r = qa['face_parts'](obs, dict(eyes=[F['eye']] if F.get('eye') else None, lids=F.get('lids'), **(F.get('parts') or {})))
        errors += r['errors']
        warnings += r['warnings']
    if D.get('deforming') and lm:
        warnings += qa['joint_rings'](obs, lm)
    return dict(ok=not errors, errors=errors, warnings=warnings)


# ---------------------------------------------------------------- write
def write(asset, slug, data, asset_dir=None, force=False):
    """handoff.json + handoff.md in assets/<slug>/, and the same as handoff_from_modeler.* for the animator (its own notes.md is
    never touched). Errors stop it unless force. If the animator skill is not installed next to this one, `animator` is None:
    tell the user where to put the skill."""
    D = dict(version=VERSION, asset=asset, slug=slug, blend=bpy.data.filepath.replace('\\', '/'), facing='-Y', up='Z', unit='m',
             meshes=[o.name for o in finished(asset)], **data)
    D['regions'] = sorted({g.name for o in finished(asset) for g in o.vertex_groups if g.name.startswith('region_')} | set(data.get('regions') or []))
    rep = check_handoff(D)
    if not rep['ok'] and not force:
        raise RuntimeError('handoff not ready:\n- ' + '\n- '.join(rep['errors']))
    D = dict(_plain(D), check=rep)
    asset_dir = asset_dir or os.path.join(os.path.dirname(_here), 'assets', slug)
    adir = animator_dir()
    out = dict(modeler=os.path.join(asset_dir, 'handoff.json'), animator=None, **rep)
    targets = [(asset_dir, 'handoff')]
    if adir:
        targets.append((os.path.join(adir, 'assets', slug), 'handoff_from_modeler'))
        out['animator'] = os.path.join(targets[1][0], 'handoff_from_modeler.json')
    for folder, name in targets:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(D, fh, indent=1)
        with open(os.path.join(folder, name + '.md'), 'w', encoding='utf-8') as fh:
            fh.write(_page(D))
    return out


def _page(D):
    lines = ['# %s - handoff to Senior Animator' % D['asset'], '',
             '- File: `%s`, %d parts tagged `gm_asset = %s` (mesh only: no skeleton, no weights)' % (D['blend'] or '(unsaved)', len(D['meshes']), D['asset']),
             '- Facing %s, %s up, metres, height %s m, bind pose %s%s' % (D['facing'], D['up'], D.get('height'), D.get('pose'),
                 ', upper arm %s deg from vertical' % D['arm_angle_deg'] if 'arm_angle_deg' in D else ''),
             '- %s. Style %s, engine %s' % ('Skin that bends' if D.get('deforming') else 'Rigid parts', D.get('style'), D.get('engine'))]

    def table(title, rows):
        if rows:
            lines.extend(['', '## ' + title, ''] + rows)
    show = lambda v: json.dumps(v) if isinstance(v, (dict, list)) else str(v)
    for title, key in (('Joints (m, left side and middle)', 'landmarks'), ('Joint chains (m)', 'chains'), ('Rigid parts and what they belong to', 'rigid'),
                       ('Clothes and the skin they follow', 'clothes'),
                       ('Loose parts', 'loose'), ('Pivots of moving props', 'pivots'), ('Face', 'face')):
        table(title, ['- %s: %s' % (k, show(v)) for k, v in (D.get(key) or {}).items()])
    if not D.get('face'):
        table('Face', ['- nothing in the face moves, on purpose'])
    table('Regions (vertex groups)', ['- ' + r for r in D.get('regions') or []])
    table('Notes', ['- ' + n for n in D.get('notes') or []])
    table('Check', ['- ' + x for x in D['check']['errors'] + D['check']['warnings']] or ['- clean'])
    table('Next', ['- Senior Animator: skeleton, weights, face, pose tests, controls, clips and the SK_ export. A mesh that cannot bend comes',
                   '  back as from_animator.md in this asset folder.'])
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------- older assets (skeleton and skin now live in the animator)
OLD = ('biped', 'build_skeleton', 'nearest_bone', 'part_map', 'skin_rigid', 'skin_auto', 'check', 'pose_test', '_mirror', '_seg_dist',
       '_coll', '_joined_copy', '_bind', '_hide_parts')


def _forward():
    """Thin forwarder: the old names of this file, from the animator's skeleton_builder.py and skin_weights.py."""
    a = animator_dir()
    paths = [os.path.join(a, 'scripts', n + '.py') for n in ('skeleton_builder', 'skin_weights')] if a else []
    if paths and all(os.path.isfile(p) for p in paths):
        both = {}
        for p in paths:
            both.update(_load(p))
        return {n: both[n] for n in OLD}

    def missing(name):
        def fn(*a, **k):
            raise RuntimeError('%s() moved to the senior-animator skill. Install that skill next to senior-modeler (same folder) to run '
                               'this older handoff.' % name)
        return fn
    return {n: missing(n) for n in OLD}


globals().update(_forward())


def write_handoff(asset, slug, info, asset_dir=None):
    """Notes of an older handoff.py that still rigs its asset: handoff.md here + handoff_from_modeler.md for the animator."""
    arm = bpy.data.objects['%s_SK' % asset]
    lines = ['# %s - handoff to Senior Animator' % asset, '',
             '- File: `%s`' % (bpy.data.filepath or '(unsaved - save first)'),
             '- Armature: `%s` (%d deform bones), mesh: `%s`, collection `%s_Rig`' % (
                 arm.name, len([b for b in arm.data.bones if b.use_deform]), info.get('mesh', asset), asset),
             '- Facing -Y, Z up, metres, height %.3f m, bind pose: %s' % (info.get('height', 0), info.get('pose', '?')),
             '- Side tokens: `L_` / `R_` prefixes (lowercase bone names). FACING = \'-Y\', SIDE_TOKENS = (\'L_\', \'R_\')',
             '- Skin: %s' % info.get('skin', '?'),
             '- Style: %s (animation style still to be chosen in the animator intake)' % info.get('style', '?'), '',
             '## Bones', '']
    for b in arm.data.bones:
        lines.append('- `%s` <- %s' % (b.name, b.parent.name if b.parent else '(root)'))
    for title, key in (('Part -> bone map', 'map'), ('Spring / secondary candidates', 'springs'),
                       ('Notes for the animator', 'notes')):
        val = info.get(key)
        if val:
            lines += ['', '## ' + title, '']
            lines += ['- %s: %s' % (k, v) for k, v in sorted(val.items())] if isinstance(val, dict) else ['- ' + x for x in val]
    lines += ['', '## Next (Senior Animator skill)', '',
              '1. `inspect_character.analyze(\'%s\', \'%s\')` + `snapshot()` - confirm facing -Y and side tokens L_/R_.' % (arm.name, info.get('mesh', asset)),
              '2. `draft_rig_config(...)` into `assets/%s/rig_config.py`; IK on legs (and arms if needed).' % slug,
              '3. Ask the animation style + clip list, then clips.py / export.py (SK_%s.fbx first).' % asset]
    text = '\n'.join(lines) + '\n'
    asset_dir = asset_dir or os.path.join(os.path.dirname(_here), 'assets', slug)
    adir = animator_dir()
    out = dict(modeler=os.path.join(asset_dir, 'handoff.md'),
               animator=os.path.join(adir, 'assets', slug, 'handoff_from_modeler.md') if adir else None)
    for p in out.values():
        if p:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w', encoding='utf-8') as fh:
                fh.write(text)
    return out
