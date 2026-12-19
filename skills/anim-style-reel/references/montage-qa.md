# 20s 混剪与 QA：命令、电平、切点

参考成品：`A:\making video\videos\anim-reel-6\out\anim-reel-6-montage-20s.mp4`
20.000s / 1920×1080 / 30fps / -16.6 LUFS / 真峰值 -2.9 dBTP。

---

## 1. 入点：每段只留“包袱”

每条 4s，混剪每段 3.333s。不要从每段 0 秒开始，否则 CUT、印章、冲击会全部被切掉。

| # | 片段 | 入点 | 尾点（源） | 留下的包袱 |
|---|---|---|---|---|
| 1 | 动态字 | 0.60 | 3.933 | CUT 3.15 + 白闪 3.86 |
| 2 | 黏土 | 0.00 | 3.333 | 场记板 2.17 的“啪” |
| 3 | 赛璐珞 | 0.40 | 3.733 | CUT! 印章 3.60 |
| 4 | 3D 穿越 | 0.36 | 3.693 | 冲击 3.68，切走时正好炸开 |
| 5 | 纸偶 | 0.50 | 3.833 | 剪刀 3.1 + 画框 3.3 |
| 6 | 像素 | 0.67 | 4.003 | 倒计时 + 3.84 闪白 |

如果换了内容，先找出每段的“视觉/声音重音”在源时间轴的秒数，再反推入点 = 重音 - 3.0 左右。

---

## 2. ffmpeg 拼片

```bash
ffmpeg -y \
 -i clips/01.mp4 -i clips/02.mp4 -i clips/03.mp4 \
 -i clips/04.mp4 -i clips/05.mp4 -i clips/06.mp4 \
 -filter_complex "\
[0:v]trim=start=0.6:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v0];\
[0:a]atrim=start=0.6:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];\
[1:v]trim=start=0:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v1];\
[1:a]atrim=start=0:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];\
[2:v]trim=start=0.4:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v2];\
[2:a]atrim=start=0.4:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a2];\
[3:v]trim=start=0.36:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v3];\
[3:a]atrim=start=0.36:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a3];\
[4:v]trim=start=0.5:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v4];\
[4:a]atrim=start=0.5:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a4];\
[5:v]trim=start=0.67:duration=3.3333,setpts=PTS-STARTPTS,fps=30[v5];\
[5:a]atrim=start=0.67:duration=3.3333,asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a5];\
[v0][a0][v1][a1][v2][a2][v3][a3][v4][a4][v5][a5]concat=n=6:v=1:a=1[v][a];\
[v]fade=t=in:st=0:d=0.08,fade=t=out:st=19.86:d=0.14:color=white[vout];\
[a]volume=1.0dB,alimiter=limit=0.6:level=disabled:attack=5:release=100,afade=t=out:st=19.6:d=0.4[aout]" \
 -map "[vout]" -map "[aout]" -t 20 \
 -c:v libx264 -preset medium -crf 17 -profile:v high -pix_fmt yuv420p \
 -c:a aac -b:a 192k -movflags +faststart out/montage-20s.mp4
```

要点：
- `trim` 用 `setpts=PTS-STARTPTS`，否则 concat 后时间戳会带原片的偏移。
- 每段 `fps=30`，保证切点落在整数帧。
- 音频统一 `aresample=48000` + `aformat=fltp:stereo`，否则 concat 可能失败。
- 片尾白闪 `fade=...:color=white` 很短（0.14s）；不要在闪白上再做 0.5s 淡出，会变灰。
- `-t 20` 是硬约束；`trim` 的 3.3333 × 6 = 19.9998，取整后刚好 20s。

---

## 3. 电平：先单条，后混剪

单条原始电平通常差很多（这次 -23 到 -30 LUFS）。不要直接拼，否则一段爆炸一段听不见。

对每条做“固定增益 + 限幅”：

```bash
ffmpeg -i raw.mp4 -c:v copy \
  -af "volume=+14.4dB,alimiter=limit=0.75:level=disabled:attack=5:release=100" \
  -c:a aac -b:a 192k norm.mp4
```

这次六条的增益与结果：

| 片段 | 原始 integrated | 增益 | 处理后 | 真峰值 |
|---|---|---|---|---|
| 动态字 | -30.4 LUFS | +14.4 dB | -17.0 | -2.0 |
| 黏土 | -27.8 LUFS | +11.8 dB | -16.9 | -1.7 |
| 赛璐珞 | -25.5 LUFS | +9.5 dB | -16.4 | -2.2 |
| 3D 穿越 | -23.0 LUFS | +7.0 dB | -16.4 | -1.5 |
| 纸偶 | -26.3 LUFS | +10.3 dB | -16.8 | -1.9 |
| 像素 | -27.0 LUFS | +11.0 dB | -16.4 | -2.5 |

规则：
- 目标单条约 -16 LUFS；差 0.6 LU 内可接受。
- `alimiter` 的 `level` 必须 `disabled`。默认是 auto-level，会把整体抬到满刻度，真峰值反而超 0。
- AAC 编码会带来 inter-sample 过冲；限幅器设在 0.6–0.75（约 -4.4 到 -2.5 dBFS），成片真峰值通常落在 -1.5 到 -3。
- **不要**对 4s 短片用单遍 `loudnorm` 追 -16：它会在短素材上自适应过头，实测 clay 从 -16.4 变 -14.9、真峰值 +0.1。用测量 + 固定增益最稳。

测原始电平：

```bash
ffmpeg -hide_banner -nostats -i in.mp4 \
  -af loudnorm=I=-16:TP=-1.5:print_format=summary -f null -
```

看 `Input Integrated` 与 `Input True Peak`。

---

## 4. QA 命令

### 4.1 文件规格 + 解码

```bash
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate -of compact in.mp4
ffmpeg -v error -i in.mp4 -f null -
```

### 4.2 联系表

```bash
# 20s，每 1.25s 一帧，4×4
ffmpeg -i montage.mp4 -vf "fps=1/1.25,scale=480:270,tile=4x4" -frames:v 1 sheet.jpg

# 六种风格各一帧，3×2
for t in 1.5 5.0 8.6 11.5 15.0 18.8; do
  ffmpeg -ss $t -i montage.mp4 -frames:v 1 -vf scale=640:360 style-$t.png
done
ffmpeg -framerate 1 -i style-%d.png -vf "tile=3x2" -frames:v 1 styles.jpg
```

（`style-*.png` 需要改成连续编号 `style-0..5.png` 再用 image2 序列。）

### 4.3 切点

在 3.333、6.667、10、13.333、16.667 前后各取 0.1s（30fps 下 3 帧），拼成切点表。0.03s 不到 1 帧，前后会落在同一段里，看不出切点。看：
- 切点前是否是上一段的“包袱帧”；
- 切点后是否是下一段的正常画面；
- 有没有黑帧/重复帧/半帧。

### 4.4 响度

```bash
ffmpeg -hide_banner -nostats -i montage.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -20
```

目标：integrated ≈ -16 LUFS，true peak ≤ -1.5 dBTP，LRA 不要离谱。

### 4.5 本机注意

- `ffmpeg` 的 `drawtext` 在这台机器会段错误：不要用它做标签/字幕。文字放进 HyperFrames/Blender，或做 PNG 叠加。
- `-ss` 放在 `-i` 前做快速 seek 时，单帧提取可能落到关键帧；要精确最后一帧，用 `-sseof -0.1` 或先 `-ss` 后解码。

---

## 5. 脚本

### `scripts/build_montage.py`

```bash
python scripts/build_montage.py \
  --clips clips/01.mp4,clips/02.mp4,clips/03.mp4,clips/04.mp4,clips/05.mp4,clips/06.mp4 \
  --in 0.6,0,0.4,0.36,0.5,0.67 \
  --out out/montage-20s.mp4 \
  --gain 1.0 --limit 0.6 --white-fade 0.14
```

默认每段 3.333s，6 段 = 20s；可用 `--seg` 改。脚本会打印最终 `ffprobe` 与 `ffmpeg` 命令，方便改。

### `scripts/qa_reel.py`

```bash
python scripts/qa_reel.py out/montage-20s.mp4 \
  --cuts 3.333,6.667,10,13.333,16.667 \
  --sheet out/contact-sheet-montage.jpg \
  --cut-sheet out/cut-boundaries.jpg
```

输出：规格、解码结果、integrated/true peak、联系表、切点表。任何一项失败都会以非零退出码结束，方便串进流水线。
