# HyperFrames 引擎速查（本机）

权威流程走 `C:\Users\31037\.agents\skills\hyperframes`（入口路由）→ 匹配路线的 workflow skill（短片讲解 = `faceless-explainer` 的 7 步门禁）。本文件只补本机事实与实测坑。

## 环境

- skill 栈目录：`C:\Users\31037\.agents\skills`（hyperframes / faceless-explainer / hyperframes-core / hyperframes-animation / hyperframes-cli …）
- CLI：`npx hyperframes`，项目 pin `hyperframes@0.10.15`；开工前可 `npx hyperframes@latest upgrade --project . --check` 探针（只读）
- 初始化：`npx --yes hyperframes init "<dir>" --non-interactive --example=blank --skill=faceless-explainer`

## 离线/大陆网络四坑（2026-12 实测）

1. `npx hyperframes skills update` 拉 GitHub manifest 必挂 → 用本地已装 skill 版继续，如实报告。
2. `hyperframes usage --json` 返回 `status: unknown` → 不许猜额度；范围决策（时长/旁白）交给用户（问卷式）。
3. init 离线时 **字体不 staging**（无 assets/fonts/）→ CJK 用系统字体 + 每帧 HTML 里 `@font-face { src: local(...) }` 声明（微软雅黑/宋体/Consolas/Georgia），lint 的 `font_family_without_font_face` 即清零；渲染机是本机 Chrome，local() 有效。
4. GSAP 默认从 jsdelivr CDN 加载 → `curl` 同版本到 `assets/vendor/`，把 index.html 与各帧模板里的 `<script src>` 全改本地路径。注意 assemble-index.mjs 会重建 index.html 并写回 CDN pin（还带 integrity），重建后要再改一次。

## faceless-explainer 关键门禁速记

- BRIEF.md：workflow/flow/message/aspect/language/length/narration；无声片 `music: none` + 帧 `voiceover: ""` + 无 SCRIPT.md → 音频步干净跳过。
- Step 4 富化 STORYBOARD.md：每帧 time-coded Scene 窗口 + focal/roles + blueprint 姿态 + 一个 `## Video direction`。
- **packet 48KB 硬上限**：`frame-packets.mjs` 会把 blueprint 全文 + 引用到的 rule 全文内联进每帧 packet。kinetic-type-beats 一个就 29KB——大 blueprint 改 `blueprint: (Compose — …)` 姿态（signature 写进 shot sequence 散文），并精简每帧引用的 rule 数。
- Step 5 worker 兜底：子代理 403（额度低）时主会话按 `_role.md` 契约自己写缺的帧；worker 版式范例可参照已交付帧。
- 共享几何常量（跨帧像素对齐的舞台/坐标）由主代理在派单 prompt 里统一下发，别各 worker 自己发明。
- Step 6：transitions inject/verify → lint → check → snapshot contact-sheet 逐看 → `preview --background`（交付前给人审）→ 保留唯一渲染确认问题。
- 已知假阳性：check 的 `text_box_overflow` 若命中 caption 词（#caption-word-*）忽略；命中帧元素才动手。lint 的 `id_requires_css_escape` 对 `getElementById` 无害，但 `querySelector(".01-...")` 会真抛 SyntaxError——数字开头一律 `[class~="..."]` 属性选择器。
- 无 `position: absolute` 的内层定位块（left/top 写了不生效、贴左上角）是 check 之外抽帧才能发现的坑——QA 抽帧必须看左半区。
