#!/usr/bin/env python3
"""Render every PDF page to a full-page PNG using PyMuPDF."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pymupdf


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default=None)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--dpi", type=int, default=None, help="override width with DPI")
    args = ap.parse_args()

    src = Path(args.pdf).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or re.sub(r"[^\w\-]+", "_", src.stem)[:40] or "page"

    doc = pymupdf.open(src)
    try:
        total = len(doc)
        for index, page in enumerate(doc, 1):
            if args.dpi:
                zoom = args.dpi / 72.0
            else:
                zoom = args.width / page.rect.width
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            pix.save(out / f"{prefix}-page-{index:02d}.png")
    finally:
        doc.close()

    print(f"pages={total} width={args.dpi and str(args.dpi)+'dpi' or args.width} out={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
