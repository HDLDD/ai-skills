# 模板说明

这些是 `A:\making video\videos\anim-reel-6` 实际跑通的版本，不是抽象示例。复制后先改路径/颜色/文案，再跑。

## hyperframes_2d_reel.html

16s 四场：动态字 / 赛璐珞 / 纸偶 / 像素。可直接放进 HyperFrames 0.8.221 工程。

需要补齐：

- `assets/fonts/NotoSansSC-VF.ttf`、`assets/fonts/NotoSerifSC-VF.ttf`（原工程在 `A:\making video\videos\anim-reel-2d\assets\fonts`）。
- `assets/audio/kt.wav`、`cel.wav`、`cut.wav`、`px.wav`（原工程同目录；或自己合成 4s 声床）。
- 如果要换字体，保留 CSS 里的 `@font-face { src: local(...) }`，否则 `check` 会报 `font_family_without_font_face`。

命令：

```bash
npm run check
npx --yes hyperframes@0.8.221 snapshot --at 1.2,5.2,9.2,11.4,15.7
npm run render
```

## blender_stopmotion.py

- 改顶部 `OUT` 到你的帧目录（确保存在）。
- `A:\blender.exe -b --python blender_stopmotion.py` → 48 张 `f_0001.png`…
- 编码（12fps → 30fps，加逐格颗粒）：

```bash
ffmpeg -framerate 12 -i frames/f_%04d.png -i clay.wav \
  -vf "noise=alls=4:allf=t+u,fps=30,format=yuv420p" \
  -c:v libx264 -crf 16 -c:a aac -b:a 192k -shortest stopmotion.mp4
```

## blender_flythrough.py

- 改顶部 `OUT`；`HF_TEST=45 A:\blender.exe -b --python blender_flythrough.py` 先出单帧测试。
- 去掉 `HF_TEST` 跑全片（120 帧，约 15–20min）。
- 编码：

```bash
ffmpeg -framerate 30 -i frames/f_%04d.png -i fly.wav \
  -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest flythrough.mp4
```

## blender_beds.py

生成 `clay.wav` / `fly.wav` 两条 4s 声床（48kHz，峰值 0.6）。改底部 `save(...)` 的路径；需要 numpy + scipy。

```bash
python blender_beds.py
```

原工程路径：`A:\blender-projects\anim-reel`，可对照 `.blend` 与渲染日志。
