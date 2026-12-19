# 抖音笔记结构差异（相对 video-course-obsidian-notes）

主体完全沿用兄弟 skill：`note-structure.md`、`01-video-template.md`、
`02-extension-template.md`、`obsidian-pitfalls.md`。每讲一个文件夹
（01-视频讲解 + 02-扩展笔记 + assets），长讲按讲师小节拆多篇+本讲索引。
抖音只改以下几条：

1. **frontmatter**：`source: douyin`，`url: <canonical>`，`video_id: <id>`；
   不写 bvid。系列课课程索引由 manifest 自动生抖音措辞。
2. **时间戳不做跳转链接**：抖音网页不支持 `?t=` 起播参数，`add_time_links.py`
   的 B 站跳转不适用——mm:ss 保留为纯文本出处标注，别生成死跳转。
3. **板书权威**：抖音教学视频常见"左讲右 WPS 打字"。板书原文与按讲解整理必须
   分开标注；英文术语以句末帧板书为准（纠错表见 douyin-acquire.md）。
4. **短讲单篇**：抖音多为几分钟短讲，一讲一篇 01 即可，不强行拆小节；
   系列课按主题归章（links.json 顺序或人工 map）。
5. **出处三件套**：transcript.txt（SenseVoice 底稿）+ frames.json
   （build_frame_ledger.py，截图↔sha256↔时间点）+ 媒体哈希（hash_vault.py）。
   媒体删后笔记仍可溯源。
6. **校验**：verify_course.py 原样跑；ASR 残留扫描项按本课纠错表补正则
   （中文无词边界，写 `lipfrog(?!...)` 式 lookahead 防误命中）。