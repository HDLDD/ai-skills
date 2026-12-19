# pptx-pdf-obsidian-notes

把 PPTX/PDF 课件切片成 Obsidian 课程笔记的 skill。

## 能力

- PPTX：PowerPoint COM 导出整页 PNG（无 PowerPoint 时 LibreOffice 回退）
- PDF：PyMuPDF 逐页渲染 PNG
- 抽取幻灯片/页面的文本、备注、表格、图片、TOC
- 按章/节/知识点切片，生成课程索引、章索引、扩展笔记
- 审计页覆盖、图片、Wiki 链接、公式分隔符和模板套话

## 安装

```bash
pip install python-pptx pymupdf pywin32
```

- Windows + PowerPoint：推荐，PPTX 保真度最高。
- 无 PowerPoint：安装 LibreOffice，脚本会尝试 `soffice`。
- 扫描 PDF：另装 OCR（Tesseract/PaddleOCR）。

## 快速开始

```bash
python scripts/prepare_course.py \
  --source "课件.zip" \
  --work "work/课程名" \
  --width 1920
```

产物：

```text
work/课程名/
├─ source/            # zip 解压后的源文件
├─ render/ch1/        # 整页 PNG
├─ extract/ch1/       # 文本/备注/TOC JSON
└─ manifest.json
```

然后按 `references/note-structure.md` 写笔记；最后：

```bash
python scripts/verify_notes.py \
  --course "<vault>/<课程名>" \
  --coverage "work/课程名/coverage.json"
```

## 规则摘要

- 整页优先，图片紧跟讲解，不堆到文末。
- 除用户明确排除的页外，一页不能少。
- 同类页可合并，但每页仍出现一次。
- 不写“这页讲什么”，不写主观感受。
- 公式用 `$...$` / `$$...$$`；不用 `\[`、`\(`、`\boxed`、`\text{中文}`。
- 课件没讲但理解需要的内容，标 `补充（课件未展开）`。
- 关键词首次出现加粗一次。

## 文件

```text
SKILL.md
scripts/
  prepare_course.py
  render_pptx.py
  render_pdf.py
  extract_pptx.py
  extract_pdf.py
  verify_notes.py
references/
  note-structure.md
  pipeline.md
  verification.md
  course-guide-template.md
```
