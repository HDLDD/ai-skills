# 笔记审计标准

`scripts/verify_notes.py` 的目标是让“漏页、缺图、断链、公式坏掉”变成可机器检查的问题。

## 运行

```bash
python scripts/verify_notes.py \
  --course "<vault>/<课程名>" \
  --coverage "<work>/<course>/coverage.json"
```

没有 `coverage.json` 时只做通用检查（链接/图片/公式/模板），不做页覆盖。

## HARD（必须为 0）

- 应显示的页没有整页图。
- 整页图被重复引用。
- 被排除的页仍被引用。
- 图片文件不存在。
- Wiki 链接无法解析。
- 行内 `$` 数量为奇数。
- 残留 `\[` 或 `\(`。
- 公式 `\text{}` 内出现中文。
- 出现“这页讲什么”套话。
- 出现“课件原页（完整）”式文末堆图。
- 课程笔记 frontmatter 缺 `course/chapter/source`，或缺 `slides/source_slides/pages`。

## SOFT（建议处理）

- 页序异常。
- 使用了 `\boxed`（Obsidian 兼容性需验证）。
- 图注与页号可能不一致。
- 正文没有被本章索引收录。

## 图片命名

```text
<prefix>-slide-NN.png   # PPTX
<prefix>-page-NN.png    # PDF
```

- 前缀与章对应，例如 `ch1`；
- 两位页码；
- 文件名全局唯一，避免跨章覆盖。

## 公式检查

Obsidian 默认 MathJax：

- 行内：`$...$`
- 独立：`$$...$$`
- 不支持/不稳定的写法：`\[...\]`、`\(...\)`、`\boxed`、`\text{中文}`。

单位与条件尽量放在公式外，例如：

```markdown
$$
H=-\sum_{i=1}^{M}P(x_i)\log_2 P(x_i)
$$

单位：bit/符号。
```

## 链接检查

Wiki 链接优先写 vault 内完整路径：

```markdown
[[课程名/第1章 绪论/00-本章索引|第1章 绪论]]
```

不要写 `[[../x]]`；不要只写 `[[00-本章索引]]`，因为不同课程可能重名。

## 人工复核

机器只能检查结构和字符串，不能判断：

- 图注是否真的对应这页；
- 公式推导是否讲对；
- 补充内容是否越界；
- 合并后的知识点是否仍然连贯。

每章至少抽 2–3 页核对整页图、图注和正文。
