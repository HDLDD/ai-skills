# -*- coding: utf-8 -*-
"""Build public/bgm.mp3 sized to the rendered timeline.

Loops the three local royalty-free tracks in order, 0.4s micro-fades at every
seam, loudness-matched to -30 LUFS so the -16 LUFS narration stays on top,
plus a 3s intro fade and a 6s outro fade.

Track selection rule (user hard line): quiet pads only — no drums, no melodic
hooks, no vocals. The <=40% amplitude cap vs narration is enforced by
mix_audio.mjs (measures both stems, auto-attenuates, asserts).
"""
import json
import math
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(os.path.dirname(ROOT), "nobel_tools", "bgm")
TRACKS = ["Inspired.mp3", "Meditation%20Impromptu%2001.mp3", "Floating%20Cities.mp3"]

INTRO_EXTRA, OUTRO_EXTRA, TRANSITION_FRAMES, FPS = 3.0, 5.0, 18, 30


def video_seconds():
    """Mirror timeline.ts: per-scene frame rounding, minus transition overlap."""
    d = json.load(open(os.path.join(ROOT, "src", "timeline.generated.json"), encoding="utf-8"))
    sc = d["scenes"]
    n = len(sc)
    secs = [
        s["lead"] + s["audioDuration"] + s["tail"]
        + (INTRO_EXTRA if i == 0 else 0)
        + (OUTRO_EXTRA if i == n - 1 else 0)
        for i, s in enumerate(sc)
    ]
    frames = sum(round(x * FPS) for x in secs) - TRANSITION_FRAMES * (n - 1)
    return frames / FPS


def dur(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=noprint_wrappers=1:nokey=1", path],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def main():
    need = video_seconds()
    os.makedirs(os.path.join(ROOT, "out", "bgm-tmp"), exist_ok=True)
    parts, got = [], 0.0
    k = 0
    while got < need + 1:
        src = os.path.join(LIB, TRACKS[k % len(TRACKS)])
        full = dur(src)
        take = min(full, need + 1 - got)
        p = os.path.join(ROOT, "out", "bgm-tmp", "p%02d.mp3" % len(parts))
        # fade each seam so the loop points do not click
        args = ["ffmpeg", "-y", "-v", "error", "-i", src, "-t", "%.3f" % take]
        if k >= len(TRACKS):
            args += ["-ss", "0"]
        args += ["-af", "afade=t=in:st=0:d=0.4,afade=t=out:st=%.3f:d=0.4" % max(0.0, take - 0.4),
                 "-ar", "44100", "-ac", "2", p]
        subprocess.run(args, check=True)
        parts.append(p)
        got += take
        k += 1

    lst = os.path.join(ROOT, "out", "bgm-tmp", "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % p.replace("\\", "/"))

    out = os.path.join(ROOT, "public", "bgm.mp3")
    fade_out = max(1.0, got - 6.0)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
         "-af", "highpass=f=50,loudnorm=I=-30:TP=-6:LRA=11,"
                "afade=t=in:st=0:d=3,afade=t=out:st=%.2f:d=6" % fade_out,
         "-ar", "44100", "-ac", "2", "-b:a", "128k", out],
        check=True)
    print("video %.1fs, bgm %.1fs (%d parts) -> %s" % (need, dur(out), len(parts), out))


if __name__ == "__main__":
    main()
