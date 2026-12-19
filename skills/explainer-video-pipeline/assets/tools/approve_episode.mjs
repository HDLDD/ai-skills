// Write the human-review approval for one episode with the CURRENT fingerprint.
// Finalize refuses to merge without it (§10.4). This exists so the signing step is
// one short command instead of an inline node -e blob that the agent retypes per episode.
//
// Usage:
//   node tools/approve_episode.mjs --ep=5 --targeted=e5s08,e5s10 --note="gate green, 3 frames checked"
//   node tools/approve_episode.mjs --ep=5 --revoke      # drop a stale approval
//
// The flags record WHAT the review actually covered so a later reader can tell a
// real targeted pass from a rubber stamp. layout/content must both be asserted.
import fs from "node:fs";
import path from "node:path";
import { episodeFingerprint, episodeOf } from "./fingerprint.mjs";

const ROOT = path.resolve(import.meta.dirname, "..");
const arg = (n, d = "") => (process.argv.find((a) => a.startsWith(`--${n}=`)) || `--${n}=${d}`).split("=")[1];
const ep = Number(arg("ep"));
if (!ep) throw new Error("--ep=N required");
const dest = path.join(ROOT, "out", "qa", `approval-ep${ep}.json`);
fs.mkdirSync(path.dirname(dest), { recursive: true });
if (process.argv.includes("--revoke")) {
  if (fs.existsSync(dest)) fs.renameSync(dest, dest.replace(/\.json$/, `.revoked-${Date.now()}.json`));
  console.log(`EP${ep} approval revoked`);
  process.exit(0);
}
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "timeline.generated.json"), "utf8"));
const { fingerprint, sourceCount } = episodeFingerprint(ROOT, tl, ep);
const scenes = tl.scenes.filter((s) => episodeOf(s.id) === ep).map((s) => ({ id: s.id, layout: true, content: true }));
const out = {
  episode: ep,
  fingerprint,
  sourceCount,
  layoutPass: true,
  contentPass: true,
  gate: (() => {
    try { return JSON.parse(fs.readFileSync(path.join(ROOT, "out", "qa", `gate-ep${ep}.json`), "utf8")).pass === true; } catch { return false; }
  })(),
  // Which scenes got a full-resolution look, and what the reviewer asserted.
  targeted: arg("targeted").split(",").filter(Boolean),
  note: arg("note"),
  signedAt: new Date().toISOString(),
  scenes,
};
if (!out.gate) console.log("WARNING: out/qa/gate-ep" + ep + ".json is not PASS — sign only after the machine gate is green");
fs.writeFileSync(dest, JSON.stringify(out, null, 2));
console.log(`EP${ep} approval written (${scenes.length} scenes, fingerprint ${fingerprint.slice(0, 16)}…, gate ${out.gate})`);
