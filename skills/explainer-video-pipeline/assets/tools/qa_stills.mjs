// Bundle once, then render QA stills for every scene at several points of its
// own narration timeline. Much cheaper than one `remotion still` per frame.
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill } from "@remotion/renderer";

const ROOT = path.resolve(import.meta.dirname, "..");
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const FPS = 30;
const points = (process.argv.find((a) => a.startsWith("--points=")) || "--points=0.12,0.4,0.7,0.93")
  .split("=")[1]
  .split(",")
  .map(Number);
const only = (process.argv.find((a) => a.startsWith("--only=")) || "--only=")
  .split("=")[1]
  .split(",")
  .filter(Boolean)
  .map(Number);

const outDir = path.join(ROOT, "out", "qa");
fs.mkdirSync(outDir, { recursive: true });

console.log("bundling…");
const t0 = Date.now();
const serveUrl = await bundle({
  entryPoint: path.join(ROOT, "src", "index.ts"),
  publicDir: path.join(ROOT, "public"),
});
console.log(`bundle ready in ${((Date.now() - t0) / 1000).toFixed(1)}s`);

// Google's headless-shell download is blocked here — use system Chrome, like remotion.config.ts does.
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

let n = 0;
for (let i = 0; i < tl.scenes.length; i++) {
  if (only.length && !only.includes(i)) continue;
  const id = `Scene${String(i + 1).padStart(2, "0")}-${tl.scenes[i].id}`;
  const total = Math.round((tl.scenes[i].lead + tl.scenes[i].audioDuration + tl.scenes[i].tail) * FPS);
  for (const p of points) {
    const frame = Math.max(1, Math.min(total - 2, Math.round(total * p)));
    const file = path.join(outDir, `${id}-p${Math.round(p * 100)}.png`);
    await renderStill({
      serveUrl,
      composition: {
        id,
        width: 1920,
        height: 1080,
        fps: FPS,
        durationInFrames: total,
        defaultProps: { i },
        props: { i },
      },
      output: file,
      frame,
      overwrite: true,
      chromiumOptions: { executable: CHROME },
    });
    n++;
    if (n % 6 === 0) console.log(`  ${n} stills…`);
  }
}
console.log(`${n} QA stills -> out/qa`);
