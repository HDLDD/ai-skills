# -*- coding: utf-8 -*-
"""示例场景(冒烟测试用):展示标准写法。正式项目替换本文件内容。
场景类名对应 scenes.json 的 cls;sid 对应 assets/timing/sXX.json。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # manim CLI 不加此路径

from manim_hybrid import *  # noqa: F401,F403


class ExFormula(HybridScene):
    sid = "s02"

    def construct(self):
        T, b = self.schedule()
        s = T["s"]
        eq = MathTex(r"e^{j\pi}+1=0", font_size=64).to_edge(UP, buff=0.95)
        tag = MathTex(r"\text{Euler}", color=DIM, font_size=30).next_to(
            eq, DOWN, buff=0.3)
        b.play(Write(eq), 1.6, s[0])
        b.play(FadeIn(tag, shift=UP * 0.2), 0.6, s[0] + 2.0)
        b.play(Circumscribe(eq, color=AMBER, fade_out=True), 1.2, s[0] + 4.0)
        self.finish(T, b, VGroup(eq, tag))


class ExGraph(HybridScene):
    sid = "s03"

    def construct(self):
        T, b = self.schedule()
        s = T["s"]
        ax = base_axes([-PI, PI, PI / 2], [-1.4, 1.4, 1], 10.0, 3.0,
                       DOWN * 1.0)
        curve = ax.plot(lambda x: float(np.sin(x)),
                        x_range=[-PI, PI, 0.02],  # 显式步长,防混叠(坑 #2)
                        color=AMBER, stroke_width=3.0)
        b.play(Create(ax), 1.0, s[0])
        b.play(Create(curve), 1.6, s[0] + 1.2)
        b.play(Circumscribe(curve, color=AMBER, fade_out=True), 1.2, s[0] + 4.0)
        self.finish(T, b, VGroup(ax, curve))
