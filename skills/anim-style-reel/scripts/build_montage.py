#!/usr/bin/env python3
"""Build a multi-clip style reel with ffmpeg.

Default target: six clips, 3.333 s each, 20 s total, white-flash ending.
The filter graph trims each clip at its punchline, normalizes fps/audio,
concatenates, applies a light master gain + limiter, and fades out audio.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def parse_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_floats(value: str) -> list[float]:
    return [float(item.strip()) for item in value.split(",") if item.strip()]


def run(cmd: list[str], dry_run: bool) -> None:
    print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
    if dry_run:
        return
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"ffmpeg failed with exit code {proc.returncode}")
    if proc.stderr.strip():
        print(proc.stderr.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True, help="comma-separated video paths")
    ap.add_argument("--in", dest="ins", required=True, help="comma-separated in-points (seconds)")
    ap.add_argument("--out", required=True, help="output mp4")
    ap.add_argument("--seg", type=float, default=None, help="seconds per segment (default 20/N)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--gain", type=float, default=1.0, help="master gain in dB")
    ap.add_argument("--limit", type=float, default=0.6, help="limiter ceiling, linear 0-1 (0.6 ≈ -4.4 dBFS)")
    ap.add_argument("--fade-in", type=float, default=0.08)
    ap.add_argument("--white-fade", type=float, default=0.14, help="0 disables the white ending")
    ap.add_argument("--audio-fade", type=float, default=0.4)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    clips = parse_csv(args.clips)
    ins = parse_floats(args.ins)
    if len(clips) != len(ins):
        raise SystemExit(f"clips ({len(clips)}) and in-points ({len(ins)}) must match")
    if not clips:
        raise SystemExit("no clips")

    for p in clips:
        if not Path(p).is_file():
            raise SystemExit(f"missing clip: {p}")

    seg = args.seg if args.seg is not None else 20.0 / len(clips)
    total = seg * len(clips)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    parts: list[str] = []
    for i, (clip, start) in enumerate(zip(clips, ins)):
        parts.append(
            f"[{i}:v]trim=start={start:.4f}:duration={seg:.4f},setpts=PTS-STARTPTS,fps={args.fps}[v{i}];"
            f"[{i}:a]atrim=start={start:.4f}:duration={seg:.4f},asetpts=PTS-STARTPTS,"
            f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]"
        )

    labels = "".join(f"[v{i}][a{i}]" for i in range(len(clips)))
    graph = ";".join(parts)
    graph += f";{labels}concat=n={len(clips)}:v=1:a=1[v][a]"

    video_filters = []
    if args.fade_in > 0:
        video_filters.append(f"fade=t=in:st=0:d={args.fade_in:.3f}")
    if args.white_fade > 0:
        video_filters.append(
            f"fade=t=out:st={total - args.white_fade:.3f}:d={args.white_fade:.3f}:color=white"
        )
    graph += ";[v]" + (",".join(video_filters) if video_filters else "null") + "[vout]"

    audio_filters = [f"volume={args.gain:.2f}dB"]
    audio_filters.append(
        f"alimiter=limit={args.limit:.3f}:level=disabled:attack=5:release=100"
    )
    if args.audio_fade > 0:
        audio_filters.append(
            f"afade=t=out:st={max(0.0, total - args.audio_fade):.3f}:d={args.audio_fade:.3f}"
        )
    graph += ";[a]" + ",".join(audio_filters) + "[aout]"

    cmd = ["ffmpeg", "-y"]
    for clip in clips:
        cmd += ["-i", clip]
    cmd += [
        "-filter_complex", graph,
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out),
    ]
    run(cmd, args.dry_run)
    if not args.dry_run:
        print(f"wrote {out} ({total:.3f}s)")


if __name__ == "__main__":
    main()
