# <ASSET> - handoff to the Senior Animator skill (characters, creatures, moving props). Mesh and numbers only: skeleton, weights,
# face bones and clips are the animator's.
#   p = r"<skill>\assets\<slug>\handoff.py"; g = {'__file__': p}; exec(open(p).read(), g); g['REPORT']
# Run after the final review, with the .blend saved. Writes handoff.json + handoff.md here and handoff_from_modeler.* into
# <senior-animator>/assets/<slug>/. Errors mean the animator could not start. Run it again after every change of the model.
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'brief.py'), encoding='utf-8').read(), globals())
ho = lib('handoff')

B = BRIEF
H = B['height_m']
N = B['name']
# u = lambda x, y, z: (x * H, y * H, z * H)                               # numbers in subject heights from the concept
# pa = lambda p, part: tuple(ho['posed'](u(*p), '%s_%s' % (N, part)))     # joints of a group that was built in another pose

FACE = 'TODO'     # an answer is needed: None = nothing in the face ever moves, not even a blink (say so to the user), else (metres, left + middle):
# FACE = dict(eye=ho['measure_eye'](N + '_Eye_L'), lids=dict(up=..., low=...), brow=dict(inner=..., outer=...), mouth=[middle, ..., corner],
#             jaw=dict(hinge=..., chin=...), nose=dict(root=..., tip=...), tongue=dict(root=..., tip=...), cheek=(x, y, z),
#             parts=dict(teeth_up='Teeth_Up', teeth_low='Teeth_Low', tongue='Tongue'))

HANDOFF = ho['write'](N, SLUG, dict(
    height=H, pose=B['pose'], style=B['style'], engine=B['engine'], deforming=B['deforming'],
    landmarks=B['landmarks'],            # TODO in brief.py: every joint, measured, the left side and the middle
    chains={},                           # joints of other limbs: {'wing_l': dict(points=[(x, y, z), ...], parent='chest', part='Wing_L')}
    rigid={},                            # {'Helmet': 'head', 'Bracer_L': 'left forearm'}: stiff parts and what they belong to
    clothes={},                          # {'Sleeve_?': 'arm', 'Shirt': 'trunk'}: follow the skin below: arm, hand, leg, foot, head, trunk
    loose={},                            # {'Cape': dict(points=[root, ..., tip], parent='chest', note='two layers')}: hair, cloth, ears, tail
    pivots={},                           # {'visor': dict(point=(x, y, z), axis=(1, 0, 0), part='Visor', note='opens 80 deg')}
    face=FACE, face_wanted=bool(B.get('face')), notes=[],
), force=globals().get('FORCE', False))
REPORT = HANDOFF
print(REPORT)
if REPORT['animator'] is None:
    print('senior-animator is not installed next to this skill: only the copy in this folder was written.')
