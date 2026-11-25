# External 3D services - Tripo3D and Meshy

Both turn text or images into textured meshes in ~1-3 minutes and can auto-rig/animate. They are fast and cheap,
but the topology is generated (dense or remeshed, not hand-laid), UVs are automatic, scale/facing are arbitrary and
fine details melt. Use them where speed matters more than control (see SKILL.md section 3). APIs read 2026-11;
check the docs if a call is rejected: Tripo https://developers.tripo3d.ai/en/docs, Meshy https://docs.meshy.ai.

## Client - `scripts/gen3d.py`
```
python gen3d.py balance  --service tripo|meshy
python gen3d.py text     --service S --prompt "..." --out <dir> [--name N] [--no-texture] [--pbr] [--quad]
                         [--faces N] [--model M] [--pose a|t] [--yes]
python gen3d.py image    --service S --image front.png [--image left.png --image back.png --image right.png]
                         --out <dir> [same options] [--yes]
python gen3d.py task     --service S --endpoint <path, no leading slash> --json '{...}' --out <dir> [--yes]   # any other task
python gen3d.py wait     --service S --task <id> [--kind <meshy path>] --out <dir>               # resume / re-download
```
- Without `--yes` it prints the request and a credit estimate and spends nothing. Show that to the user, get a yes,
  then re-run with `--yes`.
- With `--yes` it creates the task, polls until done, downloads every output into `--out`, and writes
  `<out>/<name>_job.json` (service, task ids, request, status, credits, files). Long jobs: run in the background.
- Several `--image`s = multi-view (front first; Tripo order front, left, back, right; Meshy up to 4).
- `--quad` asks for quad remesh (Tripo forces FBX output). `--faces` = face/poly target.
- Download right away: **Tripo URLs expire after ~5 minutes**; Meshy keeps files ~3 days. `wait` re-fetches a task.

## Costs (credits; check the balance first)
| Task | Tripo (1 credit = $0.01) | Meshy |
|---|---|---|
| text -> 3D | 10 mesh only, 20 textured (+10 HD texture, +5 quad) | preview 20 (+ refine texture 10) |
| image / multiview -> 3D | 20 mesh only, 30 textured | 20 mesh only, 30 textured |
| retexture | 10-30 (`models/texture`) | 10 (`openapi/v1/retexture`) |
| remesh / convert | convert 5-10 (`models/convert`) | remesh 5 (`openapi/v1/remesh`) |
| auto-rig | 25 (`animations/rig`; rig-check free) | 5 (`openapi/v1/rigging`) |
| animation | 10 per clip (`animations/retarget`) | 3 per action (`openapi/v1/animations`) |
Failed tasks are refunded by both. Log credits spent in production.md.

## Choosing
- **Image of a concept -> mesh:** both are good; multi-view (front + side/back) gives the best shape. Tripo's
  `v3.1` model is its recommended default; Meshy `latest` (Meshy 7.1).
- **Text only:** fine for props; describe shape, material and style, not story ("stylized wooden barrel with iron
  bands, chunky hand-painted look").
- **Rig/animate:** humanoids only for anything you keep; Meshy rigging needs a textured GLB facing +Z and has
  `skeleton_template` (`ue5_mannequin`, `unity_humanoid`, `mixamo`...); Tripo `spec` (`unreal`, `unity`, `mixamo`).
  For shipped characters prefer the senior-animator.

## `task` examples (raw endpoints)
- Tripo retexture: `--endpoint models/texture --json '{"input": "<task_id>", "texture_prompt": {"text": "rusty iron"}}'`
- Tripo convert to FBX quads: `--endpoint models/convert --json '{"input": "<task_id>", "format": "FBX", "quad": true, "face_limit": 8000}'`
- Tripo rig + walk: `animations/rig` `{"input": "<id>", "rig_type": "biped", "spec": "unreal", "out_format": "fbx"}`,
  then `animations/retarget` `{"input": "<rig id>", "animations": ["preset:walk", "preset:idle"], "out_format": "fbx"}`
- Meshy remesh: `--endpoint openapi/v1/remesh --json '{"input_task_id": "<id>", "topology": "quad", "target_polycount": 8000, "target_formats": ["fbx", "glb"]}'`
- Meshy rig: `openapi/v1/rigging` `{"input_task_id": "<id>", "skeleton_template": "ue5_mannequin", "height_meters": 1.8}`
- Meshy animation: `openapi/v1/animations` `{"rig_task_id": "<rig id>", "action_ids": [1, 2]}` (ids from the free
  `GET /openapi/v1/animations/library`).

## After download -> senior-modeler cleanup
1. Import the GLB/FBX into a new scene (save as `senior-modeler/assets/<slug>/<Name>.blend`).
2. Modeler section 1 "Existing model to modify": `analyze()` + `snapshot()` and look - scale to the brief's real size,
   face -Y, base on z=0, apply transforms.
3. As the route needs: decimate/remesh to budget, merge/split parts, re-unwrap if UVs fail `uv_qa`, rebake or swap
   materials to the production style, `mesh_qa`, then the normal export. Show the user before/after.
4. Reference-only route: keep it in `gen/`, never in the asset's export.
