# -*- coding: utf-8 -*-
"""QA 门:逐段 时长契约/分辨率/帧率 + 几何审计(安全框 + 下沿 150px 字幕带)+
黑底纯度 + 动感(相邻采样帧变化像素占比,线稿适用)。
卡片段为静帧,跳过动感检查。输出 out/audit_report.json,全 PASS 才允许合成。
直接运行,勿用管道截断退出码。"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SEG = ROOT / "out" / "seg"
TMP = ROOT / "out" / "audit_frames"
W, H = 1920, 1080
SAFE = (96, 120, W - 96, H - 150)  # 左右96 / 顶120(标题区0-110) / 底150(字幕区)


def grab(seg, t, name):
    f = TMP / f"{seg}_{name}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i",
                    str(SEG / f"{seg}.mp4"), "-frames:v", "1", "-y", str(f)],
                   cwd=ROOT, capture_output=True)
    return Image.open(f).convert("RGB")


def bbox(im):
    g = np.asarray(im.convert("L"), dtype=np.uint8)
    ys, xs = np.where(g > 40)
    if len(xs) == 0:
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def corner_max(im):
    g = np.asarray(im.convert("L"), dtype=float)
    return max(c.mean() for c in (g[:24, :24], g[:24, -24:],
                                  g[-24:, :24], g[-24:, -24:]))


def main():
    cfg = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    TMP.mkdir(parents=True, exist_ok=True)
    checks_all, details = {}, {}
    for seg in cfg["segments"]:
        sid = seg["id"]
        T = json.loads((ROOT / "assets" / "timing" / f"{sid}.json")
                       .read_text(encoding="utf-8"))
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate:format=duration",
             "-of", "json", str(SEG / f"{sid}.mp4")],
            capture_output=True, text=True, cwd=ROOT)
        d = json.loads(r.stdout)
        st = d["streams"][0]
        num, den = st["r_frame_rate"].split("/")
        fps = float(num) / float(den)
        dur = float(d["format"]["duration"])

        narr = T["narr_dur"]
        ts = [T["lead"] + narr * 0.45, T["lead"] + narr * 0.9, dur - 0.3]
        imgs = [grab(sid, t, f"f{i}") for i, t in enumerate(ts)]
        geom, cmax = True, 0.0
        for im in imgs:
            b = bbox(im)
            cmax = max(cmax, corner_max(im))
            if b is None:
                geom = False
                continue
            geom &= (b[0] >= SAFE[0] and b[1] >= SAFE[1]
                     and b[2] < SAFE[2] and b[3] < SAFE[3])
        n_s = 8
        ts_m = [T["lead"] + (dur - 0.4 - T["lead"]) * i / (n_s - 1)
                for i in range(n_s)]
        frames = [np.asarray(grab(sid, t, f"m{i}").convert("L"),
                             dtype=np.int16) for i, t in enumerate(ts_m)]
        ratios = [float(np.mean(np.abs(frames[i + 1] - frames[i]) > 25))
                  for i in range(n_s - 1)]
        motion = max(ratios)

        c = {
            "res": (st["width"], st["height"]) == (W, H),
            "fps30": abs(fps - 30) < 0.01,
            "dur": abs(dur - T["total"]) <= 0.25,
            "geom": bool(geom),
            "black": cmax < 8.0,
            "motion": bool(motion > 0.0015) if seg["kind"] == "manim" else True,
            # 阈值依据:真静态渲染 ≈ 0.000x(ffmpeg 精确抽帧),极简场景 ~0.002-0.004,
            # 正常内容 0.008-0.04(DSP 实测)。0.0015 对噪底保有 3 倍以上余量。
        }
        checks_all[sid] = c
        details[sid] = {"dur": round(dur, 3), "planned": T["total"],
                        "corner": round(cmax, 2),
                        "motion": round(float(motion), 4)}
        print(f"{sid}: {c} {details[sid]}")
    report = {"checks": checks_all, "details": details,
              "PASS": all(all(c.values()) for c in checks_all.values())}
    (ROOT / "out" / "audit_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("PASS" if report["PASS"] else "FAIL")
    sys.exit(0 if report["PASS"] else 1)


if __name__ == "__main__":
    main()
