# -*- coding: utf-8 -*-
"""布局自检回归测试:故意让公式压住 stems,finish 必须打出 LAYOUT-FAIL。
改自检逻辑后必跑:
  cd manim_src && python -m manim -ql --disable_caching _selftest_overlap.py SelfTestOverlap --media_dir ../media
预期日志出现 "LAYOUT-FAIL selftest: ... 重叠 dx=... dy=...";出现 LAYOUT-OK 即守卫失效。"""
import json

import numpy as np
from manim import *

from manim_hybrid import Beat, HybridScene, load_timing

T = load_timing("s02")


class SelfTestOverlap(HybridScene):
    sid = "selftest"

    def construct(self):
        b = Beat(self)
        b.to(1.0)
        bad_eq = MathTex(r"w[n]=a_0-a_1\cos(\cdots)", font_size=42).to_edge(
            UP, buff=0.62)
        stems = VGroup(*[Line([x, 1.35, 0], [x, 3.3, 0], color=GREEN)
                         for x in np.linspace(-4, 4, 30)])
        b.play(Write(bad_eq), Create(stems), 1.0, 1.0)
        self.finish(T, b, bad_eq, stems)
