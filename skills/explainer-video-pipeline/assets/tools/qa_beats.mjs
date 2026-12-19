// Beat-based full-resolution QA stills. One bundle, registered compositions only.
// Usage: node tools/qa_beats.mjs --episode=1 [--max=10] [--force]
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";

const ROOT = path.resolve(import.meta.dirname, "..");
const arg = (name, fallback = "") => (process.argv.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split("=")[1];
const episode = Number(arg("episode", "0"));
const maxFrames = Number(arg("max", "10"));
const force = process.argv.includes("--force");
const FPS = 30;
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const indices = tl.scenes.map((s, i) => ({ s, i })).filter(({ s }) => !episode || Number(s.id.slice(1, s.id.indexOf("s"))) === episode).map(({ i }) => i);
const outDir = path.join(ROOT, "out", "qa", "beats");
fs.mkdirSync(outDir, { recursive: true });

const hash = (p) => crypto.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
// Freshness must use the SAME dependency set the renderer uses (fingerprint.mjs):
// every non-scene ts/tsx. A hand-picked list silently keeps stale evidence when
// a shared viz component (not Stage/theme) changes — the stills would then prove
// nothing about the current source.
const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
const relOf = (f) => path.relative(ROOT, f).replaceAll("\\", "/");
const sharedFiles = [
  ...walk(path.join(ROOT, "src")).filter((f) => /\.(ts|tsx)$/.test(f) && !relOf(f).startsWith("src/scenes/")),
  ...["package.json", "package-lock.json", "remotion.config.ts", "tsconfig.json"].map((p) => path.join(ROOT, p)).filter(fs.existsSync),
];
const shared = Object.fromEntries(sharedFiles.map((p) => [path.relative(ROOT, p).replaceAll("\\", "/"), hash(p)]));
const lastEpisodeScene = episode ? Math.max(...indices) : tl.scenes.length - 1;
const timelinePrefix = tl.scenes.slice(0, lastEpisodeScene + 1);
const timelinePrefixHash = crypto.createHash("sha256")
  .update(JSON.stringify(timelinePrefix))
  .digest("hex");
// The full generated file is intentionally not a freshness dependency: later
// episodes may rebuild in parallel. The caller verifies the relevant prefix.

console.log("bundling for beat QA…");
const serveUrl = await bundle({ entryPoint: path.join(ROOT, "src", "index.ts"), publicDir: path.join(ROOT, "public") });
const chromiumOptions = { executable: "C:/Program Files/Google/Chrome/Application/chrome.exe" };
const coverage = { generatedAt: new Date().toISOString(), fps: FPS, episode, shared, timelinePrefix, timelinePrefixHash, scenes: [] };
let rendered = 0;

for (const i of indices) {
  const s = tl.scenes[i];
  const total = Math.round((s.lead + s.audioDuration + s.tail + (i === 0 ? 3 : 0) + (i === tl.scenes.length - 1 ? 5 : 0)) * FPS);
  const candidates = [
    { frame: Math.max(1, Math.round(1.5 * FPS)), reason: "start+1.5s" },
    ...s.captions.map((c, k) => ({ frame: Math.round((s.lead + (i === 0 ? 3 : 0) + c.start + 2.0) * FPS), reason: `caption:${k}+2s` })),
    { frame: Math.max(1, Math.round(total * 0.96)), reason: "96% end" },
  ].filter((x) => x.frame >= 1 && x.frame <= total - 2).sort((a, b) => a.frame - b.frame);
  // Keep evenly distributed frames while preserving both endpoints and beat reasons.
  const picked = [];
  if (candidates.length <= maxFrames) picked.push(...candidates);
  else {
    for (let k = 0; k < maxFrames; k++) {
      const at = Math.round(k * (candidates.length - 1) / (maxFrames - 1));
      picked.push(candidates[at]);
    }
  }
  const unique = [...new Map(picked.map((x) => [x.frame, x])).values()];
  // Remove stale frames from earlier source versions so the evidence directory
  // only contains images that belong to the current manifest.
  const keep = new Set(unique.map((x) => `${s.id}-f${String(x.frame).padStart(6, "0")}.png`));
  for (const name of fs.readdirSync(outDir)) {
    if (name.startsWith(`${s.id}-f`) && name.endsWith(".png") && !keep.has(name)) {
      fs.rmSync(path.join(outDir, name));
    }
  }
  const source = path.join(ROOT, "src", "scenes", `E${s.id.slice(1).split("-")[0]}.tsx`);
  const comp = await selectComposition({ serveUrl, id: s.id, chromiumOptions });
  const record = {
    id: s.id, index: i, totalFrames: total, durationSec: total / FPS,
    source: path.relative(ROOT, source).replaceAll("\\", "/"), sourceHash: hash(source),
    sourceMtime: fs.statSync(source).mtimeMs, frames: [],
  };
  for (const p of unique) {
    const file = path.join(outDir, `${s.id}-f${String(p.frame).padStart(6, "0")}.png`);
    if (force || !fs.existsSync(file) || fs.statSync(file).size < 30_000 || fs.statSync(file).mtimeMs < Math.max(fs.statSync(source).mtimeMs, ...sharedFiles.map((f) => fs.statSync(f).mtimeMs))) {
      await renderStill({ serveUrl, composition: comp, output: file, frame: p.frame, overwrite: true, chromiumOptions });
      rendered++;
    }
    record.frames.push({ ...p, file: path.relative(ROOT, file).replaceAll("\\", "/"), mtime: fs.statSync(file).mtimeMs });
  }
  coverage.scenes.push(record);
  console.log(`${s.id}: ${record.frames.length} beat frames`);
}
const coverageText = JSON.stringify(coverage, null, 2);
fs.writeFileSync(path.join(outDir, "coverage.json"), coverageText);
if (episode) fs.writeFileSync(path.join(outDir, `coverage-ep${episode}.json`), coverageText);
console.log(`DONE ${rendered} new stills; ${coverage.scenes.length} scenes -> out/qa/beats`);
