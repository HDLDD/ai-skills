# solarpunk-architecture

为《云阙》《林汀》《Skygarden》等可步行三维游戏设计和重建太阳朋克建筑、空中花园、住宅、廊桥与未来城区。

## 适用场景

按参考图建房子、解决“楼长得都一样 / 城市不够真实 / 重做建筑质感”，或做太阳朋克场景审查时使用。

## 核心内容

- 用参考图约束实际空间，用实机反驳方案；`references/` 含 7 张参考图与 atlas/build 文档。
- `assets/massing.mjs`、`scripts/silhouettes.mjs` 辅助体量与环境轮廓检查。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `agents/`
  - `openai.yaml`
- `assets/`
  - `massing.mjs`
- `references/`
  - `01-gate.jpg`
  - `02-terraces.jpg`
  - `03-cascade.jpg`
  - `04-valley.jpg`
  - `05-lookout.jpg`
  - `06-basin.jpg`
  - `07-river.jpg`
  - `atlas.md`
  - `build.md`
- `scripts/`
  - `silhouettes.mjs`

## 备注

纯文字建筑史、现实住宅施工和无关软件架构不触发。
