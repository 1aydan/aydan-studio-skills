# <ASSET> - soft game mesh + bake (optional, instead of surface.py): one soft even-quad mesh, detail baked across from the
# hard parts. For statues, armour and stiff creatures; hard-surface props usually do not need it. Run after build.py.
# Never for skin that bends (brief deforming=True): the even quads ignore joints and are too coarse for fingers and faces.
#   p = r"<skill>\assets\<slug>\soft.py"; g = {'__file__': p, 'RES': 1024}; exec(open(p).read(), g); g['REPORT']
# SEPARATE: parts that must move on their own (capes) keep their own game mesh. FACES: quads on the fused body.
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'brief.py'), encoding='utf-8').read(), globals())
L = {n: lib(n) for n in ('model_kit', 'soft_bake', 'uv_tools', 'texture_bake', 'review_stage', 'mesh_qa')}

B = BRIEF
if B.get('deforming') and not globals().get('FORCE'):
    raise RuntimeError('soft.py makes a mesh without rings at the joints; build the bending parts as tubes (reference/asset_types/character.md). '
                       "FORCE=True only when nothing in it bends")
SB = L['soft_bake']
SEPARATE = globals().get('SEPARATE', ())
res = globals().get('RES', B['texture_res'])
parts = L['model_kit']['parts'](B['name'])
body = [o for o in parts if o.get('gm_part') not in SEPARATE]
high = SB['fuse'](body, B['name'], voxel=0.0016 * B['height_m'])
game = [SB['retopo'](high, B['name'], faces=globals().get('FACES', 16000))]
game += [SB['game_copy'](o, B['name'], '%s_%s_Low' % (B['name'], o['gm_part'])) for o in parts if o.get('gm_part') in SEPARATE]
SB['bake_material'](B['name'], game)
REPORT = dict(faces=sum(len(o.data.polygons) for o in game))
L['uv_tools']['unwrap'](game, method='smart', res=res, margin_px=B['margin_px'])
REPORT['uv_qa'] = L['uv_tools']['uv_qa'](game, res=512, margin_px=max(1, B['margin_px'] * 512 // res))
with SB['shown'](parts):
    REPORT['bake'] = L['texture_bake']['bake'](game, B['name'], os.path.join(HERE, 'textures'), res=res, high=[high] + [o for o in parts if o not in body],
                                               color_from=parts, cage=globals().get('CAGE', 0.012) * B['height_m'], ao_samples=globals().get('AO', 32),
                                               ao_in_albedo={'stylized': 0.3, 'cartoon': 0.2}.get(B['style'], 0.0))
L['texture_bake']['swap'](game, B['name'], 'baked')
RS = L['review_stage']
RS['setup']([o.name for o in game], asset=B['name'], out_root=B['out_root'], scale_ref=None)
REPORT['review'] = RS['review'](B['name'], modes=('clay', 'wire', 'material'), concept=B.get('concept'), note=globals().get('NOTE', 'soft bake'))
REPORT['qa'] = L['mesh_qa']['summary'](L['mesh_qa']['qa'](game, B, uv=True))
print(REPORT['qa'])
