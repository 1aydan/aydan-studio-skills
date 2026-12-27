"""Run in a fresh background Blender process on the source scene. Write a new .blend."""
import argparse
import math
from pathlib import Path
import runpy
import sys

import bpy

read_plan = runpy.run_path(str(Path(__file__).with_name("sequence.py")))["read_plan"]


def animated_camera(collection, shot):
    sid = shot["id"]
    data = bpy.data.cameras.new(f"CAM_{sid}")
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    camera = bpy.data.objects.new(data.name, data)
    aim = bpy.data.objects.new(f"AIM_{sid}", None)
    aim.empty_display_type = 'PLAIN_AXES'
    aim.empty_display_size = 0.15
    collection.objects.link(camera)
    collection.objects.link(aim)
    track = camera.constraints.new('TRACK_TO')
    track.target = aim
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'
    data.dof.focus_object = aim
    if "fstop" in shot:
        data.dof.use_dof = True
        data.dof.aperture_fstop = shot["fstop"]
    for key in shot["keys"]:
        frame = key["frame"]
        camera.location = key["eye"]
        aim.location = key["aim"]
        data.lens = key["mm"]
        for owner, prop in ((camera, "location"), (aim, "location"), (data, "lens")):
            owner.keyframe_insert(data_path=prop, frame=frame)
    return camera


def build(plan, rate, set_format):
    scene = bpy.context.scene
    shots = plan["shots"]
    first, last = shots[0]["start"], shots[-1]["end"]
    if last > scene.bl_rna.properties["frame_end"].hard_max:
        raise ValueError("Sequence exceeds Blender's frame range")
    for marker in scene.timeline_markers:
        if marker.camera and first <= marker.frame <= last:
            raise ValueError(f"Existing camera cut at {marker.frame}. Resolve it in a staging copy.")
    for shot in shots:
        if "camera" in shot:
            obj = scene.objects.get(shot["camera"])
            if obj is None or obj.type != 'CAMERA':
                raise ValueError(f"{shot['id']} missing camera object {shot['camera']!r}")

    render = scene.render
    size = [render.resolution_x, render.resolution_y]
    if set_format:
        render.resolution_x, render.resolution_y = plan["size"]
        render.resolution_percentage = 100
        render.pixel_aspect_x = render.pixel_aspect_y = 1
        render.fps = round(rate)
        render.fps_base = float(render.fps / rate)
    elif size != plan["size"] or render.resolution_percentage != 100 or render.pixel_aspect_x != render.pixel_aspect_y:
        raise ValueError("Dimensions, scale or pixel aspect differ. Check the source or use --set-format.")
    if not math.isclose(render.fps / render.fps_base, float(rate), rel_tol=1e-6):
        raise ValueError("Frame rate differs. Check action timing before using --set-format.")

    scene.frame_start, scene.frame_end = first, last
    scene.frame_step = 1
    scene.use_preview_range = False
    collection = None
    cuts = []
    for shot in shots:
        if "camera" in shot:
            camera = scene.objects[shot["camera"]]
        else:
            if collection is None:
                collection = bpy.data.collections.new("Cinematic cameras")
                scene.collection.children.link(collection)
            camera = animated_camera(collection, shot)
        marker = scene.timeline_markers.new(shot["id"], frame=shot["start"])
        marker.camera = camera
        cuts.append((shot, camera))
    for cue in plan.get("cues", []):
        scene.timeline_markers.new("CUE " + cue["event"], frame=cue["frame"])
    scene.camera = cuts[0][1]
    for shot, camera in cuts:
        start, end = shot["start"], shot["end"]
        for frame in sorted({start, (start + end) // 2, end}):
            scene.frame_set(frame)
            if scene.camera != camera:
                raise RuntimeError(f"Wrong camera at {frame}, expected {camera.name}")
        print(f"{shot['id']} {start}-{end}  {camera.name}")
    scene.frame_set(first)


def main():
    if not bpy.app.background:
        raise RuntimeError("Run in a separate background process to preserve open work.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sequence", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--set-format", action="store_true", help="Match source output settings to the plan")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    dest = args.destination.resolve()
    if dest.suffix.lower() != ".blend" or dest.exists():
        raise ValueError(f"Choose a new .blend path: {dest}")
    plan, rate = read_plan(args.sequence)
    build(plan, rate, args.set_format)
    dest.parent.mkdir(parents=True, exist_ok=True)
    status = bpy.ops.wm.save_as_mainfile(filepath=str(dest), relative_remap=True)
    if 'FINISHED' not in status or not dest.is_file():
        raise RuntimeError(f"Save failed for {dest}")


if __name__ == "__main__":
    main()
