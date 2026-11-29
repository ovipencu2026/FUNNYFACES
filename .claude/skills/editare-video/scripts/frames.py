"""Contact sheets so Claude can actually watch a video, frame by frame.

Each sheet is a grid of frames with the timestamp burned on every frame. Read
the PNGs with the Read tool. Also prints integrated loudness.

Fixed rule, checked here: the video never opens on black and never fades in
from black on its first frame. The script exits with code 1 when the first
frame is black (average luma < 16) or much darker than the frame 0.5 s later
(a fade-in from black). Whether the hook text is fully visible at frame 0 is
checked by looking at the first tile of the first sheet.

    python3 frames.py video.mp4 [--every 0.5] [--start 0 --end 10] [--cols 5 --rows 4] [-o dir]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def luma(video: str, t: float) -> float:
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", video, "-frames:v", "1",
         "-vf", "signalstats,metadata=print:file=-", "-f", "null", "-"],
        capture_output=True, text=True).stdout
    return float(next(l.split("=")[1] for l in out.splitlines() if "YAVG" in l))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--every", type=float, default=0.5, help="seconds between frames")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--width", type=int, default=270, help="width of each frame in the sheet")
    ap.add_argument("-o", "--outdir")
    args = ap.parse_args()

    out = Path(args.outdir or Path(args.video).with_suffix("").as_posix() + "_frames")
    out.mkdir(parents=True, exist_ok=True)
    trim = ["-ss", str(args.start)] + (["-to", str(args.end)] if args.end else [])
    label = (
        "drawtext=text='%{pts\\:hms}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
    )
    vf = (f"setpts=PTS+{args.start}/TB,fps=1/{args.every},scale={args.width}:-2,{label},"
          f"tile={args.cols}x{args.rows}:padding=4:color=white")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *trim, "-i", args.video, "-vf", vf, str(out / "sheet_%02d.png")],
                   check=True)

    y0, y_half = luma(args.video, 0.0), luma(args.video, 0.5)

    loud = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", args.video, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    j = loud[loud.rfind("{"):loud.rfind("}") + 1]
    lufs = json.loads(j)["input_i"] if j else "?"

    sheets = sorted(out.glob("sheet_*.png"))
    print(f"{len(sheets)} sheets in {out}")
    for s in sheets:
        print(" ", s)
    print(f"integrated loudness: {lufs} LUFS (target -14)")
    print(f"first frame luma {y0:.1f}, at 0.5s {y_half:.1f} (0-255)")
    problems = []
    if y0 < 16:
        problems.append("first frame is black")
    elif y_half > 0 and y0 < 0.6 * y_half:
        problems.append("first frame is much darker than 0.5s later: looks like a fade-in from black")
    if problems:
        print("FAIL fixed rule (no black / fade-from-black opening): " + "; ".join(problems))
        sys.exit(1)
    print("OK fixed rule: opens on a real, visible image (now check the hook text on the first tile)")


if __name__ == "__main__":
    main()
