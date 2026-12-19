#!/usr/bin/env python3
"""Audit PPTX/PDF courseware notes.

Checks page coverage, image/link integrity, formula delimiters and template
boilerplate. Exit code is 1 when HARD issues are found.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

IMG_HTML = re.compile(r'<img\s+[^>]*src="([^"]+)"', re.I)
IMG_MD = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
WIKI = re.compile(r"\[\[([^\]]+)\]\]")
TEXT_MACRO = re.compile(r"\\text\{([^}]*)\}")


def strip_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    data = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.startswith((" ", "\t", "-")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data


def resolve_target(target: str, note: Path, course: Path, vault: Path,
                   notes: dict[str, Path]) -> bool:
    target = target.strip().rstrip("\\")
    if not target:
        return True
    if target.startswith(("http://", "https://", "mailto:")):
        return True
    if target in notes:
        return True
    for base in (note.parent, course, vault):
        candidate = (base / target)
        if candidate.exists() or candidate.with_suffix(".md").exists():
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", required=True)
    ap.add_argument("--coverage", default=None)
    ap.add_argument("--vault", default=None)
    args = ap.parse_args()

    course = Path(args.course).resolve()
    vault = Path(args.vault).resolve() if args.vault else course.parent
    notes = {p.relative_to(vault).with_suffix("").as_posix(): p
             for p in course.rglob("*.md")}
    note_stems = {p.stem: p for p in course.rglob("*.md")}

    hard: list[str] = []
    soft: list[str] = []
    warnings: list[str] = []

    # --- global note checks ---
    for rel, path in sorted(notes.items()):
        text = path.read_text(encoding="utf-8")
        visible = re.sub(r"`[^`]*`", "", strip_code(text))
        fm = frontmatter(text)

        if "这页讲什么" in visible:
            hard.append(f"{rel}: 出现“这页讲什么”套话")
        if "课件原页（完整）" in visible:
            hard.append(f"{rel}: 出现文末“课件原页（完整）”堆图")

        if fm.get("type") == "课程笔记":
            for key in ("course", "chapter", "source"):
                if not fm.get(key):
                    hard.append(f"{rel}: frontmatter 缺少 {key}")
            if not (fm.get("slides") or fm.get("source_slides") or fm.get("pages")):
                hard.append(f"{rel}: frontmatter 缺少 slides/pages")

        # image files
        refs = IMG_HTML.findall(visible) + IMG_MD.findall(visible)
        for ref in refs:
            if ref.startswith(("http://", "https://")):
                continue
            if not (path.parent / ref).resolve().exists():
                hard.append(f"{rel}: 图片不存在 {ref}")

        # wiki links
        for raw in WIKI.findall(visible):
            target = raw.split("|")[0].split("#")[0].strip()
            if not target:
                continue
            if not resolve_target(target, path, course, vault, notes):
                hard.append(f"{rel}: Wiki 链接无法解析 {target}")

        # math delimiters / control chars
        if "\\[" in visible or "\\(" in visible:
            hard.append(f"{rel}: 残留 \\[ 或 \\( 数学分隔符")
        single = visible.replace("$$", "")
        if single.count("$") % 2:
            hard.append(f"{rel}: 行内 $ 数量为奇数")
        for i, line in enumerate(text.splitlines(), 1):
            if any(ord(c) < 32 and c not in "\n\r\t" for c in line):
                hard.append(f"{rel}:{i}: 含控制字符")
                break
        for macro in TEXT_MACRO.findall(text):
            if re.search(r"[\u4e00-\u9fff]", macro):
                hard.append(f"{rel}: 公式 \\text{{}} 内含中文：{macro}")
        if "\\boxed" in visible:
            soft.append(f"{rel}: 使用了 \\boxed，Obsidian 兼容性需验证")

    # --- page coverage ---
    if args.coverage:
        coverage = json.loads(Path(args.coverage).read_text(encoding="utf-8"))
        for source in coverage.get("sources", []):
            chapter = course / source.get("chapter_dir", "")
            prefix = source["prefix"]
            suffix = "slide" if source["type"] == "pptx" else "page"
            pages = int(source.get("pages") or 0)
            excluded = set(int(x) for x in source.get("exclude", []))
            expected = [n for n in range(1, pages + 1) if n not in excluded]
            if not chapter.exists():
                hard.append(f"coverage: 章目录不存在 {chapter}")
                continue
            chapter_text = "\n".join(
                p.read_text(encoding="utf-8") for p in chapter.rglob("*.md")
            )
            got = []
            for n in range(1, pages + 1):
                name = f"{prefix}-{suffix}-{n:02d}.png"
                count = chapter_text.count(name)
                if n in excluded:
                    if count:
                        hard.append(f"{chapter.name}: 被排除的 {name} 仍被引用 {count} 次")
                    continue
                if count == 0:
                    hard.append(f"{chapter.name}: 缺页 {name}")
                elif count > 1:
                    hard.append(f"{chapter.name}: {name} 被引用 {count} 次")
                else:
                    got.append(n)
                found = list(chapter.rglob(name))
                if not found:
                    hard.append(f"{chapter.name}: 图片文件缺失 {name}")
            if got != expected:
                soft.append(f"{chapter.name}: 页序异常 expected={expected[:5]}... got={got[:5]}...")

    print(f"HARD={len(hard)} SOFT={len(soft)}")
    for item in hard:
        print("HARD", item)
    for item in soft:
        print("SOFT", item)
    for item in warnings:
        print("WARN", item)
    return 1 if hard else 0


if __name__ == "__main__":
    raise SystemExit(main())
