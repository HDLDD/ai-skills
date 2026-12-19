// Finalize relay-rendered scenes only after machine + manual layout/content gates.
// Usage: node tools/finalize_scene_ep.mjs --ep=1
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { episodeFingerprint, sceneFingerprint } from "./fingerprint.mjs";
const ROOT = path.resolve(import.meta.dirname, "..");
const ep = Number((process.argv.find((a) => a.startsWith("--ep=")) || "--ep=0").split("=")[1]);
if (!ep) throw new Error("--ep=N required");
const FPS = 30, TRANS = 18;
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src/timeline.generated.json"), "utf8"));
const frames = tl.scenes.map((s, i) => Math.round((s.lead + s.audioDuration + s.tail + (i === 0 ? 3 : 0) + (i === tl.scenes.length - 1 ? 5 : 0)) * FPS));
const starts = []; let cursor = 0;
for (let i = 0; i < frames.length; i++) { starts.push(cursor); cursor += frames[i] - TRANS; }
const total = cursor + TRANS;
const clipStart = (i) => i === 0 ? 0 : starts[i] + TRANS;
const clipEnd = (i) => i === tl.scenes.length - 1 ? total : starts[i + 1] + TRANS;
const idx = tl.scenes.map((s, i) => ({ s, i })).filter(({ s }) => Number(s.id.slice(1, s.id.indexOf("s"))) === ep);
if (!idx.length) throw new Error(`no EP${ep}`);
const { fingerprint: FP } = episodeFingerprint(ROOT, tl, ep);
const fail = (msg) => { console.error("FINALIZE REFUSED: " + msg); process.exit(1); };
// Re-run the cheap machine gate against current source hashes. An old PASS file
// must not approve a later source edit merely because its JSON still exists.
const beatCheck = spawnSync("python", ["-I", "tools/qa_beats.py", `--episode=${ep}`], { cwd: ROOT, encoding: "utf8", maxBuffer: 64e6 });
if (beatCheck.status !== 0) fail((beatCheck.stdout || "") + (beatCheck.stderr || "") || "beat machine gate failed");
const report = JSON.parse(fs.readFileSync(path.join(ROOT, `out/qa/beats/report-ep${ep}.json`), "utf8"));
if (!(report.pass ?? report.summary?.pass)) fail(`beat machine gate failed for EP${ep}`);
const approvalPath = path.join(ROOT, `out/qa/approval-ep${ep}.json`);
if (!fs.existsSync(approvalPath)) fail(`missing manual approval ${path.relative(ROOT, approvalPath)}`);
const approval = JSON.parse(fs.readFileSync(approvalPath, "utf8"));
if (approval.fingerprint !== FP) fail("manual approval fingerprint is stale");
if (!approval.layoutPass || !approval.contentPass) fail("manual layout/content gate not both PASS");
for (const { s, i } of idx) {
  if (!approval.scenes?.some((x) => x.id === s.id && x.layout === true && x.content === true)) fail(`${s.id} lacks manual layout+content approval`);
  if (!report.scenes.some((x) => x.id === s.id && x.frames >= 4 && x.blankFrames.length / x.frames <= 0.25)) fail(`${s.id} lacks valid beat report`);
  const done = JSON.parse(fs.readFileSync(path.join(ROOT, `out/scenes/${s.id}.done.json`), "utf8"));
  const currentSceneFp = sceneFingerprint(ROOT, tl, i).fingerprint;
  // The episode fingerprint guards the approval as a whole. Per clip, the scene
// fingerprint covers its own scene, the next scene's dissolve frames and all
// shared source/assets, so a one-scene repair only invalidates that clip.
if (done.sceneFingerprint !== currentSceneFp || done.start !== clipStart(i) || done.end !== clipEnd(i)) fail(`${s.id} render fingerprint/range stale`);
  const qa = JSON.parse(fs.readFileSync(path.join(ROOT, `out/qa/video/${s.id}/result.json`), "utf8"));
  if (!qa.pass) fail(`${s.id} rendered-video QA failed`);
  const videoPath = path.join(ROOT, `out/scenes/${s.id}.mp4`);
  const videoHash = crypto.createHash("sha256").update(fs.readFileSync(videoPath)).digest("hex");
  if (qa.videoHash !== videoHash) fail(`${s.id} rendered-video QA is stale for the current mp4`);
}
const ff = (args) => { const r = spawnSync("ffmpeg", ["-hide_banner", "-y", "-v", "error", ...args], { cwd: ROOT, encoding: "utf8", maxBuffer: 64e6 }); if (r.status !== 0) fail(r.stderr || "ffmpeg failed"); };
const list = path.join(ROOT, `out/ep${ep}-scene-list.txt`);
fs.writeFileSync(list, idx.map(({ s }) => `file 'scenes/${s.id}.mp4'`).join("\n") + "\n", "utf8");
ff(["-f", "concat", "-safe", "0", "-i", `out/ep${ep}-scene-list.txt`, "-c", "copy", `out/ep${ep}-visual.mp4`]);
const audio = `out/ep${ep}-audio.m4a`;
if (!fs.existsSync(path.join(ROOT, audio))) fail(`missing ${audio}; run mix_audio.mjs --ep=${ep}`);
// A relay union and its audio must have the same frame-derived duration. Without
// this check -shortest can silently drop the final 18 frames at an episode edge.
const want = clipEnd(idx.at(-1).i) - clipStart(idx[0].i);
const audioProbe = JSON.parse(spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "json", audio], { cwd: ROOT, encoding: "utf8" }).stdout);
const audioDuration = Number(audioProbe.format.duration);
if (Math.abs(audioDuration - want / FPS) > 0.12) fail(`audio duration ${audioDuration}s != visual ${(want / FPS).toFixed(3)}s`);
ff(["-i", `out/ep${ep}-visual.mp4`, "-i", audio, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy", "-t", (want / FPS).toFixed(6), "-movflags", "+faststart", `out/ep${ep}.mp4`]);
const probe = JSON.parse(spawnSync("ffprobe", ["-v", "error", "-show_entries", "stream=codec_type,nb_frames,duration:format=duration", "-of", "json", `out/ep${ep}.mp4`], { cwd: ROOT, encoding: "utf8" }).stdout);
const v = probe.streams.find((x) => x.codec_type === "video");
// Validate the exact relay-clip union. Each non-final clip owns the 18-frame
// incoming half of its right-edge dissolve; guessing from the next scene start
// alone disagrees with the files that render_scene_relay.mjs actually writes.
if (Number(v.nb_frames) !== want) fail(`episode frame total ${v.nb_frames} != ${want}`);
console.log(`EP${ep} FINALIZED frames=${want} duration=${probe.format.duration}s fingerprint=${FP}`);
