# nativethink-inject

把 AI 整理的单词表灌进 NativeThink 生词本按 SM-2 排期，把英文文章灌进 AI 文章库；支持云同步、回报与回滚。

## 适用场景

用户说“这些词导入背单词 / 发到我的 NativeThink”“这篇文章放进 App 里读”“要让手机上也能背”时使用。

## 核心内容

- 依赖 nativethink-drive 的浏览器通道；`scripts/inject.mjs` 实现灌词与灌文章。
- 先理解灌词的三件事再动手；包含收尾纪律与回滚。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `scripts/`
  - `inject.mjs`

## 备注

与 NativeThink 数据层和 SM-2 排期配套。
