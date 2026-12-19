---
name: pptx-pdf-obsidian-notes
description: "把 PPTX/PDF 课件切片成 Obsidian 课程笔记：整页幻灯片/页面以 PNG 渲染并紧跟讲解，按章/节/知识点重组，公式用 Obsidian MathJax，生成章节索引、扩展笔记和覆盖审计。只要用户给出 .pptx、.pdf、课件压缩包，或说“PPT 切片”“PDF 切片”“整页幻灯片笔记”“把课件做成 Obsidian”“一页不能少”“不要堆到文末”，就使用本 Skill；即使用户没有明确说“切片”，只要目标是把课件转成可复习的 Obsidian 笔记，也应使用。"
compatibility: "Python 3.11+；python-pptx；PyMuPDF；Windows 上优先 PowerPoint COM 渲染，非 Windows 或没有 PowerPoint 时用 LibreOffice；扫描 PDF 需要额外 OCR。"
---

# PPTX/PDF → Obsidian 课程笔记

把课件转成“可读、可复习、可回溯”的 Obsidian 笔记。核心不是全文转写，而是：**整页图 + 知识点重组 + 公式/关键词 + 索引 + 覆盖审计**。

## 产出结构

```text
<vault>/<课程名>/
├─ 00-课程索引.md
├─ NOTE_GUIDE.md                 # 本课口径：命名、公式、图示、排除页
├─ 第1章 绪论/
│  ├─ 00-本章索引.md
│  ├─ 01-知识点.md
│  ├─ 02-知识点.md
│  ├─ 99-扩展笔记.md
│  └─ assets/
│     └─ slides/
│        ├─ ch1-slide-02.png
│        └─ ...
└─ ...
```

- 一章一文件夹；一章内按知识点拆 3–8 篇，不按固定页数硬切。
- 整页图放该章 `assets/slides/`，命名带章前缀，避免跨章重名。
- 代码/公式/表格多时，可在章内增加 `代码/` 或 `例题/` 子文件夹。

## 一、先定规则，再写笔记

在 `NOTE_GUIDE.md` 里记录本课的决定，后续每篇都遵守：

1. **保留策略**：默认保留所有页。用户明确说“首页/谢谢/作业不用”时，只排除这些页，并在 `coverage.json` 记录；其余页一页不能少。
2. **整页优先**：每页默认使用整页 PNG，不把 PPT 堆到文末；整页图紧跟对应讲解。
3. **裁剪条件**：只有公式、表格、框图需要放大时才裁剪；裁剪图不能替代整页。
4. **同类合并**：节标题页、重复目录页、同一知识点的连续页可合并到一个知识点小节，但每页仍要出现一次。
5. **不写套话**：不要每页写“这页讲什么”；用知识点标题、图注、解释、要点、易错点组织。
6. **不写主观感受**：只写课件内容、定义、推导、适用条件、判断依据；课件没讲但理解需要的内容，标 `补充（课件未展开）`。
7. **公式规范**：行内 `$...$`，独立 `$$...$$`；不要用 `\[`/`\(`；数学环境内避免中文和 `\boxed`。
8. **关键词加粗**：每个知识点首次出现的关键术语加粗一次，不整页乱加粗。
9. **来源可回溯**：frontmatter 写 `source` + `slides`/`pages`；图注写“幻灯片 N”或“第 N 页”。

## 二、工作流

### Step 0 · 盘点输入

支持：

- 单个 `.pptx` / `.pdf`
- 一个目录（多个课件）
- `.zip`（自动解压，拒绝路径穿越）
- 混合课件（PPTX + PDF）

先确认：

- 课程名、目标 vault、每章对应文件；
- 是否有扫描 PDF（文本层为空 → 需要 OCR）；
- 用户是否指定排除页（首页/谢谢/作业等）。

### Step 1 · 建工作区并抽取

```bash
python scripts/prepare_course.py \
  --source "<pptx/pdf/zip/dir>" \
  --work "<work>/<course>" \
  --vault "<vault>" \
  --course "<课程名>"
```

`prepare_course.py` 会：

- 解压/扫描输入；
- PPTX：PowerPoint COM 导出整页 PNG；失败时尝试 LibreOffice；
- PDF：PyMuPDF 逐页渲染 PNG；
- 抽取每页文本、备注、图片、TOC；
- 生成 `manifest.json`，记录源文件、页数、PNG 路径、抽取 JSON。

如果只想做其中一步：

```bash
python scripts/render_pptx.py --pptx deck.pptx --out render/ch1 --prefix ch1
python scripts/render_pdf.py  --pdf deck.pdf  --out render/ch1 --prefix ch1
python scripts/extract_pptx.py --pptx deck.pptx --out extract/ch1
python scripts/extract_pdf.py  --pdf deck.pdf  --out extract/ch1
```

**动画页怎么处理**：`render_pptx.py` 默认在临时副本里"演完"每页再导出——

1. 找出所有**退出动画**（`effect.Exit == -1`）的目标形状并**删掉**：课件常用一块
   白色矩形盖住答案，讲课时用"擦除/退出"把它移走。`Export` 不执行动画，
   不删这块就等于把答案盖着导出（这是最容易漏、也最难自己发现的一类缺内容）；
2. 删掉其余动画效果，形状都停在静态最终位置；
3. 等 0.6 s 让版面稳定，再 `Export`。

需要旧行为加 `--keep-animations`。日志里的 `removed_shapes` 就是被揭开的遮挡块数量，
渲染完看一眼：为 0 说明这套课件没有遮挡块。

**遮挡块是这套流水线最隐蔽的坑**：遇到"某页看起来缺内容 / 答案被盖住 / 动画没播完"，
按 `references/render-pitfalls.md` 里的症状→诊断→修复→验收流程走一遍。
核心一句：`Export` 渲染的是**形状静态状态**，不是动画某一帧；白块只有靠退出动画才会消失。

**交叉校验的边界**：`check_render_fidelity.py` 拿 PDF 导出比对 PNG，能抓"某条渲染路径
丢块"，但**抓不到遮挡块**——PNG 和 PDF 都不执行动画，两边都盖着，比对结果一致。
所以遮挡块只能在渲染阶段用 `effect.Exit` 处理，事后审计发现不了。

### Step 2 · 先看结构，再切片

读 `manifest.json` 和抽取 JSON，按文档自己的结构切片：

- PPTX：章 → 节 → 知识点；节标题页和重复目录页并入相邻知识点。
- PDF：书签/TOC → 章 → 节；没有书签时按标题字号/编号推断。
- 扫描 PDF：先 OCR，再按标题/段落重建结构；OCR 结果要标注置信度/待核对。

产出 `coverage.json`（建议放在工作区）：

```json
{
  "course": "通信原理（第7版）",
  "sources": [
    {
      "file": "c7-第1章 绪论P38.pptx",
      "type": "pptx",
      "prefix": "ch1",
      "pages": 38,
      "chapter_dir": "第1章 绪论",
      "exclude": [1, 37, 38]
    }
  ]
}
```

`exclude` 只放用户明确不要的页；默认空数组。`coverage.json` 是审计的唯一口径。

### Step 3 · 写正文

按 `references/note-structure.md` 的模板写。每篇正文建议：

```markdown
---
type: 课程笔记
course: "课程名"
chapter: "第1章 绪论"
section: "1.2 通信系统模型"
source: "c7-第1章 绪论P38.pptx"
slides: "8-12"
tags:
  - 课程名
  - 知识点
cssclasses:
  - course-notes
---

# 02 通信系统模型

> [!info] 本节位置
> - 本章索引：[[课程名/第1章 绪论/00-本章索引|第1章 绪论]]
> - 上一篇：[[...]]
> - 下一篇：[[...]]
> - 课件：`c7-第1章 绪论P38.pptx`，幻灯片 8–12

> [!abstract] 一句话总结
> ...

## 2.1 一般模型

<img src="assets/slides/ch1-slide-09.png" width="860" style="max-width:100%;height:auto;" alt="幻灯片 9">

<div class="fig-cap">幻灯片 9：通信系统一般模型</div>

知识点正文。关键术语**加粗一次**。

> [!note] 补充（课件未展开）
> 只补理解必需、课件没展开的内容；不要写主观评价。

## 本节小结

- ...

## 自测

> [!question]- 1. ...
> ...
```

要求：

- 图片放在对应知识点下，不集中堆到章末。
- 同类页合并时，图注仍逐页标“幻灯片 N”。
- 公式只用 `$...$` / `$$...$$`；单位/条件放公式外或写 ASCII。
- 课件原文与补充分开；补充必须标 `补充（课件未展开）`。
- 每篇 2–3 道折叠自测题。

### Step 4 · 写索引

- `00-本章索引.md`：本章主线、幻灯片地图、公式速查、易错点、相关章节。
- `00-课程索引.md`：课程信息、章节表、进度、复习路线。
- `99-扩展笔记.md`：考点、公式速查、易错点、典型题/自拟题。

所有 Wiki 链接使用 **vault 内完整路径**，避免同名笔记歧义。

分节笔记和索引/扩展的**逐条写作口径**已经写成两份契约，派单或自己写都直接引用，不要口头复述：

- `references/writer-contract.md` — 分节笔记（frontmatter、正文骨架、公式、禁止项、自检）。
- `references/index-contract.md` — `00-本章索引` 与 `99-扩展笔记` 的必备小节清单。
  其中最重要的一条：**索引/扩展里不再嵌任何整页图**，整页图只在分节笔记出现一次。
- `references/render-pitfalls.md` — 整页图"缺内容"的排查：遮挡块/退出动画、动作路径、
  嵌入视频、画布外内容，含诊断代码、验收方法与真实案例数据。渲染对不上时先读它。

### Step 5 · 审计

```bash
python scripts/verify_notes.py \
  --course "<vault>/<课程名>" \
  --coverage "<work>/<course>/coverage.json"
```

审计之后、交付之前，统一一次图注口径（幂等，已规范的不会改动）：

```bash
python scripts/normalize_fig_caps.py --course "<vault>/<课程名>"
```

HARD 问题必须为 0：

- 应显示的页没有整页图，或整页图重复；
- 图片文件缺失；
- Wiki 链接无法解析；
- 公式分隔符不匹配、残留 `\[`/`\(`、公式内中文 `\text{}`；
- 出现“这页讲什么”套话；
- 出现“课件原页（完整）”式文末堆图；
- frontmatter 缺 `course/chapter/source/slides`。

SOFT 问题：页面顺序异常、图注与页号不符、正文未被章节索引收录、待核对过多。

### Step 6 · 人工复核

至少检查：

- 每页整页图是否清晰、是否裁掉了边缘；
- 图注与页面内容是否一致；
- 公式在 Obsidian 阅读视图是否能渲染；
- 同类页合并后是否仍能逐页回溯；
- 补充内容是否明确标成补充。

## 三、脚本

| 脚本 | 用途 |
|---|---|
| `scripts/prepare_course.py` | 一键解压/扫描/渲染/抽取/生成 manifest |
| `scripts/render_pptx.py` | PPTX → 整页 PNG（PowerPoint COM / LibreOffice；**默认先清空动画再导出**） |
| `scripts/render_pdf.py` | PDF → 整页 PNG（PyMuPDF） |
| `scripts/extract_pptx.py` | PPTX 文本/备注/表格/图片抽取 |
| `scripts/extract_pdf.py` | PDF 文本/TOC/图片抽取 |
| `scripts/batch_course.py` | 按 `coverage.json` 批量跑多章：`plan/extract/render/copy/all` |
| `scripts/normalize_fig_caps.py` | 图注统一成 `幻灯片 N：…`，幂等，支持 `--dry-run` |
| `scripts/expand_math_blocks.py` | 把单行 `$$f$$` 展开成 Obsidian 的三行式块公式 |
| `scripts/math_lint.py` | Obsidian 公式专项体检：块式写法、行内环境、裸下标、表格里的竖线 |
| `scripts/check_render_fidelity.py` | 用同一份课件的 PDF 导出交叉比对 PNG，抓"半渲染/缺块"的页 |
| `scripts/verify_notes.py` | 覆盖、链接、图片、公式、模板审计 |
| `scripts/site_export.py` | 网页端增量导出：笔记按正文 md5、图片按源大小，生成暂存目录与上传清单 |

写完正文后的固定顺序：`expand_math_blocks.py` → `math_lint.py`（必须 0 条）→
`normalize_fig_caps.py` → `verify_notes.py`（必须 HARD=0）。
`verify_notes.py` 只抓 `\[`/`\(`/`\text{中文}`/`$` 不配平这类粗问题；**单行 `$$…$$`、
行内 `$…$` 里塞 `cases`/`bmatrix`、正文裸 `A_max`** 只有 `math_lint.py` 会抓到，
两个都得跑。

## 三·五、多章批量与子代理派单

一章一章手工作业量上不去（一次真实任务：14 个 PPTX / 1053 页 / 9 章 566 张整页图）。
可复用的分工是：**主代理管机器活，子代理管写作**。

1. 主代理先把 `coverage.json` 填好（每章 `file/type/prefix/pages/chapter_dir/exclude`），
   排除页只放用户点名的页型（首页、谢谢页、作业页），并在课程索引里写清口径。
2. `batch_course.py ... all` 一次跑完渲染 + 抽取 + 按排除页拷进 vault。
   PowerPoint COM 一次只能开一个演示文稿，**串行跑**，不要并发。
3. 先建好每章的 `00-本章索引.md` / `99-扩展笔记.md` 占位文件，再派分节笔记的写手，
   这样写手正文里的 wikilink 一开始就能解析。
4. 派单只给三样东西：`references/writer-contract.md` 的路径、第 1 章样板笔记的路径、
   **精确到文件名的页码分工表**（哪个文件覆盖哪几页、前后篇叫什么）。
   同时明确禁止：渲染、装包、改图片、改别人的文件、跑校验脚本。
5. 每章按 25–40 页一个写手切分；超过 40 页的章拆成 2–3 个写手，页区间不重叠。
6. 写手全部回来后，主代理统一跑 `verify_notes.py`，**自己修 HARD**（常见是
   `\text{}` 里塞中文、`\[`/`\(`），再派索引/扩展写手用 `references/index-contract.md`。
7. 写手回报的「待核对」清单要汇总进 `99-扩展笔记`，不要散落在分节笔记里。

踩过的坑：

- 写手会自己改文件名（如把 `08-电话信号的编译` 写成 `08-电话信号的编译码器`）——
  文件名必须在任务书里写死，主代理事后按磁盘实际名字建索引。
- 文字层（`slides.json`）里的公式基本是缺的，只给写手 JSON 等于让他们编公式；
  任务书里要写死「必须逐页 Read PNG」。
- 图注口径会飘（`图 12：`、`§10.5 节首页：`），最后用 `normalize_fig_caps.py` 收一次。
- 校验器按「整页图在整个课程目录里出现一次」判定，索引页重复引图会被判 HARD。
- **整页图"缺内容"九成是遮挡块**（白色矩形 + 退出动画），不是动画没播完。`Export` 不执行
  动画，白块会一直盖着答案。修复靠"删掉 `Exit == -1` 的形状"再导出；像素比对和 PDF
  交叉比对都发现不了（两边都盖着）。完整排查见 `references/render-pitfalls.md`。
- 重渲染时输出目录里残留旧 PNG 会让改名步骤把文件改名成自己而报 `WinError 2`——
  `render_pptx.py` 现在会先清空输出目录再导出。

## 四、依赖

```bash
pip install python-pptx pymupdf pywin32
```

- Windows + PowerPoint：PPTX 用 COM 渲染，保真度最高。
- 没有 PowerPoint：安装 LibreOffice，`render_pptx.py` 会尝试 `soffice`。
- 扫描 PDF：另行安装 OCR（Tesseract/PaddleOCR），本 skill 只负责检测“无文本层”并提示。

## 五、与 B 站视频切片 skill 的区别

| 项目 | 视频切片 | 本 skill |
|---|---|---|
| 时间锚点 | `视频 mm:ss` | `幻灯片 N` / `第 N 页` |
| 采图 | 关键帧 | 整页渲染（默认每页） |
| 文本源 | 字幕/转写 | PPT 文本/备注、PDF 文本层 |
| 拆篇 | 讲师视频小节 | 课件节/知识点 |
| 补充 | 视频外扩展 | `补充（课件未展开）` |
| 索引 | 讲索引 | 章索引 + 课程索引 |

保留视频 skill 的：位置 callout、一句话总结、图注、本节小结、自测、扩展笔记、路径链接、审计习惯。

## 六、把笔记发布成网页（可选的最后一步）

如果这套笔记还有一个网页阅读端（例如 `http://<host>:8000/astm32/`），写完之后要按
**增量**方式同步，不要整站重传：

```bash
python scripts/site_export.py --vault D:/Astm32 --state <拉下来的状态目录> --stage <暂存目录>
tar cf - -C <暂存目录> . | ssh … "tar xf - -C <站点根>"
```

- 站点格式、`index.json` 字段、增量算法、验收与回退，见
  `references/site-publish.md`（含两个真实故障：图片子请求 401、Markdown 图片 404）。
- 脚本只写变更：正文去 frontmatter 后 md5 变化才更新笔记；图片源文件大小没变就跳过，
  避免把几千张只是重新编码的图重传一遍。
- 写完网页端后必须验证：`notes`/`img`/`index.json` 三处计数、抽 1 张图 md5 对比、
  抽 1 篇新笔记看正文，并确认不带认证仍然 401。

