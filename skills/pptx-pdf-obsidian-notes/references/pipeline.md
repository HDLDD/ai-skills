# PPTX/PDF 处理管线

## 1. 输入

支持：

- 单个 `.pptx` / `.pdf`
- 一个目录（递归找 PPTX/PDF）
- `.zip`（安全解压，拒绝 `..` 路径穿越）
- PPTX + PDF 混合

不处理：旧 `.ppt`（先用 LibreOffice/PowerPoint 另存为 `.pptx`）、扫描件无 OCR 的纯图片 PDF。

## 2. 整页渲染

### PPTX：PowerPoint COM（Windows 首选）

优点：保真度最高，字体/形状/公式/图片按 PowerPoint 原样导出。

- 通过 `win32com.client.DispatchEx("PowerPoint.Application")` 打开只读、无窗口；
- `Presentation.Export(out, "PNG", width, height)`；
- 宽度默认 1920，高度按 `SlideWidth/SlideHeight` 等比计算；
- 导出文件名可能是“幻灯片N.PNG”，按数字重命名为 `<prefix>-slide-NN.png`。

### PPTX：LibreOffice 回退

没有 PowerPoint 时：

```text
soffice --headless --convert-to pdf --outdir <tmp> deck.pptx
```

再用 PyMuPDF 把 PDF 逐页渲染成 PNG。字体/形状可能与 PowerPoint 略有差异。

### PDF

用 PyMuPDF：

```python
doc = pymupdf.open(pdf)
page = doc[i]
pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
pix.save(out / f"{prefix}-page-{i+1:02d}.png")
```

默认按宽度 1920 计算 zoom；也可用 `--dpi 200`。

### 命名

```text
<prefix>-slide-01.png   # PPTX
<prefix>-page-01.png    # PDF
```

`prefix` 建议取 `ch1`、`ch2`，与章目录对应；不要用无意义序号。

## 3. 文本抽取

### PPTX

`extract_pptx.py` 输出：

```json
{
  "source": "...",
  "total_slides": 38,
  "slides": [
    {
      "slide": 9,
      "title": "通信系统一般模型",
      "texts": ["..."],
      "notes": "演讲者备注",
      "images": ["slide-009-img-01.png"],
      "tables": 0,
      "charts": 0
    }
  ]
}
```

- `texts` 只用于理解内容，不直接当笔记正文；
- `notes` 是演讲者备注，优先级高于纯文本框；
- 公式对象可能抽不全，以整页 PNG 为准。

### PDF

`extract_pdf.py` 输出：

```json
{
  "total_pages": 120,
  "toc": [{"level": 1, "title": "第1章", "page": 1}],
  "pages": [
    {"page": 1, "text": "...", "blocks": [], "needs_ocr": false}
  ]
}
```

- 有 TOC 优先用 TOC 切片；
- `needs_ocr=true` 表示文本层过少，需要 OCR；
- 扫描 PDF 的图注/公式必须人工核对。

## 4. 覆盖配置

`coverage.json` 是审计唯一口径：

```json
{
  "course": "课程名",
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

- `exclude` 只能放用户明确不要的页；
- 默认空数组；
- 每页整页图必须在章目录中恰好出现一次；
- 如果同一页需要多处引用，复制图片文件但不要重复引用同一文件名（审计会报重复）。

## 5. 失败处理

| 现象 | 处理 |
|---|---|
| PowerPoint COM 报路径找不到 | 确认路径是绝对路径；不要用 GBK 终端传中文参数给 PowerShell |
| `Export` 只出部分页 | 检查源文件是否只读/受保护；重试或换 LibreOffice |
| 导出文件名乱码 | 正常现象，按数字重命名；不要按文件名排序 |
| PDF 文本为空 | 扫描件，先 OCR |
| 表格/公式抽不全 | 以整页 PNG 为准，不要凭抽取文本编造 |
| 图片过大 | 宽度 1600–1920；公式多时 2400 |
