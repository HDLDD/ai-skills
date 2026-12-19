#!/usr/bin/env python3
"""Render every PPTX slide to a full-page PNG.

Windows + PowerPoint uses COM (best fidelity). Otherwise LibreOffice is used
to convert to PDF, then PyMuPDF renders each page.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def _rename_numbered(out: Path, prefix: str) -> int:
    numbered = []
    for name in os.listdir(out):
        match = re.search(r"(\d+)", name)
        if not match:
            continue
        target = out / f"{prefix}-slide-{int(match.group(1)):02d}.png"
        source = out / name
        if source == target:
            numbered.append((int(match.group(1)), str(source)))
            continue
        numbered.append((int(match.group(1)), str(source)))
    for number, source in sorted(numbered):
        target = out / f"{prefix}-slide-{number:02d}.png"
        if Path(source) == target:
            continue
        if target.exists():
            target.unlink()
        os.replace(source, target)
    return len(numbered)


def _strip_animations(pres) -> tuple[int, int, int]:
    """Materialise the end-of-show state of every slide.

    Two things happen in a real slideshow that `Export` ignores:
      1. a shape with an *exit* animation is **gone** at the end — in these
         decks the teacher parks an opaque white rectangle on top of the answer
         and wipes it away, so a plain export shows the answer covered;
      2. everything else just keeps its static position.

    So: delete the exit-animated shapes first, then drop all remaining effects.
    Returns (slides, removed_shapes, removed_effects).
    """
    slides = removed = effects = 0
    for slide in pres.Slides:
        doomed: dict[int, object] = {}
        sequences = []
        try:
            sequences.append(slide.TimeLine.MainSequence)
        except Exception:
            pass
        try:
            inter = slide.TimeLine.InteractiveSequences
            for i in range(1, inter.Count + 1):
                sequences.append(inter.Item(i))
        except Exception:
            pass
        for seq in sequences:
            for i in range(1, seq.Count + 1):
                try:
                    effect = seq.Item(i)
                    if effect.Exit == -1:  # msoTrue
                        shape = effect.Shape
                        doomed[shape.Id] = shape
                except Exception:
                    pass
        for shape in doomed.values():
            try:
                shape.Delete()
                removed += 1
            except Exception:
                pass
        for seq in sequences:
            try:
                while seq.Count:
                    seq.Item(1).Delete()
                    effects += 1
            except Exception:
                pass
        slides += 1
    return slides, removed, effects


def render_with_powerpoint(src: Path, out: Path, prefix: str, width: int,
                           finish_animations: bool = True) -> int:
    import win32com.client  # type: ignore

    # a re-render of the whole deck must not leave stale pages behind
    for stale in out.glob("*.png"):
        stale.unlink()
    ppt = win32com.client.DispatchEx("PowerPoint.Application")
    tmpdir = tempfile.mkdtemp(prefix="pptx_finish_")
    work = src
    if finish_animations:
        work = Path(tmpdir) / src.name
        shutil.copy2(src, work)
    try:
        try:
            ppt.Visible = True
        except Exception:
            pass
        pres = ppt.Presentations.Open(str(work), ReadOnly=not finish_animations,
                                      Untitled=False, WithWindow=False)
        try:
            if finish_animations:
                n_slides, n_removed, n_effects = _strip_animations(pres)
                print(f"final state: slides={n_slides} removed_shapes={n_removed} "
                      f"removed_effects={n_effects}")
            slide_w = float(pres.PageSetup.SlideWidth)
            slide_h = float(pres.PageSetup.SlideHeight)
            height = int(round(width * slide_h / slide_w))
            total = int(pres.Slides.Count)
            # let PowerPoint finish laying out / repainting before the first Export
            time.sleep(0.6)
            pres.Export(str(out), "PNG", width, height)
        finally:
            pres.Close()
    finally:
        ppt.Quit()
        shutil.rmtree(tmpdir, ignore_errors=True)
    exported = _rename_numbered(out, prefix)
    if exported != total:
        raise RuntimeError(f"PowerPoint exported {exported} pages, expected {total}")
    print(f"engine=powerpoint slides={total} size={width}x{height} out={out}")
    return total


def _find_soffice() -> str | None:
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def render_with_libreoffice(src: Path, out: Path, prefix: str, width: int) -> int:
    import pymupdf  # type: ignore

    soffice = _find_soffice()
    if not soffice:
        raise RuntimeError("Neither PowerPoint COM nor LibreOffice is available")
    with tempfile.TemporaryDirectory(prefix="pptx_pdf_") as tmp:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(src)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        pdfs = list(Path(tmp).glob("*.pdf"))
        if not pdfs:
            raise RuntimeError("LibreOffice did not produce a PDF")
        doc = pymupdf.open(pdfs[0])
        try:
            total = len(doc)
            for index, page in enumerate(doc, 1):
                zoom = width / page.rect.width
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                pix.save(out / f"{prefix}-slide-{index:02d}.png")
        finally:
            doc.close()
    print(f"engine=libreoffice slides={total} width={width} out={out}")
    return total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pptx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default=None, help="output name prefix")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--engine", choices=["auto", "powerpoint", "libreoffice"], default="auto")
    ap.add_argument("--keep-animations", action="store_true",
                    help="export the initial animation state (default: strip animations first)")
    args = ap.parse_args()

    src = Path(args.pptx).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    prefix = args.prefix or re.sub(r"[^\w\-]+", "_", src.stem)[:40] or "slide"

    if args.engine in ("auto", "powerpoint"):
        try:
            render_with_powerpoint(src, out, prefix, args.width,
                                   finish_animations=not args.keep_animations)
            return 0
        except Exception as exc:
            if args.engine == "powerpoint":
                raise
            print(f"PowerPoint render failed: {exc}; falling back to LibreOffice")

    render_with_libreoffice(src, out, prefix, args.width)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
