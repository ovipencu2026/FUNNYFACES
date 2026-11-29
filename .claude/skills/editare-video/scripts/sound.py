"""Sound pass: clean the voice, add sound effects and music under it, set loudness.

    python3 sound.py in.mp4 -o out.mp4 [--music track.mp3 --music-db -22]
                     [--sfx sfx.json] [--no-denoise] [--lufs -14]

sfx.json: [{"file": "sfx/whoosh.wav", "at": 3.2, "db": -12}, ...]  - one soft
sound only where a graphic arrives; everything else stays silent.

Voice chain (free stand-in for Auphonic): high-pass 80 Hz, FFT denoise, gentle
compression. Music is ducked under the voice with a sidechain compressor, then
the mix is normalised to -14 LUFS / -1 dBTP (YouTube, Instagram, TikTok).
Video is copied untouched.
"""
import argparse
import json
import subprocess
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--music")
    ap.add_argument("--music-db", type=float, default=-22.0)
    ap.add_argument("--sfx")
    ap.add_argument("--no-denoise", action="store_true")
    ap.add_argument("--lufs", type=float, default=-14.0)
    args = ap.parse_args()

    cmd = ["ffmpeg", "-v", "error", "-y", "-i", args.video]
    voice = "highpass=f=80," + ("" if args.no_denoise else "afftdn=nf=-25,") + \
        "acompressor=threshold=-20dB:ratio=3:attack=5:release=120"
    chains = [f"[0:a]{voice}[voice]"]
    mix_inputs = ["[voice]"]
    n = 1

    if args.music:
        cmd += ["-stream_loop", "-1", "-i", args.music]
        chains.append(f"[voice]asplit=2[voice][key]")
        chains.append(f"[{n}:a]volume={args.music_db}dB[mus]")
        chains.append("[mus][key]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[ducked]")
        mix_inputs.append("[ducked]")
        n += 1

    if args.sfx:
        for j, fx in enumerate(json.loads(Path(args.sfx).read_text())):
            cmd += ["-i", fx["file"]]
            ms = int(fx["at"] * 1000)
            chains.append(f"[{n}:a]volume={fx.get('db', -12)}dB,adelay={ms}|{ms}[fx{j}]")
            mix_inputs.append(f"[fx{j}]")
            n += 1

    chains.append(
        f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,"
        f"loudnorm=I={args.lufs}:TP=-1:LRA=11[out]"
    )
    cmd += ["-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[out]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
            "-movflags", "+faststart", args.output]
    subprocess.run(cmd, check=True)
    print(f"-> {args.output}")


if __name__ == "__main__":
    main()
