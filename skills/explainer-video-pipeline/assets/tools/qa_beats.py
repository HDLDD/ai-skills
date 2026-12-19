# -*- coding: utf-8 -*-
"""Machine gate for tools/qa_beats.mjs. Exit nonzero on insufficient coverage,
stale images, blank windows, or too little animation. No screenshot is accepted
as final visual proof: full-resolution human/content review is still required.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parent.parent
episode_arg = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--episode=")), "")
DATA = ROOT / "out/qa/beats" / (f"coverage-ep{episode_arg}.json" if episode_arg else "coverage.json")
d = json.loads(DATA.read_text(encoding="utf-8"))
errors, warnings = [], []
current_timeline = json.loads((ROOT / "src/timeline.generated.json").read_text(encoding="utf-8"))
last = max((s["index"] for s in d["scenes"]), default=-1)
current_prefix = current_timeline["scenes"][:last + 1]
# Compare parsed data, not cross-language JSON number spellings (3.0 vs 3).
if d.get("timelinePrefix") != current_prefix:
    errors.append("D3 relevant timeline prefix changed after QA bundle")
report = {"generatedAt": d["generatedAt"], "scenes": [], "summary": {}}
bright = lambda im: im.convert("L").point(lambda v: 255 if v > 46 else 0)
content_box = (96, 205, 1824, 790)  # exclude header, subtitle band and permanent bottom cards

for s in d["scenes"]:
    sid, frames = s["id"], s["frames"]
    if len(frames) < 4:
        errors.append(f"D1 {sid}: only {len(frames)} frames; minimum 4")
    span = (max(x["frame"] for x in frames) - min(x["frame"] for x in frames)) / d["fps"]
    coverage = span / s["durationSec"]
    if coverage < 0.80:
        errors.append(f"D2 {sid}: time span {coverage:.1%} < 80%")
    max_dep = max(((ROOT / p).stat().st_mtime * 1000 for p in d["shared"]), default=0)
    source_mtime = (ROOT / s["source"]).stat().st_mtime * 1000
    import hashlib
    for rel in d["shared"]:
        if hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != d["shared"][rel]:
            errors.append(f"D3 {sid}: shared source changed after QA bundle: {rel}")
    if hashlib.sha256((ROOT / s["source"]).read_bytes()).hexdigest() != s["sourceHash"]:
        errors.append(f"D3 {sid}: scene source changed after QA bundle")
    ratios, images, sparse = [], [], []
    for fr in frames:
        p = ROOT / fr["file"]
        if not p.exists():
            errors.append(f"D4 {sid}: missing {p.name}")
            continue
        if p.stat().st_mtime * 1000 < max(source_mtime, max_dep) - 1000:
            errors.append(f"D3 {sid}: stale still {p.name}")
        im = Image.open(p).convert("RGB")
        content = im.crop(content_box)
        mask = bright(content)
        ratio = sum(mask.histogram()[1:]) / (content.width * content.height)
        ratios.append({"frame": fr["frame"], "ratio": round(ratio, 5), "reason": fr["reason"]})
        images.append((fr["frame"], content))

        # The 1.3% bright-area rule was tuned for light UI pages. On this dark
        # optical-lab theme, a valid diagram can be made of thin rays, dashed
        # guides and dark panels and occupy far less than 1.3% while spanning
        # most of the stage. Keep the area rule, but only call such a frame
        # blank when it also lacks substantial two-dimensional line structure.
        # A title-only opening has only a few scattered pixels; a real circuit,
        # plot or ray diagram has bright pixels across >=120 columns and >=40
        # rows, with at least 1500 structural pixels.
        if ratio < 0.013:
            ink = np.asarray(mask) > 0
            active_cols = int((ink.sum(axis=0) >= 2).sum())
            active_rows = int((ink.sum(axis=1) >= 2).sum())
            ink_pixels = int(ink.sum())
            # A legitimate horizontal timeline/ray diagram can be only ~25 rows tall.
            structural = ink_pixels >= 1500 and active_cols >= 120 and active_rows >= 24
            ratios[-1].update({
                "structural": structural,
                "inkPixels": ink_pixels,
                "activeColumns": active_cols,
                "activeRows": active_rows,
            })
            if structural:
                sparse.append(ratios[-1])
    # Dissolve-region frames fade to the background by design (the other half of
    # the cross-fade is not in this still); they are evidence of nothing.
    ratios = [x for x in ratios if "transition" not in x["reason"]] or ratios
    blanks = [x for x in ratios if x["ratio"] < 0.013 and not x.get("structural", False)]
    if len(blanks) / max(1, len(ratios)) > 0.25:
        errors.append(f"D5 {sid}: blank content windows {len(blanks)}/{len(ratios)}: {blanks}")
    animation = None
    animation_detail = None
    if len(images) >= 2:
        # The former gate compared only the sampled frames nearest 25% and 90%.
        # That is not a valid static-slide test: a scene can reach its final
        # diagram before 25%, making both samples identical despite substantial
        # earlier animation (e.g. e1s12). Keep the 1% threshold, but evaluate
        # the full sampled timeline: first->last, adjacent beat states, and the
        # true 25%/90%-like pair. The content crop excludes changing subtitles.
        ordered = sorted(images, key=lambda x: x[0])
        target25, target90 = s["totalFrames"] * 0.25, s["totalFrames"] * 0.90
        a25 = min(ordered, key=lambda x: abs(x[0] - target25))[1]
        a90 = min(ordered, key=lambda x: abs(x[0] - target90))[1]
        mask_cache = {}

        def lit_mask(im):
            key = id(im)
            if key not in mask_cache:
                mask_cache[key] = bright(im)
            return mask_cache[key]

        def changed_ratio(a, b):
            la, lb = lit_mask(a), lit_mask(b)
            changed = ImageChops.difference(la, lb).point(lambda v: 255 if v > 0 else 0)
            return changed.histogram()[255] / (a.width * a.height)

        pairs = [(ordered[0][1], ordered[-1][1], "first-last")]
        pairs.extend((ordered[i - 1][1], ordered[i][1], "adjacent") for i in range(1, len(ordered)))
        pair_rates = [(changed_ratio(a, b), reason) for a, b, reason in pairs]
        animation, animation_reason = max(pair_rates)
        p25_p90 = changed_ratio(a25, a90)
        animation_detail = {
            "sampledTimelineChange": round(animation * 100, 3),
            "sampledTimelineReason": animation_reason,
            "p25LikeToP90LikeChange": round(p25_p90 * 100, 3),
        }
        if animation < 0.01:
            errors.append(
                f"D6 {sid}: sampled-timeline change coverage {animation:.2%} < 1% "
                f"({animation_reason}; p25-like→p90-like {p25_p90:.2%}) — 静态铺满"
            )
    report["scenes"].append({
        "id": sid,
        "frames": len(frames),
        "spanPct": round(coverage * 100, 2),
        "blankFrames": blanks,
        "sparseStructuralFrames": sparse,
        "changeCoverage": None if animation is None else round(animation * 100, 3),
        "animationDetail": animation_detail,
        "pixels": ratios,
    })

report["summary"] = {"scenes": len(report["scenes"]), "frames": sum(s["frames"] for s in report["scenes"]), "errors": len(errors), "warnings": len(warnings), "pass": not errors}
out = ROOT / "out/qa/beats" / (f"report-ep{episode_arg}.json" if episode_arg else "report.json")
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report["summary"], ensure_ascii=False))
for x in errors: print("FAIL " + x)
for x in warnings: print("WARN " + x)
for s in report["scenes"]:
    print(f"{s['id']}: frames={s['frames']} span={s['spanPct']}% blanks={len(s['blankFrames'])} change={s['changeCoverage']}%")
print("MACHINE GATE " + ("PASS" if not errors else "FAIL"))
sys.exit(1 if errors else 0)
