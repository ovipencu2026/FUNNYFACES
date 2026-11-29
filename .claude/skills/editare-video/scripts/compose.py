"""Lay rendered graphics and B-roll over the cut video, by time.

overlays.json is a list; each item places one file:
  {"file": "g/titlu.mov", "start": 1.2, "x": 0, "y": 0, "w": 1080}          # transparent graphic
  {"file": "broll/cafea.mp4", "start": 6.0, "dur": 2.5, "fullscreen": true} # B-roll, voice keeps going

Graphics should be HyperFrames renders with --format mov (ProRes 4444, alpha).
The voice track of the base video is always kept; overlay audio is dropped.

    python3 compose.py cut.mp4 overlays.json -o graphics.mp4
"""
import argparse
import json
import subprocess
from pathlib import Path


def probe(path: str) -> tuple[int, int, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
         "-of", "json", path],
        capture_output=True, check=True, text=True,
    ).stdout
    j = json.loads(out)
    return j["streams"][0]["width"], j["streams"][0]["height"], float(j["format"]["duration"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("overlays")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()

    W, H, _ = probe(args.video)
    items = json.loads(Path(args.overlays).read_text())
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", args.video]
    chains, last = [], "[0:v]"
    for i, it in enumerate(items, start=1):
        _, _, fdur = probe(it["file"])
        dur = it.get("dur", fdur)
        start = it["start"]
        cmd += ["-itsoffset", f"{start:.3f}", "-i", it["file"]]
        if it.get("fullscreen"):
            scale = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
            x = y = 0
        else:
            scale = f"scale={it.get('w', W)}:-1"
            x, y = it.get("x", 0), it.get("y", 0)
        chains.append(f"[{i}:v]{scale},format=yuva420p[o{i}]")
        chains.append(
            f"{last}[o{i}]overlay={x}:{y}:eof_action=pass:enable='between(t,{start:.3f},{start + dur:.3f})'[b{i}]"
        )
        last = f"[b{i}]"
    if not items:
        raise SystemExit("no overlays")
    cmd += ["-filter_complex", ";".join(chains), "-map", last, "-map", "0:a?",
            "-c:v", "libx264", "-crf", str(args.crf), "-pix_fmt", "yuv420p", "-c:a", "copy",
            "-movflags", "+faststart", args.output]
    subprocess.run(cmd, check=True)
    print(f"{len(items)} overlays -> {args.output}")


if __name__ == "__main__":
    main()
