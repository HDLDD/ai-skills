"""Expand one-line `$$formula$$` into Obsidian's canonical three-line block."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ONE_LINE = re.compile(r'^\$\$(.+)\$\$$')


def fix(text: str) -> tuple[str, int]:
    lines = text.split('\n')
    out: list[str] = []
    n = 0
    fence = False
    for line in lines:
        if line.lstrip().startswith('```'):
            fence = not fence
            out.append(line)
            continue
        if fence:
            out.append(line)
            continue
        m = ONE_LINE.match(line.strip())
        if not m or line.strip().startswith(('>', '|', '- ', '* ')):
            out.append(line)
            continue
        body = m.group(1).strip()
        if not body:
            out.append(line)
            continue
        if out and out[-1].strip():
            out.append('')
        out.extend(['$$', body, '$$'])
        n += 1
    return '\n'.join(out), n


def main() -> int:
    root = Path(sys.argv[1])
    total = 0
    for path in sorted(root.rglob('*.md')):
        if path.name == 'NOTE_GUIDE.md':
            continue
        text = path.read_text(encoding='utf-8')
        new, n = fix(text)
        if n:
            path.write_text(new, encoding='utf-8')
            total += n
            print(f'{path.relative_to(root)}: {n}')
    print('--- expanded', total)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
