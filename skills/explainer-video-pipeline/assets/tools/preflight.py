# -*- coding: utf-8 -*-
"""Pre-render guards for the network course (mistakes we already paid for).

Checks, per chapter:
  L1  every scene renders a <Head> (title missing is invisible until you look)
  L2  no text baseline below SAFE_Y (caption bar swallows it; 600 is NOT safe)
  L3  every m("phrase") anchor sits inside ONE caption chunk (、，。； split chunks)
  L4  scene ids in src/scenes match the timeline one-to-one
  L5  sceneList IDS cover the timeline (render guard catches this late)
  L6  duplicate baselines in one file (two lines stacked on each other)
  L7  <Stage index> equals the scene's global timeline position
  L8  m() beats defined in narration order (resolved times non-decreasing)
  L9  density: one text block <=45 chars, page literal total <=300 chars
  L10 narration marked ★/必记 must use <MemFormula>
  L11 example scenes: single <ExamplePanel>, >=3 beats, <=1 Card
Exit 0 and ALL PASS when clean.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAFE_Y = float(os.environ.get("SAFE_Y", "580"))  # origin ~350 with a 46px Heading; caption bar top is 943

chapter = ""
for a in sys.argv[1:]:
    if a.startswith("--chapter="):
        chapter = a.split("=")[1].zfill(2)

tl = json.load(open(ROOT / "src" / "timeline.generated.json", encoding="utf-8"))
scenes = tl["scenes"]
by_id = {s["id"]: s for s in scenes}

files = sorted((ROOT / "src" / "scenes").glob("C*.tsx"))
if chapter:
    files = [f for f in files if f.name[1:].startswith(chapter)]

problems = []

# L0 toolchain present (a cleanup pass once emptied node_modules)
if not (ROOT / "node_modules" / "typescript" / "bin" / "tsc").exists():
    problems.append("L0 node_modules/typescript missing — run npm install (npmmirror)")
if not (ROOT / "node_modules" / "remotion" / "package.json").exists():
    problems.append("L0 node_modules/remotion missing — run npm install (npmmirror)")


for f in files:
    src = f.read_text(encoding="utf-8")
    sid = "c" + f.stem[1:]

    if "<Head" not in src or re.search(r'import \{[^}]*Head', src) is None:
        problems.append(f"L1 {f.name}: missing <Head> or Head import")

    for m in re.finditer(r'<(?:T|text|Eq)\b[^>]*?\by=\{(\d+(?:\.\d+)?)\}', src):
        y = float(m.group(1))
        if y > SAFE_Y:
            line = src.count("\n", 0, m.start()) + 1
            problems.append(f"L2 {f.name}:{line}: baseline y={y:g} > {SAFE_Y}")

    scene = by_id.get(sid)
    if scene is None:
        problems.append(f"L4 {f.name}: scene id {sid} not in timeline")
        continue

    # L7 Stage index must be the GLOBAL timeline position (chapter-local index
    # shortens the fade window and can black out the whole stage late in the scene)
    m = re.search(r"<Stage\s+index=\{(\d+)\}", src)
    if m:
        want = next((k for k, x in enumerate(scenes) if x["id"] == sid), -1)
        if int(m.group(1)) != want:
            problems.append(f"L7 {f.name}: Stage index={{ {m.group(1)} }} but timeline position is {want}")
    else:
        problems.append(f"L7 {f.name}: no <Stage index={...}> found")
    caps = scene["captions"]
    for m in re.finditer(r'\bm\(\s*"([^"]+)"', src):
        p = m.group(1)
        if not any(p in c["text"] for c in caps):
            problems.append(f'L3 {f.name}: anchor "{p}" not inside a single caption chunk')

    ys = {}
    for m in re.finditer(r'<T\b[^>]*?\bx=\{(\d+(?:\.\d+)?)\}[^>]*?\by=\{(\d+(?:\.\d+)?)\}', src):
        key = (m.group(2), m.group(1))
        ys[key] = ys.get(key, 0) + 1
    for (y, x), n in ys.items():
        if n > 1:
            problems.append(f"L6 {f.name}: {n} texts share x={x} y={y}")

    # L8 beat definition order = narration order (reveal order must not scramble)
    starts = []
    for m in re.finditer(r'\bm\(\s*"([^"]+)"', src):
        c = next((c for c in caps if m.group(1) in c["text"]), None)
        if c is not None:
            starts.append((c["start"], m.group(1), m.start()))
    for (t1, p1, _o1), (t2, p2, o2) in zip(starts, starts[1:]):
        if t2 < t1 - 1e-6:
            line = src.count("\n", 0, o2) + 1
            problems.append(
                f'L8 {f.name}:{line}: beat "{p2}" ({t2:.2f}s) defined after "{p1}" ({t1:.2f}s) — reveal order deviates from narration')

    # L9 density: single block <=45 chars, page literal total <=300 (lower bound; dynamic text not counted)
    blocks = [t.strip() for t in re.findall(r'<(?:T|text|Eq)\b[^>]*>([^<{}]+)</(?:T|text|Eq)>', src)]
    total = sum(len(t) for t in blocks)
    for t in blocks:
        if len(t) > 45:
            problems.append(f'L9 {f.name}: text block {len(t)} chars > 45: "{t[:24]}…"')
    if total > 300:
        problems.append(f'L9 {f.name}: page literal text total {total} chars > 300 (too dense)')

    # L10 memorization formulas (★/必记 in narration) must use <MemFormula>
    if any(("★" in c["text"]) or ("必记" in c["text"]) for c in caps) and "MemFormula" not in src:
        problems.append(f'L10 {f.name}: narration marked ★/必记 but no <MemFormula>')

    # L11 example scenes: one ExamplePanel, step-by-step in place, >=3 beats, not split over Cards
    zh = (scene.get("zh") or "") + " " + sid
    if "例题" in zh or "example" in zh.lower():
        if "ExamplePanel" not in src:
            problems.append(f'L11 {f.name}: example scene must solve in a single <ExamplePanel>')
        ncard = src.count("<Card")
        if ncard > 1:
            problems.append(f'L11 {f.name}: example solution split over {ncard} Cards')
        if len(starts) < 3:
            problems.append(f'L11 {f.name}: example has only {len(starts)} beats (skipping steps)')

# L4 reverse: timeline scenes must have files
for s in scenes:
    if chapter and not s["id"].startswith(f"c{chapter}"):
        continue
    if not (ROOT / "src" / "scenes" / f"C{s['id'][1:]}.tsx").exists():
        problems.append(f"L4 timeline {s['id']}: missing scene file")

# L5 registry ids
reg = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "sceneList").glob("ch*.ts"))
reg = re.sub(r"\s+", "", reg)
for s in scenes:
    if chapter and not s["id"].startswith(f"c{chapter}"):
        continue
    if f'"{s["id"]}"' not in reg:
        problems.append(f"L5 {s['id']}: not listed in sceneList IDS")

if problems:
    print(f"{len(problems)} PROBLEM(S):")
    for p in problems:
        print("  - " + p)
    sys.exit(1)
print(f"checked {len(files)} scene files, {len(scenes)} timeline scenes")
print("ALL PASS")
