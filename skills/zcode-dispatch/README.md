# zcode-dispatch

把任务派给本机 ZCode（GLM 免费额度）执行：headless 调 `B:\whale-girl\tools\zcode-dispatch.mjs`，支持 plan/edit/yolo 模式、--resume 续接、账本与日志留痕。

## 适用场景

用户说“派给 ZCode / 用 GLM 跑 / start plan 做这个 / 让 ZCode 改代码”，或要外包探索/批处理省 token 时使用。

## 核心内容

- 四条命令覆盖九成场景；模式选择不要一律 yolo；模型默认不是 GLM 且无命令行开关。
- 记录实测坑与验收方法（别只看 ok:true）。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`

## 备注

依赖 B:\whale-girl\tools\zcode-dispatch.mjs。
