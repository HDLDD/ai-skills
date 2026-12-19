# blender-face-topology

在 Blender 中塑造和复查二次元角色头模：斜侧脸颊、下颌与后脑、眼口布线、眼神、表情、耳位耳廓、眨眼穿模、发束贴脸与 HairMesh 曲线。

## 适用场景

从低模起形、细分、表情、实时预览对照，或处理戴发后的违和感时使用；一般换装或城市建模无需触发。

## 核心内容

- 含《云阙》头模多版复盘（前 18 版、25–30 版、31–35 版）、头发专题与三课时间点。
- `scripts/audit_head.py`、`scripts/compare_profiles.py` 用于轮廓测量与复查。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `agents/`
  - `openai.yaml`
- `references/`
  - `lesson.md`
  - `three-head-studies.md`
  - `transfer.md`
  - `yunque-hair.md`
  - `yunque-head.md`
  - `yunque-portrait-30.md`
  - `yunque-portrait-34.md`
  - `yunque-portrait.md`
- `scripts/`
  - `audit_head.py`
  - `compare_profiles.py`

## 备注

当前对应云阙 v0.34 头模与头发重塑。
