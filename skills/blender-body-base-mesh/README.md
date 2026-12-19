# blender-body-base-mesh

按 B 站《blender 人体裸模教程》的盒子建模步骤，在 Blender 里从半身低模做出连续、已上肤色的女性人体基础裸模。

## 适用场景

要做角色素体，或上一版被评价“堆方块 / 不像人”并要求严格按教程步骤调整时使用。

## 核心内容

- 含 84 段语音转写 + 42 帧画面核对；`scripts/base_body_builder.py` 可运行，给出关键比例与验收顺序。
- 覆盖无头颈切口、A-pose 手臂、胸腰胯、腹中线肚脐、锁骨、脊柱沟、手指脚趾与指甲；之后进入头部/头发/服装细化。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `agents/`
  - `openai.yaml`
- `references/`
  - `tutorial-cc-nudebase-asr.txt`
  - `tutorial-cc-nudebase.md`
  - `tutorial-audio/`
- `scripts/`
  - `base_body_builder.py`

## 备注

`references/tutorial-audio/` 含课程音频与字幕，文件较大，已随仓库保留。
