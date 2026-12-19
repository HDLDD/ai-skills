# douyin-obsidian-notes

把抖音视频/系列课转录并整理成 Obsidian 笔记库：resolve → meta → manifest → acquire → SenseVoice → 双笔记 → verify/回填。

## 适用场景

用户给出抖音链接并要求“转录/转文字/整理成笔记/做这门抖音课/继续下一条”时使用。

## 核心内容

- yt-dlp/lux 自动链失败时用浏览器抓 DASH 地址兜底；转写/校验/索引脚本复用 video-course-obsidian-notes。
- 覆盖 v.douyin.com 短链、www.douyin.com/video/<id>、iesdouyin 分享链。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `.gitignore`
- `SKILL.md`
- `evals/`
  - `evals.json`
- `references/`
  - `douyin-acquire.md`
  - `note-structure.md`
- `scripts/`
  - `douyin_prep.py`

## 备注

已另有独立仓库：https://github.com/HDLDD/douyin-obsidian-notes 。
