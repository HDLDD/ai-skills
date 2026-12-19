// Render the film in resumable segments (this machine OOMs past ~76k frames
// per process, and a crashed run loses everything unless we cut it up).
//
//   node tools/render_segments.mjs --segments=8            # render all, skip done
//   node tools/render_segments.mjs --segments=8 --only=3   # one segment
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const FPS = 30;
const TRANSITION = 18;
const INTRO_EXTRA = 3.0;
const OUTRO_EXTRA = 5.0;

const arg = (name, dflt) => {
  const hit = process.argv.find((a) => a.startsWith(`--${name}=`));
  return hit ? hit.split("=")[1] : dflt;
};

const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const n = tl.scenes.length;
const totalFrames =
  tl.scenes.reduce(
    (a, s, i) =>
      a +
      Math.round(
        (s.lead + s.audioDuration + s.tail + (i === 0 ? INTRO_EXTRA : 0) + (i === n - 1 ? OUTRO_EXTRA : 0)) * FPS
      ),
    0
  ) -
  TRANSITION * (n - 1);

const segments = parseInt(arg("segments", "8"), 10);
const only = arg("only", "");
const comp = arg("comp", "EM");
const per = Math.ceil(totalFrames / segments / FPS) * FPS;

console.log(`${comp}: ${totalFrames} frames = ${(totalFrames / FPS / 60).toFixed(1)} min in ${segments} segments of ~${per / FPS / 60} min`);

const done = [];
for (let k = 0; k < segments; k++) {
  const from = k * per;
  const to = Math.min(totalFrames - 1, (k + 1) * per - 1);
  if (from > to) break;
  const outPath = path.join(ROOT, "out", `seg-${String(k).padStart(2, "0")}.mp4`);
  const outRel = `out/seg-${String(k).padStart(2, "0")}.mp4`;
  if (only !== "" && parseInt(only, 10) !== k) continue;
  if (fs.existsSync(outPath) && fs.statSync(outPath).size > 1_000_000) {
    console.log(`seg ${k}: exists (${(fs.statSync(outPath).size / 1e6).toFixed(0)} MB), skip`);
    done.push(outPath);
    continue;
  }
  const t0 = Date.now();
  console.log(`seg ${k}: frames ${from}-${to} (${((to - from) / FPS / 60).toFixed(1)} min) -> ${path.basename(outPath)}`);
  const res = spawnSync(
    "npx",
    [
      "remotion", "render", comp, outRel,
      `--frames=${from}-${to}`,
      "--muted",
      "--concurrency=12",
      "--crf=18",
      "--log=error",
    ],
    {
      cwd: ROOT,
      stdio: "inherit",
      shell: true, // npx is a .cmd shim here; without a shell the child dies instantly
      env: { ...process.env, NODE_OPTIONS: "--max-old-space-size=8192" },
    }
  );
  if (res.status !== 0) {
    console.log(`seg ${k} FAILED exit=${res.status}`);
    process.exit(res.status ?? 1);
  }
  const secs = (Date.now() - t0) / 1000;
  console.log(`seg ${k} done in ${(secs / 60).toFixed(1)} min (${((to - from + 1) / secs).toFixed(1)} fps)`);
  done.push(outPath);
}

fs.writeFileSync(
  path.join(ROOT, "out", "segments.txt"),
  done.map((p) => `file '${path.basename(p).replace(/\\/g, "/")}'`).join("\n") + "\n",
  "utf8"
);
console.log(`wrote out/segments.txt (${done.length} files)`);
