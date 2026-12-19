// Mix narration into ONE bed per episode, then mix with that episode's BGM pad.
//
//   node tools/mix_audio.mjs --ep=1        # out/ep1-audio.m4a (bgm out/bgm-pad/ep1.wav)
//   node tools/mix_audio.mjs --ep=1 --test # 60s head only
//
// Each scene is padded/trimmed to its relay slot and concat'd into a single
// bed. The final duration is the exact union of the relay clips rendered by
// render_scene_relay.mjs, not merely the sum of their shortened audio slots:
//   clipStart(i) = i === 0 ? 0 : starts[i] + TRANSITION
//   clipEnd(i)   = last film scene ? total : starts[i + 1] + TRANSITION
// This matters at the film edges: EP1 needs 18 extra tail frames and EP8 must
// lose 18 tail frames. apad + atrim below make both stems exactly that long.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

const FPS = 30;
const TRANSITION = 18;
const INTRO_EXTRA = 3.0;
const OUTRO_EXTRA = 5.0;
const BGM_CAP = 0.16; // quiet-pad hard line

const arg = (name, dflt) => {
  const hit = process.argv.find((a) => a.startsWith(`--${name}=`));
  return hit ? hit.split("=")[1] : dflt;
};
const ep = Number(arg("ep", "0"));
const testMode = process.argv.includes("--test");
if (!ep) {
  console.log("usage: node tools/mix_audio.mjs --ep=N [--test]");
  process.exit(1);
}

const tl = JSON.parse(fs.readFileSync("src/timeline.generated.json", "utf8"));
const script = JSON.parse(fs.readFileSync("src/script.json", "utf8"));
const scenes = tl.scenes;
const n = scenes.length;

const epOf = (i) => Number(/^e(\d+)s/.exec(script.scenes[i].id)[1]);
const idx = scenes.map((_, i) => i).filter((i) => epOf(i) === ep);
if (!idx.length) { console.log(`no scenes for EP${ep}`); process.exit(1); }

const frames = scenes.map((s, i) =>
  Math.round((s.lead + s.audioDuration + s.tail
    + (i === 0 ? INTRO_EXTRA : 0)
    + (i === n - 1 ? OUTRO_EXTRA : 0)) * FPS));
const slots = frames.map((f, i) => (i === n - 1 ? f : f - TRANSITION));
const starts = [];
let timelineCursor = 0;
for (const f of frames) {
  starts.push(timelineCursor);
  timelineCursor += f - TRANSITION;
}
const totalFrames = timelineCursor + TRANSITION;
const clipStart = (i) => i === 0 ? 0 : starts[i] + TRANSITION;
const clipEnd = (i) => i === n - 1 ? totalFrames : starts[i + 1] + TRANSITION;
const exactFrames = clipEnd(idx.at(-1)) - clipStart(idx[0]);
const duration = testMode ? 60 : exactFrames / FPS;
const outFile = testMode ? `out/audio-test-ep${ep}.m4a` : `out/ep${ep}-audio.m4a`;
const rawFile = testMode ? outFile : `out/ep${ep}-audio-raw.m4a`;
// 正片默认无 BGM（用户定档：90 秒短循环 pad 铺满 29 分钟不可接受）。
// 要加床乐必须显式 --bgm，并且循环周期 >= 8 分钟，见 skill §5。
const noBgm = !process.argv.includes("--bgm");
const bgmFile = `out/bgm-pad/ep${ep}.wav`;
if (!noBgm && !fs.existsSync(bgmFile)) { console.log(`missing ${bgmFile} — run tools/gen_bgm_pad.py`); process.exit(1); }

const voiceInputs = idx.flatMap((i) => ["-i", `public/${scenes[i].audio}`]);
const allInputs = noBgm ? [...voiceInputs] : [...voiceInputs, "-stream_loop", "-1", "-i", bgmFile];
const bgmIdx = idx.length;
const labels = idx.map((_, k) => `[v${k}]`).join("");

const voiceFilters = () => idx.map((i, k) => {
  const leadMs = Math.round((scenes[i].lead + (i === 0 ? INTRO_EXTRA : 0)) * 1000);
  const slotSec = slots[i] / FPS;
  return `[${k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `volume=1.414,adelay=${leadMs}|${leadMs},` +
    `apad=pad_dur=${(slotSec + 1).toFixed(3)},atrim=0:${slotSec.toFixed(3)},asetpts=N/SR/TB[v${k}]`;
});

const filterText = (dur, bgmVol) => {
  const lines = [
    ...voiceFilters(),
    `${labels}concat=n=${idx.length}:v=0:a=1,apad,atrim=0:${dur.toFixed(3)},asetpts=N/SR/TB[voice]`,
  ];
  if (bgmVol === "voice") {
    lines.push(`[voice]atrim=0:${dur.toFixed(3)},alimiter=limit=0.84:level=false[out]`);
  } else if (bgmVol === null) {
    lines.push(`[${bgmIdx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
      `atrim=0:${dur.toFixed(3)},volumedetect[m]`);
  } else {
    lines.push(`[${bgmIdx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
      `volume=${bgmVol.toFixed(6)},atrim=0:${dur.toFixed(3)},asetpts=N/SR/TB[bgm]`);
    lines.push(`[bgm][voice]amix=inputs=2:duration=first:normalize=0,` +
      `atrim=0:${dur.toFixed(3)},alimiter=limit=0.84:level=false[out]`);
  }
  return lines.join(";\n") + "\n";
};

function measure(tag, inputs, text) {
  const p = `out/mix-measure-${tag}-ep${ep}.txt`;
  fs.writeFileSync(p, text, "utf8");
  const res = spawnSync("ffmpeg",
    ["-hide_banner", "-nostats", "-loglevel", "info", ...inputs,
      "-filter_complex_script", p, "-map", "[m]", "-f", "null", "-"],
    { encoding: "utf8", maxBuffer: 128 * 1024 * 1024 });
  const m = /mean_volume:\s*(-?[\d.]+) dB/.exec(res.stderr || "");
  return m ? parseFloat(m[1]) : null;
}

// BGM auto-attenuation: keep pad mean <= 16% of narration mean (first 120 s).
const measSec = Math.min(120, duration);
const measInputs = testMode ? [...voiceInputs, "-stream_loop", "-1", "-i", bgmFile] : allInputs;
const measScenes = testMode ? idx.filter((i) => slots[i] / FPS < 60) : idx;
const measLabels = measScenes.map((_, k) => `[v${k}]`).join("");
const measVoice = measScenes.map((i, k) => {
  const leadMs = Math.round((scenes[i].lead + (i === 0 ? INTRO_EXTRA : 0)) * 1000);
  const slotSec = Math.min(slots[i] / FPS, measSec);
  return `[${k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `volume=1.414,adelay=${leadMs}|${leadMs},` +
    `apad=pad_dur=${(slotSec + 1).toFixed(3)},atrim=0:${slotSec.toFixed(3)},asetpts=N/SR/TB[v${k}]`;
});
const measText = [
  ...measVoice,
  `${measLabels}concat=n=${measScenes.length}:v=0:a=1,atrim=0:${measSec.toFixed(3)},volumedetect[m]`,
].join(";\n") + "\n";
// Voice-only is the default. With no bed there is nothing to attenuate, so the
// 40%/16% amplitude guard and the amix stage are skipped entirely.
let bgmVol = "voice";
if (!noBgm) {
  const meanV = measure("voice", voiceInputs, measText);
  const meanB = measure("bgm", ["-stream_loop", "-1", "-i", bgmFile],
    `[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `atrim=0:${measSec.toFixed(3)},volumedetect[m]\n`);
  if (meanV == null || meanB == null || meanV < -80) {
    console.log(`BGM guard: measurement failed (voice=${meanV}, bgm=${meanB}) — re-check manually`);
  } else {
    const capDb = 20 * Math.log10(BGM_CAP);
    const extra = Math.min(0, capDb - (meanB - meanV));
    const ratio = Math.pow(10, (meanB - meanV + extra) / 20);
    console.log(`EP${ep} BGM/voice = ${ratio.toFixed(3)} (cap ${BGM_CAP}) ` +
      `${ratio <= BGM_CAP + 1e-6 ? "PASS" : "FAIL"}` +
      `${extra < 0 ? ` [auto-attenuated ${extra.toFixed(2)} dB]` : ""}`);
    if (ratio > BGM_CAP + 1e-6) process.exit(1);
    bgmVol = Math.pow(10, extra / 20);
  }
} else {
  console.log(`EP${ep} BGM: none — 正片纯人声轨（跳过幅比守卫与 amix）`);
}
const filterFile = `out/mix-filter-ep${ep}.txt`;
fs.writeFileSync(filterFile, filterText(duration, bgmVol), "utf8");
console.log(`EP${ep}: scenes=${idx.length} frames=${testMode ? "60s-test" : exactFrames} dur=${duration.toFixed(3)}s raw=${rawFile}`);
const res = spawnSync("ffmpeg", [
  "-y", "-hide_banner", "-loglevel", "error",
  ...allInputs, "-filter_complex_script", filterFile,
  "-map", "[out]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", rawFile,
], { stdio: "inherit", maxBuffer: 128 * 1024 * 1024 });
if (res.status !== 0) process.exit(res.status ?? 1);
if (testMode) process.exit(0);

// Two-pass EBU R128 normalization. The BGM/voice ratio was fixed above; a
// common delivery gain does not change it. Measure the actual mixed stem rather
// than guessing from peak values.
const first = spawnSync("ffmpeg", ["-hide_banner", "-nostats", "-i", rawFile,
  "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
  { encoding: "utf8", maxBuffer: 128 * 1024 * 1024 });
const jsonMatch = /\{\s*"input_i"[\s\S]*?\}/.exec(first.stderr || "");
if (first.status !== 0 || !jsonMatch) {
  console.error("loudnorm measurement failed", first.stderr?.slice(-3000));
  process.exit(1);
}
const m = JSON.parse(jsonMatch[0]);
const normalized = `out/ep${ep}-audio-normalized.m4a`;
const second = spawnSync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", "-i", rawFile,
  "-af", `loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true,aresample=48000`,
  "-c:a", "aac", "-b:a", "192k", "-ar", "48000", normalized], { stdio: "inherit" });
if (second.status !== 0) process.exit(second.status ?? 1);
const staleRaw = path.join("out", "stale", "audio-raw", `ep${ep}-${Date.now()}.m4a`);
fs.mkdirSync(path.dirname(staleRaw), { recursive: true });
fs.renameSync(rawFile, staleRaw);
fs.renameSync(normalized, outFile);
console.log(`EP${ep} loudnorm ${m.input_i} -> -16 LUFS, TP ${m.input_tp} -> -1.5 dBTP; raw isolated at ${staleRaw}`);
