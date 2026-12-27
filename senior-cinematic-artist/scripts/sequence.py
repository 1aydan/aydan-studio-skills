"""Check a cut list, export editorial timings and optionally verify a CFR movie."""
import argparse
import csv
import json
import math
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def require(condition, why):
    if not condition:
        raise ValueError(why)


def label(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def read_plan(path):
    plan = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    require(isinstance(plan, dict), "Expected a sequence object")
    raw = plan.get("fps")
    require(type(raw) is int or (isinstance(raw, str) and re.fullmatch(r"\d+/\d+", raw)),
            "Use an integer fps or an exact fraction such as 24000/1001")
    rate = Fraction(raw)
    require(1 <= rate <= 32767, "Invalid frame rate")
    size = plan.get("size")
    require(isinstance(size, list) and len(size) == 2 and
            all(type(v) is int and 4 <= v <= 65536 for v in size), "Invalid [width, height]")
    shots = plan.get("shots")
    require(isinstance(shots, list) and shots, "Supply at least one shot")
    ids = set()
    previous = None
    for shot in shots:
        require(isinstance(shot, dict), "Expected a shot object")
        sid = shot.get("id")
        require(label(sid) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", sid) and sid not in ids,
                f"Invalid or duplicate shot ID {sid!r}")
        ids.add(sid)
        start, end = shot.get("start"), shot.get("end")
        require(type(start) is type(end) is int and 0 <= start <= end, f"{sid} invalid frame range")
        if previous is not None:
            require(start == previous + 1, f"{sid} starts at {start}, expected {previous + 1}")
        previous = end
        require(label(shot.get("beat")), f"{sid} needs a beat")
        require(("camera" in shot) ^ ("keys" in shot), f"{sid} supply camera OR keys")
        if "camera" in shot:
            require(label(shot["camera"]), f"{sid} missing camera name")
            require("fstop" not in shot, f"{sid} adjust depth of field on the existing camera")
            continue
        if "fstop" in shot:
            require(number(shot["fstop"]) and shot["fstop"] >= 0.1, f"{sid} invalid f-stop")
        keys = shot["keys"]
        require(isinstance(keys, list) and keys, f"{sid} missing keys")
        last = start - 1
        for i, key in enumerate(keys):
            require(isinstance(key, dict), f"{sid} invalid camera key")
            f = key.get("frame")
            require(type(f) is int and last < f <= end and (i or f == start),
                    f"{sid} keys must begin at {start} and increase through the shot")
            last = f
            for field in ("eye", "aim"):
                xyz = key.get(field)
                require(isinstance(xyz, list) and len(xyz) == 3 and all(map(number, xyz)),
                        f"{sid} frame {f} invalid {field}")
            require(math.dist(key["eye"][:2], key["aim"][:2]) > 1e-6,
                    f"{sid} frame {f} vertical or coincident aim needs a custom camera")
            require(number(key.get("mm")) and 1 <= key["mm"] <= 5000, f"{sid} frame {f} invalid lens")
    cues = plan.get("cues", [])
    require(isinstance(cues, list), "Expected a list of cues")
    for cue in cues:
        require(isinstance(cue, dict) and label(cue.get("event")), "Every cue needs an event")
        frame = cue.get("frame")
        require(type(frame) is int and shots[0]["start"] <= frame <= previous,
                f"{cue['event']} is outside the edit")
        require(isinstance(cue.get("note", ""), str), "Expected text in cue note")
    return plan, rate


def timings(plan, rate):
    """Start and end are included. Out time is the first instant after the row."""
    first = plan["shots"][0]["start"]

    def row(sid, start, end, kind, note):
        return (sid, start, end, end - start + 1, f"{float((start - first) / rate):.6f}",
                f"{float((end + 1 - first) / rate):.6f}", kind, note)

    yield ("shot", "start", "end", "frames", "in_seconds", "out_seconds", "type_or_event", "note")
    cues = sorted(plan.get("cues", []), key=lambda c: c["frame"])
    for shot in plan["shots"]:
        sid, start, end = shot["id"], shot["start"], shot["end"]
        yield row(sid, start, end, "SHOT", shot["beat"])
        for cue in cues:
            f = cue["frame"]
            if start <= f <= end:
                yield row(sid, f, f, cue["event"], cue.get("note", ""))


def check_movie(path, size, rate, count):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=width,height,avg_frame_rate,nb_read_frames",
         "-of", "json", "-i", str(path.resolve())], text=True, capture_output=True, check=True)
    require(not result.stderr.strip(), result.stderr)
    streams = json.loads(result.stdout)["streams"]
    require(streams, "Movie has no video stream")
    video = streams[0]
    require([video["width"], video["height"]] == size, f"Expected {size}, got {video}")
    require(Fraction(video["avg_frame_rate"]) == rate, f"Expected {rate} fps, got {video}")
    require(video.get("nb_read_frames") == str(count), f"Expected {count} frames, got {video}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sequence", type=Path)
    parser.add_argument("--csv", type=Path, help="Write a new timing sheet")
    parser.add_argument("--movie", type=Path, help="Check picture size, average fps and decoded count via ffprobe")
    args = parser.parse_args()
    try:
        plan, rate = read_plan(args.sequence)
        shots = plan["shots"]
        count = shots[-1]["end"] - shots[0]["start"] + 1
        if args.movie:
            check_movie(args.movie, plan["size"], rate, count)
            print("Movie size, average rate and decoded frame count match.")
        if args.csv:
            with args.csv.open("x", newline="", encoding="utf-8-sig") as f:
                csv.writer(f).writerows(timings(plan, rate))
        print(f"{len(shots)} shots, {count} frames, {rate} fps, {float(count / rate):.3f} seconds")
    except (ValueError, OSError, ZeroDivisionError, OverflowError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc.stderr or exc) if isinstance(exc, subprocess.CalledProcessError) else str(exc))


if __name__ == "__main__":
    main()
