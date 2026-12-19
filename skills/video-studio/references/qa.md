# 检查体系（复用三 skill 的现成工具，不重复造轮子）

原则：**渲染前用工程师具全量本地跑完，渲染后用抽帧人眼+像素脚本收尾**；门禁不过不进渲染，重叠/压字/错字不带病交付。

## 1. 三档 QA（统一口径）

| 档 | 时机 | 手段 | 通过标准 |
|---|---|---|---|
| A 阶段门禁 | 渲染前 | 引擎自带检查（下表） | 0 error；PASS 全 true |
| B 段落抽帧 | 每段完成后 | contact sheet 分区读 | 无重叠/溢出/错字/空帧 |
| C 整片回抽 | 拼装后 | 成片回抽 + 跨段巡检 | 接缝、调色、音量、字幕带一致 |

## 2. 每引擎现成工具索引

### Remotion explainer-video-pipeline（`D:\skills\explainer-video-pipeline\assets\tools\`，全套现成）
- `preflight.py` — 开工前预检
- `gate_episode.mjs` — 零积分门禁：全量本地审计一次跑完再汇总
- `qa_stills.mjs` — 一次 bundle 抽全片 stills（第 f 帧 = 第 i 场第 p 时间点）
- `qa_pixels.py` — 像素体检：空帧（ink 覆盖 < 0.4%）、出框；字幕亮属正常，勿误报
- `qa_scene_video.py` — 成片回抽
- `adjudicate_overlaps.py` — 静态求交 / bbox 探针，重叠裁决
- `audit_formulas.py`、`audit_components.mjs`、`check_marks.mjs`、`check_ranges.mjs` — 公式、组件、锚点、范围审计
- `check_script.py`、`check_narration.py` — 剧本与旁白 lint（TTS 念符号、数量级措辞）
- `mix_audio.mjs`（两遍 loudnorm）、`make_srt.mjs`、`fingerprint.mjs`、`render_scene_relay.mjs`（逐场接力）

### manim-hybrid-pipeline（四道自动防线，零额外渲染时长）
1. `finish(T, b, 组...)` 场景内 AABB 布局自检——重叠深度 >0.12 单位或越安全框 → `LAYOUT-FAIL` 拦段；改自检逻辑必跑 `_selftest_overlap.py`。
2. 缺字守卫：GDI `GetGlyphIndicesW`，必须带 `GGI_MARK_NONEXISTING_GLYPHS=1`。
3. 合成硬门：自读 `audit_report.json`，PASS≠true 拒跑；审计退出码不许用管道截断后判断。
4. 一张图目检：`contact_sheet` 拼图 + 清单（遮挡/字幕带/tofu/贴边）。

纯 Manim（不走混线）时：`manimce-best-practices` 新增节的 bbox 断言（`boxes_overlap()` 逐对判交）+ `manim -s` 出海报静帧目检。

### HyperFrames
- `npx hyperframes check` — lint + runtime + layout + motion + contrast 一条命令；`content_overlap` 是 error
- `lint --json / --verbose`；`snapshot --at / --range / --composition` → contact sheet；`compare / grade-compare`（对参考片）
- 已知噪声：caption 词的 `text_box_overflow` 假阳性；`id_requires_css_escape` 警告对 `getElementById` 无害；数字开头的 `querySelector(".01-…")` 会真抛 SyntaxError
- 通用兜底：`video-studio/scripts/qa-frames.sh`（每时间戳一条 ffmpeg + 重复帧哈希自检）

## 3. 固定检查顺序

1. **门禁**：preflight / check / gate_episode / 四道防线，全部本地，0 error 才渲染。
2. **段落抽帧**：每场取 4 个点（约 0.35 / 0.6 / 0.85 / 0.97 帧位比例），contact sheet 分区读——左半区、密集标签簇、角落装饰先看。
3. **整片回抽**：接缝底色、调色一致、音量跳变、字幕带。
4. **公式/数字审计**：屏上每个数当场算或查证；带数字的场必须有审计脚本且全 PASS。
5. **交付前清单**：见 §5 交付合同。

## 4. 缺陷目录（真实案例：症状 → 根因 → 修法）

- **文字压图/互相覆盖**：Σ 下标压分数、β 标签挤在一起、标题压上一块边框 → 缺分区与 bbox 判交 → 先分区，断言 bbox 相交为空。
- **贴边溢出**：计数器组缺 `position: absolute`（left/top 不生效贴左上角）；数字组越画布 4px → 抽帧看左半区 + check 的 canvas_overflow。
- **错字**：实体码写错（"原斐/锁划"应为"原料/锋利"）→ 上屏文案发布前通读一遍；图表数字零错误是硬底线。
- **字形缺失**：雅黑无 `↔⇄⇌`（U+2194/21C4/21CC 是 tofu）→ 用 `←→`；CJK 断 fallback 同样会豆腐。
- **空帧/空窗**：ink 覆盖 <0.4%；开场 7–10 秒空窗 → 舞台框 + 分区标题 + 幽灵轮廓，不提前铺满。
- **假动画**：同一场两个时间点差分，ink 变化 <1% = 基本没动（"电路不动"被判 PPT）。
- **投影混用**：同一段俯视/正视来回切造成方位感丢失；镜像题左右轴侧视不可见 → 先定投影再画图。
- **工程坑**：ffmpeg 多输入 `-ss/-i` 不加 `-map` 会全抽第 0 帧（脚本已内置哈希自检）；assemble-index 重建 index.html 会重置 GSAP 引用回 CDN（重建后必须再归一）；snapshot 偶发竞态抽到空白帧（先看 contact sheet 对应格）。
- **音频**：烧字幕偏移要加段全局偏移 + 段内 lead；TTS 念符号/数量级措辞走旁白 lint；换配音整片固定一个语速，不逐句变速。
- **审查纪律**：suspect 清单不进阻断集（co-visible ≠ 相撞）；硬错误与可选优化分级，报告分开写。
