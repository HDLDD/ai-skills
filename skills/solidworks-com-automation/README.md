# solidworks-com-automation

用 Python + pywin32 COM 驱动 SolidWorks 2026（SP02.1）：attach/early-bind、草图、特征、阵列、保存导出、截图与 2026 版 API 差异。

## 适用场景

需要用代码创建/修改 SolidWorks 零件、装配体、工程图时使用。

## 核心内容

- 记录本机已验证边界与未验证项；environment、early binding、单位、草图、选择助手、特征、方程/全局变量。
- 配套齿轮建模 Skill。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`

## 备注

SolidWorks 2026 + Python 3.11 + pywin32 环境专用。
