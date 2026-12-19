# -*- coding: utf-8 -*-
"""Generate the scipy reference used by tools/check_elliptic.mjs.

Run:  python tools/gen_ellipref.py     (needs scipy >= 1.10)
Writes out/ellipref2.json.
"""
import json
import math
import os

import numpy as np
from scipy.special import ellipj, ellipk, ellipkinc
from scipy.signal import _filter_design as fd
from scipy.signal import ellip, ellipord, freqs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MS = [0.05, 0.316812567363, 0.7, 0.93, 0.9962]
PHIS = [0.05, 0.2, 0.5, 0.9, 1.3, math.pi / 2 - 1e-4]

ref = {"F": [], "J": [], "designs": [], "resp": [], "ord": []}

for m in MS:
    ref["F"].append({"m": m, "pts": [{"phi": p, "val": float(ellipkinc(p, m))} for p in PHIS]})
    K = float(ellipk(m))
    us = [0.02, 0.1, 0.35, 0.8, 1.2, K * 0.999]
    rows = []
    for u in us:
        s, c, d, _ = ellipj(u, m)
        rows.append({"u": float(u), "sn": float(s), "cn": float(c), "dn": float(d)})
    ref["J"].append({"m": m, "pts": rows})

SPECS = [(5, 0.5, 60), (4, 0.5, 60), (6, 0.5, 60), (7, 1.0, 50), (8, 3.0, 80), (3, 0.5, 60), (2, 1.0, 40)]
for n, rp, rs in SPECS:
    eps_sq = 10 ** (rp / 10) - 1
    ck1_sq = eps_sq / (10 ** (rs / 10) - 1)
    m = float(fd._ellipdeg(n, ck1_sq))
    z, p, k = fd.ellipap(n, rp, rs)
    zp = sorted({round(float(abs(zz.imag)), 12) for zz in z})
    pl = sorted([[round(float(x.real), 12), round(float(x.imag), 12)] for x in p])
    ref["designs"].append({
        "n": n, "rp": rp, "rs": rs, "m": m, "Km": float(ellipk(m)),
        "ck1Sq": float(ck1_sq), "k": float(k), "zerosPos": zp, "poles": pl,
    })

XS = [0.02, 0.15, 0.4, 0.62, 0.8, 0.95, 1.0, 1.2, 1.6, 2.0, 2.7, 5.0, 17.0]
for n, rp, rs in SPECS:
    b, a = ellip(n, rp, rs, 1.0, analog=True, output="ba")
    H = freqs(b, a, np.array(XS))[1]
    ref["resp"].append({
        "n": n, "rp": rp, "rs": rs, "pts": XS,
        "db": [round(float(20 * math.log10(abs(h))), 9) for h in H],
    })

for rp, rs, om in [(0.5, 60, 2), (1.0, 50, 1.5), (3.0, 80, 3), (0.5, 60, 10), (0.5, 60, 4), (2, 70, 1.2)]:
    N, _ = ellipord(1.0, om, rp, rs, analog=True)
    ref["ord"].append({"rp": rp, "rs": rs, "om": om, "N": int(N)})

out = os.path.join(ROOT, "out", "ellipref2.json")
json.dump(ref, open(out, "w"), indent=1)
print("wrote %s: %d designs, %d responses, %d orders" % (out, len(ref["designs"]), len(ref["resp"]), len(ref["ord"])))
