#!/usr/bin/env python3
"""Inventory courseware, render every page and extract text/metadata.

Supports a single PPTX/PDF, a directory, or a zip archive.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def safe_extract(zip_path: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            resolved = (target / info.filename).resolve()
            if not str(resolved).startswith(str(target.resolve())):
                print(f"skip unsafe path: {info.filename}")
                continue
            if info.is_dir():
                resolved.mkdir(parents=True, exist_ok=True)
                continue
            resolved.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, open(resolved, "wb") as dst:
                dst.write(src.read())


def prefix_for(path: Path, index: int) -> str:
    chapter = re.search(r"第\s*(\d+)\s*[章讲]", path.stem)
    if chapter:
        return f"ch{int(chapter.group(1))}"
    return f"src{index:02d}"


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="pptx/pdf/zip/dir")
    ap.add_argument("--work", required=True)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--engine", choices=["auto", "powerpoint", "libreoffice"], default="auto")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--skip-extract", action="store_true")
    ap.add_argument("--vault", default=None)
    ap.add_argument("--course", default=None)
    args = ap.parse_args()

    source = Path(args.source).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)

    single_file = source.suffix.lower() in {".pptx", ".pdf"}
    if source.suffix.lower() == ".zip":
        source_dir = work / "source"
        safe_extract(source, source_dir)
        files = sorted(
            p for p in source_dir.rglob("*")
            if p.suffix.lower() in {".pptx", ".pdf"} and p.is_file()
        )
    elif source.is_dir():
        source_dir = source
        files = sorted(
            p for p in source_dir.rglob("*")
            if p.suffix.lower() in {".pptx", ".pdf"} and p.is_file()
        )
    elif single_file:
        source_dir = source.parent
        files = [source]
    else:
        raise SystemExit(f"unsupported source: {source}")
    if not files:
        raise SystemExit("no .pptx/.pdf found")

    sources = []
    used_prefixes: dict[str, int] = {}
    for index, file in enumerate(files, 1):
        base_prefix = prefix_for(file, index)
        used_prefixes[base_prefix] = used_prefixes.get(base_prefix, 0) + 1
        prefix = base_prefix
        if used_prefixes[base_prefix] > 1:
            prefix = f"{base_prefix}_{used_prefixes[base_prefix]}"

        render_dir = work / "render" / prefix
        extract_dir = work / "extract" / prefix
        entry = {
            "file": str(file.relative_to(source_dir)),
            "type": file.suffix.lower().lstrip("."),
            "prefix": prefix,
            "render_dir": str(render_dir),
            "extract_dir": str(extract_dir),
        }

        if not args.skip_render:
            if entry["type"] == "pptx":
                run([sys.executable, str(HERE / "render_pptx.py"),
                     "--pptx", str(file), "--out", str(render_dir),
                     "--prefix", prefix, "--width", str(args.width),
                     "--engine", args.engine])
            else:
                run([sys.executable, str(HERE / "render_pdf.py"),
                     "--pdf", str(file), "--out", str(render_dir),
                     "--prefix", prefix, "--width", str(args.width)])

        if not args.skip_extract:
            if entry["type"] == "pptx":
                run([sys.executable, str(HERE / "extract_pptx.py"),
                     "--pptx", str(file), "--out", str(extract_dir)])
                data = json.loads((extract_dir / "slides.json").read_text(encoding="utf-8"))
                entry["pages"] = data.get("total_slides")
                entry["extract_file"] = str(extract_dir / "slides.json")
            else:
                run([sys.executable, str(HERE / "extract_pdf.py"),
                     "--pdf", str(file), "--out", str(extract_dir), "--images"])
                data = json.loads((extract_dir / "pages.json").read_text(encoding="utf-8"))
                entry["pages"] = data.get("total_pages")
                entry["extract_file"] = str(extract_dir / "pages.json")
                entry["needs_ocr"] = sum(1 for p in data["pages"] if p.get("needs_ocr"))

        sources.append(entry)

    if args.vault and args.course:
        (Path(args.vault).resolve() / args.course).mkdir(parents=True, exist_ok=True)

    manifest = {
        "course_work": str(work),
        "vault": str(Path(args.vault).resolve()) if args.vault else None,
        "course": args.course,
        "sources": sources,
    }
    (work / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
