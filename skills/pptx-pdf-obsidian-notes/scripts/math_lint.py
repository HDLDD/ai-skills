"""Precise Obsidian math linter (v3).

Reports only patterns that genuinely break Obsidian MathJax / markdown tables:
  BLOCK-SIDE-TEXT   opening/closing $$ shares its line with other text
  BLOCK-UNCLOSED    odd number of $$ fences
  BLOCK-INDENT      $$ fence indented (Obsidian requires it at column 0)
  INLINE-BREAKS     inline $...$ containing \\ or & (needs a $$ block)
  INLINE-ENV        \begin{...} matrix/cases inside an inline $...$
  PIPE-IN-TABLE     raw | inside $...$ on a table row (splits the cell)
  SPACE-DELIM       `$ x` / `x $`
  BAD-DELIM         \( \) \[ \]
  CJK-IN-TEXT       \text{中文}
  EMPTY-MATH        $ $
  STRAY-DOLLAR      a $ left over after removing math/code spans
  BARE-UNDERSCORE   R_b in prose (outside math/code/frontmatter) -> italics
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ENV_INLINE = re.compile(r'\\begin\{[a-z]*matrix\}|\\begin\{(?:cases|aligned|align|gather|array|split)\}')
BAD = re.compile(r'\\[\[\]()]')
TEXT_CJK = re.compile(r'\\text\{[^}]*[\u4e00-\u9fff]')
BARE_SUB = re.compile(r'[A-Za-z]_[A-Za-z0-9(]')
FRONT = re.compile(r'^---\n.*?\n---\n', re.S)


def strip_fences(text: str) -> list[tuple[int, str]]:
    """Return (original_line_no, line) with fenced code blanked."""
    out, fence = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith('```'):
            fence = not fence
            out.append((i, ''))
            continue
        out.append((i, '' if fence else line))
    return out


def main() -> int:
    root = Path(sys.argv[1])
    issues = []

    for path in sorted(root.rglob('*.md')):
        if path.name == 'NOTE_GUIDE.md':
            continue
        rel = str(path.relative_to(root))
        raw = path.read_text(encoding='utf-8')
        body = FRONT.sub(lambda m: '\n' * m.group(0).count('\n'), raw)
        lines = strip_fences(body)

        fences = [(no, j) for no, line in lines for j in
                  [m.start() for m in re.finditer(r'\$\$', line)]]
        if len(fences) % 2:
            issues.append((rel, fences[-1][0] if fences else 1, 'BLOCK-UNCLOSED', ''))
        for k in range(0, len(fences) - 1, 2):
            (li, ci), (lj, cj) = fences[k], fences[k + 1]
            ltext = dict(lines)[li]
            rtext = dict(lines)[lj]
            if ltext.strip().strip('>').strip() != '$$':
                issues.append((rel, li, 'BLOCK-SIDE-TEXT', line.strip()[:60]))
            if li != lj and dict(lines)[lj].strip().strip('>').strip() != '$$':
                issues.append((rel, lj, 'BLOCK-SIDE-TEXT', dict(lines)[lj].strip()[:60]))
            for no in range(li, lj + 1):
                if dict(lines)[no].startswith((' ', '\t')):
                    issues.append((rel, no, 'BLOCK-INDENT', dict(lines)[no].strip()[:40]))

        in_block = False
        for no, line in lines:
            if not line:
                continue
            if line.strip() == '$$':
                in_block = not in_block
                continue
            if in_block or '$$' in line:
                continue
            if BAD.search(line):
                issues.append((rel, no, 'BAD-DELIM', line.strip()[:70]))
            if TEXT_CJK.search(line):
                issues.append((rel, no, 'CJK-IN-TEXT', line.strip()[:70]))
            is_table = line.lstrip().startswith('|')
            for m in re.finditer(r'\$([^$\n]*)\$', line):
                inner = m.group(1)
                if not inner.strip():
                    issues.append((rel, no, 'EMPTY-MATH', line.strip()[:50]))
                if inner != inner.strip():
                    issues.append((rel, no, 'SPACE-DELIM', f'${inner[:30]}$'))
                if ENV_INLINE.search(inner):
                    issues.append((rel, no, 'INLINE-ENV', inner[:50]))
                elif '\\\\' in inner or re.search(r'(?<!\\)&', inner):
                    issues.append((rel, no, 'INLINE-BREAKS', inner[:50]))
                if is_table and '|' in inner:
                    issues.append((rel, no, 'PIPE-IN-TABLE', inner[:50]))
            rest = re.sub(r'\$[^$\n]*\$', ' ', line)
            rest = re.sub(r'`[^`]*`', ' ', rest)
            if '$' in rest:
                issues.append((rel, no, 'STRAY-DOLLAR', rest.strip()[:70]))
            prose = re.sub(r'\*\*|~~|==', ' ', rest)
            prose = re.sub(r'^\s*(?:[-*>]|\d+\.)\s+', ' ', prose)
            for m in BARE_SUB.finditer(prose):
                frag = prose[max(0, m.start() - 16):m.end() + 16].strip()
                if '\\' in frag or 'http' in frag or 'wikilink' in frag:
                    continue
                issues.append((rel, no, 'BARE-UNDERSCORE', frag))

    from collections import Counter
    counts = Counter(code for _, _, code, _ in issues)
    for rel, line, code, detail in issues:
        print(f'{rel}:{line}: {code} {detail}')
    print('---')
    print('total', len(issues), dict(counts))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
