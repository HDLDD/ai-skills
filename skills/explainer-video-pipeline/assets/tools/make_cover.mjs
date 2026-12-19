// Render the film's cover art — a deliverable alongside the mp4 and the .srt.
// It is its own composition (id COVER), NOT a frame pulled from the film: a
// grabbed frame carries burned-in subtitles and a mid-animation state.
//
//   node tools/make_cover.mjs                     # out/cover.png (1920x1080)
//   node tools/make_cover.mjs --comp=COVER --small  # + out/cover-1280.jpg
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";

const ROOT = path.resolve(import.meta.dirname, "..");
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const arg = (name, dflt) => {
  const hit = process.argv.find((a) => a.startsWith(`--${name}=`));
  return hit ? hit.split("=").slice(1).join("=") : dflt;
};
const comp = arg("comp", "COVER");
const out = arg("out", "out/cover.png");
const small = process.argv.includes("--small");

if (!fs.existsSync(path.join(ROOT, out.split("/")[0]))) {
  console.error(`output dir missing: ${out}`);
  process.exit(1);
}

console.log(`bundling for ${comp}…`);
const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.join(ROOT, "src", "index.ts"), publicDir: path.join(ROOT, "public") });
console.log(`bundle ready in ${((Date.now() - t0) / 1000).toFixed(1)}s`);

const propsJson = arg("props", "");
// 用 selectComposition 取注册表里的真实合成（带 defaultProps），不要手拼对象：
// 手拼时合成自带的 props 不会生效，会静默渲成一张空卡。
const composition = await selectComposition({
  serveUrl,
  id: comp,
  inputProps: propsJson ? JSON.parse(propsJson) : {},
  chromiumOptions: { executable: CHROME },
});
console.log(`composition ${composition.id} ${composition.width}x${composition.height} ${composition.durationInFrames}f`);

await renderStill({
  serveUrl,
  composition,
  output: path.join(ROOT, out),
  frame: 0,
  overwrite: true,
  chromiumOptions: { executable: CHROME },
});
console.log(`cover -> ${out}`);

if (small) {
  const jpg = path.join(ROOT, "out", "cover-1280.jpg");
  const r = spawnSync("ffmpeg", ["-y", "-v", "error", "-i", out, "-vf", "scale=1280:720", "-q:v", "3", jpg], {
    cwd: ROOT,
    encoding: "utf8",
  });
  if (r.status !== 0) {
    console.log(r.stdout || "", r.stderr || "");
    process.exit(r.status ?? 1);
  }
  console.log(`cover -> out/cover-1280.jpg`);
}
