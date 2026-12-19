#!/usr/bin/env python3
"""Rewrite every fig-cap into the canonical `幻灯片 N：<描述>` form.

Pairs each `<div class="fig-cap">` with the closest preceding
`<img src="assets/slides/chX-slide-NN.png">` and rebuilds the prefix, so a
caption can never drift from the page it sits under.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

IMG = re.compile(r'<img src="assets/slides/ch\d+-slide-(\d+)\.png"[^>]*>')
CAP = re.compile(r'(<div class="fig-cap">)(.*?)(</div>)', re.S)
PREFIX = re.compile(r'^(?:幻灯片|图|Slide)\s*\d+[：:]\s*')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", required=True, help="chapter folder inside the vault")
    ap.add_argument("--skip", default="NOTE_GUIDE.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = Path(args.course).resolve()
    skip = set(args.skip.split(","))
    files = caps = 0
    for path in sorted(root.rglob("*.md")):
        if path.name in skip:
            continue
        text = path.read_text(encoding="utf-8")
        imgs = list(IMG.finditer(text))
        edits = []
        for cap in CAP.finditer(text):
            prev = [m for m in imgs if m.start() < cap.start()]
            if not prev:
                continue
            slide = prev[-1].group(1).lstrip("0") or "0"
            body = cap.group(2).strip()
            new = f"幻灯片 {slide}：{PREFIX.sub('', body)}"
            if new != cap.group(2):
                edits.append((cap.start(2), cap.end(2), new))
        if not edits:
            continue
        for start, end, new in reversed(edits):
            text = text[:start] + new + text[end:]
        if not args.dry_run:
            path.write_text(text, encoding="utf-8")
        files += 1
        caps += len(edits)
        print(f"{path.relative_to(root)}: {len(edits)}")
    print(f"--- files={files} captions={caps}{' (dry-run)' if args.dry_run else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
