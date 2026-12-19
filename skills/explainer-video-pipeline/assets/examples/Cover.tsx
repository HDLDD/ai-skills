import React from "react";
import { AbsoluteFill } from "remotion";
import { C, F } from "./theme";
import { FP } from "./filterTheme";
import { bwMag, bwOrder, c1Mag, c1Order, besselMag, chebT, chebEps, mag2db } from "./viz/filters";
import { ellipMag, ellipMinOrder } from "./viz/elliptic";

const W = 1920;
const H = 1080;

/* 封面用同一张指标卡，曲线全部走本片已校核的数学核（不另画示意） */
const AP = 0.5;
const AS = 60;
const WS = 2;
const N_BW = Math.ceil(bwOrder(AP, AS, WS));
const N_C1 = Math.ceil(c1Order(AP, AS, WS));
const N_EL = ellipMinOrder(AP, AS, WS);

const bessel3 = (n: number): number => {
  let lo = 1, hi = 10;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (mag2db(besselMag(mid, n)) > -3) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
};
const EPS_S = 1 / Math.sqrt(Math.pow(10, AS / 10) - 1);
const c2Mag = (x: number, n: number): number => {
  const a = Math.abs(EPS_S * chebT(n, 1 / x));
  return a / Math.sqrt(1 + a * a);
};

const P = { x: 1010, y: 250, w: 780, h: 470, fMin: 0.3, fMax: 4, dbMin: -80 };
const px = (f: number) => P.x + 26 + (Math.log10(f / P.fMin) / Math.log10(P.fMax / P.fMin)) * (P.w - 52);
const py = (db: number) => P.y + 62 + (1 - (db - P.dbMin) / -P.dbMin) * (P.h - 110);
const trace = (fn: (x: number) => number): string => {
  let d = "";
  for (let i = 0; i <= 240; i++) {
    const f = P.fMin * Math.pow(P.fMax / P.fMin, i / 240);
    d += `${i ? "L" : "M"}${px(f).toFixed(1)} ${py(Math.max(P.dbMin - 4, mag2db(fn(f)))).toFixed(1)}`;
  }
  return d;
};

const CURVES = [
  { name: "巴特沃斯", n: N_BW, d: trace((x) => bwMag(x, N_BW)), c: FP.freq, dash: undefined },
  { name: "切比雪夫 I", n: N_C1, d: trace((x) => c1Mag(x, N_C1, AP)), c: FP.on, dash: undefined },
  { name: "切比雪夫 II", n: N_C1, d: trace((x) => c2Mag(x, N_C1)), c: FP.math, dash: "9 7" },
  { name: "椭圆", n: N_EL, d: trace((x) => ellipMag(x, N_EL, AP, AS)), c: FP.warn, dash: "4 6" },
  { name: "贝塞尔", n: 4, d: trace((x) => besselMag(x * bessel3(4), 4)), c: FP.time, dash: undefined },
];

const META = ["63 分钟", "26 场", "5 章", "41 条数值校核"];
/** CJK 字形按 22px、拉丁/数字按 12px 估宽，避免标签文字溢出边框 */
const textW = (s: string): number => s.split("").reduce((a, ch) => a + (ch.charCodeAt(0) > 0x2e80 ? 22 : 12), 0);

export const Cover: React.FC = () => (
  <AbsoluteFill style={{ background: FP.bg, fontFamily: F.sans }}>
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="coverGlow" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor={FP.freq} stopOpacity={0.1} />
          <stop offset="60%" stopColor="#0B0F12" stopOpacity={0} />
        </linearGradient>
      </defs>
      <rect x={0} y={0} width={W} height={H} fill="url(#coverGlow)" />
      {Array.from({ length: 15 }, (_, i) => (
        <line key={`v${i}`} x1={120 * i + 60} y1={0} x2={120 * i + 60} y2={H} stroke={FP.grid} />
      ))}
      {Array.from({ length: 8 }, (_, i) => (
        <line key={`h${i}`} x1={0} y1={130 * i + 60} x2={W} y2={130 * i + 60} stroke={FP.grid} />
      ))}

      {/* 左：片名与中心论点 */}
      <text x={110} y={300} fill={FP.time} fontSize={26} style={{ fontFamily: F.mono, letterSpacing: 3 }}>
        面向初学者 · 一集讲完
      </text>
      <text x={110} y={410} fill={C.ink} fontSize={104} style={{ fontFamily: F.display, fontWeight: 700 }}>
        滤波器设计
      </text>
      <text x={110} y={520} fill={FP.on} fontSize={104} style={{ fontFamily: F.display, fontWeight: 700 }}>
        基础
      </text>
      <text x={110} y={600} fill={C.muted} fontSize={34} style={{ fontFamily: F.sans }}>
        指标 → 阶数 → 拓扑 → 容差，照着走的一条流程
      </text>
      {(() => {
        let cx = 110;
        return META.map((m) => {
          const w = textW(m) + 44;
          const node = (
            <g key={m}>
              <rect x={cx} y={660} width={w} height={54} rx={10} fill={`${FP.num}0C`} stroke={`${FP.num}26`} />
              <text x={cx + w / 2} y={694} fill={FP.num} fontSize={22} textAnchor="middle" style={{ fontFamily: F.mono }}>
                {m}
              </text>
            </g>
          );
          cx += w + 20;
          return node;
        });
      })()}

      {/* 右：同一张指标卡上的五种逼近（现算） */}
      <rect x={P.x} y={P.y} width={P.w} height={P.h} rx={16} fill={`${FP.num}06`} stroke={`${FP.num}1E`} />
      <text x={P.x + 26} y={P.y + 40} fill={C.ink} fontSize={24} style={{ fontFamily: F.sans }}>
        同一张指标卡：通带 {AP} dB · 阻带 {AS} dB @ 2×
      </text>
      <line x1={px(P.fMin)} y1={py(0)} x2={px(P.fMax)} y2={py(0)} stroke={`${C.faint}`} />
      <line x1={px(P.fMin)} y1={py(P.dbMin)} x2={px(P.fMax)} y2={py(P.dbMin)} stroke={`${C.faint}`} />
      <line x1={px(1)} y1={py(0)} x2={px(1)} y2={py(P.dbMin)} stroke={`${FP.on}55`} strokeDasharray="3 5" />
      <line x1={px(P.fMin)} y1={py(-AS)} x2={px(P.fMax)} y2={py(-AS)} stroke={FP.ok} strokeDasharray="6 6" />
      <text x={px(P.fMax) - 4} y={py(-AS) - 12} fill={FP.ok} fontSize={20} textAnchor="end" style={{ fontFamily: F.mono }}>
        −{AS} dB
      </text>
      <text x={px(1)} y={py(P.dbMin) + 26} fill={FP.on} fontSize={19} textAnchor="middle" style={{ fontFamily: F.mono }}>
        ωc
      </text>
      {[0.5, 2].map((f) => (
        <text key={`t${f}`} x={px(f)} y={py(P.dbMin) + 26} fill={C.faint} fontSize={17} textAnchor="middle" style={{ fontFamily: F.mono }}>
          {`${f}×`}
        </text>
      ))}
      {CURVES.map((c) => (
        <path key={c.name} d={c.d} fill="none" stroke={c.c} strokeWidth={3.4} strokeDasharray={c.dash} />
      ))}
      {CURVES.map((c, i) => (
        <g key={`lg${c.name}`}>
          <line x1={P.x + i * 156} y1={P.y + P.h + 42} x2={P.x + 30 + i * 156} y2={P.y + P.h + 42} stroke={c.c} strokeWidth={3.4} strokeDasharray={c.dash} />
          <text x={P.x + 38 + i * 156} y={P.y + P.h + 48} fill={C.muted} fontSize={20} style={{ fontFamily: F.sans }}>
            {`${c.name} ${c.n}`}
          </text>
        </g>
      ))}

      <text x={110} y={980} fill={C.faint} fontSize={22} style={{ fontFamily: F.mono }}>
        屏上每个数字都由 src/viz 的数学核现算，tools/check_math.mjs 逐条断言
      </text>
    </svg>
  </AbsoluteFill>
);
