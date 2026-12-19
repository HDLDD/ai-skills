# manim-hybrid-pipeline

公式/推导/波形/频谱/几何/函数图/坐标动画类教学视频的默认管线：教案 → TTS 词级时间戳 → Manim 公式段 → 四道自动防线 → 合成/烧字幕/−14 LUFS。

## 适用场景

凡内容涉及公式、推导、波形、频谱、几何、坐标动画（数学/物理/信号/电路/通信）时默认使用；纯版面文字、无图形动画的除外。

## 核心内容

- 四道防线：布局自检、缺字守卫、合成硬门、单图目检；自动检查不增加渲染时长。
- 支持长片/剧集脚本规范（20–40 分钟/集）与脚本生成工作流；也可给既有 Remotion 工程补公式段。
- `toolkit/` 提供 scaffold、setup_env 与可运行工程模板（scenes、cards、audit_all、compose_all）。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `toolkit/`
  - `scaffold.py`
  - `setup_env.py`
  - `project/`
    - `cards/`
    - `manim_src/`
    - `scripts/`

## 备注

SKILL.md 记录了本机已验证的 Manim/TTS 环境与真实踩过的坑。
