# -*- coding: utf-8 -*-
"""Adjudicate text-overlap suspects with pixels instead of reading a frame per pair.

audit_components.mjs --include-text lists static bbox intersections. Many are
false positives because the two labels are gated by different beats (page turns,
`(1 - oldOut)` fades) and never appear in the same frame.

What this proves: a suspect whose two boxes are NEVER inked in the same sampled
frame is dismissed — time-exclusive, cannot be a collision. That half of the work
is exact and costs no vision tokens.

What this does NOT prove: ink in both boxes at once. A box may cover bars, dots or
arrows belonging to other elements, so `REAL` here only means "go look". For those,
crop the UNION of the intersection rectangles per scene (one image per episode) and
read it once — that is what this tool's output is for.

  python -I tools/adjudicate_overlaps.py --ep=6 [--min 40]

Exit 1 when at least one suspect is co-visible (needs the crop pass); 0 when every
suspect is time-exclusive (then the overlap list can be dismissed without looking).
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--ep", required=True)
ap.add_argument("--min", type=int, default=40, help="bright pixels that count as 'this label is drawn'")
a = ap.parse_args()

audit = json.loads((ROOT / "out" / f"audit-components-ep{a.ep}.json").read_text(encoding="utf-8"))
cov = json.loads((ROOT / "out" / "qa" / "beats" / f"coverage-ep{a.ep}.json").read_text(encoding="utf-8"))
frames = {s["id"]: s["frames"] for s in cov["scenes"]}
tl = json.loads((ROOT / "src" / "timeline.generated.json").read_text(encoding="utf-8"))
by_file = {}
for s in tl["scenes"]:
    m = re.match(r"e(\d+)s(\d\d)", s["id"])
    by_file["E%s s%s".replace(" ", "") % (m.group(1), m.group(2))] = s["id"]

# Stage origin inside a 1920x1080 frame: the 1728x640 content box is placed at
# (96, 205) — the same box the beat gate measures.
OX, OY = 96, 205
real, clean = [], []
for ov in audit.get("overlaps", []):
    sid = by_file.get(ov["file"].replace(".tsx", ""))
    if sid not in frames:
        clean.append((ov, "no frames"))
        continue
    both = []
    for f in frames[sid]:
        im = np.asarray(Image.open(ROOT / f["file"]).convert("L"))
        ca = im[OY + ov["a"][1]:OY + ov["a"][3], OX + ov["a"][0]:OX + ov["a"][2]]
        cb = im[OY + ov["b"][1]:OY + ov["b"][3], OX + ov["b"][0]:OX + ov["b"][2]]
        na, nb = int((ca > 60).sum()), int((cb > 60).sum())
        if na >= a.min and nb >= a.min:
            both.append((f["frame"], na, nb))
    if both:
        real.append((ov, both))
    else:
        clean.append((ov, "time-exclusive"))

for ov, why in clean:
    print("OK   %-12s L%-4s x L%-4s  %-22s | %-22s  %s" % (
        ov["file"], ov["lineA"], ov["lineB"], ov["ta"][:22], ov["tb"][:22], why))
for ov, both in real:
    print("REAL %-12s L%-4s x L%-4s  %r x %r  co-visible in %d frames: %s" % (
        ov["file"], ov["lineA"], ov["lineB"], ov["ta"], ov["tb"], len(both), both[:4]))
print("suspects=%d real=%d dismissed=%d" % (len(clean) + len(real), len(real), len(clean)))
sys.exit(1 if real else 0)
