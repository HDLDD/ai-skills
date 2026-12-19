# 整页渲染保真：遮挡块、动画与导出陷阱

这份文档记录"导出的整页图看起来缺内容"的排查方法与已修问题。遇到用户说
"这页没显示全 / 动画没播完就截图了 / 答案被盖住了"，先读这里。

## 1. 症状

- 整页 PNG 上某块区域是**空白**，但放映 PPT 到这一页讲完时那里有图/公式/波形。
- 同一个课件里只有少数页如此；文字、标题都正常。
- 自动审计（页覆盖、链接、`math_lint`）全部通过——它们只看结构，不看像素内容。

## 2. 根因：白色遮挡块 + 退出动画

课件作者常用这个手法做"逐步揭晓"：

1. 在答案/波形上盖一块**白色、无边框的矩形**（z 序在内容之上）；
2. 给这块矩形加**退出动画**（擦除、淡出、消失）；
3. 放映时点一下，白块消失，答案露出来。

PowerPoint 的 `Slide.Export` / `Presentation.Export` **不执行动画**，它渲染的是
形状的静态状态：白块还在，答案被盖住。

> 关键认知：`Export` 不是"动画第 1 帧"，而是"所有形状按静态属性画一遍"。
> 入场动画（Appear/Wipe）的形状静态就是可见的，所以入场动画不会导致缺内容；
> **只有"靠退出动画才能消失"的形状会污染导出**。

## 3. 为什么两种自动检测都抓不到

| 检测手段 | 为什么无效 |
|---|---|
| 修复前后像素比对 | 不删形状、只删动画效果时，白块两次都在，比对结果 0 差异，会误判"导出没问题" |
| PNG vs PDF 交叉比对（`check_render_fidelity.py`） | PNG 和 PDF 是同一套静态渲染，两边都盖着，逐页一致 |
| 空白页检测（ink ratio） | 白块本身有面积，页面 ink 不低，不会被判空 |

**结论：遮挡块只能在渲染阶段处理，事后审计发现不了。**

## 4. 诊断：找出带退出动画的形状

```python
import win32com.client
pres = ppt.Presentations.Open(path, ReadOnly=True, Untitled=False, WithWindow=False)
for slide in pres.Slides:
    seq = slide.TimeLine.MainSequence
    for i in range(1, seq.Count + 1):
        e = seq.Item(i)
        if e.Exit == -1:            # msoTrue；入场是 0，退出是 -1
            print(slide.SlideIndex, e.Shape.Name, e.EffectType)
```

判断是不是"遮挡块"，再看形状属性：

- `Fill.ForeColor.RGB = 16777215`（纯白）、`Line.Visible = 0`（无边框）；
- 尺寸较大（常见 300×70 pt 以上），位置压在正文/图上；
- `Shapes(k)` 的序号大于被盖内容的序号（k 越大越靠前）。

## 5. 修复（已内置在 `render_pptx.py`）

对每个幻灯片：

1. 扫 `MainSequence` 与 `InteractiveSequences`，收集 `effect.Exit == -1` 的目标形状
   （按 `Shape.Id` 去重）；
2. **删除这些形状**——它们在放映结束时就该消失；
3. 再按 `Item(1).Delete()` 清空剩余动画效果，其余形状停在静态最终位置；
4. `time.sleep(0.6)` 让版面定稿，再 `Export`。

配置项：

- 默认启用；`--keep-animations` 退回"原样导出"（用于需要复核差异时）。
- 日志 `final state: slides=N removed_shapes=M removed_effects=K`：
  **M > 0 就说明这套课件有遮挡块，M 就是被揭开的块数。**

## 6. 验收方法

1. 修复前后各导出一份到不同目录，逐字节比对，列出变化页：
   ```bash
   python - <<'PY'
   from pathlib import Path
   a, b = Path('render/old'), Path('render/new')
   print([p.name for p in sorted(a.glob('*.png'))
          if (b / p.name).exists() and p.read_bytes() != (b / p.name).read_bytes()])
   PY
   ```
2. 对变化页做"强差异"定位（`ImageChops.difference().point(lambda v: 255 if v > 40 else 0)`），
   看 bbox 是否落在原来那块空白上；再目视确认新增内容合理。
3. 注意区分两类变化：bbox 面积大（几万像素）= 揭开了内容；只有几十像素 = 字体抗锯齿抖动。

## 7. 真实案例（通信原理第7版课件，2026-11-03）

- 11 个课件 / 772 页，其中 **31 页**被遮挡块影响：第7章 15 页、第10章 6 页、
  第5章 4 页、第6章 3 页、第11章 2 页、第2章 1 页；第1/3/4/12 章为 0。
- 典型：第7章幻灯片 9 用两块 340×75 pt 白矩形盖住 $s_1(t)\cos\omega_1t$ 与
  $s_2(t)\cos\omega_2t$ 两路 2ASK 波形；幻灯片 11 用 5 块白块盖住 c、d、位定时、e
  四行各点波形。修复后这些波形全部露出。
- 该课件共 901 个动画效果，其中 24 个是退出（`Exit == -1`），全部集中在 9/10/11/19/25/33 等页。

## 8. 同类但不同的情况

| 情况 | 表现 | 处理 |
|---|---|---|
| 入场动画 | `Export` 静态就包含，不会缺 | 无需处理（删效果只为稳妥） |
| 动作路径 | 形状静态位置在路径起点，终点内容偏移 | 本次未遇到；若遇到需按 `MotionEffect.ToX/ToY` 平移形状 |
| 嵌入视频/GIF | `Export` 只取首帧 | 在笔记里注明"该页含视频，静态图仅首帧" |
| 内容在画布外 | 编辑区可见、放映和导出都不可见 | 用 `Shape.Left/Top/Width/Height` 判断是否完全在画布外 |
