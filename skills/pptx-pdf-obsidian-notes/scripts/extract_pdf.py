#!/usr/bin/env python3
"""Extract PDF bookmarks, page text and embedded-image metadata with PyMuPDF."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pymupdf


def parse_range(spec: str | None, total: int) -> tuple[int, int]:
    if not spec:
        return 1, total
    if "-" in spec:
        start, end = (int(x) for x in spec.split("-", 1))
    else:
        start = end = int(spec)
    return max(1, min(start, total)), max(start, min(end, total))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", default=None, help="1-10 or 3")
    ap.add_argument("--images", action="store_true", help="also export embedded images")
    args = ap.parse_args()

    src = Path(args.pdf).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    img_dir = out / "images"
    if args.images:
        img_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(src)
    total = len(doc)
    start, end = parse_range(args.pages, total)
    toc = [{"level": level, "title": title, "page": page}
           for level, title, page in doc.get_toc(simple=True)]

    pages = []
    for index, page in enumerate(doc, 1):
        if index < start or index > end:
            continue
        text = page.get_text("text").strip()
        blocks = []
        for block in page.get_text("blocks"):
            if len(block) >= 5 and block[4].strip():
                blocks.append({
                    "x0": round(block[0], 2), "y0": round(block[1], 2),
                    "x1": round(block[2], 2), "y1": round(block[3], 2),
                    "text": block[4].strip(),
                })
        images = []
        if args.images:
            for number, info in enumerate(page.get_images(full=True), 1):
                xref = info[0]
                try:
                    image = doc.extract_image(xref)
                    ext = image.get("ext", "png")
                    name = f"page-{index:03d}-img-{number:02d}.{ext}"
                    (img_dir / name).write_bytes(image["image"])
                    images.append(name)
                except Exception:
                    pass
        pages.append({
            "page": index,
            "text": text,
            "blocks": blocks,
            "images": images,
            "image_count": len(page.get_images(full=True)),
            "needs_ocr": len(page.get_text("words")) == 0,
        })

    meta = {"source": str(src), "total_pages": total,
            "range": [start, end], "toc": toc, "pages": pages}
    (out / "pages.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"pages={len(pages)} toc={len(toc)} needs_ocr={sum(p['needs_ocr'] for p in pages)} out={out}")
    doc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
