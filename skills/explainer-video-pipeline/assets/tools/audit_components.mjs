// Zero-token static checks for the screen contracts the older audit missed:
// 1) HTML components illegally nested inside <svg>
// 2) MathT formula labels (the audit only recognised <text>)
// 3) text baselines that enter the bottom-card band (y >= 446)
// 4) literal MathT/text collisions and simple out-of-frame boxes
// It is a suspect generator; dynamic coordinates are reported separately.
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const DIR = path.join(ROOT, "src", "scenes");
const only = Number((process.argv.find((a) => a.startsWith("--episode=")) || "").split("=")[1] || 0);
const includeText = process.argv.includes("--include-text");
const files = fs.readdirSync(DIR).filter((f) => /^E\d+s\d+\.tsx$/.test(f) && (!only || f.startsWith(`E${only}s`))).sort();

const num = (v) => {
  if (v === undefined) return undefined;
  const s = String(v).trim();
  return /^-?\d+(?:\.\d+)?$/.test(s) ? Number(s) : undefined;
};
const attr = (src, name) => {
  const r = new RegExp(`(?:^|[\\s,])${name}(?:=|:)\\s*(?:"([^"]*)"|'([^']*)'|\\{([^{}]*)\\})`).exec(src);
  return r ? (r[1] ?? r[2] ?? r[3].trim()) : undefined;
};
const charW = (ch, size) => {
  if (/[\u2e80-\u9fff\uf900-\ufaff\uff00-\uff60\u3000-\u303f]/.test(ch)) return size;
  if (/[A-Z@#%&WM]/.test(ch)) return size * 0.72;
  if (/[ilfjt.,'":;!|()[\]{}]/.test(ch)) return size * 0.34;
  return size * 0.58;
};
const textWidth = (s, size, weight = 400) =>
  [...s].reduce((n, ch) => n + charW(ch, size), 0) * (Number(weight) >= 700 ? 1.04 : 1);
const lineAt = (s, i) => s.slice(0, i).split("\n").length;
const unescapeText = (s) => s.replace(/`/g, "").replace(/\$\{[^}]*\}/g, "@").replace(/\{[^}]*\}/g, "@");

const findings = [];
const dynamic = [];
const smallType = [];
const overlaps = [];
const add = (file, line, kind, msg) => findings.push({ file, line, kind, msg });

// Fold simple literal arithmetic (x={40 + 620}, fontSize={LABEL}) so fewer
// elements fall into the "dynamic" bucket that needs human eyes. Only pure
// numeric expressions over consts declared in the same file are evaluated.
function constMap(src) {
  const m = new Map();
  for (const g of src.matchAll(/\b(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:;|$)/gm)) {
    if (!m.has(g[1])) m.set(g[1], Number(g[2]));
  }
  return m;
}
const fold = (raw, consts) => {
  if (raw === undefined) return undefined;
  const direct = num(raw);
  if (direct !== undefined) return direct;
  let expr = String(raw).trim();
  if (!/^[-+*/%(). 0-9A-Za-z_$]+$/.test(expr)) return undefined;
  expr = expr.replace(/[A-Za-z_$][\w$]*/g, (id) => (consts.has(id) ? String(consts.get(id)) : "\x00"));
  if (expr.includes("\x00")) return undefined;
  if (!/^[-+*/%(). 0-9]+$/.test(expr)) return undefined;
  try {
    const v = Function(`"use strict"; return (${expr});`)();
    return typeof v === "number" && Number.isFinite(v) ? v : undefined;
  } catch { return undefined; }
};

function translatedGroups(src) {
  const stack = [], out = [];
  const re = /<g\s+([^>]*?)(\/?)>|<\/g>/g;
  let m;
  while ((m = re.exec(src))) {
    if (m[0] === "</g>") { if (stack.length) out.push({ ...stack.pop(), to: re.lastIndex }); continue; }
    const tf = attr(m[1], "transform") || "";
    const tr = /^translate\(\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*\)$/.exec(tf);
    const parent = stack[stack.length - 1] || null;
    const g = { from: m.index, x: tr ? Number(tr[1]) : 0, y: tr ? Number(tr[2]) : 0, parent, dynamicTransform: parent?.dynamicTransform || (tf && !tr), selfClosing: m[2] === "/" };
    if (g.selfClosing) out.push({ ...g, to: re.lastIndex }); else stack.push(g);
  }
  out.push(...stack.map((g) => ({ ...g, to: src.length })));
  return out;
}
const offsetAt = (groups, index) => {
  const gs = groups.filter((g) => index >= g.from && index < g.to);
  return { x: gs.reduce((n, g) => n + g.x, 0), y: gs.reduce((n, g) => n + g.y, 0), dynamic: gs.some((g) => g.dynamicTransform) };
};

for (const file of files) {
  const src = fs.readFileSync(path.join(DIR, file), "utf8");
  const consts = constMap(src);
  const groups = translatedGroups(src);
  // 1. HTML components inside svg blocks.
  for (const m of src.matchAll(/<svg\b[\s\S]*?<\/svg>/g)) {
    const block = m[0];
    const at = m.index;
    for (const tag of ["MemFormula", "ExamplePanel", "Card", "div", "span"]) {
      const re = new RegExp(`<${tag}\\b`, "g");
      let t;
      while ((t = re.exec(block))) add(file, lineAt(src, at + t.index), "svg-html", `<${tag}> inside <svg> is not rendered by Remotion`);
    }
  }

  // 2. MathT / text labels. Coordinates are resolved independently: a label whose
  // x is dynamic still has a fixed baseline, and every label has a fixed size, so
  // the size/baseline/out-of-frame rules must not be gated on "both coords known".
  const boxes = [];
  const collect = (index, kind, attrs, rawLabel) => {
    const line = lineAt(src, index);
    const x0raw = fold(attr(attrs, "x"), consts);
    const y0raw = fold(attr(attrs, "y"), consts);
    const size = fold(attr(attrs, "fontSize"), consts) ?? 24;
    const anchor = (attr(attrs, "textAnchor") || attr(attrs, "anchor") || "start").trim();
    const ox = offsetAt(groups, index);
    const x = x0raw === undefined ? undefined : x0raw + ox.x;
    const y = y0raw === undefined ? undefined : y0raw + ox.y;
    const label = unescapeText(rawLabel).replace(/\s+/g, "");
    // A one/two-character mark that lives inside a shape (charge "+", arrow "→")
    // is part of that glyph, not a label; enlarging it breaks the shape it sits in.
    const isMark = /^[+−\-±×·→←↑↓✓✗√∅<>/]+$/.test(label);
    // A pure interpolation (`<text>{t}</text>`, an axis tick) has unknown glyphs
    // but a known position and a bounded width. Dropping it entirely hides the
    // most common collision of all: a tick number printed over a unit label.
    const placeholder = /^@+$/.test(label);
    const shown = placeholder ? "□□" : label;
    const partial = !shown || x === undefined || y === undefined;
    if (shown && !isMark && !label.includes("@")) {
      if (size < 18) add(file, line, "small-type", `${kind} ${size}px < 18px floor: ${shown.slice(0, 30)}`);
      else if (size < 22) smallType.push({ file, line, size, text: shown.slice(0, 30) });
    }
    if (partial) {
      dynamic.push({ file, line, kind, body: `${label} ${attrs}`.replace(/\s+/g, " ").slice(0, 120) });
      if (shown && (x !== undefined || y !== undefined)) {
        const w = textWidth(shown, size, num(attr(attrs, "fontWeight")) ?? 400);
        const x0 = x === undefined ? undefined : anchor === "middle" ? x - w / 2 : anchor === "end" ? x - w : x;
        boxes.push({ type: kind, file, line, text: shown, approx: placeholder, x0,
          x1: x0 === undefined ? undefined : x0 + w,
          y0: y === undefined ? undefined : y - size * 0.85, y1: y === undefined ? undefined : y + size * 0.18,
          baseline: y, size });
      }
      return;
    }
    const w = textWidth(label, size, num(attr(attrs, "fontWeight")) ?? 400);
    const x0 = anchor === "middle" ? x - w / 2 : anchor === "end" ? x - w : x;
    boxes.push({ type: kind, file, line, text: label, x0, x1: x0 + w, y0: y - size * 0.85, y1: y + size * 0.18, baseline: y, size });
  };
  for (const m of src.matchAll(/<MathT\b([^>]*?)\/>/g)) {
    let label = attr(m[1], "t") || "";
    if (/^\{/.test(label)) label = "";
    collect(m.index, "MathT", m[1], label);
  }
  for (const m of src.matchAll(/<text\b([^>]*)>([\s\S]*?)<\/text>/g)) {
    collect(m.index, "text", m[1], m[2].replace(/<[^>]+>/g, ""));
  }

  // 3. Bottom-card safety band and horizontal frame. Partial boxes (one axis
  // resolved) still take part in the rule that their known axis can judge.
  for (const b of boxes) {
    if (b.baseline !== undefined && b.baseline > 452 && b.baseline < 580) add(file, b.line, "card-band", `${b.type} baseline ${b.baseline} enters bottom-card band: ${b.text.slice(0, 42)}`);
    // Only check a right-side overflow. Local coordinates inside reusable
    // SVG helper components legitimately start near x=0 before translation.
    if (b.x1 !== undefined && b.x1 > 1726) add(file, b.line, "out-of-frame", `${b.type} x ${b.x0.toFixed(0)}..${b.x1.toFixed(0)}: ${b.text.slice(0, 42)}`);
  }

  // 4. MathT/text collisions with each other (opt-in: pages use opacity gates
  // that a purely static pass cannot resolve, so these are suspects).
  if (includeText) for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    if ([a.x0, a.x1, a.y0, a.y1, b.x0, b.x1, b.y0, b.y1].some((v) => v === undefined)) continue;
    const ox = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0);
    const oy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
    if (ox > 1 && oy > 1) {
      overlaps.push({ file, lineA: a.line, lineB: b.line,
        a: [a.x0, a.y0, a.x1, a.y1].map((v) => Math.round(v)),
        b: [b.x0, b.y0, b.x1, b.y1].map((v) => Math.round(v)),
        ta: a.text.slice(0, 24), tb: b.text.slice(0, 24) });
    }
    if (ox > 1 && oy > 1) add(file, `${a.line}x${b.line}`, "text-overlap", `${a.type}${a.approx ? "~" : ""} ${a.text.slice(0, 26)} × ${b.type}${b.approx ? "~" : ""} ${b.text.slice(0, 26)} overlap ${ox.toFixed(0)}×${oy.toFixed(0)}`);
  }
}

const out = { files: files.length, includeText, findings, dynamicCount: dynamic.length, smallType, overlaps, dynamic, note: "Structural checks are deterministic; --include-text adds opacity-blind overlap suspects that need targeted frame review." };
const dest = path.join(ROOT, "out", only ? `audit-components-ep${only}.json` : "audit-components.json");
fs.writeFileSync(dest, JSON.stringify(out, null, 2));
const txt = path.join(ROOT, "out", only ? `audit-components-ep${only}.txt` : "audit-components.txt");
fs.writeFileSync(txt, [
  `== component/text audit EP${only || "ALL"} ==`,
  `files=${files.length} findings=${findings.length} dynamic=${dynamic.length} small-type=${smallType.length}`,
  ...findings.map((f) => `[${f.file}] ${f.kind} L${f.line} ${f.msg}`),
  "",
  "== small-type (18-21px, advisory) ==",
  ...smallType.map((d) => `[${d.file}] L${d.line} ${d.size}px ${d.text}`),
  "",
  "== dynamic ==",
  ...dynamic.map((d) => `[${d.file}] L${d.line} ${d.kind} ${d.body}`),
].join("\n"));
console.log(`files=${files.length} findings=${findings.length} dynamic=${dynamic.length} small-type=${smallType.length}`);
for (const f of findings.slice(0, 80)) console.log(`[${f.file}] ${f.kind} L${f.line} ${f.msg}`);