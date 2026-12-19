"""Compare neutral Yunque Face silhouettes. Positive yaw measures the far (-X) edge.

Requires NumPy. Reads only JSON, including the embedded model in Inspect.html.
Axes in the export: X right, Y up, Z anterior. Does not load or execute scene code.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np


def read_face(path):
    if path.is_dir():
        path = path / ("head.json" if (path / "head.json").is_file() else "Inspect.html")
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".html":
        match = re.search(r'<script\b[^>]*\bid=["\x27]model["\x27][^>]*>([^<]+)</script>', text)
        if not match:
            raise ValueError("Missing embedded model")
        text = match.group(1)
    data = json.loads(text)
    face = next((m for m in data if m.get("name") == "Face"), None)
    if face is None:
        raise ValueError("Missing Face mesh")
    points = np.asarray(face["position"], dtype=float).reshape(-1, 3)
    indices = np.asarray(face["index"]).reshape(-1, 3)
    if not np.isfinite(points).all() or not indices.size or indices.dtype.kind not in "iu":
        raise ValueError("Expected finite positions and integer triangle indices")
    if indices.min() < 0 or indices.max() >= len(points):
        raise ValueError("Face index out of bounds")
    return points, indices


def section(a, b, y):
    mask = ((a[:, 1] <= y) & (b[:, 1] > y)) | ((b[:, 1] <= y) & (a[:, 1] > y))
    start = a[mask]
    step = b[mask] - start
    return start + ((y - start[:, 1]) / step[:, 1])[:, None] * step


def profile(points, indices, angles):
    # Same chin selection as the study's reference overlay. Exclude the neck.
    x, y, z = points.T
    if z.max() <= 0 or x.min() >= 0 or x.max() <= 0:
        raise ValueError("Expected a centred Face with positive anterior Z")
    top = y.max()
    height = top - y[z > .4 * z.max()].min()
    if height <= 0:
        raise ValueError("Cannot estimate head height")
    pts = points * (100.0 / height)
    pts[:, 1] = (top - y) * (100.0 / height)
    tri = pts[indices]
    a, b = tri.reshape(-1, 3), np.roll(tri, 1, axis=1).reshape(-1, 3)
    cuts = {level: section(a, b, level) for level in (61, 73, 85)}
    rows = []
    for angle in angles:
        if not np.isfinite(angle) or not 0 < abs(angle) < 75:
            raise ValueError("Use signed oblique angles between 0 and 75 degrees (exclusive)")
        rad = np.deg2rad(abs(angle))

        def extent(p, min_x):
            side = -np.sign(angle) * p[:, 0]
            keep = side >= min_x
            if not np.any(keep):
                raise ValueError("Missing facial section")
            return np.max(side[keep]*np.cos(rad) + p[keep, 2]*np.sin(rad))

        def band(lo, hi, min_x):
            # Include the exact boundaries, not just vertices inside the strip.
            middle = pts[(pts[:, 1] > lo) & (pts[:, 1] < hi)]
            return extent(np.vstack((middle, section(a, b, lo), section(a, b, hi))), min_x)

        forehead = band(18, 50, 0)
        cheek = band(67, 80, 6)
        upper, mid, lower = (extent(cuts[k], 6) for k in (61, 73, 85))
        rows.append(dict(yaw=angle, forehead=round(forehead, 3), cheek=round(cheek, 3),
                         inset=round(forehead-cheek, 3), arc=round(mid-(upper+lower)/2, 3)))
    return dict(height=round(height, 3), rows=rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path, nargs="+", help="study folder, head.json or Inspect.html")
    cli.add_argument("--angles", type=float, nargs="+", default=[38, 55])
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    results = []
    for path in args.sources:
        try:
            results.append(dict(source=str(path), **profile(*read_face(path), args.angles)))
        except (ValueError, OSError, TypeError, KeyError, AttributeError) as err:
            cli.error(f"{path}: {err}")
    if args.json:
        print(json.dumps(results, indent=2))
        return
    print("Head height = 100. Positive inset = cheek behind forehead. Positive arc = outward.")
    print(" yaw    forehead     cheek     inset       arc  source")
    for item in results:
        for r in item["rows"]:
            print("{yaw:5g} {forehead:11.3f} {cheek:9.3f} {inset:9.3f} {arc:9.3f}".format(**r),
                  item["source"])


if __name__ == "__main__":
    main()
