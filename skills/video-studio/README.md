# video-studio

视频制作总控台：把一条视频拆成镜头段，逐段选择最合适的工具/Skill（Manim、HyperFrames、Remotion、AI 实拍、2D/3D 图解、配音/BGM/字幕/封面），最后按总时间轴合成风格统一的成片。

## 适用场景

用户说“做条视频 / 讲解片 / 科普片 / 宣传片 / 混剪 / 这条片子你看着办 / 一个视频里混用几个工具”时启用；孤立单步任务（只配音、只加字幕）直接用对应单技能。

## 核心内容

- 固定七步：需求解剖 → 拆镜头段 + 图解设计 → 逐段派工具 → 一张美术方向表 → 定合成宿主与总时间轴 → 分段制作与验收 → 拼装整片与 QA。
- 每段先回答图解三问：第一眼看什么、什么在动、停在哪一帧能当海报；图、文、画面互不重叠。
- `references/` 收录 3D、HyperFrames、Manim、Remotion pipeline、QA 分册；`scripts/qa-frames.sh` 做抽帧检查。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `references/`
  - `3d.md`
  - `hyperframes.md`
  - `manim.md`
  - `qa.md`
  - `remotion-pipeline.md`
- `scripts/`
  - `qa-frames.sh`

## 备注

本机视频工程如 `A:\making video`、`D:\making video` 的顶层编排入口；具体引擎细节见 references。
