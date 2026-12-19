// L12 guard: prog()/inAt()/track() inputRanges must be strictly increasing.
//
// Resolves m("phrase") against src/timeline.generated.json exactly like mark()
// does (lead + first matching caption.start). Only the *first two time args*
// of prog are compared; "t + 0.6" is a duration, not a third time point.
// For track(sec, [[t,v],...]) only the first element of each pair is a time.
// Usage: node tools/check_ranges.mjs [--episode=N]
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const arg = (process.argv.find((a) => a.startsWith("--episode=")) || "").split("=")[1];

const byFile = new Map();
for (const s of tl.scenes) byFile.set("E" + s.id.slice(1).split("-")[0] + ".tsx", s);

/** split a call's argument list on top-level commas */
function splitArgs(inner) {
  const out = [];
  let depth = 0, quote = null, cur = "";
  for (const ch of inner) {
    if (quote) { cur += ch; if (ch === quote) quote = null; continue; }
    if (ch === '"' || ch === "'" || ch === "`") { quote = ch; cur += ch; continue; }
    if ("([{".includes(ch)) { depth++; cur += ch; continue; }
    if (")]}".includes(ch)) { depth--; cur += ch; continue; }
    if (ch === "," && depth === 0) { out.push(cur.trim()); cur = ""; continue; }
    cur += ch;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

/** collect every prog/track call with balanced parentheses */
function calls(src, name) {
  const out = [];
  const re = new RegExp(`\\b${name}\\s*\\(`, "g");
  let m;
  while ((m = re.exec(src)) !== null) {
    let depth = 1, i = m.index + m[0].length, quote = null;
    while (i < src.length && depth > 0) {
      const ch = src[i];
      if (quote) { if (ch === quote) quote = null; i++; continue; }
      if (ch === '"' || ch === "'" || ch === "`") { quote = ch; i++; continue; }
      if ("([{".includes(ch)) depth++;
      else if (")]}".includes(ch)) depth--;
      i++;
    }
    out.push({ inner: src.slice(m.index + m[0].length, i - 1), at: m.index });
  }
  return out;
}

const problems = [];
let checked = 0;
const files = fs.readdirSync(path.join(ROOT, "src", "scenes"))
  .filter((f) => /^E\d+s\d+\.tsx$/.test(f))
  .filter((f) => !arg || new RegExp(`^E${arg}s`).test(f));

for (const f of files) {
  const src = fs.readFileSync(path.join(ROOT, "src", "scenes", f), "utf8");
  const scene = byFile.get(f);
  if (!scene) continue;
  const caps = scene.captions || [];
  const lead = scene.lead || 0;
  const spokenNorm = (t) => t.normalize("NFKC").replace(/[^\p{L}\p{N}]+/gu, "");
  const resolve = (phrase) => {
    const wanted = spokenNorm(phrase);
    const c = caps.find((x) => spokenNorm(x.text).includes(wanted));
    if (!c) return null;
    let offset = c.start;
    if (c.words?.length) {
      const charAt = spokenNorm(c.text).indexOf(wanted);
      let cursor = 0;
      for (const w of c.words) {
        const n = spokenNorm(w.text).length;
        if (n > 0 && charAt < cursor + n) {
          // words are sentence-local; c.start places the sentence in the scene.
          offset = c.start + w.start + Math.max(0, charAt - cursor) / n * (w.end - w.start);
          break;
        }
        cursor += n;
      }
    }
    return lead + offset;
  };
  const lineAt = (pos) => src.slice(0, pos).split("\n").length;
  const fail = (fn, pos, times) =>
    problems.push(`${f}:${lineAt(pos)}: ${fn}() range not strictly increasing: ` +
      `${times.map((x) => x.toFixed(2)).join(" → ")} (L12)`);

  for (const call of calls(src, "prog")) {
    const a = splitArgs(call.inner);
    if (a.length < 3) continue;
    const [, from, to] = a;
    checked++;
    // "t + 0.6" / "m(...) + 0.8" — a duration, always > its own start
    if (/\+/.test(to) && !/m\(\s*"/.test(to)) continue;
    const fm = [...from.matchAll(/m\(\s*"([^"]+)"/g)].map((x) => resolve(x[1])).filter((v) => v !== null);
    const tm = [...to.matchAll(/m\(\s*"([^"]+)"/g)].map((x) => resolve(x[1])).filter((v) => v !== null);
    if (fm.length && tm.length) {
      if (tm[0] <= fm[0]) fail("prog", call.at, [fm[0], tm[0]]);
    } else if (!fm.length && !tm.length) {
      const x = parseFloat(from), y = parseFloat(to);
      if (Number.isFinite(x) && Number.isFinite(y) && y <= x) fail("prog", call.at, [x, y]);
    }
  }

  for (const call of calls(src, "track")) {
    const a = splitArgs(call.inner);
    if (a.length < 2) continue;
    const pairs = [...a[1].matchAll(/\[\s*([^,\[\]]+?)\s*,\s*([^\[\]]+?)\s*\]/g)];
    const times = pairs.map((p) => {
      const mm = /m\(\s*"([^"]+)"/.exec(p[1]);
      if (mm) return resolve(mm[1]);
      const v = parseFloat(p[1]);
      return Number.isFinite(v) ? v : null;
    }).filter((v) => v !== null);
    checked++;
    for (let i = 1; i < times.length; i++) {
      if (times[i] <= times[i - 1]) { fail("track", call.at, times); break; }
    }
  }
}

if (problems.length) {
  console.log(`${problems.length} PROBLEM(S):`);
  for (const p of problems) console.log("  - " + p);
  process.exit(1);
}
console.log(`checked ${checked} prog/track calls in ${files.length} scene files`);
console.log("ALL PASS");
