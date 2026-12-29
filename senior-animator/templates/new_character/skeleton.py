# <CHARACTER> - skeleton, weights and face from the modeler's handoff. Run in this character's own .blend (assets/<slug>/<Char>_anim.blend).
#   p = r"<skill>\assets\<slug>\skeleton.py"; g = {'__file__': p}; exec(open(p).read(), g); g['REPORT']
# Builds <Name>_SK + the skinned mesh <Name>, checks both, renders pose sheets, gives the engine's names. Then rig_config.py.
# Run it again after the mesh changed: a skeleton that already has controls stays as it is and only gets the new skin.
# FORCE=True builds a new skeleton instead and deletes the controls: only with the user's OK.
import os
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))  # this character's folder: assets/<slug>/ (outputs land here)
SKILL = os.path.dirname(os.path.dirname(HERE))     # the skill folder


def lib(name):
    g = {'__file__': os.path.join(SKILL, 'scripts', name + '.py')}
    exec(open(g['__file__'], encoding='utf-8').read(), g)
    return g


sk, sw, fr = lib('skeleton_builder'), lib('skin_weights'), lib('face_rig')

# ---------------------------------------------------------------- TODO decisions (SKILL.md section 2)
ENGINE = 'Unreal 5'          # 'Unreal 5' | 'Unreal 4' | 'Unity' | 'Godot' | 'Generic': whose names the bones get
ENGINE_FBX = None            # path of the engine's own skeletal mesh = use that skeleton; None = custom skeleton
BUDGET = 110                 # bones agreed with the user
FACE = 'small'               # 'small' | 'full' | None = nothing in the face moves, only with the user's yes
RIGID = {}                   # {part pattern: bone} where the handoff's words do not name the right one
RULES = {}                   # {part pattern: bone or rule} for parts nothing below covers, or to replace a rule. Clothes: the rule of the skin below

HO = sk['read_handoff'](HERE)
N, LM, F, H = HO['asset'], HO.get('landmarks') or {}, HO.get('face') if FACE else None, HO['height']
if FACE and not F:
    raise RuntimeError("the handoff describes no face, but FACE = '%s'. Ask the modeler for it, or set FACE = None with the user's yes" % FACE)
sk['load_parts'](HO)
FORCE = globals().get('FORCE', False)
KEEP = dict(force=FORCE, stand_in=sk['has_controls'](N) and not FORCE)      # controls exist: skin a stand-in, then swap the skin
rows = fr['face_bones'](F, FACE, engine=bool(ENGINE_FBX)) if F else []
bends = HO['deforming']

# ---------------------------------------------------------------- skeleton
names_ok = None
if ENGINE_FBX:
    trip = sk['round_trip'](ENGINE_FBX, os.path.join(HERE, 'export', 'round_trip.fbx'))
    if not trip['ok']:
        raise RuntimeError('the engine skeleton does not survive the round trip: %s' % trip)
    source = sk['read_fbx'](ENGINE_FBX)['bones']
    bones = sk['fit_engine'](source, LM)
    more, extra, guessed = sk['extra_rows'](HO, bones, engine=True)
    bones.update(sk['extra_bones'](rows + more))
    ARM = sk['build_fitted'](N, bones, **KEEP)
    ARM['engine_fbx'] = ENGINE_FBX                             # export.py proves its files against it
    names_ok = sk['check_engine'](sk['bones_of'](ARM), source)
elif LM:
    body = dict(arm_segments=2, leg_segments=2, fingers=bends, twist=1 if bends else 0)       # 1 segment = a stiff limb in one piece
    more, extra, guessed = sk['extra_rows'](HO, sk['biped'](LM, **body))
    ARM = sk['build_skeleton'](N, sk['biped'](LM, extra=rows + more, **body), **KEEP)
else:                                                          # animals, machines, props: the handoff's chains and pivots
    bones, extra, guessed = sk['creature'](HO)
    ARM = sk['build_skeleton'](N, bones, **KEEP)

# ---------------------------------------------------------------- weights
NAMES = {b.name for b in ARM.data.bones}
left = lambda base: sk['side_name'](NAMES, base, 'L') or base     # 'upperarm' -> L_upperarm or upperarm_l
one = lambda base: sw['mirrored'](lambda p: {left(base): np.ones(len(p))})
face, table, lost = {}, {}, {}
if F:                                                          # parts of a face are stiff and follow one bone
    face = {'Lid*Low*': one('eyelid_low') if left('eyelid_low') in NAMES else 'head', 'Eyelid*Low*': one('eyelid_low') if left('eyelid_low') in NAMES else 'head',
            'Lid*': one('eyelid'), 'Eyelid*': one('eyelid'), 'Brow*': one('brow'), 'Eyebrow*': one('brow'), 'Eye*': one('eye'),
            'Teeth*Up*': 'head', 'Teeth*Low*': 'jaw', 'Tongue*': 'tongue' if 'tongue' in NAMES else 'jaw'}
    face = {k: v for k, v in face.items() if not isinstance(v, str) or v in NAMES}
if bends and LM:
    limb = lambda joints, bones, wide: sw['two_sided'](lambda lm: lambda p: sw['chain'](p, [lm[k] for k in joints], [left(b) for b in bones], wide * H, NAMES), LM)
    trunk = sw['two_sided'](lambda lm: lambda p: sw['shoulders'](p, sw['spine'](p, ARM), lm, sk['side_name'](NAMES, 'clavicle')), LM)
    toes = lambda lm: lambda p: sw['blend'](left('foot'), left('ball'), sw['step'](lm['ball'][1] + 0.01 * H, lm['ball'][1] - 0.01 * H, p[:, 1]))
    table = {'arm': limb(('shoulder', 'elbow', 'wrist', 'hand_tip'), ('upperarm', 'lowerarm', 'hand'), 0.02),
             'hand': sw['two_sided'](lambda lm: lambda p: sw['hand'](p, lm, left, NAMES), LM),
             'leg': limb(('hip', 'knee', 'ankle', 'ball'), ('thigh', 'calf', 'foot'), 0.03),
             'foot': sw['two_sided'](toes, LM),
             'head': fr['face_rule'](F, NAMES, neck=trunk) if F else 'head',
             '*': trunk}
skin_rules, lost = sw['body_rules'](N, table, HO.get('clothes')) if table else ({}, {})
rules = {**RULES, **face, **sw['extra_rules'](extra, NAMES), **sw['owner_rules'](N, {**RIGID, **(HO.get('rigid') or {})}, NAMES), **skin_rules}
near = {}                                                      # parts nobody named. Stiff: the nearest bone. A creature's skin: the nearest bones, a rough start
if not (bends and LM):                                         # (a biped's skin never guesses: skin_parts() stops and names the parts)
    swing = [b for r in extra.values() for b in r['bones']] if LM or not HO.get('chains') else [k.lower() for k in HO.get('pivots') or {}]
    swing += [sw['swap'](b) for b in swing]                    # an ear or a lid moves what was named for it, nothing else
    near = {bpy.data.objects[o]['gm_part']: b for o, b in sw['part_map'](N, None, ARM, skip=swing).items()}
    near = {part: (lambda p: sw['nearest'](p, ARM, skip=swing)) if bends else b for part, b in near.items() if not any(sw['fnmatch'].fnmatch(part, p) for p in rules)}
skin = sw['skin_parts'](N, {**rules, **near}, smooth={'Body': 2} if bends else None)

# ---------------------------------------------------------------- checks and pictures, then names
sk['drive_twists'](ARM)
loose = [n for r in extra.values() for b in r['bones'] for n in (b, sw['swap'](b))]
stiff = False if bends else None if any(len(r['bones']) > 1 for r in extra.values()) else True      # None: a stiff body with loose parts
REPORT = dict(bones=len(ARM.data.bones), engine=names_ok, check=sw['check'](N, rigid=stiff, budget=BUDGET), skin=skin,
              guessed=dict(parents=guessed, parts={k: b if isinstance(b, str) else 'nearest bones' for k, b in near.items()}), regions_missing=lost,
              poses=sw['pose_sheet'](N, os.path.join(HERE, 'renders', 'skin_poses.png')) if LM else None)
if F:
    REPORT['face'] = fr['check_face'](N, F, set_=FACE)
    REPORT['face_sheet'] = fr['face_sheet'](N, F, os.path.join(HERE, 'renders', 'face_poses.png'))['path']
REPORT['strip'] = {lod: sk['strip_list'](ARM, lod, loose=loose) for lod in (1, 2)}      # bones to remove in the engine, for each LOD
ARM, REPORT['names'] = sk['finish_skeleton'](N, ENGINE)
new = REPORT['names'].get('renamed') or {}
REPORT['strip'] = {lod: [new.get(b, b) for b in bones] for lod, bones in REPORT['strip'].items()}
REPORT['ok'] = all(REPORT[k]['ok'] for k in ('check', 'engine', 'face') if REPORT.get(k)) and REPORT['names'].get('reskin', {'ok': True})['ok']
print(REPORT)
