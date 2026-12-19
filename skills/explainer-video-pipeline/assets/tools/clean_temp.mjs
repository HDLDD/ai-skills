// Remove Remotion webpack bundles left in %TEMP% after renders (~618 MB each).
// Age-filtered so a parallel render's fresh bundle is never touched.
//   node tools/clean_temp.mjs            # older than 120 min
//   node tools/clean_temp.mjs --minutes=0
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const arg = (n, d) => {
  const hit = process.argv.find((a) => a.startsWith(`--${n}=`));
  return hit ? Number(hit.split("=")[1]) : d;
};
const maxAge = arg("minutes", 120) * 60 * 1000;
const now = Date.now();
let freed = 0;
let removed = 0;

for (const name of fs.readdirSync(os.tmpdir())) {
  if (!/^remotion-(webpack-bundle|v[\d.]+-assets)/.test(name)) continue;
  const dir = path.join(os.tmpdir(), name);
  let st;
  try {
    st = fs.statSync(dir);
  } catch {
    continue;
  }
  if (!st.isDirectory() || now - st.mtimeMs < maxAge) continue;
  let size = 0;
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p);
      else {
        try {
          size += fs.statSync(p).size;
        } catch {}
      }
    }
  };
  try {
    walk(dir);
    fs.rmSync(dir, { recursive: true, force: true });
    removed++;
    freed += size;
  } catch {}
}
console.log(`removed ${removed} remotion temp dir(s), freed ${(freed / 1e6).toFixed(0)} MB`);
