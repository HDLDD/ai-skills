# video-resource-tool

获取或分析公开视频、教程、音轨、字幕与关键帧：B 站、YouTube、yt-dlp 支持链接和本地音视频；本地 SenseVoice 转写、智能选帧、时间点截图与解码检查。

## 适用场景

用户要进修视频、提取资源、核实口述或对照屏幕操作时使用。

## 核心内容

- `scripts/bili_meta.py`、`source_meta.py`、`transcribe_sensevoice.py`、`smart_shots.py` 等。
- 不依赖 Obsidian；要建课程笔记库另用 video-course-obsidian-notes。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `LICENSE`
- `SKILL.md`
- `requirements.txt`
- `agents/`
  - `openai.yaml`
- `references/`
  - `usage.md`
- `scripts/`
  - `bili_meta.py`
  - `resources.py`
  - `season_meta.py`
  - `smart_shots.py`
  - `source_meta.py`
  - `transcribe_sensevoice.py`

## 备注

与课程笔记管线共享转写能力。
