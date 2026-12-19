# anim-style-reel

多动画风格样片/混剪：动态字体、黏土定格、二维赛璐珞、低多边形 3D 穿越、关节纸偶、像素/故障六种动画语言，各 4–5 秒，可拼 20 秒混剪。

## 适用场景

用户说“各种风格 / 六种都做 / 风格样片 / 不要只换背景 / 定格动画 / 纸偶 / 像素故障 / 动态字 / 低多边形 3D”时启用。

## 核心内容

- 核心底线：换动画语言而不是换皮肤——去掉颜色与背景，六条运动仍可区分；去掉声音，节奏仍不同。
- `assets/templates/` 提供真实跑通的 HyperFrames 页面、Blender 脚本与声床；`scripts/build_montage.py`、`qa_reel.py` 负责合片与 QA。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `assets/`
  - `templates/`
- `references/`
  - `blender.md`
  - `hyperframes-2d.md`
  - `montage-qa.md`
- `scripts/`
  - `build_montage.py`
  - `qa_reel.py`

## 备注

参考实现：`A:\making video\videos\anim-reel-6`。
