# HyperFrames 2D 四场：实现细节

对应模板：`assets/templates/hyperframes_2d_reel.html`（16s，四场，HyperFrames 0.8.221）。
本文只讲“为什么这样写”和真实踩坑；完整 DOM/JS 直接看模板。

## 1. 组合契约

```html
<div id="root" data-composition-id="main" data-start="0" data-duration="16"
     data-width="1920" data-height="1080">
  <section class="scene clip" data-start="0"  data-duration="4" data-track-index="0">…</section>
  <section class="scene clip" data-start="4"  data-duration="4" data-track-index="0">…</section>
  <section class="scene clip" data-start="8"  data-duration="4" data-track-index="0">…</section>
  <section class="scene clip" data-start="12" data-duration="4" data-track-index="0">…</section>
  <audio id="bed-kt"  src="assets/audio/kt.wav"  data-start="0"  data-duration="4" data-track-index="10" data-volume="0.55"></audio>
  <audio id="bed-cel" src="assets/audio/cel.wav" data-start="4"  data-duration="4" data-track-index="11" data-volume="0.55"></audio>
  <audio id="bed-cut" src="assets/audio/cut.wav" data-start="8"  data-duration="4" data-track-index="12" data-volume="0.55"></audio>
  <audio id="bed-px"  src="assets/audio/px.wav"  data-start="12" data-duration="4" data-track-index="13" data-volume="0.55"></audio>
</div>
```

- 根节点属性缺一不可；每场是 `.clip`，有自己的 `data-start/duration/track-index`。
- 音频元素必须有**唯一 id**。没有 id 时渲染器不会把它算进时间线，成片静音，且不一定报错。
- 场与场之间硬切，不做转场；20s 混剪会在这些硬切上二次切。

时间线：

```js
const tl = gsap.timeline({ paused: true });
/* …所有 from/to，绝对时间 = 场景全局秒数… */
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
document.fonts.ready.then(() => tl.seek(0));
```

时间全部写全局秒（0–16），不要写“场景内相对秒”。渲染器 seek 到某一帧时，GSAP 必须能只靠 `tl.seek` 还原，所以不要用 `setInterval`、`requestAnimationFrame` 或随机数驱动画面。

---

## 2. 场一：动态字体（0–4s）

结构：全屏背景 + 网格 + 三个词 + 画框 + 红线 + CUT + 闪白。
关键帧：

| 时间 | 动作 |
|---|---|
| 0.10 | `MAKE` 从下往上裁切进入（`clip-path: inset(0 0 100% 0)` → 0） |
| 0.75 | `A` 从 0 旋转 90° 弹入，`back.out(1.7)` |
| 1.25 | `FILM` 从 x=1150 滑入，同时 `clip-path` 从左揭示 |
| 2.00 | 背景翻黑，网格反色，标签/注释变浅色 |
| 2.05 | 三词缩到 0.56，重排到左上 |
| 2.15 | 画框淡入 |
| 3.05 | 三词淡出 |
| 3.15 | `CUT` 弹出（0.18s，`power4.out`） |
| 3.55 / 3.60 / 3.65 | CUT 左右各抖 0.05s |
| 3.86 | 白闪 0.9 → 0.08s 内消失 |

注意：
- 字体要大、要粗；小字只做标签（12px 的标签会触发 `text_below_floor` 警告，不影响出片）。
- 反色时连同网格、标签一起改，不能只改背景。
- `clip-path` 动画比 `width` 动画省事，也不会让文字重排。

---

## 3. 场二：二维赛璐珞（4–8s）

画三格分镜（RUN / JUMP / LAND），每格有手绘边框和标题。火柴人从第一格跑到第三格，跳一下，落地后出现红框和 `CUT!` 印章。

火柴人 SVG 结构（简化）：

```html
<g id="cel-char">
  <g id="cel-leg-b" transform="translate(-10,-2) rotate(0)">
    <rect x="-6" y="0" width="12" height="46" rx="6"/>
  </g>
  <g id="cel-arm-b" transform="translate(-14,-58) rotate(0)">
    <rect x="-4" y="0" width="8" height="34" rx="4"/>
  </g>
  <circle cx="0" cy="-72" r="18"/>
  <!-- 身体、前腿、前臂同理 -->
</g>
```

每帧：

```js
const phase = (frame * Math.PI * 2) / 8 + Math.PI / 4;
const s = Math.sin(phase);
cel.legB.setAttribute("transform", `translate(-10,-2) rotate(${(-s * 30).toFixed(1)})`);
cel.legF.setAttribute("transform", `translate(10,-2) rotate(${(s * 30).toFixed(1)})`);
cel.armB.setAttribute("transform", `translate(-14,-58) rotate(${(s * 22).toFixed(1)})`);
cel.armF.setAttribute("transform", `translate(14,-58) rotate(${(-s * 22).toFixed(1)})`);
```

要点：
- 左右腿/臂的 pivot 要横向错开（±10 / ±14），否则相位重合时两条腿叠成一条。
- 相位加 `Math.PI/4`，让第一帧不是“立正”而是迈步中，开场更像动画。
- 跳跃段不要用跑步相位；单独用一条 y 曲线，落地时压扁 0.9/1.1 再回弹。
- 印章 `CUT!` 在 3.6s：先大后小、带 -6° 旋转，同时整格红框出现，给混剪一个明确尾点。

---

## 4. 场三：关节纸偶（8–12s）

画面：奶油色背景、红色太阳、多层纸片城市（前/中/后三层，硬阴影），关节小人从左侧走到右侧；2.55s 剪刀从右下入画，3.1s 剪两下，3.3s 画框落下。

纸感的三件事：
1. 每层色块都有 `feDropShadow dx=14 dy=16 stdDeviation=0`（硬阴影，不是模糊投影）。
2. 背景层反向缓慢平移（-30px/4s），中景 +30px/4s，形成纸片分层。
3. 全屏加 3–5% 的纸纹/颗粒（CSS 噪点或半透明纹理）。

关节人：
- 腿：大腿 + 小腿两层 pivot；走路时髋角 ±25°，膝角只在摆腿时弯 38°。
- 手臂：肩 pivot 在身体边缘外（±42），前臂再一层 12° 弯；袖子和外套要有色差，否则手臂会糊在身体里。
- 停下后右臂抬到 -155°，指向画框。

剪刀的坑（真实踩过）：

```html
<!-- 正确：父级负责定位，内层只做动画 -->
<g transform="translate(1560,430)">
  <g id="cut-scissors">
    <polygon …/>
    <polygon …/>
    <circle …/>
  </g>
</g>
```

如果 GSAP 直接对带 `transform="translate(...)"` 的 `<g>` 做 `x` 动画，GSAP 会用自己的 transform 覆盖原属性，剪刀会跳到画面中央。父级定位 + 子级动画是通用解法。

---

## 5. 场四：像素/故障（12–16s）

```html
<canvas id="pxc" width="160" height="90"></canvas>
```

CSS：

```css
#pxc { width: 100%; height: 100%; image-rendering: pixelated; }
```

绘制全部在 160×90 坐标系里做，最后浏览器放大。所有坐标用整数，线宽 1–2px。

- 城市场景：深蓝夜空、楼块、随机窗灯、底部铁轨/站台、像素小人。
- 故障：`pxoff` 离屏 canvas 先拷贝整屏；当 `p>0.55`，随机切 6–12 条横带，左右错位 4–20px；再叠 2px 的品红/青色偏移。
- 倒计时：`p>0.8` 画圆环 + 数字；数字按 `p` 分段 3/2/1。
- 闪白：`p>0.96` 时 `globalAlpha = min(1,(p-0.96)/0.04)` 铺白。
- 整个绘制由 GSAP 代理驱动：

```js
const state = { p: 0 };
function draw() { /* 只读 state.p，不读 Date.now() */ }
tl.to(state, { p: 1, duration: 4, ease: "none", onUpdate: draw }, 12);
```

这样才能在任意帧被 seek 还原；如果用 `requestAnimationFrame` + 时间戳，抽帧和渲染会不同步。

---

## 6. check / snapshot / render

```bash
cd <project>-2d
npx --yes hyperframes@0.8.221 check
npx --yes hyperframes@0.8.221 snapshot --at 1.2,5.2,9.2,11.4,15.7
npm run render
```

- check 必须 0 error。常见 error 与修法：
  - `media_missing_id`：音频缺 id。
  - `font_family_without_font_face`：系统字体没写 `@font-face`。
  - `text_occluded`：文字被别的元素盖住；删装饰元素或调整层级。
  - 对比度 < 4.5：改颜色，不要改字号糊弄。
- snapshot 输出在 `.hyperframes/artifacts/snapshots/<uuid>/`，逐张看关键帧；尤其看切点前 1–2 帧和动作的极值帧。
- 渲染 16s/1080p 约 25–35s（6 workers，本机）；输出在 `renders/`。

---

## 7. 2D 自检清单

- [ ] 四场是否各自有独立的运动语法（排版 / 线条 / 关节 / 像素），而不是同一套位移？
- [ ] 每个动作在 snapshot 里能对应上时间点？
- [ ] 有没有文字被遮挡、对比度不足、12px 以下正文？
- [ ] 音频是否每段都有声音，且不爆？
- [ ] 切点前是否有“包袱帧”（CUT、印章、画框、闪白）给混剪用？
