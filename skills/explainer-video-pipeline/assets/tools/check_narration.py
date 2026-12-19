# -*- coding: utf-8 -*-
"""Zero-credit narration lint: catch what only a listening human would hear.

The spoken track is generated verbatim from src/script.json's `narration`, so a
leftover English placeholder or an editing note is not a typo — it is audio that
goes out to the viewer. This project really shipped (and had to redo) three of
them: "色散账余量 huge。改写：…", "分 suck 灌流量，改：…", "隐形 glue".
None of them broke tsc, check_marks, preflight, or a single pixel of frame QA.

Rules (all deterministic, no model, no render):
  N1  lowercase-starting Latin token, len>=2   -> unreadable-as-Chinese residue
  N2  Capitalised word (Marcuse, Photoshop)    -> proper noun, transliterate it
  N3  editing-residue markers                  -> notes that were never deleted
  N4  exact duplicate caption inside one scene  -> double-paste
  N5  caption with no CJK at all               -> placeholder line
  N6  a numeric claim word (数量级/倍/分之一) with no digits nearby -> vague, verify

Usage:
  python -I tools/check_narration.py                 # whole course
  python -I tools/check_narration.py --ep=5          # one episode
  python -I tools/check_narration.py --allow=ppm,log # extra whitelisted tokens
Exit 0 when clean, 1 with a list of scene:line findings.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Uppercase acronyms (LED, PIN, DWDM, OSNR, dB) are intentionally read letter by
# letter by the TTS voice and are legal per the speak.mjs contract, so only
# *lowercase-starting* runs are suspect. Extend with --allow if a term is fine.
ALLOW = set("""
mbnb wifi kb mb gb tb nm um mm cm km kg ms us ns ps db dbm ghz mhz hz
""".split())

RESIDUE = re.compile(
    r"改写[:：]|改[:：]\s|[:：]\s*改[写成]|待写|待补|待改|TODO|FIXME|XXX|占位|"
    r"需核对|\[需[^\]]{0,6}\]|不要念|口播时|这句删"
)
NUMWORD = re.compile(r"数量级|整整|大约|差不多|倍|分之一|几倍|十个|上百")
CJK = re.compile(r"[\u3400-\u9fff]")

ap = argparse.ArgumentParser()
ap.add_argument("--ep", default="")
ap.add_argument("--allow", default="")
a = ap.parse_args()
allow = ALLOW | {x.strip().lower() for x in a.allow.split(",") if x.strip()}

book = json.loads((ROOT / "src" / "script.json").read_text(encoding="utf-8"))
findings = []
for sc in book["scenes"]:
    sid = sc["id"]
    if a.ep and not sid.startswith("e%s" % a.ep):
        continue
    narr = sc.get("narration", "")
    for m in re.finditer(r"[A-Za-z][A-Za-z.\-']{1,}", narr):
        tok = m.group(0)
        low = tok.lower().strip(".-'")
        if low in allow or tok in allow:
            continue
        ctx = narr[max(0, m.start() - 26):m.end() + 26].replace("\n", " ")
        if tok[0].islower():
            findings.append(("N1", sid, "%r in narration -> TTS reads it literally: …%s…" % (tok, ctx)))
        elif re.fullmatch(r"[A-Z][a-z]{2,}", tok):
            findings.append(("N2", sid, "%r is a proper noun -> transliterate or add --allow: …%s…" % (tok, ctx)))
    for m in RESIDUE.finditer(narr):
        findings.append(("N3", sid, "editing residue %r: …%s…" % (m.group(0), narr[max(0, m.start() - 26):m.end() + 30])))
    if not CJK.search(narr):
        findings.append(("N5", sid, "narration has no Chinese at all: %s" % narr[:60]))
    # duplicate caption / duplicate sentence inside the scene
    sents = [s.strip() for s in re.split(r"[。！？]", narr) if len(s.strip()) >= 6]
    for dup in {s for s in sents if sents.count(s) > 1}:
        findings.append(("N4", sid, "duplicated sentence will be spoken twice: %s" % dup[:60]))
    # vague magnitude claims
    for m in re.finditer(r"(整整|差不多|将近|好几|几)?\s*[一二三四五六七八九十百十几几]{1,3}\s*个数量级", narr):
        win = narr[max(0, m.start() - 60):m.end() + 20]
        if not re.search(r"\d|[十百千]\s*的?\s*[负]?\s*[一二三四五六七八九十]", win):
            findings.append(("N6", sid, "magnitude claim %r with no number to check it against" % m.group(0)))

out = ROOT / "out" / ("narration-lint-ep%s.txt" % a.ep if a.ep else "narration-lint.txt")
out.parent.mkdir(exist_ok=True)
out.write_text("\n".join("%s %s %s" % f for f in findings) or "clean\n", encoding="utf-8")

# N1-N5 are defects: they reach the audio. N6 is a review checklist of magnitude
# claims (correct ones also match the pattern), so it prints but never blocks the
# gate — otherwise every episode fails on "六个数量级" said correctly.
blocking = [f for f in findings if f[0] != "N6"]
checklist = [f for f in findings if f[0] == "N6"]
for kind, sid, msg in blocking:
    print("[%s] %s %s" % (kind, sid, msg))
if checklist:
    print("CHECKLIST (verify each claim against a number, not a gate failure):")
    for kind, sid, msg in checklist:
        print("  [N6] %s %s" % (sid, msg))
print("scenes=%d blocking=%d checklist=%d -> %s" % (
    len([s for s in book["scenes"] if not a.ep or s["id"].startswith("e%s" % a.ep)]),
    len(blocking), len(checklist), out.relative_to(ROOT)))
sys.exit(1 if blocking else 0)
