# solidworks-parametric-gear-modeling

在 SolidWorks 中用 Python 做工程正确的渐开线直齿轮/齿轮副：渐开线数学、闭合齿廓、单样条拉伸 + 圆周阵列、DIN 6885 键槽、齿根圆角、齿轮配合与中心距。

## 适用场景

建齿轮、齿轮副、齿轮系装配时使用；先读 solidworks-com-automation。

## 核心内容

- 齿廓契约、已验证建模顺序、推荐参数组、键槽、齿轮副中心距与验证项。
- 列出反模式；未做验证不得报告完成。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`

## 备注

验证环境 SolidWorks 2026 SP02.1，模型 m3/z24。
