#!/usr/bin/env python3
"""Extract slide text, notes, tables/charts and embedded pictures from PPTX."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pptx import Presentation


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
    ap.add_argument("--pptx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slides", default=None, help="1-10 or 3")
    args = ap.parse_args()

    src = Path(args.pptx).resolve()
    out = Path(args.out).resolve()
    img_dir = out / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    prs = Presentation(str(src))
    total = len(prs.slides)
    start, end = parse_range(args.slides, total)

    slides = []
    for idx, slide in enumerate(prs.slides, 1):
        if idx < start or idx > end:
            continue
        texts, images = [], []
        tables = charts = 0
        for shape in slide.shapes:
            try:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    texts.append(shape.text_frame.text.strip())
            except Exception:
                pass
            if getattr(shape, "has_table", False):
                tables += 1
            if getattr(shape, "has_chart", False):
                charts += 1
            if getattr(shape, "shape_type", None) == 13:
                image = shape.image
                name = f"slide-{idx:03d}-img-{len(images)+1:02d}.{image.ext}"
                (img_dir / name).write_bytes(image.blob)
                images.append(name)

        title = ""
        try:
            if slide.shapes.title and slide.shapes.title.text.strip():
                title = slide.shapes.title.text.strip()
        except Exception:
            pass
        if not title and texts:
            title = texts[0].splitlines()[0][:100]

        notes = ""
        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            pass

        slides.append({
            "slide": idx,
            "title": title,
            "texts": texts,
            "notes": notes,
            "images": images,
            "tables": tables,
            "charts": charts,
        })

    meta = {"source": str(src), "total_slides": total,
            "range": [start, end], "slides": slides}
    (out / "slides.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"slides={len(slides)} images={len(list(img_dir.glob('*')))} out={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
