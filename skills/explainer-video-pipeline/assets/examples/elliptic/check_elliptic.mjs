// Validate a Jacobi-elliptic kernel stage by stage against scipy 1.17.
// Reference data comes from tools/gen_ellipref.py; run that first if stale.
//   node tools/check_elliptic.mjs [--src=src/viz/elliptic.ts] [--ref=out/ellipref2.json]
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ROOT = path.resolve(import.meta.dirname, "..");
const arg = (name, dflt) => {
  const hit = process.argv.find((a) => a.startsWith(`--${name}=`));
  return hit ? hit.split("=").slice(1).join("=") : dflt;
};
const SRC = path.resolve(ROOT, arg("src", "src/viz/elliptic.ts"));
const REF = path.resolve(ROOT, arg("ref", "out/ellipref2.json"));
const ref = JSON.parse(fs.readFileSync(REF, "utf8"));
const E = await import(pathToFileURL(SRC).href);
console.log(`kernel: ${SRC}\nref:    ${REF}`);

let fails = 0;
const near = (name, got, want, tol) => {
  const d = Math.abs(got - want);
  if (d > tol) {
    console.log(`FAIL  ${name}  got ${got}  want ${want}  (Δ ${d.toExponential(2)} > ${tol})`);
    fails++;
  }
};

// Tolerances: the contract is the drawn curve, i.e. |H| in dB to 1e-6. The
// stages feeding it only need to be far better than what the screen shows.
for (const g of ref.F) {
  for (const p of g.pts) near(`F(${p.phi}|${g.m})`, E.ellipF(p.phi, g.m), p.val, 1e-9);
}
for (const g of ref.J) {
  for (const p of g.pts) {
    const q = E.ellipj(p.u, g.m);
    near(`sn(${p.u}|${g.m})`, q.sn, p.sn, 1e-9);
    near(`cn(${p.u}|${g.m})`, q.cn, p.cn, 1e-9);
    near(`dn(${p.u}|${g.m})`, q.dn, p.dn, 1e-9);
  }
}
for (const d of ref.designs) {
  const mine = E.ellipZpk(d.n, d.rp, d.rs);
  near(`K(m) n=${d.n}`, E.ellipK(d.m), d.Km, 1e-12);
  near(`deg m n=${d.n}`, E.ellipDeg(d.n, d.ck1Sq), d.m, 1e-9);
  near(`gain k n=${d.n}`, mine.k, d.k, 1e-8);
  const myZ = [...new Set(mine.zeros.map((z) => Math.round(Math.abs(z) * 1e12) / 1e12))].sort((a, b) => a - b);
  d.zerosPos.forEach((z, i) => near(`zero ${i} n=${d.n}`, myZ[i], z, 1e-8));
  const myP = [...mine.poles]
    .map((p) => [Math.round(p.re * 1e12) / 1e12, Math.round(p.im * 1e12) / 1e12])
    .sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  d.poles.forEach((p, i) => {
    near(`pole ${i}.re n=${d.n}`, myP[i][0], p[0], 1e-8);
    near(`pole ${i}.im n=${d.n}`, myP[i][1], p[1], 1e-8);
  });
}
for (const r of ref.resp) {
  r.pts.forEach((p, i) => {
    const got = 20 * Math.log10(Math.max(E.ellipMag(p, r.n, r.rp, r.rs), 1e-18));
    near(`|H|@${p} n=${r.n}/${r.rp}/${r.rs}`, got, r.db[i], 1e-6);
  });
}
for (const o of ref.ord) near(`minOrder rp=${o.rp} rs=${o.rs} om=${o.om}`, E.ellipMinOrder(o.rp, o.rs, o.om), o.N, 0);

console.log(fails ? `\n${fails} elliptic checks FAILED` : `\nall ${ref.F.length + ref.J.length + ref.designs.length + ref.resp.length + ref.ord.length} elliptic stages match scipy`);
process.exit(fails ? 1 : 0);
