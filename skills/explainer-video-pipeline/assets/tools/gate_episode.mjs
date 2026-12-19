// Local zero-credit gate for one episode. It does not replace visual approval;
// it ensures the deterministic checks and the machine frame gate are all green
// before a human/targeted review starts.
// All steps run even after a failure so one pass lists every defect (an early
// exit costs one full round-trip per mistake).
// Usage: node tools/gate_episode.mjs --ep=5 [--force-stills] [--fast]
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const ep = Number((process.argv.find((a) => a.startsWith("--ep=")) || "").split("=")[1]);
if (!ep) throw new Error("--ep=N required");
const force = process.argv.includes("--force-stills");
const fast = process.argv.includes("--fast");   // skip the browser frame stage
const steps = [];
const run = (name, cmd, args, { fatal = true } = {}) => {
  const started = Date.now();
  console.log(`\n=== ${name} ===`);
  const r = spawnSync(cmd, args, { cwd: ROOT, encoding: "utf8", maxBuffer: 128e6, shell: process.platform === "win32" && cmd === "npx" });
  const out = `${r.stdout || ""}${r.stderr || ""}`;
  process.stdout.write(out);
  const ok = r.status === 0;
  steps.push({ name, ok, seconds: Math.round((Date.now() - started) / 1000), tail: out.trim().split("\n").slice(-10) });
  if (!ok && fatal) console.log(`\n--- ${name} FAILED, continuing with the remaining checks ---`);
  return { ok, out };
};
const finish = (pass) => {
  const report = { episode: ep, pass, fast, finishedAt: new Date().toISOString(), steps };
  fs.mkdirSync(path.join(ROOT, "out", "qa"), { recursive: true });
  fs.writeFileSync(path.join(ROOT, "out", "qa", `gate-ep${ep}.json`), JSON.stringify(report, null, 2));
  console.log(`\nGATE EP${ep} ${pass ? "PASS" : "FAIL"}`);
  for (const s of steps) console.log(`  ${s.ok ? "ok  " : "FAIL"} ${s.name} (${s.seconds}s)`);
  process.exit(pass ? 0 : 1);
};

run("TypeScript", "npx", ["tsc", "--noEmit"]);
run("Marks", "node", ["tools/check_marks.mjs"]);
run("Ranges", "node", ["tools/check_ranges.mjs"]);
run("Preflight", "python", ["-I", "tools/preflight.py", `--episode=${ep}`]);
run("Script contract", "python", ["-I", "tools/check_script.py", `--ep=${ep}`]);
// The spoken track is not covered by any frame check: an English placeholder in
// narration renders as perfect pixels and reads as broken Chinese on the audio.
run("Narration lint", "python", ["-I", "tools/check_narration.py", `--ep=${ep}`]);
const comp = run("Component/svg audit", "node", ["tools/audit_components.mjs", `--episode=${ep}`]);
let structural = 0;
try {
  structural = (JSON.parse(fs.readFileSync(path.join(ROOT, "out", `audit-components-ep${ep}.json`), "utf8")).findings || []).length;
} catch { structural = -1; }
if (structural !== 0) console.log(`\nComponent findings=${structural} (structural failures: HTML-in-svg, card-band intrusion, out-of-frame)`);
if (fast) finish(steps.every((s) => s.ok) && structural === 0);

run("Beat stills", "node", ["tools/qa_beats.mjs", `--episode=${ep}`, ...(force ? ["--force"] : [])]);
const beat = run("Beat gate", "python", ["-I", "tools/qa_beats.py", `--episode=${ep}`]);
let summary = {};
try { summary = JSON.parse(fs.readFileSync(path.join(ROOT, "out", "qa", "beats", `report-ep${ep}.json`), "utf8")).summary || {}; } catch { }
for (const s of (beat.ok ? JSON.parse(fs.readFileSync(path.join(ROOT, "out", "qa", "beats", `report-ep${ep}.json`), "utf8")).scenes || [] : [])) {
  if (s.frames < 4) console.log(`  FAIL ${s.id}: only ${s.frames} beat frames`);
  if ((s.blankFrames?.length || 0) / Math.max(1, s.frames) > 0.25) console.log(`  FAIL ${s.id}: ${(s.blankFrames || []).length}/${s.frames} blank frames`);
}
const scenesOk = (beat.ok ? JSON.parse(fs.readFileSync(path.join(ROOT, "out", "qa", "beats", `report-ep${ep}.json`), "utf8")).scenes || [] : [])
  .filter((s) => s.frames >= 4 && (s.blankFrames?.length || 0) / Math.max(1, s.frames) <= 0.25).length;
const wantScenes = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "script.json"), "utf8"))
  .scenes.filter((s) => Number(/^e(\d+)s/.exec(s.id)[1]) === ep).length;
finish(steps.every((s) => s.ok) && structural === 0 && (summary.pass ?? false)
  && (summary.errors ?? 1) === 0 && scenesOk === wantScenes);
