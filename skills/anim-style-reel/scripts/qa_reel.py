#!/usr/bin/env python3
"""QA a rendered reel: probe, decode, loudness, contact sheet, cut boundaries."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def need_ffmpeg() -> None:
    for exe in ("ffmpeg", "ffprobe"):
        if not shutil.which(exe):
            raise SystemExit(f"{exe} not found on PATH")


def probe(path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,channels,sample_rate",
        "-of", "json", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def decode_check(path: str) -> tuple[bool, str]:
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    err = proc.stderr.strip()
    return proc.returncode == 0 and not err, err


def loudness(path: str) -> dict:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", path,
        "-af", "ebur128=peak=true", "-f", "null", "-",
    ]
    text = subprocess.run(cmd, capture_output=True, text=True).stderr
    i_vals = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s+LUFS", text)
    lra_vals = re.findall(r"LRA:\s*(-?\d+(?:\.\d+)?)\s+LU", text)
    peak_vals = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s+dBFS", text)
    return {
        "integrated_lufs": float(i_vals[-1]) if i_vals else None,
        "lra_lu": float(lra_vals[-1]) if lra_vals else None,
        "true_peak_dbtp": float(peak_vals[-1]) if peak_vals else None,
    }


def contact_sheet(path: str, out: str, duration: float, count: int = 16) -> None:
    interval = duration / count
    vf = f"fps=1/{interval:.6f},scale=480:270,tile=4x4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", vf, "-frames:v", "1", out]
    subprocess.run(cmd, check=True)
    print(f"contact sheet: {out}")


def cut_sheet(path: str, out: str, cuts: list[float], pad: float = 0.1) -> None:
    with tempfile.TemporaryDirectory(prefix="qa-cuts-") as tmp:
        tmpdir = Path(tmp)
        idx = 0
        for t in cuts:
            for at in (max(0.0, t - pad), t + pad):
                dst = tmpdir / f"cut-{idx:02d}.png"
                cmd = [
                    "ffmpeg", "-y", "-v", "error",
                    "-ss", f"{at:.4f}", "-i", path,
                    "-frames:v", "1", "-vf", "scale=480:270", str(dst),
                ]
                subprocess.run(cmd, check=True)
                idx += 1
        rows = len(cuts)
        vf = f"tile=2x{rows}"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", "1", "-i", str(tmpdir / "cut-%02d.png"),
            "-vf", vf, "-frames:v", "1", out,
        ]
        subprocess.run(cmd, check=True)
    print(f"cut sheet: {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--cuts", default="", help="comma-separated cut times in seconds")
    ap.add_argument("--sheet", help="write a 4x4 contact sheet")
    ap.add_argument("--cut-sheet", dest="cut_sheet_path", help="write a 2-column cut-boundary sheet")
    ap.add_argument("--json", dest="json_path", help="write the report as JSON")
    args = ap.parse_args()

    need_ffmpeg()
    if not Path(args.video).is_file():
        raise SystemExit(f"missing video: {args.video}")

    data = probe(args.video)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration", 0.0))

    ok, err = decode_check(args.video)
    loud = loudness(args.video)
    cuts = [float(x.strip()) for x in args.cuts.split(",") if x.strip()]

    print(f"file:      {args.video}")
    print(f"duration:  {duration:.3f}s")
    if video:
        print(
            f"video:     {video.get('codec_name')} "
            f"{video.get('width')}x{video.get('height')} @ {video.get('r_frame_rate')}"
        )
    else:
        print("video:     MISSING")
    if audio:
        print(
            f"audio:     {audio.get('codec_name')} "
            f"{audio.get('sample_rate')}Hz {audio.get('channels')}ch"
        )
    else:
        print("audio:     MISSING")
    print(f"decode:    {'OK' if ok else 'FAILED'}")
    if err:
        print(err.splitlines()[-1])
    print(
        "loudness:  "
        f"{loud['integrated_lufs']} LUFS, peak {loud['true_peak_dbtp']} dBTP, LRA {loud['lra_lu']} LU"
    )

    if args.sheet:
        Path(args.sheet).parent.mkdir(parents=True, exist_ok=True)
        contact_sheet(args.video, args.sheet, duration)
    if cuts and args.cut_sheet_path:
        Path(args.cut_sheet_path).parent.mkdir(parents=True, exist_ok=True)
        cut_sheet(args.video, args.cut_sheet_path, cuts)

    report = {
        "file": args.video,
        "duration": duration,
        "video": video,
        "audio": audio,
        "decode_ok": ok,
        "decode_error": err,
        "loudness": loud,
        "cuts": cuts,
    }
    if args.json_path:
        Path(args.json_path).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"json: {args.json_path}")

    if not ok or not video or not audio:
        raise SystemExit(1)
    if loud["true_peak_dbtp"] is not None and loud["true_peak_dbtp"] > 0:
        raise SystemExit("true peak above 0 dBTP — lower the limiter ceiling")
    if loud["true_peak_dbtp"] is not None and loud["true_peak_dbtp"] > -1.0:
        print("warning: true peak is above -1.0 dBTP; web players may clip")
    if loud["integrated_lufs"] is not None and not (-20.0 <= loud["integrated_lufs"] <= -12.0):
        print("warning: integrated loudness is outside the usual -20..-12 LUFS range")


if __name__ == "__main__":
    main()
