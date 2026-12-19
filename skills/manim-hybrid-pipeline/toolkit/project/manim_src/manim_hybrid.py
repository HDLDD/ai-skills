# -*- coding: utf-8 -*-
"""Manim 混合管线基础库:场景基类(时长契约 + 版面自检)、节拍器、通用助手。
契约与坑清单见 skill 的 SKILL.md。

场景文件开头必须:
    import sys; from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from manim_hybrid import *      # manim CLI 不会把场景目录加进 sys.path

颜色语义合同(默认值,可按工程覆盖):连续包络/模拟/输入=青,离散序列/样本=绿,
频谱/强调/结果=琥珀,系统/算子(h、T、Σ、z)/相位/复数域=紫,辅助=灰。
公式解剖配色:MathTex 多段染色,每段用它所指对象的颜色,公式与图同色可读(EP1 实践)。"""
import json
from pathlib import Path

import numpy as np
from manim import *

CYAN, GREEN = "#22D3EE", "#34D399"
AMBER, PURPLE, DIM = "#F5A623", "#A78BFA", "#7C8FA6"
SAFE_X = (-6.40, 6.40)   # 96px 侧边距
SAFE_Y = (-3.0, 3.10)    # 三分区:标题区 0-110px / 内容区 110-950px / 字幕区 ≥950px

FONT_CN = "Microsoft YaHei"


def cn(text, size=30, color=WHITE):
    """中文术语标注:屏幕名词一律中文(用户既定),用 Pango Text + 雅黑。
    MathTex 只放数学符号;禁 \text{英文} 当术语标签。"""
    return Text(text, font=FONT_CN, font_size=size, color=color)


def load_timing(sid, timing_dir=None):
    d = timing_dir or (Path(__file__).resolve().parent.parent
                       / "assets" / "timing")
    f = d / f"{sid}.json"
    if not f.exists():
        raise FileNotFoundError(
            f"缺少场景时间轴 {f}——先跑 scripts/gen_tts.py 生成 "
            f"assets/timing/sXX.json,再渲染场景。")
    return json.loads(f.read_text(encoding="utf-8"))


def fit(tex, w=12.4):
    if tex.width > w:
        tex.scale_to_fit_width(w)
    return tex


class Beat:
    """渲染器时钟校正节拍器:帧量化误差不跨动画累积。
    b.play(anim1, anim2, ..., run_time, at):末两位=时长/绝对节拍,其余为动画(可传列表)。"""

    def __init__(self, scene):
        self.s = scene
        self.clock = 0.0

    def now(self):
        t = getattr(self.s.renderer, "time", None)
        return self.clock if t is None else t

    def to(self, t):
        d = t - self.now()
        if d > 1 / 60:
            self.s.wait(d)
        self.clock = t

    def play(self, *args):
        rt, at = args[-2], args[-1]
        anims = []
        for a in args[:-2]:
            if isinstance(a, (list, tuple)):
                anims.extend(a)
            else:
                anims.append(a)
        self.to(at)
        self.s.play(*anims, run_time=rt)
        self.clock = at + rt


class HybridScene(Scene):
    """场景基类:sid 对应 timing/sXX.json;finish 声明版面组并自检。

    finish(T, b, 组1, 组2, ...):同组内允许重叠(标签进面板/点在线上),
    跨组在公式带(顶边>2.2)重叠 >tol 或任何组越安全框 → LAYOUT-FAIL
    (render_all 见之即拦该段)。回归测试:_selftest_overlap.py。"""

    sid = ""

    def schedule(self):
        T = load_timing(self.sid)
        b = Beat(self)
        b.to(T["lead"])
        return T, b

    def finish(self, T, b, *groups, tol=0.12):
        b.to(T["total"])
        boxes = []
        for g in groups:
            if g is None:
                continue
            cs = [g.get_corner(p) for p in (UL, UR, DL, DR)]
            boxes.append((min(c[0] for c in cs), min(c[1] for c in cs),
                          max(c[0] for c in cs), max(c[1] for c in cs)))
        bad = []
        checked = set()
        for i, bb in enumerate(boxes):
            if (bb[0] < SAFE_X[0] or bb[1] < SAFE_Y[0]
                    or bb[2] > SAFE_X[1] or bb[3] > SAFE_Y[1]):
                bad.append(f"组{i} 越安全框 {tuple(round(v, 2) for v in bb)}")
        for i, bi in enumerate(boxes):
            if bi[3] <= 2.2:
                continue
            for j, bj in enumerate(boxes):
                if j == i or (j, i) in checked:
                    continue
                checked.add((i, j))
                dx = min(bi[2], bj[2]) - max(bi[0], bj[0])
                dy = min(bi[3], bj[3]) - max(bi[1], bj[1])
                if dx > tol and dy > tol:
                    bad.append(f"公式带组{i} 压到组{j}: "
                               f"重叠 dx={dx:.2f} dy={dy:.2f}")
        if bad:
            for msg in bad:
                print(f"LAYOUT-FAIL {self.sid}: {msg}")
        else:
            print(f"LAYOUT-OK {self.sid}")


def base_axes(x_range, y_range, x_len, y_len, shift):
    return Axes(x_range=x_range, y_range=y_range, x_length=x_len,
                y_length=y_len,
                axis_config={"stroke_width": 2.0, "include_tip": True,
                             "tip_length": 0.15, "tip_width": 0.15,
                             "include_ticks": False}).shift(shift)


def n_axis(x0, x1, y, label=None, label_color=DIM):
    """裸序列行的横轴:带箭头 + 可选轴端标注(n/k/t)。图不许省略横轴。"""
    g = VGroup(Arrow([x0, y, 0], [x1, y, 0], buff=0, stroke_width=2.5,
                     color=WHITE, tip_length=0.14))
    if label:
        g.add(MathTex(label, color=label_color, font_size=26).next_to(
            g[0].get_right(), DR, buff=0.08))
    return g


def ax_end_label(ax, label, color=DIM):
    return MathTex(label, color=color, font_size=26).next_to(
        ax.x_axis.get_end(), DR, buff=0.08)


def stem_rows(pts, color=GREEN, base_y=0.0):
    """pts: [(x, y)] 已映射到画面坐标的离散序列 stems,基线在 base_y。"""
    g = VGroup()
    for x, y in pts:
        g.add(Line([x, base_y, 0], [x, y, 0], color=color, stroke_width=2.4))
        g.add(Dot([x, y, 0], radius=0.035, color=color))
    return g


def dirichlet(w, N=16):
    den = np.where(np.abs(np.sin(w / 2)) < 1e-9, 1e-9, np.sin(w / 2))
    return np.abs(np.sin(N * w / 2) / den) / N


def dtft_db(win, nmax, grid=2400):
    """|W(e^jw)| dB(峰值归一 0 dB),w∈[-π,π]。频谱必须真算,不许示意曲线。"""
    n = np.arange(nmax)
    w = np.linspace(-np.pi, np.pi, grid)
    W = np.exp(-1j * np.outer(w, n)) @ win
    mag = np.abs(W) / np.abs(W).max()
    return w, 20 * np.log10(np.maximum(mag, 1e-4))
