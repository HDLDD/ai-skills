# Blender 两条 3D：黏土定格 + 低模穿越

模板：
- `assets/templates/blender_stopmotion.py`（48 帧 @12fps，黏土片场）
- `assets/templates/blender_flythrough.py`（120 帧 @30fps，霓虹电影城）

本机 Blender 4.2.3 LTS：`A:\blender.exe`。EEVEE Next 的引擎名是 `BLENDER_EEVEE_NEXT`，不是旧版 `BLENDER_EEVEE`。

---

## 1. 黏土定格：为什么是 12fps

定格动画的“手工感”来自**不连续**：帧率低、位置不精确、光有轻微跳动。
所以场景帧率设 12，48 帧 = 4s；所有物体每帧打关键帧，插值 `CONSTANT`；相机每帧加确定性的微小抖动。

```python
sc.render.fps = 12
sc.frame_start = 1
sc.frame_end = 48

def jit(f, seed, amp):
    return ((math.sin(f * 12.9898 + seed) * 43758.5453) % 1.0 - 0.5) * 2.0 * amp

cam.location = (cx + jit(f, 1.3, 0.012), cy + jit(f, 2.7, 0.01), cz + jit(f, 3.9, 0.012))
```

渲染 PNG 序列，再用 ffmpeg 把 12fps 变成 30fps：

```bash
ffmpeg -framerate 12 -i frames/f_%04d.png -i clay.wav \
  -vf "noise=alls=4:allf=t+u,fps=30,format=yuv420p" \
  -c:v libx264 -crf 16 -c:a aac -b:a 192k -shortest stopmotion.mp4
```

`noise` 必须在 `fps=30` 前：每一张定格保留自己的颗粒，重复帧也共用同一张颗粒，才像逐格拍摄。反过来会变成 30fps 的均匀噪点。

### 场景搭建

坐标单位约 1 = 10cm。桌面 z=0，背景板 y=3.2。

- 摄影机机身：圆角盒 1.55×0.95×0.98，teal，放在 z=0.78；下面加一块深色底座（不然悬空）。
- 镜头：沿 Y 轴的圆柱 + 金色环 + 青色自发光玻璃。
- 双胶片盘：z=1.62，深 mustard 盘体 + 浅 mustard 辐条 + 红轴心。辐条必须比盘体更靠前（y 小 0.035），否则会埋进盘里看不见。
- 场记板：奶油色底板 + 红色拍板 + 白条纹；拍板挂在后缘的 hinge empty 上，2.17s 从 -30° 合到 0°。
- 小人：腿是两根胶囊，身体是压扁的球，头/帽子/眼睛；手臂挂肩部 pivot。腿要按小人的绝对世界坐标创建，再 parent 到根空物体，否则会留在世界原点（这次真实踩过）。
- `CUT` 字：Text → mesh，extrude 0.12，bevel 0.025，rotate X=90°，`align_y='BOTTOM_BASELINE'`，放在桌前 1.2 处，别太靠前/太大，否则被画幅裁掉。

黏土材质：

```python
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.6
noise = nodes.new("ShaderNodeTexNoise")   # Scale 22–30, Detail 8
bump = nodes.new("ShaderNodeBump")        # Strength 0.25–0.35, Distance 0.03
```

几何：Bevel（0.06–0.16，segments 2）+ Subsurf（1–2）+ Displace（Clouds，strength 0.02）。先倒角再细分，边缘是圆的但不是塑料。

灯光：大 area key（暖，900W，size 4.2）、fill（冷，320W，size 5）、rim（暖，700W）。相机 40mm、f/4、focus 对机身；AgX + Punchy。渲染 24 samples，约 2s/帧。

---

## 2. 低模穿越：城市是“发光条 + 倒角盒子”

120 帧 @30fps，4s。核心不是建模精细，而是**速度线和发光节奏**。

### 城市生成

- 街道沿 Y 轴，宽 12；楼在 x=±7.8 起，随机宽度 2.8–4.4、深度 2.8–4.6、高度 3.6–12.5。
- 每栋楼：倒角盒子（bevel 0.07，1 segment，平面着色）+ 临街窗带（薄自发光盒）+ 店面灯条 + 屋顶灯条，部分加天线。
- 远景点缀：x=±16–24 的深色高楼，带 3 个窗灯，建立纵深。
- 地面：深蓝黑、roughness 0.3、metallic 0.2；路面中央青色虚线，两侧品红边线。
- 假反射：几条 0.2 宽、4–8 长的自发光细条放在 z=0.016，靠近大屏；比开光追便宜，读起来像湿路面。
- 胶片盘地标：torus（major 2.1）+ 辐条 + 轴心，挂在楼侧，缓慢旋转。

### 大屏与太阳

大屏 19×10.4，位于 y=27，面向 -Y。材质：

```text
Texture Coordinate(Generated) → Separate XYZ(Y) → ColorRamp
  0.0  #ff2f7e
  0.52 #5a2ea6
  1.0  #2ee6e0
→ Principled Emission Color, Strength 2.2
```

文字 `CUT` 是 3D Text，extrude 0.24、bevel 0.035、白色自发光 6，放在屏前 0.45。
屏后放一个半径 8.5 的品红圆盘当“落日”，从屏上方露出半圆。

### 相机与速度

4 个关键帧（30fps）：

| 帧 | 位置 | 目标 | 焦距 |
|---|---|---|---|
| 1 | (0,-25,1.0) | (0,-4,3.0) | 24 |
| 40 | (0.5,-10,1.8) | (0,8,3.6) | 25 |
| 80 | (-0.5,3,3.1) | (0,20,5.2) | 27 |
| 120 | (0,13.5,4.7) | (0,27,6.5) | 31 |

Bezier + `AUTO_CLAMPED`。motion blur 0.35。相机的 y 从 -25 到 13.5，4s 内冲过 38.5 个单位；广角 + 接近屏时焦距变长，形成“抵达”。

### 闪白：不要让它全程挡屏

在屏前放一块 22×13 的白色自发光板，初始 `scale=0.001`，只在 f113 之前保持，f114 放大到 1，f117 自发光 26、f120 到 55。这样前 3.7s 大屏渐变可见，最后才白掉。

如果闪白板一直 full size，屏幕会被它挡住，渲染出来是棕色/灰色（这次真实踩过）。

### 灯光与后期

- Sun：暖橙色，从屏后方低角度打，energy 2.2。
- 大 fill：冷蓝 area，7000W，size 18，从镜头前上方照楼体。
- 两侧侧光：青 / 品红各 3500W，size 8，擦亮楼体侧面。
- 世界：深紫蓝 `#1b1940`，strength 1.25；太暗会全黑，太亮会洗掉霓虹。
- Compositor：`Glare / FOG_GLOW`，quality HIGH，threshold 1.1，size 7，`mix=-0.3`（负值是保留更多原图，不是没有效果）。
- AgX + Punchy；EEVEE 16 samples；motion blur 0.35。

### 先单帧，再全片

模板带一个环境变量开关：

```bash
HF_TEST=45 A:\blender.exe -b --python flythrough.py
```

它只渲染第 45 帧到 `fly_test_.png`，用来检查构图、屏幕渐变、楼体曝光。全片 120 帧约 15–20min；不要没看单帧就等全片。

---

## 3. 真实踩坑

| 症状 | 原因 | 修法 |
|---|---|---|
| 黏土小人悬空 | 腿用世界坐标 (0,0) 建，再 parent 到偏移的小人根节点 | 按小人的世界坐标建腿；或先设 parent 的 matrix_parent_inverse |
| 胶片盘像实心圆饼 | 辐条和盘体同色、同深度，埋进盘里 | 盘体调暗，辐条更靠前、更亮 |
| CUT 字被裁掉 | 字太靠前、太大 | 往后退 0.3–0.4、缩小 10–15%、相机 aim 下移 |
| 大屏是棕色 | 闪白板全程挡在屏前 | 闪白板初始 scale=0.001，最后几帧才放大 |
| 城市全是黑剪影 | 世界/补光太暗，楼体颜色太深 | world 1.25、fill 7000W、楼体提到中调、加侧光 |
| 渲染完发现屏幕文字糊 | 相机太近 + 运动模糊 + 焦距变化 | 先单帧看；必要时把最后 10 帧的移动放缓 |
| 12fps 看起来不够“定格” | 用了平滑插值或没逐帧打键 | 全部 `CONSTANT`，相机加微抖，动作按 6fps 换姿势 |
| 全片渲染 40min+ | 采样/分辨率/运动模糊过高 | 16 samples、1080p、motion blur 0.35；先用单帧定曝光 |
