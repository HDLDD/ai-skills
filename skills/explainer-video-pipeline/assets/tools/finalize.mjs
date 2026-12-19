// Concat rendered segments, normalise the narration bed to -16 LUFS / -1.5 dBTP,
// and mux into the deliverable. Run after render_segments.mjs.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const out = (args, opts = {}) => {
  const r = spawnSync("ffmpeg", ["-hide_banner", ...args], { cwd: ROOT, encoding: "utf8", ...opts });
  if (r.status !== 0) {
    console.log(r.stdout || "", r.stderr || "");
    process.exit(r.status ?? 1);
  }
  return r;
};
const dur = (p) =>
  parseFloat(
    spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path.join(ROOT, p)], {
      encoding: "utf8",
    }).stdout.trim()
  );

const step = (process.argv.find((a) => a.startsWith("--step=")) || "--step=all").split("=")[1];

if (step === "all" || step === "concat") {
  const list = fs.readFileSync(path.join(ROOT, "out", "segments.txt"), "utf8").trim().split(/\r?\n/);
  console.log(`concat ${list.length} segments`);
  out(["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "out/segments.txt", "-c", "copy", "out/em-visual.mp4"]);
  console.log(`  em-visual.mp4 = ${dur("out/em-visual.mp4").toFixed(2)}s`);
}

if (step === "all" || step === "loudnorm") {
  console.log("loudnorm pass 1 (measure)");
  const p1 = out(
    ["-v", "info", "-i", "out/audio.m4a", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
    { maxBuffer: 1 << 26 }
  );
  const blob = (p1.stderr || "").match(/\{[^{}]*"input_i"[\s\S]*?\}/);
  if (!blob) process.exit("no loudnorm measurement found");
  const m = JSON.parse(blob[0]);
  console.log(`  measured I=${m.input_i} LUFS  TP=${m.input_tp} dBTP  LRA=${m.input_lra}`);
  console.log("loudnorm pass 2 (apply)");
  out([
    "-y", "-v", "error", "-i", "out/audio.m4a",
    "-af",
    `loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true`,
    "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "out/audio-final.m4a",
  ]);
  console.log(`  audio-final.m4a = ${dur("out/audio-final.m4a").toFixed(2)}s`);
}

if (step === "all" || step === "mux") {
  console.log("mux");
  out([
    "-y", "-v", "error", "-i", "out/em-visual.mp4", "-i", "out/audio-final.m4a",
    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy", "-shortest", "out/em-waves.mp4",
  ]);
  console.log(`  out/em-waves.mp4 = ${dur("out/em-waves.mp4").toFixed(2)}s`);
}
