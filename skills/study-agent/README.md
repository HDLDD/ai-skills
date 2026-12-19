# study-agent — 学习助手 Skill（跨 agent 平台）

把知识讲透，并写进用户的 Obsidian vault（与桌面版学习助手共享同一份笔记格式）。

## 安装

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1   # Windows
```
```bash
bash scripts/install.sh                                        # macOS / Linux / Git Bash
```

或手动：把整个 `study-agent/` 目录复制到目标平台的 skills 目录。

| 平台 | skills 根目录 |
|------|--------------|
| ZCode / 多平台共享 | `~/.agents/skills` |
| Claude Code | `~/.claude/skills` |
| Codex | `~/.Codex/skills` |

安装后**重启平台**生效。

> 若本机各平台的 skills 目录已统一（用 Junction/符号链接指向同一个主库），只需装到主库一次即可——
> 三个目标路径实际是同一处，重复安装无害但没必要。

## 用法

1. 首次告诉它 vault 路径（默认 `D:\Study vault`），它会记到 `~/.study-agent.json`；
2. 说 **「我想学 二叉树」** → 讲透式讲解 → 默认问一句是否落笔记；
3. 说 **「复习」/「考考我」** → 挑到期笔记提问、讲评、写易错点、推下次复习日期。

## 文件

```
SKILL.md              # 工作流 + 文件契约
reference/explain.md  # 讲解规范（9 小节）
reference/notes.md    # 笔记格式 + 学习地图 + 复习方式
scripts/install.*     # 安装脚本（无其他依赖）
```

## 边界

- 无脚本、无依赖：状态存在笔记 frontmatter（`next_review`）里，任何平台都能用。
- 不做 RAG 检索、图片搜索、插件系统——用平台自带能力替代。
- 桌面版另有界面（知识树面板、测验、统计、插件）；两者共享 vault 笔记。
