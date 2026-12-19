# -*- coding: utf-8 -*-
"""Pixel QA over out/qa/*.png: catch blank frames and ink drawn off-canvas."""
import os
import sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QA = os.path.join(ROOT, "out", "qa")

flags = []
rows = []
for f in sorted(os.listdir(QA)):
    if not f.endswith(".png"):
        continue
    im = np.asarray(Image.open(os.path.join(QA, f)).convert("L"), dtype=np.int16)
    h, w = im.shape
    # background is near-black; anything clearly lit is content
    ink = im > 46
    cov = ink.mean()
    ys, xs = np.nonzero(ink)
    if cov < 0.004:
        flags.append("%-28s BLANK  coverage %.2f%%" % (f, cov * 100))
        continue
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    rows.append((f, cov * 100, x0, x1, y0, y1))
    if x1 > w - 8 or x0 < 8 or y1 > h - 6 or y0 < 4:
        flags.append("%-28s OFF-CANVAS bbox x[%d,%d] y[%d,%d]" % (f, x0, x1, y0, y1))
    # content must stay clear of the subtitle band (bottom ~150 px) except the caption itself
    band = ink[h - 150 : h - 90, :].mean()
    if band > 0.06:
        flags.append("%-28s SUBTITLE-BAND CROWD (%.1f%% lit in rows %d-%d)" % (f, band * 100, h - 150, h - 90))

print("%d frames checked" % len(rows))
for f, c, x0, x1, y0, y1 in rows:
    print("  %-28s ink %5.1f%%  x[%4d,%4d] y[%4d,%4d]" % (f, c, x0, x1, y0, y1))
print("\nFLAGS: %d" % len(flags))
for x in flags:
    print("  " + x)
sys.exit(0)
