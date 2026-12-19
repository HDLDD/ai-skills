// beatframes.mjs — 按"节拍+2s ∪ 末态"抽帧（skill §9.7 帧采样计划）
//   node tools/beatframes.mjs --from=out/complex-transforms-full.mp4
//   node tools/beatframes.mjs --from=out/ep5.mp4 --ep=5
//   node tools/beatframes.mjs --from=... --scene=e5s11      # 单场
// 输出 out/beats/<scene>-b<k>.png + 6-up 拼图 out/beats-mont/mXX.png
// 帧时刻 = 每个字幕条起点 +2.0s（节拍显出）∪ 场始+1.5s ∪ 96% 末态；节拍间隔>25s 中段补帧；每场 ≤10 帧
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require2 = createRequire(import.meta.url);
const ROOT = path.resolve(import.meta.dirname, "..");
const FPS = 30;
const TRANSITION = 18, INTRO = 3.0, OUTRO = 5.0;

const arg = (n, d) => { const h = process.argv.find((a) => a.startsWith(`--${n}=`)); return h ? h.split("=").slice(1).join("=") : d; };
const from = arg("from", "out/fiber-optics-full.mp4");
const epFilter = arg("ep", "");
const sceneFilter = arg("scene", "");

const tl = require2(path.join(ROOT, "src", "timeline.generated.json"));
const script = require2(path.join(ROOT, "src", "script.json"));
const n = tl.scenes.length;
const frames = tl.scenes.map((s, i) =>
  Math.round((s.lead + s.audioDuration + s.tail + (i === 0 ? INTRO : 0) + (i === n - 1 ? OUTRO : 0)) * FPS));
const starts = []; let c = 0;
for (let i = 0; i < n; i++) { starts.push(c); c += frames[i] - TRANSITION; }
const totalFrames = c + TRANSITION;
const clipStart = (i) => i === 0 ? 0 : starts[i] + TRANSITION;
const clipEnd = (i) => i === n - 1 ? totalFrames : starts[i + 1] + TRANSITION;

const outDir = path.join(ROOT, "out", "beats");
if (fs.existsSync(outDir)) {
  const stale = path.join(ROOT, "out", "stale", `beats-${Date.now()}`);
  fs.mkdirSync(path.dirname(stale), { recursive: true });
  fs.renameSync(outDir, stale);
}
fs.mkdirSync(outDir, { recursive: true });
const montDir = path.join(ROOT, "out", "beats-mont");
fs.mkdirSync(montDir, { recursive: true });

let total = 0;
const extracted = [];
// A relay clip starts after the incoming 18-frame dissolve. Episode-local
// seeks subtract the first clip start, then compensate for the 18 frames
// cropped from every noninitial scene.
const epFile = /ep\d+\.mp4$/.test(from);
const epStartOf = (idx) => {
  const ep = +(/^e(\d+)s/.exec(tl.scenes[idx].id)[1]);
  const first = tl.scenes.findIndex((s) => +(/^e(\d+)s/.exec(s.id)[1]) === ep);
  return clipStart(first);
};
for (let i = 0; i < n; i++) {
  const sc = tl.scenes[i];
  const id = sc.id;
  if (sceneFilter && id.split("-")[0] !== sceneFilter) continue;
  const ep = +(/^e(\d+)s/.exec(id)[1]);
  if (epFilter && ep !== +epFilter) continue;
  const baseLocal = epFile ? (starts[i] - epStartOf(i)) / FPS : starts[i] / FPS;
  const dur = frames[i] / FPS;
  const base = baseLocal;
  // 节拍时刻：每条字幕条起点（台词锚点即节拍）
  const beats = sc.captions.map((cp) => cp.start).filter((t, k, a) => k === 0 || t - a[k - 1] > 1.0);
  const times = new Set();
  times.add(Math.min(dur - 0.5, 1.5));
  for (const b of beats) { const t = b + 2.0; if (t > 0 && t < dur - 0.5) times.add(t); }
  // 中段补帧：相邻节拍间隔 >25s
  const sorted = [...beats].sort((a, b) => a - b);
  for (let k = 1; k < sorted.length; k++) {
    if (sorted[k] - sorted[k - 1] > 25) times.add(sorted[k - 1] + 12.5);
  }
  times.add(Math.max(0.5, dur * 0.96 - 0.2));
  const list = [...times].sort((a, b) => a - b);
  // 密集字幕场节拍时刻可爆炸（e1s09 38条→40时刻）：均匀抽样保首保尾（尾=96%末态），禁 slice 砍尾
  let sel = list;
  if (list.length > 10) {
    sel = [list[0]];
    const step = (list.length - 1) / 8;
    for (let k = 1; k <= 8; k++) sel.push(list[Math.round(k * step)]);
    sel[sel.length - 1] = list[list.length - 1];
  }
  for (let k = 0; k < sel.length; k++) {
    const out = path.join(outDir, `${id}-b${String(k).padStart(2, "0")}.png`);
    const r = spawnSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y",
      "-ss", (base + sel[k]).toFixed(2), "-i", path.join(ROOT, from), "-frames:v", "1", out]);
    if (r.status === 0) { extracted.push(out); total++; }
  }
}
console.log(`${total} beat frames -> out/beats (${extracted.length} ok)`);

console.log(`montage: python tools/beats_mont.py（PIL 6-up -> out/beats-mont）`);
