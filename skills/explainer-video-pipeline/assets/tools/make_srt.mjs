// Sidecar subtitles with the ORIGINAL formula text (the burned-in captions carry
// the TTS-normalised wording, which reads badly for equations). Timing comes
// from the spoken chunks; sentence i of the normalised text maps 1:1 to
// sentence i of the script text, so durations stay exact.
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const script = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "script.json"), "utf8"));
const SPEECH = await import("./speak.mjs").then((m) => m.speak);

const SENT = /(?<=[。！？!?])/;
const MAX_CHUNK = 20;
const MID = /(?<=[，、；：,;:])/;
const DROP = /[\s。，、；：！？,;:!?\.—·\-–]/g;

const chunksOf = (sent) => {
  if (sent.length <= MAX_CHUNK) return [sent];
  const out = [];
  let buf = "";
  for (const frag of sent.split(MID).filter(Boolean)) {
    if (buf.length + frag.length <= MAX_CHUNK) buf += frag;
    else {
      if (buf) out.push(buf);
      buf = frag;
    }
  }
  if (buf) out.push(buf);
  return out;
};

const pad = (s) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${sec.toFixed(3).padStart(6, "0")}`.replace(".", ",");
};

let idx = 0;
const lines = [];
let mismatch = 0;
// scene-local caption times → global film times (same cursor maths as the mix)
const FPS = 30;
const TRANSITION = 18;
const INTRO = 3.0;
let cursor = 0;
for (let s = 0; s < tl.scenes.length; s++) {
  const scene = tl.scenes[s];
  const extraBefore = s === 0 ? INTRO : 0;
  const base = cursor / FPS + scene.lead + extraBefore;
  cursor +=
    Math.round(
      (scene.lead +
        scene.audioDuration +
        scene.tail +
        extraBefore +
        (s === tl.scenes.length - 1 ? 5 : 0)) *
        FPS
    ) - TRANSITION;
  const spokenSents = script.scenes[s].narration.split(SENT).filter((x) => x.trim());
  const displaySents = script.scenes[s].display.split(SENT).filter((x) => x.trim());
  const caps = scene.captions.map((c) => ({ start: c.start + base, end: c.end + base }));
  let ci = 0;
  for (let si = 0; si < displaySents.length; si++) {
    const want = chunksOf(spokenSents[si] ?? "").length;
    const slice = caps.slice(ci, ci + want);
    if (!slice.length) {
      mismatch++;
      continue;
    }
    ci += want;
    const start = slice[0].start;
    const end = (slice[slice.length - 1].end ?? slice[0].end) + 0.12;
    // display sentence re-chunked on its own punctuation, spread over that span
    const dChunks = chunksOf(displaySents[si]);
    const weights = dChunks.map((c) => Math.max(1, c.replace(DROP, "").length));
    const tot = weights.reduce((a, b) => a + b, 0);
    let acc = 0;
    dChunks.forEach((c, k) => {
      const st = start + (acc / tot) * (end - start);
      acc += weights[k];
      const en = start + (acc / tot) * (end - start);
      lines.push(`${++idx}\n${pad(st)} --> ${pad(en)}\n${c.replace(/[。！？]$/, "")}\n`);
    });
  }
}
fs.writeFileSync(path.join(ROOT, "out", "em-waves.srt"), lines.join("\n"), "utf8");
console.log(`${lines.length} cues, ${mismatch} sentence-alignment misses -> out/em-waves.srt`);
void SPEECH;
