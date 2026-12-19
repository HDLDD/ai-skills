---
name: anim-style-reel
description: 制作真正的“多种动画风格”样片/混剪，而不是给同一镜头换背景：动态字体、黏土定格、二维赛璐珞、低多边形 3D 穿越、关节纸偶、像素/故障六种动画语言，各 4–5s，可拼 20s 混剪。当用户说“各种风格”“动画风格”“六种都做”“风格样片/混剪”“不要只换背景”“换背景不算风格”，或点名定格动画、纸偶、像素/故障、动态字、低多边形 3D 短片时使用；也适用于把同一主题拆成多套动画语言的提案。内含 HyperFrames、Blender、ffmpeg 全流程、可复用模板与 QA 脚本。
---

# 多动画技法样片 / 混剪（anim-style-reel）

参考实现：`A:\making video\videos\anim-reel-6`（六条 4s + 20s 混剪，已验收）。
同目录 `assets/templates/` 是这次真实跑通的 HyperFrames 页面、两个 Blender 脚本和声床脚本。

> 底线：**换动画语言，不是换皮肤。** 背景、材质、配色变了，但镜头、运动、构图、内容没变，就不算风格。
> 判断方法：把颜色和背景全部去掉，只看运动；六条仍应能被区分。再把声音去掉，只看节奏；六条仍应不同。

---

## 0. 先写“技法表”，再动手

开工前先填这张表，每行都必须有不同的“运动语法”和“内容动作”：

| 技法 | 这条要证明什么 | 运动语法 | 声音签名 | 工具 |
|---|---|---|---|---|
| 动态字体 | 排版就是角色 | 字块裁切、位移、反色、闪白 | 打字机 + 低频冲击 | HyperFrames |
| 黏土定格 | 手工、可触摸 | 12fps 步进、逐帧微抖、挤压 | 纸黏土轻响 + 木琴 | Blender |
| 二维赛璐珞 | 分镜与夸张动作 | 逐格线条、肢体摆动、盖章 | 铅笔 + 脚步 + 印章 | HyperFrames/SVG |
| 低多边形 3D 穿越 | 空间、速度、抵达 | 快速 dolly、穿屏、镜头拉近 | 上升合成器 + 冲击 | Blender |
| 关节纸偶 | 层叠、手工机关 | 关节分段、剪刀、画框落下 | 纸步 + 剪裁 + 滑纸 | HyperFrames/SVG |
| 像素/故障 | 信号与失真 | 像素步进、扫描线、切片错位、倒计时 | 8-bit + CRT + 倒计时 | Canvas 2D |

如果只能填出“同一个镜头 + 不同背景”，说明还没找到风格，继续想。
共享一个母题（例如 CUT）可以，但构图、镜头逻辑、运动、声音必须各走各的。

---

## 1. 交付结构

```
<project>/
  clips/
    01-kinetic-type.mp4
    02-stopmotion-clay.mp4
    03-cel-2d.mp4
    04-flythrough-3d.mp4
    05-paper-cutout.mp4
    06-pixel-glitch.mp4
  out/
    <name>-montage-20s.mp4
    contact-sheet-styles-6.jpg
    contact-sheet-montage.jpg
```

- 单条：1920×1080、30fps、4–5s、48kHz 立体声、约 -16 LUFS、真峰值 ≤ -1.5 dBTP。
- 混剪：6 × 3.333s = 20.000s；顺序建议 2D→3D→2D→3D→2D→2D，避免连续同质感。
- 每条必须有独立声床；不要把同一条音乐铺满六条。

时间预算（六条，一人一机）：概念/技法表 20–30min；四条 2D 60–90min；黏土 30–45min（渲染约 2min）；3D 穿越 60–90min（渲染 15–20min）；声床 20min；混剪与 QA 30min。

---

## 2. 工程初始化

### HyperFrames（四条 2D）

```bash
mkdir <project>-2d && cd <project>-2d
npx --yes hyperframes@0.8.221 init   # 或手写 index.html + package.json
```

- 版本钉在 `0.8.221`；`npm run check`、`npm run render`。
- 渲染输出在 `renders/`，不是 `out/`。
- 系统字体必须在 CSS 里写 `@font-face { font-family: "..."; src: local("..."); }`，否则 check 报 `font_family_without_font_face`。
- 参考页面：`assets/templates/hyperframes_2d_reel.html`（16s，四场，真实可渲染）。
  它引用了 `assets/fonts/NotoSansSC-VF.ttf`、`assets/fonts/NotoSerifSC-VF.ttf` 与 `assets/audio/*.wav`；复制后补齐这三个资源，或改成本机字体/自己合成的 wav。

### Blender（两条 3D）

- 本机：`A:\blender.exe`，Blender 4.2.3 LTS，EEVEE Next。
- 模板：`assets/templates/blender_stopmotion.py`、`assets/templates/blender_flythrough.py`。
- 复制后先改顶部的 `OUT` 路径与素材参数；两个脚本都自带“单帧测试”开关，见第 5 节。

---

## 3. 2D 四条：HyperFrames / SVG / Canvas

### 3.1 动态字体（无图像）

内容：`MAKE` / `A` / `FILM` 三次入场 → 整体反色、缩位 → 线框 → `CUT` 盖章 → 闪白。
关键不是字体好看，而是**排版自己演戏**：裁切揭示、位移、反色、参考线、画面框、闪白。

- 0.1s MAKE 从下方裁切进入；0.75s A 旋转弹入；1.25s FILM 从右滑入。
- 2.0s 背景翻黑，三词缩位到左上；2.15s 画框出现；3.15s CUT 弹出。
- 3.86s 白闪 0.04s，给混剪留切点。

### 3.2 二维赛璐珞（火柴人分镜）

内容：三格分镜（RUN / JUMP / LAND），火柴人从左跑到右，跳起，落地，红框 + `CUT!` 印章。
用 SVG 画人，四肢是嵌套 `<g>`，每帧用 `setAttribute("transform", ...)` 改关节角；跑步相位加 `Math.PI/4` 偏移，避免手脚重叠。

### 3.3 关节纸偶

内容：纸片城市（多层色块 + 纸阴影），关节小人走过，剪刀从右侧入画，剪下画框，画框落下定格。
- 纸感来自：`feDropShadow` 硬阴影、分层前后景、每层不同视差、纸纹颗粒。
- 关节人：大腿/小腿、上臂/前臂各一层 pivot；走路由相位驱动，停下时抬手指向画框。
- 剪刀是一个 `<g>`，外层父 `<g transform="translate(1560,430)">`，**不要**把 `translate` 和 GSAP 的 `x` 放在同一个 `<g>` 上（见第 7 节）。

### 3.4 像素/故障

内容：160×90 canvas 画 CRT 城市，放大到 1920×1080，`image-rendering: pixelated`；像素小人走路；故障切片；3-2-1 倒计时；闪白。
- 低分辨率 canvas + 关闭平滑，是像素感的根，不是加马赛克滤镜。
- 故障：离屏 canvas 拷贝整屏，再随机切 6–12 条横带，左右错位 4–20px，叠品红/青色偏移。
- 倒计时在 `p>0.8` 后画；闪白在 `p>0.96` 后按 `(p-0.96)/0.04` 提升 alpha。
- GSAP 只驱动一个代理对象 `{p:0}`，在 `onUpdate` 里重绘，保证可 seek。

### 2D 共同约束

```
<div id="root" data-composition-id="main" data-start="0" data-duration="16"
     data-width="1920" data-height="1080">
  <section class="scene clip" data-start="0" data-duration="4" data-track-index="0">…</section>
  …
  <audio id="bed-kt" src="assets/audio/kt.wav" data-start="0" data-duration="4"
         data-track-index="10" data-volume="0.55"></audio>
</div>
```

- 每个音频必须唯一 `id`，否则渲染静音（`media_missing_id`）。
- GSAP 时间线必须 `paused:true`，`window.__timelines["main"] = tl`，并在 `document.fonts.ready` 后 `tl.seek(0)`。
- `npm run check` 要 0 error；12px 小标签的 `text_below_floor`、SVG 关节的 pivot 警告可以接受。
- 文字遮挡/对比度：check 报 `text_occluded` / 对比度 < 4.5 就改，不要靠“看起来还行”。

详细代码与逐条修法：`references/hyperframes-2d.md`。

---

## 4. 3D 两条：Blender

### 4.1 黏土定格（12fps 步进）

内容：黏土摄影机、双胶片盘、场记板、戴帽小人、黏土 `CUT` 字。
- 场景帧率设 **12fps**，总 48 帧；所有关键帧插值 `CONSTANT`，逐帧打关键帧；相机每帧加 ±0.01 的确定性抖动（`sin` 噪声），这是“手摆”的来源。
- 黏土材质：Principled + Noise→Bump（指纹/颗粒）+ Displace（Clouds，strength 0.02）；几何先 Bevel 再 Subsurf，圆但不塑料。
- 胶片盘：深 mustard 盘体 + 浅 mustard 辐条 + 红轴心；辐条要凸出盘面，否则看不见。
- 场记板在 2.17s 合上；小人手臂每 2 帧换一次角度（6fps 的抽帧感）。
- 世界光 + 大面积 key/fill/rim；相机 f/4，focus 对摄影机机身；AgX Punchy。
- 渲染：1920×1080，24 samples，PNG 序列；`ffmpeg -framerate 12 -i f_%04d.png -i clay.wav -vf "noise=alls=4:allf=t+u,fps=30,format=yuv420p"`。颗粒必须在 `fps=30` 之前加，这样每一张定格仍有自己的颗粒。

### 4.2 低多边形 3D 穿越

内容：霓虹电影城市，街道两侧低模楼、窗带、胶片盘地标，尽头是青→紫→品红的 `CUT` 大屏；相机从街口冲到屏前，最后闪白。
- 120 帧 @30fps；EEVEE Next 16 samples；motion blur 0.35；Compositor `Glare / FOG_GLOW`，`mix=-0.3`。
- 楼体是倒角盒子 + 平面着色；靠窗带、店面、屋顶灯条建立节奏，不靠贴图。
- 大屏：`Generated → Separate XYZ(Y) → ColorRamp(青/紫/品红) → Emission Color`，强度 2.2；文字 `CUT` 是 3D Text，白色自发光。
- 相机 4 个关键帧：街口低机位 → 街中 → 抬升 → 屏前；焦距 24→31；Bezier + AUTO_CLAMPED。
- 路面反射用几条细长的自发光色带假造，比开光追便宜。
- **闪白板**默认 scale=0.001，只在最后 6 帧放大；不要让它全程挡在屏幕前（会把渐变屏挡成棕色）。
- 渲染前先用 `HF_TEST=45 blender -b --python flythrough.py` 出单帧，检查构图/曝光/屏幕渐变，再跑全片。全片约 15–20min。

详细材质、灯光、相机与踩坑：`references/blender.md`。

---

## 5. 声音设计：一条一个“声音签名”

不要六条共用一条 BGM；每条至少要有 2 个只属于它的声音：

- 动态字：打字机击键、低频 impact、反色 whoosh。
- 黏土：轻黏土拍击、木琴、胶片盘马达、场记板“啪”。
- 赛璐珞：铅笔沙沙、脚步、印章落地。
- 3D 穿越：上升 drone、whoosh、四拍 kick、抵达冲击。
- 纸偶：纸步、剪刀两下、纸张滑落。
- 像素：8-bit 方波、CRT 行频、故障噪声、倒计时 beep。

合成要点：48kHz 立体声，短 fade，峰值先留 0.6；每条时长与画面严格 4.000s。
电平不要用单遍 `loudnorm`（4s 短片会飘）：先测 raw integrated，再用固定增益打到约 -16 LUFS，最后过 `alimiter=limit=0.6~0.75:level=disabled`。`level` 一定要 disabled，默认 auto-level 会把安静段抬起来。AAC 还会产生约 1dB 的 inter-sample 过冲，所以 limiter 要留 -2.5dB 左右。

参考：`assets/templates/blender_beds.py`（黏土/穿越两条的真实声床），`references/montage-qa.md`（测量与增益表）。

---

## 6. 20s 混剪

6 段 × 3.333s。入点不是“每段开头”，而是每段的**包袱**：

| # | 片段 | 入点 | 理由 |
|---|---|---|---|
| 1 | 动态字 | 0.60s | 跳过起手，保留 CUT + 白闪 |
| 2 | 黏土 | 0.00s | 保留场记板 2.17s 的“啪” |
| 3 | 赛璐珞 | 0.40s | 结尾盖章 CUT! 在 3.6s |
| 4 | 3D 穿越 | 0.36s | 结尾冲击在 3.68s，正好切走 |
| 5 | 纸偶 | 0.50s | 剪刀 + 画框落下都在后 1.5s |
| 6 | 像素 | 0.67s | 倒计时 + 闪白都在最后 0.7s |

用 `scripts/build_montage.py` 一条命令拼：

```bash
python scripts/build_montage.py \
  --clips clips/01.mp4,clips/02.mp4,...,clips/06.mp4 \
  --in 0.6,0,0.4,0.36,0.5,0.67 \
  --out out/montage-20s.mp4
```

脚本内部做 `trim → setpts → fps=30 → concat`，音频做 `volume → alimiter(level=disabled) → afade`，片尾 0.14s fade-to-white；这些参数都可以在脚本顶部改。想让结尾更“收”，把白闪换成 0.2s 黑场，但不要在白闪中间做长淡出，会变成灰。

---

## 7. QA：必须真的跑

1. 2D：`npm run check` 0 error；再 `npx hyperframes@0.8.221 snapshot --at 1.2,5.2,9.2,11.4,15.7`，逐张看。
2. Blender：先单帧测试；看构图、曝光、屏幕渐变、闪白是否挡屏。
3. 单条：`ffprobe` 看 1920×1080/30fps/4s；`ffmpeg -v error -i x.mp4 -f null -` 解码；测 integrated/true peak。
4. 混剪：抽 4×4 联系表 + 切点前后各 0.03s 的切点表，确认没有黑帧/错位；整片解码。
5. 听感：至少确认每条有自己的声音签名、切点不炸、结尾不突然截断。

`scripts/qa_reel.py` 把这些串起来：

```bash
python scripts/qa_reel.py out/montage-20s.mp4 \
  --cuts 3.333,6.667,10,13.333,16.667 \
  --sheet out/contact-sheet-montage.jpg \
  --cut-sheet out/cut-boundaries.jpg
```

本机 ffmpeg 的 `drawtext` 会段错误：不要用 drawtext 做标签/字幕，用 HyperFrames/Blender 里的文字对象，或预先做好的 PNG 叠加。

---

## 8. 症状 → 病因 → 修法（这次真实踩过的）

| 症状 | 病因 | 修法 |
|---|---|---|
| 2D 渲染完全没有声音 | `<audio>` 缺唯一 `id` | 每个音频加 `id="bed-*"` |
| check 报 `font_family_without_font_face` | 用了系统字体但没声明 | 加 `@font-face { src: local(...) }` |
| 火柴人手臂消失/穿进身体 | 四肢 GSAP `x` 覆盖了 SVG 的 `transform`，或 pivot 太靠内 | 用父级 `<g>` 承担位移；pivot 外移，跑步相位加偏移 |
| 剪刀出现在画面中央 | 动画 `x` 覆盖了外层的 `translate` | 把 `translate` 放到父 `<g>`，动画只动内层 |
| 黏土小人悬空/腿不见了 | 腿按绝对坐标建在了相机下面，再 parent 到小人 | 按小人世界坐标建腿，再 parent |
| 黏土 CUT 字被画面裁掉 | 前景字太靠前/太大 | 往后退 0.3–0.4、缩小 10–15%，或把相机 aim 下移 |
| 3D 大屏是棕色/没有渐变 | 闪白板一直挡在屏前 | 闪白板初始 scale=0.001，最后几帧再放大 |
| 3D 城市全是黑剪影 | 环境光和补光太弱、楼体颜色太深 | 提高 world/fill，楼体提到中调，加侧光 |
| 混剪最后一帧变灰 | 白闪期间做了长视频淡出 | 只保留极短的 fade-to-white，或改成黑场收尾 |
| 单条响度够但真峰值 +2dBTP | `alimiter` 默认 auto-level，或 AAC 过冲 | `level=disabled`，limit 降到 0.6~0.75 |

更多逐条细节见三份 reference。

---

## 9. 复用清单

- [ ] 技法表六行都不同；遮住颜色仍可区分。
- [ ] 每条 4–5s，各自有声音签名；没有共用 BGM。
- [ ] 2D check 0 error；关键帧逐张看过。
- [ ] Blender 先单帧后全片；闪白/屏幕不挡主体。
- [ ] 单条与混剪都做了解码、响度、切点、联系表。
- [ ] 交付目录只留成品与两张联系表，临时抽帧/测试图清理掉。

参考文件：

- `references/hyperframes-2d.md` — 四场 2D 的时间线、SVG/Canvas 代码与 check 修法。
- `references/blender.md` — 黏土定格与低模穿越的材质、灯光、相机、渲染参数。
- `references/montage-qa.md` — ffmpeg 拼片、入点表、响度、QA 命令。
- `assets/templates/` — 真实跑通的 HTML/Blender/声床脚本，依赖说明见 `assets/templates/README.md`。
