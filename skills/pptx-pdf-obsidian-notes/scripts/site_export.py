#!/usr/bin/env python3
"""Build an incremental update for a flattened Obsidian site export.

The site layout (see references/site-publish.md):
    index.json     [{i,t,p,d,s,n,x}]
    imgmap.json    {"<abs source>": {src,out,size}}
    notes/<i>.md   source note with YAML frontmatter stripped
    img/<name>.webp

Usage:
    python site_export.py --vault D:/Astm32 --state <pulled state> --stage <out> \
        [--quality 80] [--image-filter 计算机网络课件笔记] [--dry-run]

`--state` must contain index.json / imgmap.json and optionally
notes_md5.txt / img_md5.txt (output of `md5sum *` on the server).
Only notes whose body hash differs and images whose source size changed
are staged, which keeps an update to a few hundred files instead of 5000+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

SKIP_DIRS = {'.obsidian', '.trash', '.git', 'node_modules', '.smart-env'}
FM = re.compile(r'^---\r?\n.*?\r?\n---\r?\n', re.S)
H1 = re.compile(r'^#\s+(.+)$', re.M)
IMG_TAG = re.compile(r'<img\b[^>]*\bsrc\s*=\s*"([^"]+)"', re.I)
MD_IMG = re.compile(r'!\[[^\]]*\]\(([^)\s]+)\)')
SKIP_URL = re.compile(r'^(https?:|data:|//)')
EXT = re.compile(r'\.(png|jpe?g|gif|svg|webp)$', re.I)


def body_of(text: str) -> str:
    return FM.sub('', text, count=1)


def excerpt(text: str) -> str:
    s = FM.sub('', text, count=1)
    s = re.sub(r'```[\s\S]*?```', ' ', s)
    s = re.sub(r'\[\[([^\]|]+)(?:\|([^\]]*))?\]\]', lambda m: m.group(1), s)
    s = re.sub(r'<[^>]+>', ' ', s)
    s = re.sub(r'[#>*_`|\[\]()]', ' ', s)
    s = re.sub(r'[-–—]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:120]


def read_md5(path: Path) -> dict[str, str]:
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            out[name.strip()] = digest
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--vault', required=True)
    ap.add_argument('--state', required=True)
    ap.add_argument('--stage', required=True)
    ap.add_argument('--quality', type=int, default=80)
    ap.add_argument('--image-filter', default='',
                    help='comma separated path fragments; only those images are rebuild')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    vault = Path(args.vault).resolve()
    state = Path(args.state).resolve()
    stage = Path(args.stage).resolve()
    idx_path, map_path = state / 'index.json', state / 'imgmap.json'
    index = json.loads(idx_path.read_text(encoding='utf-8')) if idx_path.exists() else []
    imgmap = json.loads(map_path.read_text(encoding='utf-8')) if map_path.exists() else {}
    note_md5 = read_md5(state / 'notes_md5.txt')
    img_md5 = read_md5(state / 'img_md5.txt')
    filters = [s for s in args.image_filter.split(',') if s]

    by_path = {e['p']: e for e in index}
    next_id = max((int(e['i']) for e in index), default=-1) + 1

    notes, changed, new = [], [], []
    images: dict[str, Path] = {}
    for p in sorted(vault.rglob('*.md')):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        rel = p.relative_to(vault).as_posix()
        text = p.read_text(encoding='utf-8')
        body = body_of(text)
        digest = hashlib.md5(body.encode('utf-8')).hexdigest()
        parts = rel.split('/')
        title_m = H1.search(body)
        title = title_m.group(1).strip() if title_m else p.stem
        entry = by_path.get(rel)
        if entry is None:
            entry = {'i': f'{next_id:04d}', 't': title, 'p': rel,
                     'd': parts[0] if len(parts) > 1 else '',
                     's': parts[1] if len(parts) > 2 else '',
                     'n': len(text), 'x': excerpt(text)}
            next_id += 1
            index.append(entry)
            new.append(entry)
        else:
            entry.update({'t': title,
                          'd': parts[0] if len(parts) > 1 else '',
                          's': parts[1] if len(parts) > 2 else '',
                          'n': len(text), 'x': excerpt(text)})
            if note_md5.get(f"{entry['i']}.md") != digest:
                changed.append(entry)
        notes.append((entry, p, body))

        for m in list(IMG_TAG.finditer(text)) + list(MD_IMG.finditer(text)):
            src = m.group(1)
            if SKIP_URL.match(src) or src == 'miss':
                continue
            local = (p.parent / src).resolve()
            if not local.exists() or not EXT.search(local.suffix):
                continue
            if filters and not any(f in str(local) for f in filters):
                continue
            old = imgmap.get(str(local))
            if old and old.get('size') == local.stat().st_size:
                continue
            images[str(local)] = local

    print(f'notes={len(notes)} new={len(new)} changed={len(changed)} '
          f'images={len(images)}')
    if args.dry_run:
        return 0

    (stage / 'notes').mkdir(parents=True, exist_ok=True)
    (stage / 'img').mkdir(parents=True, exist_ok=True)

    todo = {e['i'] for e in new} | {e['i'] for e in changed}
    staged_notes = 0
    for entry, p, body in notes:
        if entry['i'] in todo:
            with open(stage / 'notes' / f"{entry['i']}.md", 'w',
                      encoding='utf-8', newline='') as fh:
                fh.write(body)
            staged_notes += 1

    from PIL import Image
    outs, upload = {}, []
    for src_str, src in images.items():
        out = src.stem + '.webp'
        if out in outs:
            print(f'  WARN name collision: {src_str} vs {outs[out]}')
            continue
        outs[out] = src_str
        dst = stage / 'img' / out
        im = Image.open(src)
        im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
        im.save(dst, 'WEBP', quality=args.quality, method=6)
        imgmap[src_str] = {'src': src_str, 'out': out, 'size': src.stat().st_size}
        if hashlib.md5(dst.read_bytes()).hexdigest() != img_md5.get(out):
            upload.append(out)

    (stage / 'index.json').write_text(
        json.dumps(index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (stage / 'imgmap.json').write_text(
        json.dumps(imgmap, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (stage / 'upload_notes.txt').write_text(
        '\n'.join(sorted(p.name for p in (stage / 'notes').glob('*.md'))), encoding='utf-8')
    (stage / 'upload_img.txt').write_text('\n'.join(sorted(upload)), encoding='utf-8')

    print(f'staged notes={staged_notes} images={len(outs)} upload_img={len(upload)}')
    print(f'stage={stage}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
