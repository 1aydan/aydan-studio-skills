"""Build a portable, offline flipbook and texture review page from VFX exports."""
import argparse
import base64
import json
from pathlib import Path
import struct


def load(path):
    meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 26:
        raise ValueError(f"Expected a PNG at {path}")
    w, h = struct.unpack(">II", data[16:24])
    cols, rows = meta["columns"], meta["rows"]
    fw, fh = meta["frame_size"]
    cw, ch = meta["cell_size"]
    gutter = meta["gutter"]
    if (meta["file"] != path.name or meta["size"] != [w, h] or
            (cw * cols, ch * rows) != (w, h) or gutter < 0 or
            (fw + 2 * gutter, fh + 2 * gutter) != (cw, ch) or
            not 1 <= meta["frames"] <= cols * rows or
            (meta["frames"] > 1 and not meta.get("fps", 0) > 0)):
        raise ValueError(f"Sidecar disagrees with texture or playback settings at {path}")
    return {"meta": meta, "src": "data:image/png;base64," + base64.b64encode(data).decode()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("textures", nargs="+", type=Path, help="Generated PNGs with adjacent JSON")
    parser.add_argument("--out", type=Path, required=True, help="New HTML file")
    a = parser.parse_args()
    if a.out.suffix.lower() != ".html":
        parser.error("--out must end in .html")
    payload = json.dumps([load(p) for p in a.textures], allow_nan=False).replace("<", r"\u003c")
    template = Path(__file__).resolve().parents[1] / "templates" / "review.html"
    page = template.read_text(encoding="utf-8").replace("/*DATA*/", payload)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("x", encoding="utf-8") as f:
        f.write(page)
    print(f"{a.out}  {len(a.textures)} texture(s)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(str(exc))
