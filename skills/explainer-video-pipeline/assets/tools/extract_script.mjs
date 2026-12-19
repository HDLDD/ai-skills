// Parse SCRIPT.md section 2 into src/script.json (the single source of truth).
import fs from "node:fs";
import path from "node:path";
import { speak } from "./speak.mjs";

const ROOT = path.resolve(import.meta.dirname, "..");
const md = fs.readFileSync(path.join(ROOT, "SCRIPT.md"), "utf8");

const ACT = {
  S01: "I", S02: "I",
  M1: "II",
  S03: "III", S04: "III", E1: "III", S05: "III",
  S06: "IV", B1: "IV", S07: "IV",
  S08: "V", I1: "V", S09: "V",
  S10: "VI", S11: "VI", S12: "VI",
  S13: "VII", S14: "VII",
  S15: "VIII", S16: "VIII", W1: "VIII",
  S17: "IX", S18: "X", S19: "XI", S20: "XI", S21: "XII", S22: "XII",
};

const body = md.split("## 2. 分场剧本")[1].split("## 3. ")[0];
const blocks = body.split(/^### /m).slice(1);

const clean = (s) =>
  s
    .replace(/[*_`]/g, "")
    .replace(/【|】/g, "")
    .replace(/[ \t]+/g, " ")
    .trim();

const scenes = [];
const diffs = [];
for (const b of blocks) {
  const lines = b.split("\n");
  const head = lines[0].split("·");
  const code = head[0].trim();
  const title = head.slice(1).join("·").trim();
  const ni = lines.findIndex((l) => l.trim() === "**旁白**");
  if (ni < 0) throw new Error(`no 旁白 in ${code}`);
  const quotes = [];
  for (let i = ni + 1; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith("**")) break;
    if (l.startsWith(">")) quotes.push(l.replace(/^>\s?/, ""));
  }
  const paras = [];
  for (const q of quotes) {
    const t = clean(q);
    if (!t) continue;
    paras.push(t);
  }
  const spoken = paras.map(speak);
  scenes.push({
    id: code.toLowerCase(),
    zh: `${code} · ${title}`,
    act: ACT[code] || "?",
    narration: spoken.join(""),
    display: paras.join(""),
  });
  spoken.forEach((t, i) => {
    if (t !== paras[i]) diffs.push(`${code}  ${paras[i]}\n     →  ${t}`);
  });
}

const out = { note: "generated from SCRIPT.md by tools/extract_script.mjs", scenes };
fs.writeFileSync(path.join(ROOT, "src", "script.json"), JSON.stringify(out, null, 2), "utf8");

let total = 0;
for (const s of scenes) {
  const n = [...s.narration].length;
  total += n;
  console.log(`${s.id.padEnd(4)} act ${s.act.padEnd(4)} ${String(n).padStart(5)}  ${s.zh}`);
}
console.log(`\n${scenes.length} scenes, ${total} narration chars (~${(total / 4.146 / 60).toFixed(1)} min @4.15 chars/s)`);

const bad = [];
for (const s of scenes) {
  for (const ch of s.narration) {
    if (/[∇∂εμηθ²³×√ΦΔπλσωρ≈±^<>|]/.test(ch)) bad.push(`${s.id}: ${ch} ${s.narration.slice(Math.max(0, s.narration.indexOf(ch) - 20), 60)}`);
  }
}
console.log(`rewritten paragraphs: ${diffs.length}`);
fs.writeFileSync(path.join(ROOT, "out", "speak-diffs.txt"), diffs.join("\n"), "utf8");
console.log(bad.length ? "RESIDUAL SYMBOLS:\n" + bad.join("\n") : "no residual symbols");
