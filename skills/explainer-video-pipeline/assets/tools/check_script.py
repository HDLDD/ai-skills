# -*- coding: utf-8 -*-
"""Validate SCRIPT-epN.md against its 教案-epN.md (the upstream contract).

Checks:
  C1  scene ids: script == 教案 scene table, same order, no extras/missing
  C2  every 教案 m("phrase") beat appears VERBATIM in that scene's narration
  C3  narration char count within ±10% of 教案 duration × 60 × 4.15
  C4  narration is TTS-safe (no math symbols / formula marks)
  C5  duration lines match 教案 durations (±0.1 min)
Exit 0 + ALL PASS when clean.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CS = 4.15  # spoken chars per second

ep = ""
for a in sys.argv[1:]:
    if a.startswith("--ep="):
        ep = a.split("=")[1]

jiao = (ROOT / "docs" / f"教案-ep{ep}.md").read_text(encoding="utf-8")
scr = (ROOT / "scripts" / f"SCRIPT-ep{ep}.md").read_text(encoding="utf-8")

# ---- parse 教案 scene ids (play order = §5 场景分解表 table order) ----------
# v2 教案的 §3 例题表头也带 slug（先于 §5 出现），必须把取序限制在 §5 区域内。
m5 = re.search(r"##\s*5\..*?(?=\n##\s*6\.|\Z)", jiao, re.S)
sec5 = m5.group(0) if m5 else jiao
jd_ids = re.findall(rf"\be{ep}s(\d\d)-([a-z0-9][a-z0-9-]*)", sec5)
seen, jd_order = set(), []
for kk, slug in jd_ids:
    sid = f"e{ep}s{kk}-{slug.rstrip('-')}"
    if sid not in seen:
        seen.add(sid)
        jd_order.append(sid)

# ---- 教案 durations (场景分解表 row "| eNsKK-xxx | X.X |" first; fallback: "X.Xmin" on the sid's line) ----
jd_dur = {}
for sid in jd_order:
    row_d = re.search(r"^\|\s*" + re.escape(sid) + r"\s*\|\s*(\d(?:\.\d)?)\s*\|", jiao, flags=re.M)
    if row_d:
        jd_dur[sid] = float(row_d.group(1))
    else:
        pat = re.compile(re.escape(sid) + r"[^\n]*?(\d(?:\.\d)?)\s*min")
        m = pat.search(jiao)
        if m:
            jd_dur[sid] = float(m.group(1))

# ---- beats per scene: 只取 §5 表"动画演出"列，兼容两种记法 ----------------
#   EP1 式：①"短语"→动画动作；EP2 式：第1拍(短语)动画动作。
#   屏上内容列也有 ①"…"（文本块标签），必须按列号取，不能整行扫。
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

jd_beats = {}
for sid in jd_order:
    beats = []
    # (a) m("…") syntax anywhere in the 教案 (legacy/v1 style)
    starts = [m.start() for m in re.finditer(re.escape(sid), jiao)]
    if starts:
        last = starts[-1]
        block = jiao[last:]
        # 排除数学表达式里的假 m(：如 §6 复算式 "(z/a)^m（截断 200 项）"——
        # m 前紧邻字母/数字/数学符号时不是节拍记号（v1 真记号前是标点/箭头/引号/行首）
        beats += re.findall(r"(?<![A-Za-z0-9_^)})⁻ⁿ²³ᵐ])m[（(]([^()（）]{2,14})[)）]", block)
    # (b) §5 表行 → 动画演出列（正则吃掉 sid 单元格后，内容列从 0=时长 起；
    #     动画列自动识别：含 第N拍( 或 ①" 记法、且不含「文本块」字样的那个单元格
    #     ——屏上内容列同样有 ①"…"（文本块标签），必须排除）
    row = re.search(rf"^\|\s*{re.escape(sid)}\s*\|(.*)$", sec5, re.M)
    if row:
        parts = row.group(1).split("|")
        anim = next((p for p in parts
                     if re.search(r"第\d+拍[（(]|[①②③④⑤⑥⑦⑧⑨⑩⑪⑫][「\"]", p) and "文本块" not in p), "")
        beats += [b for pair in re.findall(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫]「([^」]{2,14})」|[①②③④⑤⑥⑦⑧⑨⑩⑪⑫]\"([^\"]{2,14})\"", anim) for b in pair if b]
        beats += re.findall(r"第\d+拍[（(]([^()（）]{2,14})[)）]", anim)
    # (c) 兜底：「节拍短语总表」标题下的行「- e2sNN：短语 / 短语 / …」（取最后一处；
    #     不做全文兜底——场职责/衔接行同样是 "- e1sNN：" 开头，会误捕）
    if not beats:
        kk = re.match(rf"e{ep}s(\d\d)-", sid)
        mtbl = re.search(r"节拍短语总表", jiao)
        if kk and mtbl:
            tail = jiao[mtbl.start():]
            tbl = re.findall(rf"^\s*- e{ep}s{kk.group(1)}：(.+)$", tail, flags=re.M)
            if tbl:
                beats = [b.strip() for b in tbl[-1].split("/") if b.strip()]
    # dedupe, keep order
    seen_b, ordered = set(), []
    for b in beats:
        b = b.strip()
        if b and b not in seen_b:
            seen_b.add(b)
            ordered.append(b)
    jd_beats[sid] = ordered

# ---- parse script ----------------------------------------------------------
body = scr.split("## 分场剧本")[1]
blocks = re.split(r"^### ", body, flags=re.M)[1:]
sc = {}
order = []
for b in blocks:
    lines = b.split("\n")
    sid = lines[0].split("·")[0].strip().lower()
    dur = re.search(r"\*\*时长\*\*\s*([0-9.]+)", b)
    ni = lines.index("**旁白**") if "**旁白**" in lines else None
    nar_lines, disp_lines, mode = [], [], None
    for l in lines:
        if l.strip() == "**旁白**":
            mode = "nar"; continue
        if l.strip() == "**屏显**":
            mode = "disp"; continue
        if mode and l.startswith("**"):
            mode = None
        if mode == "nar" and l.startswith(">"):
            nar_lines.append(l[1:].strip())
        if mode == "disp" and l.startswith(">"):
            disp_lines.append(l[1:].strip())
    sc[sid] = {
        "narr": "".join(nar_lines),
        "disp": "\n".join(disp_lines),
        "dur": float(dur.group(1)) if dur else None,
    }
    order.append(sid)

problems = []

# C1 ids
if order != jd_order:
    missing = [s for s in jd_order if s not in order]
    extra = [s for s in order if s not in jd_order]
    if missing:
        problems.append(f"C1 script missing scenes: {missing}")
    if extra:
        problems.append(f"C1 script has extra scenes: {extra}")
    if not missing and not extra:
        problems.append("C1 scene ORDER differs from 教案")

# C5 durations
for sid in order:
    if sid in sc and sid in jd_dur and sc[sid]["dur"] is not None:
        if abs(sc[sid]["dur"] - jd_dur[sid]) > 0.1:
            problems.append(f"C5 {sid}: script {sc[sid]['dur']}min vs 教案 {jd_dur[sid]}min")

# C2/C3/C4
BAD = "∇∂∫ΣΩωπ×·√±²³≈≥≤|^<>{}[]()/$%&@"
for sid in jd_order:
    if sid not in sc:
        continue
    nar = sc[sid]["narr"]
    n = len([c for c in nar])
    # C2 beats（空白不敏感：speak 归一化会在拉丁与汉字之间插空格）
    _squash = lambda t: "".join(t.split())
    _nar_sq = _squash(nar)
    for b in jd_beats.get(sid, []):
        if _squash(b) not in _nar_sq:
            problems.append(f'C2 {sid}: beat "{b}" NOT verbatim in narration')
    # C3 length
    if sid in jd_dur:
        target = jd_dur[sid] * 60 * CS
        if abs(n - target) > target * 0.10:
            problems.append(f"C3 {sid}: narration {n} chars, target {target:.0f} (±10%)")
    # C4 TTS safety
    for ch in set(nar) & set(BAD):
        idx = nar.index(ch)
        problems.append(f'C4 {sid}: TTS-unsafe char "{ch}" near …{nar[max(0, idx-12):idx+12]}…')
    if not sc[sid]["disp"]:
        problems.append(f"C4 {sid}: 屏显 empty")

if problems:
    print(f"{len(problems)} PROBLEM(S):")
    for p in problems:
        print("  - " + p)
    sys.exit(1)
tot = sum(len(sc[s]["narr"]) for s in order if s in sc)
print(f"checked {len(order)} scenes vs 教案; narration {tot} chars (~{tot/CS/60:.1f} min)")
print("ALL PASS")
