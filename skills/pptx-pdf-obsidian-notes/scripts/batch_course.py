#!/usr/bin/env python3
"""Drive render + extract + vault copy for every source in coverage.json.

coverage.json shape:
{
  "course": "...",
  "sources": [
    {"file": "c7-第2章 确知信号P31.pptx", "type": "pptx", "prefix": "ch2",
     "pages": 31, "chapter_dir": "第2章 确知信号", "exclude": [1, 30, 31]}
  ]
}

Sub-commands:
  plan     print the keep/exclude plan and what is already on disk
  extract  run the text extractor for every source
  render   render full-page PNGs into <work>/ch<prefix>/slides
  copy     copy kept pages into <vault>/<course>/<chapter_dir>/assets/slides
  all      extract + render + copy
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load(coverage: Path) -> tuple[dict, list[dict]]:
    data = json.loads(coverage.read_text(encoding="utf-8"))
    return data, data["sources"]


def kept(source: dict) -> list[int]:
    exclude = set(source.get("exclude") or [])
    return [i for i in range(1, int(source["pages"]) + 1) if i not in exclude]


def run(script: str, args: list[str]) -> None:
    subprocess.run([sys.executable, str(HERE / script), *args], check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage", required=True)
    ap.add_argument("--source-dir", required=True, help="folder holding the pptx/pdf files")
    ap.add_argument("--work", required=True, help="scratch dir for extracts and renders")
    ap.add_argument("--vault", required=True, help="Obsidian vault root")
    ap.add_argument("--course-dir", default=None,
                    help="note folder inside the vault (default: coverage.json's course)")
    ap.add_argument("--only", default=None, help="comma separated prefixes, e.g. ch2,ch3")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("cmd", choices=["plan", "extract", "render", "copy", "all"])
    args = ap.parse_args()

    coverage = Path(args.coverage).resolve()
    data, sources = load(coverage)
    course_name = args.course_dir or data["course"]
    work = Path(args.work).resolve()
    only = set((args.only or "").split(",")) - {""}

    for source in sources:
        prefix = source["prefix"]
        if only and prefix not in only:
            continue
        src = Path(args.source_dir).resolve() / source["file"]
        pages = kept(source)
        render_dir = work / prefix / "slides"
        extract_dir = work / prefix / "extract"
        target = Path(args.vault).resolve() / course_name / source["chapter_dir"] / "assets/slides"
        log(f"{prefix}: {source['chapter_dir']} keep={len(pages)}/{source['pages']} "
            f"excluded={source.get('exclude')}")

        if args.cmd in ("plan",):
            have = len(list(target.glob(f'{prefix}-slide-*.png'))) if target.exists() else 0
            log(f"  -> already in vault: {have}")
            continue

        if args.cmd in ("extract", "all") and not (extract_dir / "slides.json").exists():
            if source["type"] == "pptx":
                run("extract_pptx.py", ["--pptx", str(src), "--out", str(extract_dir)])
            else:
                run("extract_pdf.py", ["--pdf", str(src), "--out", str(extract_dir)])

        if args.cmd in ("render", "all") or (args.cmd == "copy"):
            if args.cmd in ("render", "all") and len(list(render_dir.glob("*.png"))) < int(source["pages"]):
                render_dir.mkdir(parents=True, exist_ok=True)
                if source["type"] == "pptx":
                    run("render_pptx.py", ["--pptx", str(src), "--out", str(render_dir),
                                           "--prefix", prefix, "--width", str(args.width)])
                else:
                    run("render_pdf.py", ["--pdf", str(src), "--out", str(render_dir),
                                          "--prefix", prefix, "--width", str(args.width)])
            if args.cmd in ("copy", "all"):
                target.mkdir(parents=True, exist_ok=True)
                copied = 0
                for n in pages:
                    dst = target / f"{prefix}-slide-{n:02d}.png"
                    if dst.exists():
                        continue
                    shutil.copy2(render_dir / dst.name, dst)
                    copied += 1
                log(f"  -> copied {copied}, total in vault {len(list(target.glob('*.png')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
