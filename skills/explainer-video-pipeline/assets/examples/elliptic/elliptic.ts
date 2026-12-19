/**
 * Jacobi-elliptic kernel for Cauer (elliptic) filters — real arguments only.
 *
 * Follows the algorithm scipy's `ellipap` uses (Lutovac/Tosic/Evans ch. 5 and
 * 12, Orfanidis ECE521 notes). Every stage is asserted against scipy 1.17 in
 * tools/check_math.mjs, so curves drawn from it are the response of a real
 * elliptic filter instead of a sketch.
 *
 * Convention: parameter m = k^2, analog prototype with passband edge at 1.
 */

interface C {
  re: number;
  im: number;
}
const cmul = (a: C, b: C): C => ({ re: a.re * b.re - a.im * b.im, im: a.re * b.im + a.im * b.re });
const cabs = (a: C): number => Math.hypot(a.re, a.im);

/** Gauss-Legendre nodes/weights on [-1,1] (roots of P_n by Newton). */
const glRule = (n: number): { x: number[]; w: number[] } => {
  const x: number[] = [], w: number[] = [];
  for (let i = 1; i <= n; i++) {
    let t = Math.cos((Math.PI * (i - 0.25)) / (n + 0.5));
    let p = 0;
    for (let k = 0; k < 40; k++) {
      let p0 = 1, p1 = t;
      for (let j = 2; j <= n; j++) {
        const p2 = ((2 * j - 1) * t * p1 - (j - 1) * p0) / j;
        p0 = p1;
        p1 = p2;
      }
      p = p1;
      const dp = (n * (t * p1 - p0)) / (t * t - 1);
      const d = p / dp;
      t -= d;
      if (Math.abs(d) < 1e-16) break;
    }
    let p0 = 1, p1 = t;
    for (let j = 2; j <= n; j++) {
      const p2 = ((2 * j - 1) * t * p1 - (j - 1) * p0) / j;
      p0 = p1;
      p1 = p2;
    }
    const dp = (n * (t * p1 - p0)) / (t * t - 1);
    x.push(t);
    w.push(2 / ((1 - t * t) * dp * dp));
  }
  return { x, w };
};
const GL = glRule(10);

/**
 * F(phi | m) = integral_0^phi dtheta / sqrt(1 - m sin^2 theta),
 * by composite Gauss-Legendre (10 panels x 10 nodes).
 */
export const ellipF = (phi: number, m: number): number => {
  if (phi === 0) return 0;
  const panels = 24;
  const half = phi / panels / 2;
  let sum = 0;
  for (let p = 0; p < panels; p++) {
    const mid = (p + 0.5) * (phi / panels);
    for (let q = 0; q < GL.x.length; q++) {
      const th = mid + half * GL.x[q];
      const s = Math.sin(th);
      sum += GL.w[q] / Math.sqrt(Math.max(1e-300, 1 - m * s * s));
    }
  }
  return sum * half;
};

/** Complete elliptic integral of the first kind K(m), via AGM. */
export const ellipK = (m: number): number => {
  let a = 1, b = Math.sqrt(Math.max(0, 1 - m));
  for (let i = 0; i < 60; i++) {
    const na = (a + b) / 2;
    b = Math.sqrt(a * b);
    a = na;
    if (Math.abs(a - b) < 1e-16 * a) break;
  }
  return Math.PI / (2 * a);
};

export interface Jacobi {
  sn: number;
  cn: number;
  dn: number;
}

/**
 * Jacobi sn/cn/dn for 0 <= u <= K(m) — the only range this module asks for.
 * Inverts u = F(phi | m) by Newton, then sn = sin(phi).
 */
export const ellipj = (u: number, m: number): Jacobi => {
  const mm = m <= 0 ? 0 : m >= 1 ? 1 - 1e-15 : m;
  let phi = (u / ellipK(mm)) * (Math.PI / 2);
  for (let i = 0; i < 16; i++) {
    const s = Math.sin(phi);
    const err = ellipF(phi, mm) - u;
    phi -= err * Math.sqrt(Math.max(1e-300, 1 - mm * s * s));
    if (Math.abs(err) < 1e-13) break;
  }
  const sn = Math.sin(phi);
  return { sn, cn: Math.cos(phi), dn: Math.sqrt(Math.max(0, 1 - mm * sn * sn)) };
};

/** Solve the degree equation n*K(m)/K'(m) = K(m1')/K(m1) for m, by nomes. */
export const ellipDeg = (n: number, m1: number): number => {
  const q = Math.exp(-Math.PI * (ellipK(1 - m1) / ellipK(m1)) / n);
  let num = 0, den = 1;
  for (let i = 0; i <= 60; i++) num += Math.pow(q, i * (i + 1));
  for (let i = 1; i <= 60; i++) den += 2 * Math.pow(q, i * i);
  return 16 * q * Math.pow(num / den, 4);
};

export interface EllipDesign {
  /** transmission-zero frequencies on the j omega axis */
  zeros: number[];
  poles: C[];
  k: number;
}

const cache = new Map<string, EllipDesign>();

/** Analog elliptic prototype: passband edge 1, rp dB ripple, rs dB down in the stopband. */
export const ellipZpk = (n: number, rp: number, rs: number): EllipDesign => {
  const key = `${n}|${rp}|${rs}`;
  const hit = cache.get(key);
  if (hit) return hit;

  const epsSq = Math.pow(10, rp / 10) - 1;
  const ck1Sq = epsSq / (Math.pow(10, rs / 10) - 1);
  const m = ellipDeg(n, ck1Sq);
  const capK = ellipK(m);

  const zeros: number[] = [];
  const sn: number[] = [], cn: number[] = [], dn: number[] = [];
  for (let j = 1 - (n % 2); j < n; j += 2) {
    const v = ellipj((j * capK) / n, m);
    sn.push(v.sn);
    cn.push(v.cn);
    dn.push(v.dn);
    if (Math.abs(v.sn) > 1e-14) zeros.push(1 / (Math.sqrt(m) * v.sn));
  }

  // arc_jac_sc(1/eps | complementary modulus) = F(atan(1/eps) | 1 - ck1Sq)
  const r = ellipF(Math.atan(1 / Math.sqrt(epsSq)), 1 - ck1Sq);
  const v0 = (capK * r) / (n * ellipK(ck1Sq));
  const { sn: sv, cn: cv, dn: dv } = ellipj(v0, 1 - m);

  const poles: C[] = [];
  for (let i = 0; i < sn.length; i++) {
    const den = 1 - Math.pow(dn[i] * sv, 2);
    const re = -(cn[i] * dn[i] * sv * cv) / den;
    const im = -(sn[i] * dv) / den;
    poles.push({ re, im });
    if (n % 2 === 1 && Math.abs(im) <= 1e-14 * Math.hypot(re, im)) continue;
    poles.push({ re, im: -im });
  }

  let numP: C = { re: 1, im: 0 }, numZ = 1;
  for (const p of poles) numP = cmul(numP, { re: -p.re, im: -p.im });
  for (const z of zeros) numZ *= z * z; // each +/-jz pair contributes z^2
  let k = numP.re / numZ;
  if (n % 2 === 0) k /= Math.sqrt(1 + epsSq);

  const out = { zeros, poles, k };
  cache.set(key, out);
  return out;
};

/** |H(jx)| of the elliptic prototype at normalized frequency x. */
export const ellipMag = (x: number, n: number, rp: number, rs: number): number => {
  const { zeros, poles, k } = ellipZpk(n, rp, rs);
  let num = 1;
  for (const z of zeros) num *= z * z - x * x;
  let den: C = { re: 1, im: 0 };
  for (const p of poles) den = cmul(den, { re: -p.re, im: x - p.im });
  return (Math.abs(k) * Math.abs(num)) / cabs(den);
};

const db = (v: number): number => 20 * Math.log10(Math.max(v, 1e-18));

/** True when the design holds rp over 0..1 and rs for every x >= omegaS. */
export const ellipMeets = (n: number, rp: number, rs: number, omegaS: number): boolean => {
  let worst = -Infinity;
  for (let i = 0; i <= 3000; i++) {
    const x = omegaS * Math.pow(1e4, i / 3000);
    worst = Math.max(worst, db(ellipMag(x, n, rp, rs)));
  }
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i <= 1500; i++) {
    const v = db(ellipMag(i / 1500, n, rp, rs));
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  return worst <= -rs + 1e-4 && hi <= 1e-9 && lo >= -rp - 1e-4;
};

/** Minimum order meeting rp/rs with the stopband starting at omegaS. */
export const ellipMinOrder = (rp: number, rs: number, omegaS: number): number => {
  for (let n = 1; n <= 24; n++) if (ellipMeets(n, rp, rs, omegaS)) return n;
  return 24;
};
