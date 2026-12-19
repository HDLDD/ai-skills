# -*- coding: utf-8 -*-
"""Technical and beat-coverage QA for one relay-rendered scene clip.

The render relay starts the next scene before invoking this check.  This is a
machine gate only: full-resolution layout and V10-V13 content review remain
mandatory before episode finalization.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
CONTENT_BOX = (96, 205, 1824, 790)  # exclude header, subtitle band and bottom cards

ap = argparse.ArgumentParser()
ap.add_argument("--id", required=True)
ap.add_argument("--video", required=True)
ap.add_argument("--expect-frames", type=int, required=True)
ap.add_argument("--local-offset", type=int, default=0, help="scene-local frames omitted at the clip start (18 after a dissolve)")
a = ap.parse_args()

p = Path(a.video)
if not p.is_absolute():
    p = ROOT / p
errors = []
if not p.exists() or p.stat().st_size < 100_000:
    print(json.dumps({"id": a.id, "pass": False, "errors": ["missing/tiny video"]}, ensure_ascii=False))
    sys.exit(1)

probe = json.loads(subprocess.check_output([
    "ffprobe", "-v", "error", "-select_streams", "v:0",
    "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames:format=duration",
    "-of", "json", str(p),
], text=True))
st = probe["streams"][0]
frames = int(st.get("nb_frames", 0))
duration = float(probe["format"]["duration"])
if st["codec_name"] != "h264":
    errors.append("codec not h264")
if (st["width"], st["height"]) != (1920, 1080):
    errors.append("resolution mismatch")
if st["r_frame_rate"] != "30/1":
    errors.append("fps mismatch")
if abs(frames - a.expect_frames) > 1:
    errors.append(f"frame count {frames} != {a.expect_frames}")
if abs(duration - a.expect_frames / FPS) > 0.08:
    errors.append(f"duration {duration} != {a.expect_frames / FPS}")

timeline = json.loads((ROOT / "src/timeline.generated.json").read_text(encoding="utf-8"))
scene_index = next((i for i, s in enumerate(timeline["scenes"]) if s["id"] == a.id), None)
if scene_index is None:
    print(json.dumps({"id": a.id, "pass": False, "errors": ["scene absent from timeline"]}, ensure_ascii=False))
    sys.exit(1)
scene = timeline["scenes"][scene_index]
lead = float(scene["lead"]) + (3.0 if scene_index == 0 else 0.0)
last_frame = max(1, frames - 2)
candidates = [
    (round(1.5 * FPS) - a.local_offset, "start+1.5s"),
    (round(0.96 * last_frame), "96% end"),
    (frames - 1, "outgoing-transition-end"),
]
for k, cap in enumerate(scene.get("captions", [])):
    candidates.append((round((lead + float(cap["start"]) + 2.0) * FPS) - a.local_offset, f"caption:{k}+2s"))
# De-duplicate clamped frames, then evenly sample while preserving first/last.
by_frame = {}
for frame, reason in candidates:
    frame = min(last_frame, max(1, frame))
    by_frame.setdefault(frame, reason)
ordered = sorted(by_frame.items())
if len(ordered) > 10:
    chosen = [ordered[round(i * (len(ordered) - 1) / 9)] for i in range(10)]
    ordered = list(dict.fromkeys(chosen))
if len(ordered) < 4:
    errors.append(f"D1 only {len(ordered)} beat frames; minimum 4")
span = (ordered[-1][0] - ordered[0][0]) / FPS if ordered else 0
coverage = span / max(duration, 0.001)
if coverage < 0.80:
    errors.append(f"D2 time span {coverage:.1%} < 80%")

qadir = ROOT / "out/qa/video" / a.id
qadir.mkdir(parents=True, exist_ok=True)
samples = []
images = []
for n, (frame, reason) in enumerate(ordered):
    sec = frame / FPS
    out = qadir / f"beat-{n:02d}-f{frame:05d}.png"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{sec:.6f}",
        "-i", str(p), "-frames:v", "1", str(out),
    ], check=True)
    im = Image.open(out).convert("RGB")
    content = im.crop(CONTENT_BOX)
    gray = content.convert("L")
    ink = sum(gray.histogram()[47:]) / (content.width * content.height)
    sample = {
        "frame": frame, "sec": round(sec, 3), "reason": reason,
        "inkRatio": round(ink, 5), "file": str(out.relative_to(ROOT)),
    }
    # Match qa_beats.py: on the dark optical-lab theme, thin rays and plots
    # may occupy <1.3% while spanning the stage. They are blank only when
    # they also lack substantial two-dimensional line structure.
    if ink < 0.013:
        mask = np.asarray(gray.point(lambda v: 255 if v > 46 else 0)) > 0
        active_cols = int((mask.sum(axis=0) >= 2).sum())
        active_rows = int((mask.sum(axis=1) >= 2).sum())
        ink_pixels = int(mask.sum())
        # A legitimate horizontal timeline/ray diagram can be only ~25 rows tall.
        structural = ink_pixels >= 1500 and active_cols >= 120 and active_rows >= 24
        sample.update({
            "structural": structural,
            "inkPixels": ink_pixels,
            "activeColumns": active_cols,
            "activeRows": active_rows,
        })
    samples.append(sample)
    images.append((frame, content))
# The clip's last 18 frames are the *outgoing half* of the dissolve: the incoming
# scene is not part of this file, so going to black there is correct by
# construction. Counting it as a blank window punishes a healthy clip and burns
# 10% of the blank budget on every scene.
judgeable = [x for x in samples if "transition" not in x["reason"]]
blanks = [x for x in judgeable if x["inkRatio"] < 0.013 and not x.get("structural", False)]
if len(judgeable) < 4:
    errors.append(f"D1 only {len(judgeable)} non-transition samples; need >=4")
if judgeable and len(blanks) / len(judgeable) > 0.25:
    errors.append(f"D5 blank content windows {len(blanks)}/{len(judgeable)}: {blanks}")

animation = None
animation_detail = None
if len(images) >= 2:
    # Match qa_beats.py: judge the whole sampled timeline, not only the pair
    # nearest 25%/90%. A scene may reach its final diagram before 25%; that
    # diagnostic pair can then be identical despite substantial earlier motion.
    ordered = sorted(images, key=lambda x: x[0])
    target25, target90 = frames * 0.25, frames * 0.90
    early25 = min(ordered, key=lambda x: abs(x[0] - target25))[1]
    late90 = min(ordered, key=lambda x: abs(x[0] - target90))[1]
    masks = {}

    def lit_mask(im):
        key = id(im)
        if key not in masks:
            masks[key] = im.convert("L").point(lambda v: 255 if v >= 47 else 0)
        return masks[key]

    def changed_ratio(a, b):
        diff = ImageChops.difference(lit_mask(a), lit_mask(b)).point(lambda v: 255 if v > 0 else 0)
        return diff.histogram()[255] / (a.width * a.height)

    pairs = [(ordered[0][1], ordered[-1][1], "first-last")]
    pairs.extend((ordered[i - 1][1], ordered[i][1], "adjacent") for i in range(1, len(ordered)))
    rates = [(changed_ratio(a, b), reason) for a, b, reason in pairs]
    animation, animation_reason = max(rates)
    p25_p90 = changed_ratio(early25, late90)
    animation_detail = {
        "sampledTimelineChange": round(animation * 100, 3),
        "sampledTimelineReason": animation_reason,
        "p25LikeToP90LikeChange": round(p25_p90 * 100, 3),
    }
    if animation < 0.01:
        errors.append(
            f"D6 sampled-timeline change coverage {animation:.2%} < 1% "
            f"({animation_reason}; p25-like→p90-like {p25_p90:.2%})"
        )

result = {
    "id": a.id, "pass": not errors, "errors": errors,
    "video": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
    "videoHash": hashlib.sha256(p.read_bytes()).hexdigest(),
    "frames": frames, "duration": duration, "samples": samples,
    "beatFrames": len(samples), "spanPct": round(coverage * 100, 2),
    "blankFrames": blanks,
    "changeCoverage": None if animation is None else round(animation * 100, 3),
    "animationDetail": animation_detail,
}
(qadir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
sys.exit(1 if errors else 0)
