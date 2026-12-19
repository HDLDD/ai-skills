# STM32 标准库 Keil 工程配置

当用户说以下任何内容时触发本技能：
- "新建 STM32 工程" / "创建新项目" / "new project" / "new_project"
- "用标准库建工程" / "配置 Keil 工程" / "初始化工程"
- "复制标准库到工程" / "加 hardware 驱动"

在 **STM32F103 标准库(SPL V3.5) + Keil MDK** 场景下使用。

## 用途

一次命令完成 STM32F103 标准库 Keil 工程初始化：
- 自动生成完整 `.uvprojx` + `.uvoptx`（工程名=文件夹名）**或**在已有工程基础上添加
- 复制标准库代码：`library/`（46 个外设驱动）、`start/`（CMSIS+启动文件）、`user/`（main 模板）、`system/`（Delay）、`hardware/`（LED/key/BUZZER/lightsensor 等）
- 配置工程：5 个源文件组（start/library/system/user/hardware）、Define=USE_STDPERIPH_DRIVER、IncludePath 含 5 个目录、C99、ARM Compiler 5、ST-Link 调试器、HEX 可选
- **绝不删除用户文件**：已有文件跳过不覆盖；修改 `.uvprojx` 前自动备份 `.bak`；`clean` 需 y 确认

## 使用流程

### 1. 问 2 个问题（如已知可跳过）

```
1. 芯片型号？  （如 STM32F103C8 / C4 / ZE；不答默认 C8）
2. 工程文件夹建好了吗？  （没有就现在建）
```

### 2. 运行脚本

```bash
cd <工程文件夹>                    # 进入工程目录(文件夹已建好)
python ~/.claude/skills/stm32-new-project/new_project.py --device STM32F103C8
```

常用参数：
```bash
python ~/.claude/skills/stm32-new-project/new_project.py                # 默认 C8
python ~/.claude/skills/stm32-new-project/new_project.py --device STM32F103ZE   # 指定芯片
python ~/.claude/skills/stm32-new-project/new_project.py --hex           # 开 HEX 输出
python ~/.claude/skills/stm32-new-project/new_project.py clean           # 清编译产物(需 y 确认)
```

### 3. 告诉用户

> 工程已配置完成: <文件夹>
> 双击打开 <文件夹>/<文件夹名>.uvprojx
> Keil 中 F7 编译, F8 下载
> 写代码: user/main.c 为主程序, hardware/ 放外设驱动, 头文件直接 #include "xxx.h" 即可

## 芯片识别（选启动文件用）

| 容量字母(型号第10位) | 例 | 密度 |
|---|---|---|
| 4 / 6 | C4, R6 | LD |
| 8 / B / C | C8, RB, RC | MD |
| E | ZE | HD |
| F / G | VF, ZG | XL |

## hardware / system 动态跟随

`system/`（延时函数等）和 `hardware/`（外设驱动）是**用户自己的代码目录**，文件列表**动态生成**，每次运行脚本都按工程目录当前内容重建这两个组：

- **新增文件**（如往 `hardware/` 加 `OLED.c`）→ 工程目录里放好 .c/.h，重跑脚本自动进组
- **删除文件** → 工程和模板源都删掉后，重跑脚本自动从组移除
- **改动模板源**：在 `A:\akeil5xm\模板_标准库\` 的 hardware/system 里加驱动后，运行技能目录里的同步脚本：

```bash
bash ~/.claude/skills/stm32-new-project/sync-template.sh
```

（同步方向：A盘模板源 → 技能目录副本，技能目录内改动会被覆盖）

## 注意事项

- **不要手动修改技能目录里的模板代码**——统一在 A 盘模板源 `A:\akeil5xm\模板_标准库\` 里改，再运行 sync-template.sh 同步
- 工程目录**不能是技能目录本身**（脚本有保护会拒绝）
- 在 Keil 里新建过工程的目录（已有 `.uvprojx`）也能用：脚本在原有基础上添加，保留工程名和用户改动
- 脚本是幂等的：重复运行不重复添加组、不覆盖已有代码
- 完整说明见技能目录内 `使用说明.md`

## 已保存的项目配置

| 项目 | 位置 |
|------|------|
| 模板源（A 盘，与技能同步） | `A:\akeil5xm\模板_标准库\` |
| 技能目录（独立副本） | `~/.claude/skills/stm32-new-project/` |
