#!/usr/bin/env python3
"""Cross-check rendered page PNGs against a PDF export of the same deck.

Why: PowerPoint's PNG `Export` and its PDF export go through different
rasterisers. A page where a shape is missing in one path but present in the
other shows up as a block of very different luminance. Comparing the two
catches half-rendered pages that a blank-page check would miss.

Usage:
  python check_render_fidelity.py --pdf deck.pdf --png-dir render/ch1 --prefix ch1
  python check_render_fidelity.py --pptx deck.pptx --png-dir render/ch1 --prefix ch1
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

CELL = 48
DIFF_THRESHOLD = 28
FLAG_CELLS = 40


def export_pdf(pptx: Path) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="fidelity_"))
    out = tmp / (pptx.stem + ".pdf")
    try:
        import win32com.client  # type: ignore

        ppt = win32com.client.DispatchEx("PowerPoint.Application")
        try:
            try:
                ppt.Visible = True
            except Exception:
                pass
            pres = ppt.Presentations.Open(str(pptx), ReadOnly=True,
                                          Untitled=False, WithWindow=False)
            try:
                pres.SaveAs(str(out), 32)
            finally:
                pres.Close()
        finally:
            ppt.Quit()
        if out.exists():
            return out
    except Exception as exc:
        print(f"PowerPoint PDF export failed: {exc}", file=sys.stderr)
    for exe in ("soffice", "libreoffice"):
        try:
            subprocess.run([exe, "--headless", "--convert-to", "pdf",
                            "--outdir", str(tmp), str(pptx)], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            break
        except Exception:
            continue
    if not out.exists():
        raise RuntimeError("could not export a PDF (no PowerPoint, no LibreOffice)")
    return out


def grid(img) -> list[int]:
    from PIL import Image

    small = img.convert("L").resize((CELL, int(CELL * img.height / img.width)),
                                    Image.BOX)
    return list(small.getdata())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf")
    ap.add_argument("--pptx")
    ap.add_argument("--png-dir", required=True)
    ap.add_argument("--prefix", required=True)
    args = ap.parse_args()

    import pymupdf
    from PIL import Image

    if args.pdf:
        pdf = Path(args.pdf)
    elif args.pptx:
        pdf = export_pdf(Path(args.pptx).resolve())
    else:
        ap.error("需要 --pdf 或 --pptx")
    png_dir = Path(args.png_dir).resolve()

    doc = pymupdf.open(pdf)
    flagged = []
    missing = []
    for index, page in enumerate(doc, 1):
        png = png_dir / f"{args.prefix}-slide-{index:02d}.png"
        if not png.exists():
            missing.append(index)
            continue
        zoom = 1920 / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        ref = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        cur = Image.open(png)
        bad = sum(1 for a, b in zip(grid(ref), grid(cur)) if abs(a - b) > DIFF_THRESHOLD)
        if bad >= FLAG_CELLS:
            flagged.append((index, bad))
    doc.close()

    print(f"pages={index} png_present={index - len(missing)} "
          f"missing_png={len(missing)} flagged={len(flagged)}")
    for n in missing[:20]:
        print(f"   page {n}: no PNG")
    for n, bad in flagged:
        print(f"   page {n}: {bad} differing cells — open PNG vs PDF page side by side")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
