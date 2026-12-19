# easyeda-pro-api-pcb-design

用 EasyEDA Pro（嘉立创 EDA 专业版）API 从零完成 PCB 设计：环境接通、元器件摆放、45° 手工布线、DRC 读取修复、GND 铺铜重建。

## 适用场景

用户说“操作嘉立创 EDA 画 PCB / 画板子 / 复刻开源工程”时使用。

## 核心内容

- 记录本机固定环境（EDA 3.2.166、工程目录、API Gateway 配置、桥接启动）。
- 标准流程不可跳步；给出可复用脚本与验收清单。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`

## 备注

需要配合 easyeda-api-skill（第三方桥接 Skill）与本机 EDA 环境。
