# Blender and tool notes (learned building this skill, Blender 5.2)

- Dark subject on a dark background: use `concept_match.cutout()` and put the cut-out in the brief; the default threshold fragments the mask.
  Gunmetal/black parts that match the background still split the mask: `cutout(close=N, fill=True)` (N ~0.5-1 % of the image
  height) bridges the gaps and fills holes; crop above sheet floor lines or panel borders first, they join the subject.
  Lineup/key-art illustrations with busy backgrounds can't be cut out: set `concept=None` and judge by eye from a crop.
  Blender's `save_render` applies the view transform: set Standard first when converting concepts, or the colours wash out.
- Voxel remesh melts thin plates when coarse: fuse at about 0.16% of the height, and keep soft game meshes around 15-20k quads.
- QuadriFlow is not usable here (Blender 5.2): it rejects voxel output that passes every manifold check, and octree output really
  is non-manifold. Decimate leaves messy triangles and stray long edges. Use `soft_bake.retopo()`.
- Objects in a collection hidden in the outliner are invalid bake sources ("No valid selected objects"): wrap the bake in `soft_bake.shown()`.
- Bevels on thin traced plates collapse into QA degenerate errors. `shell()` needs none: dome + smooth shading carries the form.
- `tube(taper=)` takes absolute radii in metres, not ratios.
- Object `matrix_world` is stale right after setting location/rotation (no depsgraph update) - use local transforms or
  `view_layer.update()` before reading world matrices.
- Read modifier names BEFORE `modifier_apply` (the RNA struct is freed afterwards).
- A live bevel modifier on UV seams can bleed texels from other islands into the bake - unwrap after `freeze()`.
- Bevels on seams (`mark_seam`) cut every bevel rail off as its own 1 px island (hollow outlines, a full margin each):
  `merge_strips()` joins them back (~30 -> ~57 % fill). Blender's pack margin pads EACH island (gap = 2x): `pack()` halves it.
- Workbench renders text objects with shadows; set `visible_shadow = False` on labels.
- numpy 2: `np.ptp(a)`, not `a.ptp()`. `bpy.ops.render.render(scene=name)` renders a named scene.
- EEVEE engine id is `BLENDER_EEVEE` in 5.x (`BLENDER_EEVEE_NEXT` in 4.2-4.4): use `review_stage._engine()`.
- `Mesh.flip_normals()` does not exist in 5.2; use `bmesh.ops.reverse_faces`.
- n-gons block tangent export (FBX/glTF warn); the exporter triangulates n-gons on its temp copies.
- Better FBX `FBX201800` writes header 7500; built-in FBX writes 7400.
