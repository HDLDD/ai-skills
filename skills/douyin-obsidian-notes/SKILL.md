---
name: douyin-obsidian-notes
description: "把抖音视频/抖音系列课转录并整理成 Obsidian 笔记库（v.douyin.com 短链、www.douyin.com/video/<id>、iesdouyin 分享链）：脚本化 resolve→meta→manifest→acquire（yt-dlp/lux 自动链失败时浏览器抓 DASH 地址兜底）→本地 SenseVoice 转写→双笔记→verify/回填，思路与 bilibili-obsidian-notes 完全一致，转写/校验/索引脚本直接复用 video-course-obsidian-notes。只要用户给出抖音链接并要求「转录」「转文字」「整理成笔记」「做这门抖音课」「继续下一条」，就用本 Skill；B 站/YouTube 链接走 video-course-obsidian-notes。整门抖音系列课不要只按单条流程做。"
compatibility: "Python 3.11 + sherpa_onnx；yt-dlp/ffmpeg/ffprobe/curl；兄弟 skill video-course-obsidian-notes 必须在 D:\\skills 下（脚本引用其转写/校验/manifest）；浏览器兜底需要 browser-use MCP 或人工 F12。Windows-first。"
---

# 抖音 → Obsidian 笔记

把抖音的课/讲座落成**可校验、可续跑**的 Obsidian 笔记库。与 B 站管线同一思路：
manifest 建骨架、acquire 幂等采集、子代理写笔记、脚本回填校验。差别只在采集层
（抖音要 cookie/签名，yt-dlp 直连必失败，见 `references/douyin-acquire.md`）。

**复用边界（不复制）**：转写 `transcribe_sensevoice.py`、取流 `douyin_media.py`、
建库 `course_prep.cmd_manifest/write_indexes`（已加 source=douyin 分支）、校验
`verify_course.py`、回填 `fill_indexes.py`、修链 `fix_course_md.py`、备份
`hash_vault.py` 全部来自 `D:\skills\video-course-obsidian-notes\scripts\`。
本 skill 只写抖音采集层 `scripts/douyin_prep.py`。

## 模式判断

| 需求 | 走哪条 |
|---|---|
| 单条抖音 → 转录/一篇笔记 | Step 1–6，manifest 省略 --map 自动生成单章 |
| 多条抖音 = 一门系列课 | 先 `meta --links links.json` 出全课结构 → 串行 acquire → 派子代理写（规则读 video-course 的 `references/batch-pipeline.md` + `subagent-rules.md`） |
| 只要纯文本不要笔记库 | acquire 出 transcript.txt 即交付，或直接用 DSH video2text |

## 流程

1. **resolve/meta**
   ```bash
   python scripts/douyin_prep.py meta --work work/dy --url "https://v.douyin.com/XXXX/" --title "讲标题" --author "作者"
   # 系列课：links.json = [{"url":..., "title":...}, ...]，meta --links links.json
   ```
   标题/作者：分享页是 JS 渲染，curl 拿不到；用 browser-use 读页面正文，或让用户给。
2. **manifest**（建库骨架+索引桩，抖音措辞）
   ```bash
   python scripts/douyin_prep.py manifest --work work/dy --vault "D:/Astm32/某抖音课" [--map map.json]
   ```
3. **acquire**（幂等：有 transcript.txt 就跳过）
   ```bash
   python scripts/douyin_prep.py acquire --work work/dy --threads 8
   ```
   链 A（video2text yt-dlp→lux）失败会打印"待媒体"：按 `references/douyin-acquire.md`
   在浏览器播起来抓两条 DASH 地址，写 `work/dy/eNN/media.json`，重跑 acquire。
   要抽帧加 `--with-video --times 00:07:50,...`。
4. **写笔记**：结构读 video-course 的 `references/note-structure.md` 与两份模板；
   抖音差异见 `references/note-structure.md`（本 skill）：板书才是权威、mm:ss 不做跳转链接。
5. **校验+回填**（直接调兄弟 skill）
   ```bash
   python D:/skills/video-course-obsidian-notes/scripts/verify_course.py --vault <库> --strict
   python D:/skills/video-course-obsidian-notes/scripts/fill_indexes.py --vault <库>
   python D:/skills/video-course-obsidian-notes/scripts/fix_course_md.py --vault <库>
   ```
6. **status** 看进度：`douyin_prep.py status --work work/dy --vault <库>`。

## 坑（实测来的，别重试错路）

- **别用 `--cookies-from-browser chrome`**：Chrome 127+ App-Bound 加密，DPAPI 必失败。
- **DASH 地址有时效**（几小时）：抓到立刻下；403 就重播再抓。
- **media-audio 与 media-video 是两条**：转写只要音频；抽帧才要视频。
- **转写喂原始 .m4a**：别喂已转好的 audio_16k.wav（输入输出同文件 ffmpeg 报错）。
- **抖音主页不是播放列表**：系列课靠 links.json 人工/浏览器收集，别指望 --playlist。
- **教学类视频板书英文才是权威**：ASR 中英混说错得规律（lipfrog→leapfrog 等），
  抽句末帧核对，笔记区分「板书原文」与「按讲解整理」。
- 删除媒体前 `hash_vault.py` 拍哈希备份（用户规矩：先备份再删除）。

## 验收

- 合成断言不算验收：拿真实抖音链接跑 resolve→acquire→transcript→一篇笔记→verify 全链。
- acquire 退出码 2 = 有待媒体页，不是崩溃；status 的 pending 列对应 media.json 缺失。