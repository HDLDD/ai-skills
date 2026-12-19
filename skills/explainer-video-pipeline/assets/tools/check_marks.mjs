// QA: every m("phrase") in a scene must match a real caption chunk.
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const script = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "script.json"), "utf8"));
const ids = script.scenes.map((s) => s.id);

const dir = path.join(ROOT, "src", "scenes");
let missing = 0;
let checked = 0;

for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".tsx"))) {
  const lead = f.match(/^([A-Za-z]\d*)/);
  if (!lead) continue;
  const id = lead[1].toLowerCase();
  const sceneIdx = ids.indexOf(id);
  if (sceneIdx < 0) {
    console.log(`?? ${f}: no scene with id '${id}'`);
    continue;
  }
  const scene = tl.scenes[sceneIdx];
  const text = scene.captions.map((c) => c.text).join("|");
  const src = fs.readFileSync(path.join(dir, f), "utf8");
  const phrases = [...src.matchAll(/\bm\(\s*"([^"]+)"/g)].map((m) => m[1]);
  const bad = phrases.filter((p) => !text.includes(p));
  checked += phrases.length;
  if (bad.length) {
    missing += bad.length;
    console.log(`${f} (${id}, ${scene.captions.length} chunks, ${scene.audioDuration.toFixed(0)}s)`);
    for (const b of bad) console.log(`   MISSING  "${b}"`);
  }
}
console.log(`\n${checked} marks checked, ${missing} unresolved`);
