---
name: video-resource-tool
description: 获取或分析用户指定的公开视频、教程、音轨、字幕和关键帧。适用于 B 站、YouTube、yt-dlp 支持的其他链接和本地音视频。支持本地 SenseVoice 多语言转写、智能选帧、时间点截图与解码检查。用户要求进修视频、提取资源、核实口述或对照屏幕操作时使用。无需 Obsidian，建立课程笔记库另用 video-course-obsidian-notes。
---

# 视频资源工具

从本技能目录调用 scripts/resources.py。只取本次任务需要的内容。链接或文件路径放在选项前，带空格或 & 的输入要加引号。每个来源独立建目录，多项输入串行处理。优先使用用户指定的输出位置。本机临时采集可用 D:/Temp/VideoResources，交付成品另存项目目录。不要改动原媒体。

## 根据请求选择步骤

1. 先用 meta 核对标题、时长、分集和可用字幕。用户只问视频信息时到此为止。处理多 P 或合集时先列清单，按用户指定范围传入各条实际链接，见[操作说明](references/usage.md)。
2. 只需要语音时使用 audio --speech-audio --verify。需要保留较高音质时省略 --speech-audio。只要现有字幕用 subs。字幕缺失或需要核实口述时用 transcribe，默认本地自动识别语言。若已采集同一来源，沿用相同输出目录和选项。
3. 学习教程时将语音和画面对应。先查章节、字幕或转写，再用 frames 的智能选帧和 --at 定点帧补查关键操作前后。长视频优先按讲解位置抽查，避免无目的地抓取全片。B 站链接可用 ?t=秒 供回看，保留已有的分 P 参数。
4. 读 manifest.json 及实际文件，区分成功、没有匹配资源、失败和前置资源不可用。只有 --verify 成功才报告整轨解码通过。分段识别结果为空时查看 speech_events.json，不能据此断言整条视频无声。音乐片段的语言标签不作口述证据。
5. 输出用户要的资源或结论，写明覆盖范围和时间点。将讲师口述、画面可见操作、自己的推断分开。术语、快捷键和参数以可辨认画面交叉核对。不要将抽帧称作完整观看。

```powershell
$tool = 'D:/skills/video-resource-tool/scripts/resources.py'
$out = 'D:/Temp/VideoResources'
python $tool $url --out $out --get meta subs
python $tool $url --out $out --get audio transcribe --speech-audio --verify
python $tool $url --out $out --get video frames --height 720 --at 00:15 02:10
```

## 边界与恢复

- 使用用户可访问且允许处理的来源。遇到权限、地区、付费或 DRM 限制时说明具体情况，可处理用户提供的本地副本。不读取浏览器凭据，不绕过访问限制。
- 如下载缓慢，查 .part 的增长和工具输出。以学习为目的时优先小音轨。远端分段定位慢时可先获取独立音轨，再按本地时间定位。不要删除用户资源或清空整个输出根目录。
- 若来源缺少独立音轨，采集可能先取得含音视频的文件再提取音频。硬字幕需要看画面。自动选帧会漏掉短暂菜单，必要时在时间点前后补帧。
- 脚本基于 video-course-obsidian-notes 的采集部分改写，保留 MIT 许可。原版仍负责课程索引、笔记和 Obsidian 库管理。
