# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.24", "Pillow>=10"]
# ///
"""Generate VFX textures or assemble existing numbered PNGs. See --help."""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageColor

import fields


def positive(s):
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError("Expected a positive integer")
    return n


def parse():
    cmd = argparse.ArgumentParser(description=__doc__)
    actions = cmd.add_subparsers(required=True, dest="action")
    for action in ("mask", "sheet", "pack", "channels", "ramp", "flow"):
        p = actions.add_parser(action)
        p.add_argument("--out", required=True, type=Path, help="New .png path. Also writes .json.")
        if action in ("mask", "sheet", "flow"):
            p.add_argument("--size", type=positive, default=256, help="Pixels per side per frame")
            p.add_argument("--seed", type=int, default=17)
        if action in ("mask", "sheet"):
            recipes = fields.MASKS if action == "mask" else fields.SHOTS + fields.LOOPS
            p.add_argument("recipe", choices=recipes)
            p.add_argument("--mode", choices=("gray", "alpha", "color"), default="gray" if action == "mask" else "alpha")
            p.add_argument("--power", type=float, default=1.0, help="Coverage exponent, >1 tightens")
            p.add_argument("--colors", help="Low to high comma-separated RGB hex stops for color mode")
        if action in ("sheet", "pack"):
            p.add_argument("--cols", type=positive, help="Default is ceil(sqrt(frame count))")
            p.add_argument("--fps", type=float, default=24.0)
            p.add_argument("--gutter", type=int, default=0, help="Extruded pixels on each side per cell")
        if action == "sheet":
            p.add_argument("--frames", type=positive, default=16)
            p.add_argument("--loose", action="store_true", help="Also save the source PNGs")
        if action == "pack":
            p.add_argument("source", type=Path, help="Directory of numbered L, RGB or RGBA PNGs")
            p.add_argument("--loop", action="store_true")
        if action == "channels":
            p.add_argument("maps", type=Path, nargs="+", help="2 to 4 masks for R G [B [A]]")
        if action == "ramp":
            p.add_argument("colors", help="Comma-separated RGB hex stops")
            p.add_argument("--width", type=positive, default=256)
            p.add_argument("--height", type=positive, default=8)
    a = cmd.parse_args()
    if a.out.suffix.lower() != ".png":
        cmd.error("--out must end in .png")
    if max(getattr(a, k, 1) for k in ("width", "height", "size")) > 16384:
        cmd.error("The maximum output dimension is 16384 pixels")
    if getattr(a, "seed", 0) < 0 or getattr(a, "gutter", 0) < 0:
        cmd.error("Seed and gutter must be non-negative")
    for key in ("power", "fps"):
        n = getattr(a, key, 1)
        if not math.isfinite(n) or n <= 0:
            cmd.error(f"{key} must be finite and positive")
    if a.action in ("mask", "sheet") and a.colors and a.mode != "color":
        cmd.error("--colors requires --mode color")
    return a


def palette(stops):
    stops = (stops or "7a16c4,ff5428,ffbc38,fff6c6").split(",")
    if len(stops) < 2 or not all(re.fullmatch(r"#?[a-fA-F0-9]{6}", s) for s in stops):
        raise ValueError("Specify at least two comma-separated six-digit RGB values")
    colors = [ImageColor.getrgb("#" + s.lstrip("#")) for s in stops]
    return np.array([np.interp(np.linspace(0, 1, 256), np.linspace(0, 1, len(colors)), c)
                     for c in zip(*colors)]).T.round().astype(np.uint8)


def generate(a, phase):
    values = fields.render(a.recipe, a.size, a.seed, phase, getattr(a, "power", 1))
    pixels = np.rint(values * 255).astype(np.uint8)
    if a.mode in ("gray", "rg"):
        return Image.fromarray(pixels)
    rgb = palette(a.colors)[pixels] if a.mode == "color" else np.full((*pixels.shape, 3), 255, np.uint8)
    return Image.fromarray(np.dstack((rgb, pixels)))


def read_png(path):
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode not in ("L", "RGB", "RGBA") or im.is_animated:
            raise ValueError(f"Expected a single L, RGB or RGBA PNG at {path}")
        with path.open("rb") as f:
            f.seek(24)
            if f.read(1) != b"\x08":
                raise ValueError(f"Convert {path} to 8 bits per channel first")
        if "transparency" in im.info:
            raise ValueError(f"Convert color-key transparency to RGBA first at {path}")
        return im.copy()


def numbered(folder):
    frames = {}
    stems = set()
    for path in folder.iterdir():
        if path.suffix.lower() != ".png":
            continue
        m = re.fullmatch(r"(.*?)([0-9]+)", path.stem)
        if not m or int(m[2]) in frames:
            raise ValueError(f"Expected unique trailing frame numbers, check {path.name}")
        stems.add(m[1])
        frames[int(m[2])] = path
    if len(stems) != 1 or len(frames) < 2 or max(frames) - min(frames) + 1 != len(frames):
        raise ValueError("Use one PNG sequence with at least two consecutive frames and a shared prefix")
    return [frames[i] for i in sorted(frames)]


def channels(paths):
    if not 2 <= len(paths) <= 4:
        raise ValueError("Supply two, three or four input masks")
    planes = []
    for path in paths:
        im = read_png(path)
        if im.mode == "RGBA":
            im = im.getchannel("A")
        if im.mode != "L" or (planes and im.size != planes[0].size):
            raise ValueError("Use equal-sized grayscale or RGBA masks. RGBA contributes alpha.")
        planes.append(im)
    if len(planes) == 2:
        planes.append(Image.new("L", planes[0].size))
    return Image.merge("RGBA" if len(planes) == 4 else "RGB", planes)


def build(a, temp):
    meta = {"file": a.out.name, "kind": a.action, "settings": {
        k: v for k, v in vars(a).items() if k not in ("action", "out", "source", "maps")}}
    count, loop, source = 1, False, None
    if a.action == "sheet":
        count, loop = a.frames, a.recipe in fields.LOOPS
        if count < 2:
            raise ValueError("A flipbook needs at least two frames")
    elif a.action == "pack":
        source = numbered(a.source)
        count, loop = len(source), a.loop
        meta["sources"] = [p.name for p in source]
    cols = getattr(a, "cols", None) or math.ceil(math.sqrt(count))
    if cols > count:
        raise ValueError("Column count exceeds the number of frames")
    rows, g = math.ceil(count / cols), getattr(a, "gutter", 0)
    if hasattr(a, "size") and max(cols, rows) * (a.size + 2 * g) > 16384:
        raise ValueError("Grid exceeds 16384 pixels per side. Reduce the cell size or split the sheet.")
    if a.action == "channels":
        first = channels(a.maps)
        meta["sources"] = [p.name for p in a.maps]
        semantic = "channels"
    elif a.action == "ramp":
        first = Image.fromarray(palette(a.colors)[None, :, :]).resize((a.width, a.height), Image.Resampling.BILINEAR)
        semantic = "ramp"
    elif source:
        first = read_png(source[0])
        semantic = {"L": "gray", "RGB": "rgb", "RGBA": "rgba"}[first.mode]
    else:
        if a.action == "flow":
            a.recipe, a.mode = "flow", "rg"
        first = generate(a, 0.5 if count == 1 else 0)
        semantic = a.mode
    w, h = first.size
    cw, ch = w + g * 2, h + g * 2
    atlas_size = (cw * cols, ch * rows)
    if max(atlas_size) > 16384:
        raise ValueError(f"Atlas {atlas_size} exceeds the tool's 16384 px side limit. Split it or reduce cell size.")
    atlas = Image.new(first.mode, atlas_size)
    loose = temp / (a.out.stem + "_frames")
    if getattr(a, "loose", False):
        loose.mkdir()
    for i in range(count):
        if i == 0:
            frame = first
        elif source:
            frame = read_png(source[i])
        else:
            # Each cell covers the interval [i/N, (i+1)/N). The endpoint is outside playback.
            frame = generate(a, i / count)
        if frame.size != (w, h) or frame.mode != first.mode:
            raise ValueError(f"Inconsistent frame dimensions or mode at index {i}")
        if loose.exists():
            frame.save(loose / f"frame_{i:04d}.png")
        if g:
            pad = [(g, g), (g, g)] + ([(0, 0)] if frame.mode != "L" else [])
            frame = Image.fromarray(np.pad(np.asarray(frame), pad, mode="edge"))
        atlas.paste(frame, ((i % cols) * cw, (i // cols) * ch))
    meta.update(semantic=semantic, mode=atlas.mode, size=list(atlas_size), frame_size=[w, h],
                cell_size=[cw, ch], gutter=g, columns=cols, rows=rows, frames=count,
                tileable=getattr(a, "recipe", "") in fields.TILES)
    if count > 1:
        meta.update(order="top-left, row-major", fps=a.fps, seconds=count / a.fps, loop=loop)
    if atlas.mode == "RGBA":
        meta["alpha"] = "independent data" if semantic == "channels" else "straight"
    dest = temp / a.out.name
    atlas.save(dest)
    check = read_png(dest)
    if check.mode != atlas.mode or check.size != atlas.size or check.tobytes() != atlas.tobytes():
        raise ValueError("Saved PNG did not match its source pixels")
    meta["extrema"] = check.getextrema()
    dest.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main():
    a = parse()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    outputs = [a.out, a.out.with_suffix(".json")]
    if getattr(a, "loose", False):
        outputs.append(a.out.with_name(a.out.stem + "_frames"))
    for path in outputs:
        if path.exists():
            raise FileExistsError(f"Choose a fresh output, {path} exists")
    with TemporaryDirectory(dir=a.out.parent) as folder:
        temp = Path(folder)
        meta = build(a, temp)
        for path in outputs:
            (temp / path.name).rename(path)
    print(f"{a.out}  {meta['mode']}  {meta['size']}  {meta['frames']} frame(s)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise SystemExit(str(exc))
