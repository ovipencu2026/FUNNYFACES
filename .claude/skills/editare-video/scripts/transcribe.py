"""Word-level transcript of a video or audio file, with faster-whisper.

Writes <input>.words.json next to the input (or to -o) and prints a readable
transcript, one line per phrase, each with its start and end second, so Claude
can find retakes and pauses without listening to the file.

    python3 transcribe.py clip.mp4 [--model small] [--lang ro] [-o out.json]

Audio is decoded with ffmpeg rather than PyAV: faster-whisper 1.2.1 fails to
open files with av 19 ("unexpected keyword argument 'metadata_errors'").
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

SR = 16000


def decode(path: str) -> np.ndarray:
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(pcm, np.float32)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--model", default="small", help="tiny|base|small|medium|large-v3 (no .en model for Romanian)")
    ap.add_argument("--lang", default="ro")
    ap.add_argument("-o", "--output")
    ap.add_argument("--prompt", default=None, help="words the model should expect, e.g. brand names")
    args = ap.parse_args()

    audio = decode(args.input)
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio,
        language=args.lang,
        word_timestamps=True,
        vad_filter=False,  # keep every word: retakes are exactly what we want to see
        initial_prompt=args.prompt,
        condition_on_previous_text=False,  # stops Whisper merging a retake into the line before it
    )

    phrases, words = [], []
    for seg in segments:
        ws = [
            {"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 2)}
            for w in (seg.words or [])
        ]
        if not ws:
            continue
        words.extend(ws)
        phrases.append({"s": ws[0]["s"], "e": ws[-1]["e"], "text": " ".join(w["w"] for w in ws)})

    out = Path(args.output) if args.output else Path(args.input).with_suffix(".words.json")
    out.write_text(
        json.dumps(
            {"source": str(args.input), "language": info.language, "duration": round(len(audio) / SR, 3),
             "phrases": phrases, "words": words},
            ensure_ascii=False,
            indent=1,
        )
    )
    for p in phrases:
        print(f"[{p['s']:7.2f} - {p['e']:7.2f}] {p['text']}")
    print(f"\n-> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
