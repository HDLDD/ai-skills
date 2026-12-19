// Episode-scoped source fingerprint shared by render and finalize gates.
// Later episodes may change without invalidating an approved earlier episode.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

export const episodeOf = (id) => Number(/^e(\d+)s/.exec(id)?.[1]);

export function episodeFingerprint(ROOT, timeline, episode) {
  const scenes = timeline.scenes.map((s, i) => ({ s, i }));
  const selected = scenes.filter(({ s }) => episodeOf(s.id) === episode);
  if (!selected.length) throw new Error(`no scenes for EP${episode}`);
  const last = selected.at(-1).i;
  const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
  const rel = (f) => path.relative(ROOT, f).replaceAll("\\", "/");
  const files = [
    ...walk(path.join(ROOT, "src"))
      .filter((f) => /\.(ts|tsx)$/.test(f) && !rel(f).startsWith("src/scenes/")),
    ...selected.map(({ s }) => path.join(ROOT, "src", "scenes", `E${s.id.slice(1).split("-")[0]}.tsx`)),
    ...["package.json", "package-lock.json", "remotion.config.ts", "tsconfig.json"]
      .map((x) => path.join(ROOT, x)).filter(fs.existsSync),
    ...walk(path.join(ROOT, "public"))
      .filter((f) => /\.(png|jpg|svg)$/.test(f) || (rel(f).startsWith("public/voiceover/") && episodeOf(path.basename(f)) === episode)),
  ].sort();
  const fp = crypto.createHash("sha256");
  fp.update(`episode:${episode}\0`);
  for (const f of files) {
    fp.update(rel(f)).update("\0").update(crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex")).update("\0");
  }
  // Global frame offsets depend on every preceding scene's rounded duration.
  // Hash the relevant prefix, not the whole file: later episodes cannot stale EP1.
  const prefix = timeline.scenes.slice(0, last + 1).map(({ id, lead, audioDuration, tail, captions }) =>
    ({ id, lead, audioDuration, tail, captions }));
  fp.update("timeline-prefix\0").update(JSON.stringify(prefix)).update("\0");
  return { fingerprint: fp.digest("hex"), sourceCount: files.length + 1 };
}

/** Per-scene render identity. A coordinate fix in one scene must not force the
 * entire episode to render again. Shared components, imported scene helpers,
 * assets and the relevant timeline prefix still invalidate dependent clips. */
export function sceneFingerprint(ROOT, timeline, index) {
  const scene = timeline.scenes[index];
  if (!scene) throw new Error(`no scene at index ${index}`);
  const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
  const rel = (f) => path.relative(ROOT, f).replaceAll("\\", "/");
  const sceneFiles = new Set();
  const addScene = (file) => {
    if (sceneFiles.has(file)) return;
    sceneFiles.add(file);
    const src = fs.readFileSync(file, "utf8");
    for (const m of src.matchAll(/\bfrom\s+["']\.\/(E\d+s\d+)["']/g)) {
      const dep = path.join(path.dirname(file), `${m[1]}.tsx`);
      if (fs.existsSync(dep)) addScene(dep);
    }
  };
  addScene(path.join(ROOT, "src", "scenes", `E${scene.id.slice(1).split("-")[0]}.tsx`));
  // Relay clip i contains the first 18 frames of scene i+1 (the incoming half
  // of the dissolve). Its render identity therefore depends on both scenes.
  const next = timeline.scenes[index + 1];
  if (next) addScene(path.join(ROOT, "src", "scenes", `E${next.id.slice(1).split("-")[0]}.tsx`));
  const files = [
    ...walk(path.join(ROOT, "src"))
      .filter((f) => /\.(ts|tsx)$/.test(f) && !rel(f).startsWith("src/scenes/")),
    ...sceneFiles,
    ...["package.json", "package-lock.json", "remotion.config.ts", "tsconfig.json"]
      .map((x) => path.join(ROOT, x)).filter(fs.existsSync),
    ...walk(path.join(ROOT, "public"))
      .filter((f) => /\.(png|jpg|svg)$/.test(f) || (rel(f).startsWith("public/voiceover/") && path.basename(f) === `${scene.id}.mp3`)),
  ].sort();
  const fp = crypto.createHash("sha256");
  fp.update(`scene:${scene.id}\0`);
  for (const f of files) {
    fp.update(rel(f)).update("\0").update(crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex")).update("\0");
  }
  const prefixEnd = next ? index + 2 : index + 1;
  const prefix = timeline.scenes.slice(0, prefixEnd).map(({ id, lead, audioDuration, tail, captions }) =>
    ({ id, lead, audioDuration, tail, captions }));
  fp.update("timeline-prefix\0").update(JSON.stringify(prefix)).update("\0");
  return { fingerprint: fp.digest("hex"), sourceCount: files.length + 1 };
}
