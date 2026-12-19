# stm32-new-project

STM32F103 标准库（SPL V3.5）+ Keil MDK 工程一键初始化：生成 .uvprojx/.uvoptx，复制标准库、启动文件、模板与 hardware 驱动。

## 适用场景

用户说“新建 STM32 工程 / 用标准库建工程 / 配置 Keil 工程 / 复制标准库到工程”时使用。

## 核心内容

- `new_project.py` 一条命令完成新建或在已有工程上添加；`hardware/` 含 LED、按键、蜂鸣器、光敏、OLED 等驱动。
- `library/`（46 个外设驱动）、`start/`、`system/`、`user/` 模板齐全；`使用说明.md` 为详细手册。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `new_project.py`
- `sync-template.sh`
- `使用说明.md`
- `hardware/`
  - `BUZZER.c`
  - `BUZZER.h`
  - `LED.c`
  - `LED.h`
  - `OLED.c`
  - `OLED.h`
  - `OLED_Font.h`
  - `key.c`
  - `key.h`
  - `lightsensor.c`
  - `lightsensor.h`
- `library/`
  - `misc.c`
  - `misc.h`
  - `stm32f10x_adc.c`
  - `stm32f10x_adc.h`
  - `stm32f10x_bkp.c`
  - `stm32f10x_bkp.h`
  - `stm32f10x_can.c`
  - `stm32f10x_can.h`
  - `stm32f10x_cec.c`
  - `stm32f10x_cec.h`
  - `stm32f10x_crc.c`
  - `stm32f10x_crc.h`
  - … 其余 34 个文件
- `start/`
  - `core_cm3.c`
  - `core_cm3.h`
  - `startup_stm32f10x_cl.s`
  - `startup_stm32f10x_hd.s`
  - `startup_stm32f10x_hd_vl.s`
  - `startup_stm32f10x_ld.s`
  - `startup_stm32f10x_ld_vl.s`
  - `startup_stm32f10x_md.s`
  - `startup_stm32f10x_md_vl.s`
  - `startup_stm32f10x_xl.s`
  - `stm32f10x.h`
  - `system_stm32f10x.c`
  - … 其余 1 个文件
- `system/`
  - `Delay.c`
  - `Delay.h`
- `user/`
  - `main.c`
  - `stm32f10x_conf.h`
  - `stm32f10x_it.c`
  - `stm32f10x_it.h`

## 备注

已有 STM32 标准库学习与实验线沉淀。
