# explainer-video-pipeline

端到端生产中文科普/技术讲解视频：Remotion + 程序化动画 + 逐句配音 + 字幕；解说词单一数据源，配音时长驱动时间轴，动画节拍钉在台词上。

## 适用场景

做讲解视频、科普片、分集课程、合成长片，或排查配音对不上、字幕飘、TTS 403、渲染漏段、长片 OOM 等问题时使用；本机 Windows + 大陆网络环境专用。

## 核心内容

- 支持真 3D 透视相机、电路/工程图可视化、参考片语法移植、逐场抽帧 QA、长片分段渲染与断点续跑、两遍 loudnorm。
- 支持分集系列（集前缀、程序化 BGM、GB 电路符号库、帧遮挡审计）与五集无损合集。
- `assets/tools/` 内置大量审计与构建脚本（check_marks、audit_formulas、adjudicate_overlaps、approve_episode 等）。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `assets/`
  - `examples/`
    - `elliptic/`
  - `tools/`

## 备注

沉淀自《通信原理》8h29 长片、电磁场、DSP、滤波器等真实工程；开工前先读 SKILL.md 的“开工铁律”。
