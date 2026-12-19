// Per-scene global-frame render relay. Source-fingerprinted, resumable, retry x3.
// Immediately launches the next scene before checking the clip just completed.
// Usage: NODE_OPTIONS=--max-old-space-size=8192 node tools/render_scene_relay.mjs --episodes=1 --workers=2
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawn } from "node:child_process";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { episodeOf, episodeFingerprint, sceneFingerprint } from "./fingerprint.mjs";

const ROOT = path.resolve(import.meta.dirname, "..");
const arg = (name, fallback = "") => (process.argv.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split("=")[1];
const episodes = arg("episodes", "1").split(",").filter(Boolean).map(Number);
const only = arg("only", "").split(",").filter(Boolean);
const workers = Math.max(1, Math.min(2, Number(arg("workers", "2"))));
const force = process.argv.includes("--force");
const FPS = 30, TRANS = 18;
const tlPath = path.join(ROOT, "src", "timeline.generated.json");
const tlBytes = fs.readFileSync(tlPath);
const tl = JSON.parse(tlBytes.toString("utf8"));
const timelineHash = crypto.createHash("sha256").update(tlBytes).digest("hex");
const starts = []; let cursor = 0;
for (let i = 0; i < tl.scenes.length; i++) {
  starts.push(cursor);
  cursor += Math.round((tl.scenes[i].lead + tl.scenes[i].audioDuration + tl.scenes[i].tail + (i === 0 ? 3 : 0) + (i === tl.scenes.length - 1 ? 5 : 0)) * FPS) - (i === tl.scenes.length - 1 ? 0 : TRANS);
}
// The composition rounds each scene independently before subtracting transitions.
const expectedTotal = tl.scenes.reduce((n, s, i) => n + Math.round((s.lead + s.audioDuration + s.tail + (i === 0 ? 3 : 0) + (i === tl.scenes.length - 1 ? 5 : 0)) * FPS) - (i === tl.scenes.length - 1 ? 0 : TRANS), 0);
if (cursor !== expectedTotal) throw new Error(`Timeline total mismatch: ${cursor} != ${expectedTotal}`);
const fpByEpisode = new Map();
const fingerprintFor = (ep) => {
  if (!fpByEpisode.has(ep)) fpByEpisode.set(ep, episodeFingerprint(ROOT, tl, ep));
  return fpByEpisode.get(ep);
};
const outDir = path.join(ROOT, "out", "scenes"); fs.mkdirSync(outDir, { recursive: true });
const staleDir = path.join(ROOT, "out", "stale", "scene-rerenders"); fs.mkdirSync(staleDir, { recursive: true });
const logDir = path.join(ROOT, "out", "logs"); fs.mkdirSync(logDir, { recursive: true });
// A dissolve occupies [starts[i+1], starts[i+1]+17]. Keep that whole overlap
// in the PREVIOUS clip, then start clip i+1 at its first post-dissolve frame.
// Cutting at starts[i+1] would drop the outgoing scene from the cross-fade and
// leave the concatenated episode 18 frames short.
const clipStart = (i) => i === 0 ? 0 : starts[i] + TRANS;
const clipEnd = (i) => i === tl.scenes.length - 1 ? cursor : starts[i + 1] + TRANS;
const jobs = tl.scenes.map((s, i) => {
  const ep = episodeOf(s.id);
  const sceneFp = sceneFingerprint(ROOT, tl, i);
  return { s, i, ep, ...fingerprintFor(ep), sceneFingerprint: sceneFp.fingerprint, sceneSourceCount: sceneFp.sourceCount, start: clipStart(i), end: clipEnd(i) };
})
  .filter(({ s, i, ep }) => (episodes.includes(ep) || !episodes.length) && (!only.length || only.includes(s.id) || only.includes(String(i))));

const run = (cmd, args, opts = {}) => new Promise((resolve, reject) => {
  const p = spawn(cmd, args, { cwd: ROOT, windowsHide: true, ...opts });
  let stdout = "", stderr = "";
  if (p.stdout) p.stdout.on("data", (d) => { stdout += d; process.stdout.write(d); });
  if (p.stderr) p.stderr.on("data", (d) => { stderr += d; process.stderr.write(d); });
  p.on("error", reject);
  p.on("exit", (code) => code === 0 ? resolve({ stdout, stderr }) : reject(new Error(`${cmd} exited ${code}\n${stderr.slice(-3000)}`)));
});
const validDone = (j) => {
  const dp = path.join(outDir, `${j.s.id}.done.json`);
  if (!fs.existsSync(dp) || !fs.existsSync(path.join(outDir, `${j.s.id}.mp4`))) return false;
  try {
    const d = JSON.parse(fs.readFileSync(dp, "utf8"));
    const currentTimelineHash = crypto.createHash("sha256").update(fs.readFileSync(tlPath)).digest("hex");
    const currentFp = sceneFingerprint(ROOT, tl, j.i).fingerprint;
    return !force && currentTimelineHash === timelineHash && d.sceneFingerprint === currentFp && d.start === j.start && d.end === j.end;
  } catch { return false; }
};

console.log(`queue ${jobs.length} scenes, workers=${workers}`);
for (const ep of new Set(jobs.map((j) => j.ep))) console.log(`EP${ep} fingerprint ${fingerprintFor(ep).fingerprint}`);
const serveUrl = await bundle({ entryPoint: path.join(ROOT, "src", "index.ts"), publicDir: path.join(ROOT, "public") });
const chromiumOptions = { executable: "C:/Program Files/Google/Chrome/Application/chrome.exe" };
const comp = await selectComposition({ serveUrl, id: "FO", chromiumOptions });
let next = 0, completed = 0, failed = 0;
const active = new Set();
const qaTasks = new Set();
const finished = [];
let wake = null;
const enqueue = (result) => {
  finished.push(result);
  if (wake) { const resolve = wake; wake = null; resolve(); }
};

async function renderJob(j) {
  const currentTimelineHash = crypto.createHash("sha256").update(fs.readFileSync(tlPath)).digest("hex");
  const currentFp = sceneFingerprint(ROOT, tl, j.i).fingerprint;
  if (currentTimelineHash !== timelineHash || currentFp !== j.sceneFingerprint) {
    console.error(`SOURCE-CHANGED ${j.s.id}: stop the relay, fix sources, then restart; the active bundle is frozen`);
    return false;
  }
  const final = path.join(outDir, `${j.s.id}.mp4`);
  const temp = path.join(outDir, `${j.s.id}.rendering.mp4`);
  const donePath = path.join(outDir, `${j.s.id}.done.json`);
  const logPath = path.join(logDir, `${j.s.id}.log`);
  for (const f of [temp, donePath]) if (fs.existsSync(f)) fs.rmSync(f, { force: true });
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      console.log(`START ${j.s.id} frames ${j.start}-${j.end} attempt ${attempt}`);
      await renderMedia({
          serveUrl, composition: comp, codec: "h264", outputLocation: temp,
          frameRange: [j.start, j.end - 1], muted: true, concurrency: 8, crf: 18,
          chromiumOptions, logLevel: "warn",
          onProgress: ({ renderedFrames, encodedFrames, progress }) => {
            if (renderedFrames > 0 && renderedFrames % 600 === 0) console.log(`${j.s.id} ${(progress * 100).toFixed(1)}% frames=${renderedFrames}/${j.end - j.start} encoded=${encodedFrames}`);
          },
        });
      const q = await run("ffprobe", ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "json", temp]);
      const n = Number(JSON.parse(q.stdout).streams[0].nb_frames);
      if (n !== j.end - j.start) throw new Error(`probe frames ${n} != ${j.end - j.start}`);
      if (fs.existsSync(final)) fs.renameSync(final, path.join(staleDir, `${j.s.id}-${Date.now()}.mp4`));
      fs.renameSync(temp, final);
      fs.writeFileSync(donePath, JSON.stringify({ id: j.s.id, index: j.i, start: j.start, end: j.end, frames: n, fingerprint: j.fingerprint, sceneFingerprint: j.sceneFingerprint, sourceCount: j.sourceCount, sceneSourceCount: j.sceneSourceCount, finishedAt: new Date().toISOString(), size: fs.statSync(final).size }, null, 2));
      console.log(`DONE ${j.s.id}`);
      return true;
    } catch (e) {
      console.error(`FAIL ${j.s.id} attempt ${attempt}: ${e.message}`);
      if (fs.existsSync(temp)) fs.renameSync(temp, path.join(staleDir, `${j.s.id}-failed-${Date.now()}.mp4`));
      if (attempt < 3) await new Promise((r) => setTimeout(r, 60_000));
    }
  }
  return false;
}

async function checkFinished(j) {
  // Relay rule: the next job is already active before this check starts.
  const resultPath = path.join(ROOT, "out", "qa", "video", j.s.id, "result.json");
  try {
    await run("python", ["-I", "tools/qa_scene_video.py", "--id", j.s.id, "--video", `out/scenes/${j.s.id}.mp4`, "--expect-frames", String(j.end - j.start), "--local-offset", String(j.start - starts[j.i])]);
    const qa = JSON.parse(fs.readFileSync(resultPath, "utf8"));
    if (!qa.pass) throw new Error(qa.errors.join("; "));
    console.log(`QA-PASS ${j.s.id}`);
  } catch (e) { failed++; console.error(`QA-FAIL ${j.s.id}: ${e.message}`); }
}

while (next < jobs.length || active.size) {
  // Fill free workers first; never wait on the previous scene's QA here.
  while (active.size < workers && next < jobs.length) {
    const j = jobs[next++];
    if (validDone(j)) {
      console.log(`SKIP ${j.s.id} fingerprint+range verified`);
      completed++;
      const qa = checkFinished(j);
      qaTasks.add(qa);
      qa.finally(() => qaTasks.delete(qa));
      continue;
    }
    const p = renderJob(j).then((ok) => {
      active.delete(p);
      enqueue({ j, ok });
    }).catch((e) => {
      active.delete(p);
      console.error(e);
      enqueue({ j, ok: false });
    });
    active.add(p);
  }
  if (!finished.length && active.size) {
    await new Promise((resolve) => { wake = resolve; });
    continue;
  }
  // A freed render slot has already been refilled above. Now inspect the clip.
  while (finished.length) {
    const { j, ok } = finished.shift();
    if (ok) {
      completed++;
      const qa = checkFinished(j);
      qaTasks.add(qa);
      qa.finally(() => qaTasks.delete(qa));
    } else {
      failed++;
      console.error(`GIVEUP ${j.s.id}`);
    }
  }
}
if (qaTasks.size) await Promise.allSettled([...qaTasks]);
// Final sweep: the last completed clip can miss its QA task when the worker
// loop exits on the same tick. Re-run QA for any done clip without a result.
for (const j of jobs) {
  const resultPath = path.join(ROOT, "out", "qa", "video", j.s.id, "result.json");
  if (!validDone(j)) continue;
  let stale = true;
  if (fs.existsSync(resultPath)) {
    try {
      const qa = JSON.parse(fs.readFileSync(resultPath, "utf8"));
      const videoPath = path.join(ROOT, "out", "scenes", `${j.s.id}.mp4`);
      const videoHash = crypto.createHash("sha256").update(fs.readFileSync(videoPath)).digest("hex");
      stale = qa.videoHash !== videoHash;
    } catch { stale = true; }
  }
  if (stale) await checkFinished(j);
}
const failedFile = path.join(ROOT, "out", "scene-relay-result.json");
fs.writeFileSync(failedFile, JSON.stringify({ fingerprints: Object.fromEntries([...fpByEpisode].map(([ep, x]) => [ep, x.fingerprint])), sceneFingerprints: Object.fromEntries(jobs.map((j) => [j.s.id, j.sceneFingerprint])), timelineHash, completed, failed, finishedAt: new Date().toISOString(), pass: failed === 0 }, null, 2));
console.log(`RELAY DONE completed=${completed} failed=${failed}`);
process.exit(failed ? 1 : 0);
