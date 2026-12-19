# 采集与验证

在技能目录下执行。使用 Python 3.11 或更新版本，FFmpeg 和 ffprobe 要能从命令行调用。检查缺少的依赖，按需使用独立的 Python 环境。requirements.txt 包含远端解析、智能选帧与本地转写依赖。模型文件不随技能分发。

```powershell
Set-Location 'D:/skills/video-resource-tool'
$env:PYTHONUTF8 = '1'
python scripts/resources.py --help
ffmpeg -version
ffprobe -version
```

## 常用组合

将下方变量替换为具体请求中的文件或链接。每个来源占一个参数。--get 默认仅取 meta。明确给出 --out，不向 Obsidian 库写入。

```powershell
$out = 'D:/Temp/VideoResources'
python scripts/resources.py $url1 $url2 --out $out --get meta
python scripts/resources.py $url1 --out $out --get subs --sub-langs 'zh.*,en.*'
python scripts/resources.py $url1 --out $out --get video --height 1080 --verify
python scripts/resources.py $url1 --out $out --get audio transcribe --speech-audio --language auto --verify
python scripts/resources.py $localVideo --out $out --get frames --fps 1
python scripts/resources.py $localVideo --out $out --get frames --at 7.5 01:05 00:11:13
python scripts/resources.py $localAudio --out $out --get transcribe --language en --chunk-seconds 15
```

- meta 提取标题、时长等可用信息。远端解析器未必返回字幕清单或章节。
- video 使用不高于 --height 的可选画质，默认上限 720。无法确定高度的通用直链可能保持原画质。检查 manifest 中实际分辨率和音轨。本地视频只记录路径，不复制。
- audio 优先复用已取得的视频音轨。远端单独获取音频时，默认优先较高音质，--speech-audio 优先较小音轨。如果没有单独音轨，可能先下载含画面的视频。独立音轨保留来源编码，混合文件默认抽取第一条音轨并封装成 MKA。
- subs 读取本地内嵌文字字幕或匹配的在线字幕，包括平台自动字幕。--sub-langs 只对在线来源生效。图形字幕或硬字幕需要单独查看。不要把平台自动字幕称为作者手写字幕。
- frames 自动依赖 video。--at 指定秒数、分秒或时分秒，生成 PNG。无 --at 时使用 smart_shots.py，默认每秒分析两帧。查看 shots.json、snap 和拼图。长片可调低 --fps，逐步检查关键时段，避免内存占用过高。
- transcribe 自动依赖 audio。本地 SenseVoice 模型查找顺序为 --model-dir、环境变量 SENSEVOICE_MODEL_DIR、用户目录下的 models/sensevoice。目录需含 model.int8.onnx 与 tokens.txt。可指定 auto、zh、en、ja、ko、yue。分段默认 15 秒，输出 transcript.txt、transcript.json、transcript.srt 和 speech_events.json。字幕是分段级时间，不是逐字对齐。混合音乐和讲解的分段可能误分类，结合邻段和画面判断。
- 用户只需要现有字幕时不要自动转写。用户要理解内容时，优先读已有字幕，缺失时再转写。涉及外语和专有名词时保留原词并查界面。截取局部后必须把局部时间加回原片起点。

## 多集清单

```powershell
New-Item -ItemType Directory -Force -Path $out | Out-Null
python scripts/bili_meta.py --url $biliUrl --out "$out/parts.json"
python scripts/season_meta.py $biliUrl "$out/season.json"
python scripts/source_meta.py --url $playlistUrl --playlist --out "$out/list.json"
```

三个命令按场景择一。第一条列出同一 BV 的分 P，第二条适用于包含多个独立 BV 的 B 站合集，第三条用于其他支持的播放列表。先核对 pages，再将目标分集链接传给 resources.py。单链接模式不自动展开整个播放列表。

## 结果判读

每个工作子目录按来源标识命名。相同链接、相同输出根目录可复用已完成的媒体，改动本地输入会生成新目录。manifest.json 中 requested 是最近的请求，results 按类型保留最近一次结果，注意其他项可能来自更早的运行。每 15 秒输出正在运行的阶段与临时文件总量，大小不变也可能正在转写或解码。不要同时向同一来源的相同工作目录写入。

ok 表示该步骤成功，empty 表示没有匹配的字幕、有效口述或关键帧，error 表示失败，blocked 表示缺少上游结果。empty 不导致整体退出失败。--verify 对请求涉及的音轨或视频流做完整解码，视频和音轨都要验证时同时请求 video audio。另行核对时长与原片是否一致。不要将 .part 文件作为成品交付。
