# AI Skills · 自建 Skill 合集

这台电脑上长期沉淀下来的 **33 个自建 / 深度定制 AI Agent Skill** 合集。每个目录都是一个可独立阅读的 `SKILL.md`（部分带 `scripts/`、`references/`、`assets/`、`evals/`），并配有 `README.md` 说明定位、适用场景、核心内容与用法。

> 这些 Skill 源于真实工程：学习应用（NativeThink / CetExam）、课程笔记库（D:\Astm32）、讲解视频流水线（《通信原理》8h29）、3D 项目（云阙 / 远汀号）、STM32/嘉立创 EDA/SolidWorks 实战等。多数规则、坑位与验收口径都来自实际返工，不是纸面设计。

## 分类一览

### 视频制作与自动化

| Skill | 作用 |
| --- | --- |
| [video-studio](skills/video-studio/) | 视频制作总控台：拆镜头段、逐段派工具（Manim / HyperFrames / Remotion / AI / 2D/3D 图解）、总时间轴合成；**视频自动化流程的顶层入口** |
| [explainer-video-pipeline](skills/explainer-video-pipeline/) | Remotion 长片讲解流水线：单一解说词数据源、配音驱动时间轴、分段渲染与断点续跑、两遍 loudnorm |
| [manim-hybrid-pipeline](skills/manim-hybrid-pipeline/) | 公式/推导/波形/频谱类教学视频：教案→TTS 词级时间戳→Manim→四道自动防线→合成 |
| [motion-polish](skills/motion-polish/) | 动画流畅度七条规范：缓动/spring、时长表、交错、微动、30fps 位移、转场方向、文字不动容器动 |
| [anim-style-reel](skills/anim-style-reel/) | 六种动画语言样片/混剪：动态字体、黏土定格、赛璐珞、低多边形 3D、纸偶、像素/故障 |
| [video-resource-tool](skills/video-resource-tool/) | 公开视频/音频/字幕/关键帧获取与分析：SenseVoice 转写、智能选帧、时间点截图、解码检查 |

### 课程笔记

| Skill | 作用 |
| --- | --- |
| [video-course-obsidian-notes](skills/video-course-obsidian-notes/) | 视频课程 → Obsidian 笔记库：短讲一篇、长讲多篇、章/讲索引、深度模式、三重校验；独立仓库 [video-course-obsidian-notes](https://github.com/HDLDD/video-course-obsidian-notes) |
| [douyin-obsidian-notes](skills/douyin-obsidian-notes/) | 抖音视频/系列课专线：resolve→meta→manifest→acquire（浏览器取 DASH 兜底）→转写→双笔记；独立仓库 [douyin-obsidian-notes](https://github.com/HDLDD/douyin-obsidian-notes) |
| [bilibili-obsidian-notes](skills/bilibili-obsidian-notes/) | B 站课程笔记初代实现（旧名/别名，已由 video-course-obsidian-notes 演进）；独立仓库 [bilibili-obsidian-notes](https://github.com/HDLDD/bilibili-obsidian-notes) |
| [pptx-pdf-obsidian-notes](skills/pptx-pdf-obsidian-notes/) | PPTX/PDF 整页切片 → Obsidian：渲染、抽取、图注归一、保真度检查、覆盖审计、网页发布规则 |

### 学习产品（NativeThink / CetExam 生态）

| Skill | 作用 |
| --- | --- |
| [nativethink-drive](skills/nativethink-drive/) | 无浏览器 MCP 时驱动 NativeThink 页面：打开、点按、按键、读 localStorage、本地构建自测 |
| [nativethink-inject](skills/nativethink-inject/) | 把 AI 整理的单词表/英文文章灌进 NativeThink（SM-2 排期、文章库、云同步、回滚） |
| [think-in-english-bank](skills/think-in-english-bank/) | 「母语思维」题库数据文件职责、字段、进度证据位置与新增题步骤 |
| [think-in-english-coach](skills/think-in-english-coach/) | 四层 15 个模式的思维陪练、判分与复习排期 |
| [think-in-english-rubric](skills/think-in-english-rubric/) | 二元判分口径：11 条判据，逐条判，任一不过即不过 |
| [vocab-session-and-cards](skills/vocab-session-and-cards/) | 背单词会话状态机、预载门、断点续学、滑动手势、卡面字号、真机 React 坑 |
| [wordbank-pipeline](skills/wordbank-pipeline/) | 大词库数据流水线与加载层：core/detail、两层去重、IndexedDB/localStorage、缓存换代 |
| [sm2-vocab-progress](skills/sm2-vocab-progress/) | SM-2 排期与进度权威源：五档评分、EF/间隔、到期队列、答错重排与三条护栏 |
| [study-agent](skills/study-agent/) | 讲透知识 → 询问后落 Obsidian → 学习地图；复习时挑到期笔记提问 |

### 3D / 角色与场景

| Skill | 作用 |
| --- | --- |
| [character-atelier](skills/character-atelier/) | 实时三维游戏角色设计打磨：捏脸、体型、头发、服装、蒙皮、神态与同机位对照 |
| [solarpunk-architecture](skills/solarpunk-architecture/) | 云阙/林汀/Skygarden 太阳朋克建筑、空中花园、住宅、廊桥与城区 |
| [blender-body-base-mesh](skills/blender-body-base-mesh/) | 按 B 站教程步骤的 Blender 人体基础裸模（含可运行脚本、转写与时间点） |
| [blender-face-topology](skills/blender-face-topology/) | 二次元头模布线、五官、眼神、表情、头发与《云阙》多版复盘 |

### 嵌入式 / EDA / CAD

| Skill | 作用 |
| --- | --- |
| [stm32-new-project](skills/stm32-new-project/) | STM32F103 标准库 Keil 工程一键初始化（工程文件、标准库、启动文件、hardware 驱动） |
| [easyeda-pro-api-pcb-design](skills/easyeda-pro-api-pcb-design/) | 嘉立创 EDA Pro API 画 PCB：环境接通、摆放、45° 布线、DRC、铺铜 |
| [easyeda-schematic-layout-patterns](skills/easyeda-schematic-layout-patterns/) | 嘉立创 EDA 原理图绘制规范与踩雷手册（六步流程、符号方向、DRC） |
| [easyeda-schematic-layout-rules](skills/easyeda-schematic-layout-rules/) | 原理图排版规律（分块、标签、位号、连线、DRC） |
| [solidworks-com-automation](skills/solidworks-com-automation/) | Python + pywin32 COM 驱动 SolidWorks 2026（草图/特征/导出/API 差异） |
| [solidworks-parametric-gear-modeling](skills/solidworks-parametric-gear-modeling/) | 渐开线直齿轮/齿轮副参数化建模与验证 |

### 桌面与系统

| Skill | 作用 |
| --- | --- |
| [uu-remote-file-transfer](skills/uu-remote-file-transfer/) | UU 远程在电脑与手机间互传文件（面板自动化、剪贴板、落地核验） |
| [zcode-dispatch](skills/zcode-dispatch/) | 把耗时任务 headless 派给本机 ZCode（GLM 免费额度），留账本与日志 |
| [kugou-music-control](skills/kugou-music-control/) | Windows 快捷键 + OCR 操控酷狗音乐（播放/切歌/音量/点播） |
| [dsh-voice-io-repair](skills/dsh-voice-io-repair/) | DSH 桌面版语音输入/输出链路诊断与修复 |

## 怎么用

- **作为 Agent Skill**：把需要的目录放到你的 Agent Skill 搜索路径（例如 Claude Code / Codex / Qoder 的 `skills/` 目录），Agent 会读取其中的 `SKILL.md` 自动触发。
- **直接阅读**：每个目录的 `README.md` 是入口，`SKILL.md` 是完整规则；脚本在 `scripts/`，参考资料在 `references/`。
- **组合使用**：`video-studio` 是视频任务的顶层编排器，会按段落调用 Manim / HyperFrames / Remotion / pipeline 等；学习产品线通常是 `nativethink-drive` + `nativethink-inject` / 思维教练 / 词库与 SM-2 组合。

## 说明

- 这些 Skill 中大量规则带本机路径（`A:\`、`B:\`、`D:\`）、本机软件版本（Blender 5.2、SolidWorks 2026、嘉立创 EDA 3.2.166、ESP-IDF v5.5.6 等）；换机器使用时按实际环境替换路径与工具。
- 本仓库只收录个人自建或深度定制的 Skill；第三方安装的 Skill（如通用 `blender-agent-skills` 包、`stm32-app-main`、`juyouci`、`easyeda-api-skill` 等）未纳入。
- 各 Skill 内若自带 `LICENSE`，以该文件为准；其余为个人实践经验沉淀，引用第三方工具/资料时请遵循其各自许可。
- 部分 Skill 有独立仓库并被本合集收录了一份副本：
  - https://github.com/HDLDD/video-course-obsidian-notes
  - https://github.com/HDLDD/douyin-obsidian-notes
  - https://github.com/HDLDD/bilibili-obsidian-notes

## 统计

- 自建 / 深度定制 Skill：**33 个**
- 视频制作与自动化 6 · 课程笔记 4 · 学习产品 9 · 3D/角色 4 · 嵌入式/EDA/CAD 6 · 桌面与系统 4
