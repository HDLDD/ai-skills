# nativethink-drive

在任何 agent 平台拉起浏览器驱动 NativeThink（网页版或本地构建）：打开页面、页面内跑 JS、按中文文案点按钮、等文案、模拟按键、读 localStorage。

## 适用场景

没有浏览器 MCP 时需要真实操作 NativeThink 界面、做端到端自测或读取运行时状态时使用。

## 核心内容

- 三档通道按手头环境选择；`scripts/ntdrive.mjs`、`ntlib.mjs` 提供命令封装。
- 记录了五条实测硬事实与本地构建通道（跑未上线版本 / 不碰线上数据）。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `scripts/`
  - `ntdrive.mjs`
  - `ntlib.mjs`

## 备注

NativeThink 测试与注入类 Skill 的底座。
