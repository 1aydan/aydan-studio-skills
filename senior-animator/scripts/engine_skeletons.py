# Engine skeletons (library): bone lists, the template -> engine name table, and renaming a Blender armature to match.
#   g = {'__file__': p := os.path.join(SKILL, 'scripts', 'engine_skeletons.py')}; exec(open(p).read(), g)
#   g['rename'](ARM, 'Unreal 5')          before the rig: deform bones get the engine's names (weights follow)
#   g['SIDE_TOKENS']['Unreal 5']          pass to analyze() / draft_rig_config()
#   g['add_helpers'](ARM, 'Unreal 5')     after build_rig: Unreal's ik_*/weapon_* bones (re-run with the rig)
#   g['check'](ARM, 'Unreal 5')           matched / missing core bones / custom bones the engine does not define
# Sources
#   Unreal 5, Unreal 4  Bone lists exported from the editor, in export order. Names are exact.
#   Unity   HumanBodyBones: https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/humanbodybones.md
#           Root is added to the table, because Humanoid has no root bone.
#   Godot   SkeletonProfileHumanoid: https://docs.godotengine.org/en/stable/classes/class_skeletonprofilehumanoid.html
#   Generic keeps the character's own names. Quadruped rows are a convention only: no engine defines a standard quadruped.
# To add an engine: add a column to BONES and entries to COLUMNS, LISTS and SIDE_TOKENS.

UE5_MANNY = """
root center_of_mass ik_foot_root ik_foot_l ik_foot_r ik_hand_root ik_hand_gun ik_hand_l ik_hand_r interaction
pelvis spine_01 spine_02 spine_03 spine_04 spine_05
clavicle_l clavicle_out_l clavicle_scap_l upperarm_l lowerarm_l hand_l
index_metacarpal_l index_01_l index_02_l index_03_l middle_metacarpal_l middle_01_l middle_02_l middle_03_l
pinky_metacarpal_l pinky_01_l pinky_02_l pinky_03_l ring_metacarpal_l ring_01_l ring_02_l ring_03_l
thumb_01_l thumb_02_l thumb_03_l weapon_l wrist_inner_l wrist_outer_l
lowerarm_correctiveRoot_l lowerarm_bck_l lowerarm_fwd_l lowerarm_in_l lowerarm_out_l
lowerarm_twist_01_l lowerarm_twist_02_l
upperarm_correctiveRoot_l upperarm_bck_l upperarm_fwd_l upperarm_in_l upperarm_out_l
upperarm_twist_01_l upperarm_twistCor_01_l upperarm_twist_02_l upperarm_bicep_l upperarm_tricep_l upperarm_twistCor_02_l
clavicle_pec_l clavicle_pec_r
clavicle_r clavicle_out_r clavicle_scap_r upperarm_r lowerarm_r hand_r
index_metacarpal_r index_01_r index_02_r index_03_r middle_metacarpal_r middle_01_r middle_02_r middle_03_r
pinky_metacarpal_r pinky_01_r pinky_02_r pinky_03_r ring_metacarpal_r ring_01_r ring_02_r ring_03_r
thumb_01_r thumb_02_r thumb_03_r weapon_r wrist_inner_r wrist_outer_r
lowerarm_correctiveRoot_r lowerarm_bck_r lowerarm_fwd_r lowerarm_in_r lowerarm_out_r
lowerarm_twist_01_r lowerarm_twist_02_r
upperarm_correctiveRoot_r upperarm_bck_r upperarm_fwd_r upperarm_in_r upperarm_out_r
upperarm_twist_01_r upperarm_twistCor_01_r upperarm_twist_02_r upperarm_bicep_r upperarm_tricep_r upperarm_twistCor_02_r
neck_01 neck_02 head spine_04_latissimus_l spine_04_latissimus_r sword_holder sword_holder2 sword_holder3
thigh_l calf_l calf_correctiveRoot_l calf_kneeBack_l calf_knee_l calf_twist_01_l calf_twist_02_l calf_twistCor_02_l
foot_l ankle_bck_l ankle_fwd_l ball_l
thigh_correctiveRoot_l thigh_bck_l thigh_bck_lwr_l thigh_fwd_l thigh_fwd_lwr_l thigh_in_l thigh_out_l
thigh_twist_01_l thigh_twistCor_01_l thigh_twist_02_l thigh_twistCor_02_l
thigh_r calf_r calf_correctiveRoot_r calf_kneeBack_r calf_knee_r calf_twist_01_r calf_twist_02_r calf_twistCor_02_r
foot_r ankle_bck_r ankle_fwd_r ball_r
thigh_correctiveRoot_r thigh_bck_lwr_r thigh_bck_r thigh_fwd_lwr_r thigh_fwd_r thigh_in_r thigh_out_r
thigh_twist_01_r thigh_twistCor_01_r thigh_twist_02_r thigh_twistCor_02_r
""".split()

UE4_MANNEQUIN = """
root ik_foot_root ik_foot_l ik_foot_r ik_hand_root ik_hand_gun ik_hand_l ik_hand_r
pelvis spine_01 spine_02 spine_03
clavicle_l upperarm_l lowerarm_l hand_l
index_01_l index_02_l index_03_l middle_01_l middle_02_l middle_03_l
pinky_01_l pinky_02_l pinky_03_l ring_01_l ring_02_l ring_03_l thumb_01_l thumb_02_l thumb_03_l
weapon_l lowerarm_twist_01_l upperarm_twist_01_l
clavicle_r upperarm_r lowerarm_r hand_r
index_01_r index_02_r index_03_r middle_01_r middle_02_r middle_03_r
pinky_01_r pinky_02_r pinky_03_r ring_01_r ring_02_r ring_03_r thumb_01_r thumb_02_r thumb_03_r
weapon_r lowerarm_twist_01_r upperarm_twist_01_r
neck_01 head sword_holder
thigh_l calf_l calf_twist_01_l foot_l ball_l thigh_twist_01_l
thigh_r calf_r calf_twist_01_r foot_r ball_r thigh_twist_01_r
""".split()

UNITY_HUMANOID = """
Hips Spine Chest UpperChest Neck Head Jaw LeftEye RightEye
LeftShoulder LeftUpperArm LeftLowerArm LeftHand RightShoulder RightUpperArm RightLowerArm RightHand
LeftUpperLeg LeftLowerLeg LeftFoot LeftToes RightUpperLeg RightLowerLeg RightFoot RightToes
LeftThumbProximal LeftThumbIntermediate LeftThumbDistal LeftIndexProximal LeftIndexIntermediate LeftIndexDistal
LeftMiddleProximal LeftMiddleIntermediate LeftMiddleDistal LeftRingProximal LeftRingIntermediate LeftRingDistal
LeftLittleProximal LeftLittleIntermediate LeftLittleDistal
RightThumbProximal RightThumbIntermediate RightThumbDistal RightIndexProximal RightIndexIntermediate RightIndexDistal
RightMiddleProximal RightMiddleIntermediate RightMiddleDistal RightRingProximal RightRingIntermediate RightRingDistal
RightLittleProximal RightLittleIntermediate RightLittleDistal
""".split()

GODOT_HUMANOID = """
Root Hips Spine Chest UpperChest Neck Head Jaw LeftEye RightEye
LeftUpperLeg LeftLowerLeg LeftFoot LeftToes RightUpperLeg RightLowerLeg RightFoot RightToes
LeftShoulder LeftUpperArm LeftLowerArm LeftHand
LeftThumbMetacarpal LeftThumbProximal LeftThumbDistal LeftIndexProximal LeftIndexIntermediate LeftIndexDistal
LeftMiddleProximal LeftMiddleIntermediate LeftMiddleDistal LeftRingProximal LeftRingIntermediate LeftRingDistal
LeftLittleProximal LeftLittleIntermediate LeftLittleDistal
RightShoulder RightUpperArm RightLowerArm RightHand
RightThumbMetacarpal RightThumbProximal RightThumbDistal RightIndexProximal RightIndexIntermediate RightIndexDistal
RightMiddleProximal RightMiddleIntermediate RightMiddleDistal RightRingProximal RightRingIntermediate RightRingDistal
RightLittleProximal RightLittleIntermediate RightLittleDistal
""".split()

COLUMNS = ('Unreal 5', 'Unreal 4', 'Unity', 'Godot')

BONES = [
    # template, Unreal 5, Unreal 4, Unity, Godot
    # body
    ('root', 'root', 'root', 'Root',                   'Root'),
    ('pelvis', 'pelvis', 'pelvis', 'Hips',                   'Hips'),
    ('spine_01', 'spine_01', 'spine_01', 'Spine',                  'Spine'),
    ('spine_02', 'spine_02', 'spine_02', 'Chest',                  'Chest'),
    ('spine_03', 'spine_03', 'spine_03', 'UpperChest',             'UpperChest'),
    ('spine_04', 'spine_04', None, None,                     None),
    ('spine_05', 'spine_05', None, None,                     None),
    ('neck_01', 'neck_01', 'neck_01', 'Neck',                   'Neck'),
    ('neck_02', 'neck_02', None, None,                     None),
    ('head', 'head', 'head', 'Head',                   'Head'),
    # arm
    ('L_clavicle', 'clavicle_l', 'clavicle_l', 'LeftShoulder',           'LeftShoulder'),
    ('L_upperarm', 'upperarm_l', 'upperarm_l', 'LeftUpperArm',           'LeftUpperArm'),
    ('L_lowerarm', 'lowerarm_l', 'lowerarm_l', 'LeftLowerArm',           'LeftLowerArm'),
    ('L_hand', 'hand_l', 'hand_l', 'LeftHand',               'LeftHand'),
    # roll bones
    ('L_upperarm_twist_01', 'upperarm_twist_01_l', 'upperarm_twist_01_l', None, None),
    ('L_upperarm_twist_02', 'upperarm_twist_02_l', None, None, None),
    ('L_lowerarm_twist_01', 'lowerarm_twist_01_l', 'lowerarm_twist_01_l', None, None),
    ('L_lowerarm_twist_02', 'lowerarm_twist_02_l', None, None, None),
    ('L_thigh_twist_01', 'thigh_twist_01_l', 'thigh_twist_01_l', None, None),
    ('L_thigh_twist_02', 'thigh_twist_02_l', None, None, None),
    ('L_calf_twist_01', 'calf_twist_01_l', 'calf_twist_01_l', None, None),
    ('L_calf_twist_02', 'calf_twist_02_l', None, None, None),
    # palm
    ('L_index_metacarpal', 'index_metacarpal_l', None, None, None),
    ('L_middle_metacarpal', 'middle_metacarpal_l', None, None, None),
    ('L_ring_metacarpal', 'ring_metacarpal_l', None, None, None),
    ('L_pinky_metacarpal', 'pinky_metacarpal_l', None, None, None),
    # fingers
    ('L_thumb_01', 'thumb_01_l', 'thumb_01_l', 'LeftThumbProximal',      'LeftThumbMetacarpal'),
    ('L_thumb_02', 'thumb_02_l', 'thumb_02_l', 'LeftThumbIntermediate',  'LeftThumbProximal'),
    ('L_thumb_03', 'thumb_03_l', 'thumb_03_l', 'LeftThumbDistal',        'LeftThumbDistal'),
    ('L_index_01', 'index_01_l', 'index_01_l', 'LeftIndexProximal',      'LeftIndexProximal'),
    ('L_index_02', 'index_02_l', 'index_02_l', 'LeftIndexIntermediate',  'LeftIndexIntermediate'),
    ('L_index_03', 'index_03_l', 'index_03_l', 'LeftIndexDistal',        'LeftIndexDistal'),
    ('L_middle_01', 'middle_01_l', 'middle_01_l', 'LeftMiddleProximal',     'LeftMiddleProximal'),
    ('L_middle_02', 'middle_02_l', 'middle_02_l', 'LeftMiddleIntermediate', 'LeftMiddleIntermediate'),
    ('L_middle_03', 'middle_03_l', 'middle_03_l', 'LeftMiddleDistal',       'LeftMiddleDistal'),
    ('L_ring_01', 'ring_01_l', 'ring_01_l', 'LeftRingProximal',       'LeftRingProximal'),
    ('L_ring_02', 'ring_02_l', 'ring_02_l', 'LeftRingIntermediate',   'LeftRingIntermediate'),
    ('L_ring_03', 'ring_03_l', 'ring_03_l', 'LeftRingDistal',         'LeftRingDistal'),
    ('L_pinky_01', 'pinky_01_l', 'pinky_01_l', 'LeftLittleProximal',     'LeftLittleProximal'),
    ('L_pinky_02', 'pinky_02_l', 'pinky_02_l', 'LeftLittleIntermediate', 'LeftLittleIntermediate'),
    ('L_pinky_03', 'pinky_03_l', 'pinky_03_l', 'LeftLittleDistal',       'LeftLittleDistal'),
    # leg
    ('L_thigh', 'thigh_l', 'thigh_l', 'LeftUpperLeg',           'LeftUpperLeg'),
    ('L_calf', 'calf_l', 'calf_l', 'LeftLowerLeg',           'LeftLowerLeg'),
    ('L_foot', 'foot_l', 'foot_l', 'LeftFoot',               'LeftFoot'),
    ('L_ball', 'ball_l', 'ball_l', 'LeftToes',               'LeftToes'),
    # face (face_rig.py; the Unreal names are our own convention, the mannequins have no face bones)
    ('jaw', 'jaw', 'jaw', 'Jaw', 'Jaw'),
    ('L_eye', 'eye_l', 'eye_l', 'LeftEye', 'LeftEye'),
    ('L_eyelid', 'eyelid_l', 'eyelid_l', None, None),
    ('L_eyelid_low', 'eyelid_low_l', 'eyelid_low_l', None, None),
    ('L_brow', 'brow_l', 'brow_l', None, None),
    ('L_brow_out', 'brow_out_l', 'brow_out_l', None, None),
    ('L_cheek', 'cheek_l', 'cheek_l', None, None),
    ('L_mouth_corner', 'mouth_corner_l', 'mouth_corner_l', None, None),
    # quadruped only (convention)
    ('L_scapula', 'scapula_l', 'scapula_l', 'LeftShoulder',           'LeftShoulder'),
    ('L_hock', 'hock_l', 'hock_l', 'LeftHock',               'LeftHock'),
    ('L_front_paw', 'front_paw_l', 'front_paw_l', 'LeftFrontPaw',           'LeftFrontPaw'),
    ('L_hind_paw', 'hind_paw_l', 'hind_paw_l', 'LeftHindPaw',            'LeftHindPaw'),
    ('tail_01', 'tail_01', 'tail_01', 'Tail01',                 'Tail01'),
    ('tail_02', 'tail_02', 'tail_02', 'Tail02',                 'Tail02'),
    ('tail_03', 'tail_03', 'tail_03', 'Tail03',                 'Tail03'),
]


LISTS = {'Unreal 5': UE5_MANNY, 'Unreal 4': UE4_MANNEQUIN, 'Unity': UNITY_HUMANOID, 'Godot': GODOT_HUMANOID}
ENGINES = COLUMNS + ('Generic',)
SIDE_TOKENS = {'Unreal 5': ('_l', '_r'), 'Unreal 4': ('_l', '_r'), 'Unity': ('Left', 'Right'), 'Godot': ('Left', 'Right')}

# skeleton_builder.py biped() names -> template names
ALIASES = {'spine': 'spine_01', 'chest': 'spine_02', 'neck': 'neck_01'}
# the humanoid every engine needs (Unity's 15 required bones)
CORE = ['pelvis', 'spine_01', 'head'] + [s + b for s in ('L_', 'R_') for b in
                                         ('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot')]

# Unreal's extra bones, biped only: (name, parent, joint it sits on and follows). Parents come first.
_UNREAL_IK = [
    ('ik_foot_root', 'root', 'root'),
    ('ik_foot_l', 'ik_foot_root', 'foot_l'),
    ('ik_foot_r', 'ik_foot_root', 'foot_r'),
    ('ik_hand_root', 'root', 'root'),
    ('ik_hand_gun', 'ik_hand_root', 'hand_r'),
    ('ik_hand_l', 'ik_hand_gun', 'hand_l'),
    ('ik_hand_r', 'ik_hand_gun', 'hand_r'),
    ('weapon_l', 'hand_l', 'hand_l'),
    ('weapon_r', 'hand_r', 'hand_r'),
]
HELPERS = {'Unreal 5': [('center_of_mass', 'root', 'root'), ('interaction', 'root', 'root')] + _UNREAL_IK,
           'Unreal 4': _UNREAL_IK}
NON_ANIMATED = {'center_of_mass', 'interaction'}


def _right(name, engine):
    if engine.startswith('Unreal'):
        return name[:-2] + '_r'
    return 'Right' + name[len('Left'):]


def _table(engine):
    column = COLUMNS.index(engine) + 1
    table = {}
    for row in BONES:
        name = row[column]
        if name:
            table[row[0]] = name
            if row[0].startswith('L_'):
                table['R_' + row[0][2:]] = _right(name, engine)
    return table


TABLES = {engine: _table(engine) for engine in COLUMNS}


def _sided(name, engine):
    """A bone of the character's own in the engine's style: L_ear_01 -> ear_01_l or LeftEar01, so controls and clips see its side."""
    side, base = name[0], name[2:]
    if engine.startswith('Unreal'):
        return '%s_%s' % (base, side.lower())
    for a, b in (('upperarm', 'upper_arm'), ('lowerarm', 'lower_arm'), ('thigh', 'upper_leg'), ('calf', 'lower_leg')):
        base = base.replace(a, b)
    return {'L': 'Left', 'R': 'Right'}[side] + ''.join(p[:1].upper() + p[1:] for p in base.split('_'))


def rename(armature, engine, aliases=None, extras=False):
    """Rename deform bones to the engine's names; bones not in the table keep theirs. Blender updates vertex groups.
    extras=True (skeleton.py does): L_ and R_ bones that are not in the table get the engine's side ending too.
    aliases: {bone: template name} for skeletons with other names, e.g. {'UpperArm.L': 'L_upperarm'}.
    Returns {old: new}. Run before the rig: rig configs and actions refer to deform bones by name."""
    import bpy
    if engine == 'Generic':
        return {}
    arm = bpy.data.objects[armature]
    names = [b.name for b in arm.data.bones]
    if any(n.startswith('CTRL_') for n in names):
        raise RuntimeError('Rename before building the rig: %s already has controls' % armature)
    aliases = dict(ALIASES, **(aliases or {}))
    plan = {n: TABLES[engine].get(aliases.get(n, n)) for n in names}
    if extras:
        plan = {n: new or (_sided(n, engine) if n[:2] in ('L_', 'R_') else None) for n, new in plan.items()}
    plan = {old: new for old, new in plan.items() if new and new != old}
    wanted = list(plan.values())
    clashes = sorted({n for n in wanted if wanted.count(n) > 1 or n in names})
    if clashes:
        raise ValueError('Two bones want the same engine name: %s. Fix with aliases.' % clashes)
    for old, new in plan.items():
        arm.data.bones[old].name = new
    return plan


def add_helpers(armature, engine):
    """Add the engine's helper bones as unweighted deform bones so they export, following their joints. build_rig
    removes every constraint, so call this after it. Bones already on the armature are kept. Returns the bones added."""
    import bpy
    if engine not in HELPERS:
        return []
    arm = bpy.data.objects[armature]
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    added, helpers = [], []
    for name, parent, joint in HELPERS[engine]:
        if joint not in eb or parent not in eb:          # a one-armed creature skips that side
            continue
        helpers.append((name, joint))
        if name not in eb and arm.get('engine_fbx'):     # fitted from the engine's own mesh: it has all bones it needs
            helpers.pop()
            continue
        if name not in eb:
            b, src = eb.new(name), eb[joint]
            b.head, b.tail, b.roll = src.head.copy(), src.tail.copy(), src.roll
            b.parent = eb[parent]
            b.use_deform, b.use_connect = True, False
            added.append(name)
    bpy.ops.object.mode_set(mode='POSE')
    for name, joint in helpers:
        pb = arm.pose.bones[name]
        for c in [c for c in pb.constraints if c.name == 'Engine']:
            pb.constraints.remove(c)
        if name not in NON_ANIMATED:
            con = pb.constraints.new('COPY_TRANSFORMS')
            con.name, con.target, con.subtarget = 'Engine', arm, joint
    bpy.ops.object.mode_set(mode='OBJECT')
    if 'DEF' in arm.data.collections:
        for name in added:
            arm.data.collections['DEF'].assign(arm.data.bones[name])
    return added


def check(armature, engine):
    """Compare an armature with the engine's list. missing = core humanoid bones it lacks (bipeds only);
    custom = bones the engine does not define, which is fine for hair, tails and props."""
    import bpy
    if engine == 'Generic':
        return {'matched': [], 'missing': [], 'custom': []}
    names = [b.name for b in bpy.data.objects[armature].data.bones if not b.name.startswith(('CTRL_', 'MCH_', 'SNAP_'))]
    table = TABLES[engine]
    official = set(LISTS[engine]) | {table['root']}
    return {'matched': [n for n in names if n in official],
            'missing': [table[t] for t in CORE if table[t] not in names],
            'custom': [n for n in names if n not in official]}
