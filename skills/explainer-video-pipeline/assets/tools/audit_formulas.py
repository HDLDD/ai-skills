# -*- coding: utf-8 -*-
"""Independent theoretical audit of the on-screen formulas (does NOT reuse the TS kernel).

1) Sallen-Key, exactly as drawn in F20: R-R series; C1 from the mid node to OUTPUT;
   C2 from the + input to GND; unity-gain follower. Solve the node equations, then read
   w0 from "phase = -90 deg" and Q from |H(w0)| -- exact for a 2nd-order lowpass with
   unit DC gain. Compare with skF0 / skQ.
2) Passive twin-T (T: R,R + C to gnd; pi: 2C,2C + R/2 to gnd): null frequency and the
   half-power bandwidth -> Q. Compare with twinTF0 / twinTQ(0).
3) LC ladder built from the prototype g-values shown on screen: cascade ABCD with
   Rs = RL = 1 and compare the whole curve against the Butterworth magnitude.
4) Step-response overshoot of a 2nd-order section vs the exp(-pi z / sqrt(1-z^2)) law.

Run: python tools/audit_formulas.py
"""
import math

import numpy as np

TWO_PI = 2 * math.pi
fails = []
checks = 0


def report(name, got, want, tol, unit="", absolute=False):
    global checks
    checks += 1
    ok = abs(got - want) <= (tol if absolute else abs(want) * tol + 1e-12)
    print("%-44s got %12.6f  want %12.6f %s  %s" % (name, got, want, unit, "PASS" if ok else "FAIL"))
    if not ok:
        fails.append(name)


# ------------------------------------------------------------------ 1) Sallen-Key
def sk_H(R, C1, C2, s):
    """Stacked 2x2 node solve: unknowns (Va, Vb), Vout = Vb."""
    n = len(s)
    A = np.zeros((n, 2, 2), dtype=complex)
    b = np.zeros((n, 2), dtype=complex)
    A[:, 0, 0] = 2 / R + s * C1
    A[:, 0, 1] = -1 / R - s * C1
    b[:, 0] = 1 / R
    A[:, 1, 0] = 1 / R
    A[:, 1, 1] = -1 / R - s * C2
    return np.linalg.solve(A, b[:, :, None])[:, 1, 0]


R = 1 / (TWO_PI * 1000 * math.sqrt(22e-9 * 10e-9))  # the film's skR(1k, 22n, 10n)
C1, C2 = 22e-9, 10e-9
w = np.geomspace(2 * np.pi * 100, 2 * np.pi * 1e5, 20001)
H = sk_H(R, C1, C2, 1j * w)
ph = np.unwrap(np.angle(H))
k = np.argmin(np.abs(ph + math.pi / 2))
lo, hi = w[max(k - 2, 0)], w[min(k + 2, len(w) - 1)]
for _ in range(80):
    mid = math.sqrt(lo * hi)
    sgn = np.angle(sk_H(R, C1, C2, 1j * np.array([mid])))[0] + math.pi / 2
    if sgn > 0:
        lo = mid
    else:
        hi = mid
w0_num = math.sqrt(lo * hi)
Q_num = abs(sk_H(R, C1, C2, 1j * np.array([w0_num])))[0]
report("SK f0 (节点分析 vs skF0)", w0_num / TWO_PI, 1 / (TWO_PI * R * math.sqrt(C1 * C2)), 1e-5, "Hz")
report("SK Q  (节点分析 vs skQ)", Q_num, 0.5 * math.sqrt(C1 / C2), 5e-4)
report("SK 直流增益 = 1", abs(sk_H(R, C1, C2, 1j * np.array([1.0])))[0], 1.0, 1e-5)

# --------------------------------------------------------------------- 2) twin-T
def tt_H(Rv, Cv, s):
    n = len(s)
    g, y2C, yC, gh = 1 / Rv, s * 2 * Cv, s * Cv, 2 / Rv  # T: R,R + 并2C ; pi: C,C + 并R/2
    A = np.zeros((n, 3, 3), dtype=complex)
    b = np.zeros((n, 3), dtype=complex)
    Z = np.zeros(n)
    A[:, 0] = np.stack([2 * g + y2C, Z, np.full(n, -g)], axis=1)
    A[:, 1] = np.stack([Z, 2 * yC + gh, np.full(n, -yC)], axis=1)
    A[:, 2] = np.stack([np.full(n, -g), -yC, g + yC], axis=1)
    b[:, 0] = np.full(n, g)
    b[:, 1] = yC
    return np.linalg.solve(A, b[:, :, None])[:, 2, 0]


Rt, Ct = 1e4, 1e-9
wt = np.geomspace(2 * np.pi * 1e2, 2 * np.pi * 2e6, 60001)
mag = np.abs(tt_H(Rt, Ct, 1j * wt))
i0 = np.argmin(mag)
w_null = wt[i0]
report("双T 陷波频率 vs 1/(2πRC)", w_null / TWO_PI, 1 / (TWO_PI * Rt * Ct), 5e-3, "Hz")
half = 1 / math.sqrt(2)
lo = i0
while lo > 0 and mag[lo] < half:
    lo -= 1
hi = i0
while hi < len(mag) - 1 and mag[hi] < half:
    hi += 1
report("双T 固有 Q（半功率带宽法）", (w_null / TWO_PI) / ((wt[hi] - wt[lo]) / TWO_PI), 0.25, 0.10)

# ------------------------------------------------------------------ 3) LC ladder
# 与 SCRIPT.md §4.2 那张表一致（表值取自 g_k = 2 sin((2k-1)pi/2n)，四阶行另与教材对照）
G = {n: [round(2 * math.sin((2 * k - 1) * math.pi / (2 * n)), 4) for k in range(1, n + 1)]
     for n in (1, 2, 3, 4, 5)}
wl = np.geomspace(0.05, 20, 20001)
s = 1j * wl
for n, g in G.items():
    M = np.zeros((len(s), 2, 2), dtype=complex)
    M[:, 0, 0] = 1
    M[:, 1, 1] = 1
    for k2, gv in enumerate(g):
        E = np.zeros((len(s), 2, 2), dtype=complex)
        E[:, 0, 0] = 1
        E[:, 1, 1] = 1
        if k2 % 2 == 0:
            E[:, 1, 0] = s * gv
        else:
            E[:, 0, 1] = s * gv
        M = M @ E
    Rs = RL = 1.0
    Hl = RL / (M[:, 0, 0] * RL + M[:, 0, 1] + Rs * (M[:, 1, 0] * RL + M[:, 1, 1]))
    ref = 0.5 / np.sqrt(1 + wl ** (2 * n))
    report("LC 梯形 g 表 vs 巴特沃斯 n=%d" % n,
           float(np.max(np.abs(20 * np.log10(np.abs(Hl)) - 20 * np.log10(ref)))), 0.0, 0.01,
           "dB 峰值偏差", absolute=True)

# ------------------------------------------------------------------ 4) overshoot
for Q in (0.51, 0.707, 1.0, 2.56):
    z = 1 / (2 * Q)
    t = np.linspace(0, 80, 800001)
    x = v = 0.0
    h = t[1] - t[0]
    peak = 0.0
    for _ in range(1, len(t)):
        v += ((1.0 - x) - 2 * z * v) * h
        x += v * h
        if x > peak:
            peak = x
    meas = (peak - 1.0) * 100
    pred = 0.0 if z >= 1 else math.exp(-math.pi * z / math.sqrt(1 - z * z)) * 100
    report("阶跃过冲 Q=%.3f（积分 vs 公式）" % Q, meas, pred, 0.02, "%")

print("\nAUDIT: %d checks, %d failed" % (checks, len(fails)))
for f in fails:
    print("  FAILED:", f)
