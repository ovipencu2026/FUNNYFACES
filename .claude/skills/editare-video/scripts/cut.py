"""The cut: plan which parts of the recording to keep, then render them.

1. plan   - from <clip>.words.json, propose keep-segments: speech is kept, every
            gap longer than --max-gap seconds is dropped. Writes <clip>.cut.json.
            Claude then deletes the segments that are mistakes or retakes
            (keep the LAST clean take of each line) by editing that file.
2. render - join the kept segments into a NEW file; the original is never touched.

    python3 cut.py plan clip.words.json [--max-gap 0.5] [--pad 0.12]
    python3 cut.py render clip.mp4 clip.cut.json -o clip.cut.mp4 [--av-offset 0.04]

--av-offset fixes a camera whose picture runs behind (positive) or ahead
(negative) of the sound, in seconds, before anything is cut.
"""
import argparse
import json
import subprocess
from pathlib import Path


def plan(args: argparse.Namespace) -> None:
    data = json.loads(Path(args.words).read_text())
    words, dur = data["words"], data["duration"]
    segs: list[dict] = []
    for w in words:
        s, e = max(0.0, w["s"] - args.pad), min(dur, w["e"] + args.pad)
        if segs and w["s"] - segs[-1]["_last_end"] <= args.max_gap:
            segs[-1]["end"] = e
            segs[-1]["text"] += " " + w["w"]
        else:
            segs.append({"start": s, "end": e, "text": w["w"]})
        segs[-1]["_last_end"] = w["e"]
    # Padding can make neighbours overlap; clip so no frame plays twice.
    for a, b in zip(segs, segs[1:]):
        if a["end"] > b["start"]:
            mid = (a["_last_end"] + b["start"] + args.pad) / 2
            a["end"] = b["start"] = round(mid, 3)
    out = [{"start": round(s["start"], 3), "end": round(s["end"], 3), "text": s["text"]} for s in segs]
    dest = Path(args.output) if args.output else Path(args.words.replace(".words.json", ".cut.json"))
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    kept = sum(s["end"] - s["start"] for s in out)
    for i, s in enumerate(out):
        print(f"{i:3d} [{s['start']:7.2f} - {s['end']:7.2f}] {s['text']}")
    print(f"\n{len(out)} segments, {kept:.1f}s of {dur:.1f}s kept -> {dest}")


def render(args: argparse.Namespace) -> None:
    segs = json.loads(Path(args.cut).read_text())
    if not segs:
        raise SystemExit("cut list is empty")
    if Path(args.output).resolve() == Path(args.video).resolve():
        raise SystemExit("refusing to overwrite the original")
    fade = 0.012  # tiny audio fades so joins do not click
    parts, labels = [], []
    off = args.av_offset
    for i, s in enumerate(segs):
        a, b = s["start"], s["end"]
        parts.append(f"[0:v]trim={a + off:.3f}:{b + off:.3f},setpts=PTS-STARTPTS[v{i}]")
        parts.append(
            f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d={fade},afade=t=out:st={max(0, b - a - fade):.3f}:d={fade}[a{i}]"
        )
        labels.append(f"[v{i}][a{i}]")
    parts.append(f"{''.join(labels)}concat=n={len(segs)}:v=1:a=1[v][a]")
    script = Path(args.output).with_suffix(".filter.txt")
    script.write_text(";\n".join(parts))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", args.video, "-filter_complex_script", str(script),
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", args.output],
        check=True,
    )
    script.unlink()
    total = sum(s["end"] - s["start"] for s in segs)
    print(f"{len(segs)} segments, {total:.1f}s -> {args.output}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("words")
    p.add_argument("--max-gap", type=float, default=0.5)
    p.add_argument("--pad", type=float, default=0.12, help="seconds kept before/after each word")
    p.add_argument("-o", "--output")
    r = sub.add_parser("render")
    r.add_argument("video")
    r.add_argument("cut")
    r.add_argument("-o", "--output", required=True)
    r.add_argument("--av-offset", type=float, default=0.0)
    r.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()
    plan(args) if args.cmd == "plan" else render(args)


if __name__ == "__main__":
    main()
