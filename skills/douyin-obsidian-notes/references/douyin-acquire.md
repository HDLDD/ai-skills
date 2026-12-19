# 抖音取流兜底：浏览器抓 DASH 地址 → media.json

acquire 链 A（video2text 的 yt-dlp→lux）失败时用本流程。原理与坑的完整版在
video-course-obsidian-notes 的 `references/douyin.md`，这里是操作清单。

## 1 拿规范地址

```bash
python scripts/douyin_prep.py resolve "https://v.douyin.com/XXXX/"
# → {"ok":true,"id":"...","canonical":"https://www.douyin.com/video/<id>"}
```

## 2 浏览器播起来（browser-use MCP）

1. `navigate_page` 到 canonical。
2. 抖音常不自动播放：`press_key` 空格（或点播放器），等 3–5 秒让媒体请求发出。
3. `evaluate_script` 跑（只读，无副作用）：
   ```js
   performance.getEntriesByType('resource').map(e => e.name)
     .filter(n => /media-(video|audio)/.test(n))
   ```
4. 取 `media-audio-und-mp4a` 一条、`media-video-hvc1` 一条。
   - performance 可能被站点清空或还没条目：改用 `list_network_requests` 筛
     `media-audio` / `media-video`（别整份读 dump，几百条十几万字符）。
5. 顺带读页面正文拿**标题/作者/章节要点**（`00:08 第一句` 列表），写进 meta 与抽帧时间点。

无 MCP 时人工：F12 → Network → 过滤 media-video/media-audio → 右键 Copy link address。

## 3 写 media.json 并重跑

`work/dy/eNN/media.json`：
```json
{"audio": "https://v26-web.douyinvod.com/...media-audio...",
 "video": "https://v26-web.douyinvod.com/...media-video..."}
```
```bash
python scripts/douyin_prep.py acquire --work work/dy --no-auto --with-video
```
脚本自动带桌面 UA + `Referer: https://www.douyin.com/`。下完打印体积与 probe。

## 4 抽帧核对（教学类必做）

- 从章节要点拿每句起点；抽**句末**帧（下一句起点 −15~30 s），板书已敲完。
- `douyin_media.py frames --video ... --times ... --width 1400`，笔记 `![]()` 嵌 2–3 张。
- acquire 有视频时会自动跑 `video-course-obsidian-notes/scripts/smart_shots.py` →
  `frames/smart/shots.txt + snap/`（画面安定且内容量最大才截）。板书边讲边写的课，
  平台期≈讲师停顿，选帧天然落在写满的时刻；仍与句末帧互相核对。
  按视频类型加参数（PPT 红笔/黄高亮标注课 `--ink-split 0.003 --masked-dedup`、IDE 录屏
  `--masked-dedup`，打字板/动画/公式用默认）见 `video-course-obsidian-notes/SKILL.md` Step 4。
- ASR 纠错表（板书为准）：lipfrog→leapfrog；ski→scale；post→cost；
  adance/ad once→advance；governness→governance；conrable/sential→considerable/substantial。

## 5 失败判读

- fetch 后文件 <20 KB 或 403：地址过期 → 回第 2 步重播再抓，**别原样重试**。
- 链 A 的 yt-dlp 报 "Fresh cookies needed"：预期内，直接走链 B，别试 cookies-from-browser。
- HEVC 4K 网页播不动没关系：ffmpeg 抽帧/转码不受影响。