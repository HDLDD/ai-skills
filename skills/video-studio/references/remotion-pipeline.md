# Remotion + explainer-video-pipeline 速查（本机）

权威流程整个在 `D:\skills\explainer-video-pipeline\SKILL.md`——**开工前先通读它的"⚡ 开工铁律"**，32 个工具、§9.8 零积分门禁、§10.4 逐场接力+源码指纹、§11.5 公式书本排版四通道都在那。本文件只留决策级事实。

## 适用判据

- 每集 5–15min、逐句旁白+字幕、章-场组织、连载/合集 → 用它，没有替代。
- 参考实现规模档：40s 样片（circuit-lab）→ 14min 单集（transforms-explainer）→ 81min 单集（em-waves）→ 8 集 291min（signals-systems）→ 8 集 120 场（fiber-optics）。

## 本机硬事实

- 渲染天花板 ~9.5fps（CPU），3 进程并行可到 2.8×；长片必须分段渲染 + 断点续跑，按 pipeline §10 的接力协议走。
- TTS：Edge TTS **7.3.1 直连可用**（403 是版本问题不是网络问题）；换配音引擎后字幕必须重新对齐（旁白是画面 QA 的盲区）。
- 积分纪律：门禁全部本地跑完再汇总（§9.8），子代理批量派单带可校验契约，渲染等全部交件后才开。
- 交付口径（封面、B站投稿包、无损合集 concat -c copy）pipeline 里都有现成协议。

## 与另两引擎的边界

- 纯公式推导镜头若 Remotion 手写动画成本高，走 Manim 零件嵌入（SKILL.md §3，`<OffthreadVideo>`）。
- ≤90s 的短片不要起 pipeline——工程开销不成比例，用 HyperFrames。
