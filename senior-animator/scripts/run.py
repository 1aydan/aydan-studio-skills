# Runs a skill script without Blender MCP, in a Blender of its own:
#   blender -b --factory-startup [<file>.blend] --python-exit-code 1 -P "<skill>/scripts/run.py" -- "<skill>/assets/<slug>/<script>.py" [KEY=value ...] [SAVE=<file>.blend]
# KEY=value become globals of the script (python values, or plain text), SAVE writes the file afterwards. Without a .blend the scene starts
# empty: the default cube would stand in every picture. With SAVE the new file gets its name first, so scripts that need one find it.
import sys
import bpy

args = sys.argv[sys.argv.index('--') + 1:]
g = {'__file__': args[0], '__name__': 'skill_script'}
for a in args[1:]:
    k, v = a.split('=', 1)
    try:
        g[k] = eval(v, {})
    except Exception:
        g[k] = v
if not bpy.data.filepath:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
save = g.pop('SAVE', None)
if save and not bpy.data.filepath:
    bpy.ops.wm.save_as_mainfile(filepath=save)
exec(compile(open(args[0], encoding='utf-8').read(), args[0], 'exec'), g)
if save:
    bpy.ops.wm.save_as_mainfile(filepath=save)
print('DONE', args[0])
