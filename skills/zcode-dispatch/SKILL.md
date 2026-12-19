---
name: zcode-dispatch
description: 把任务派给本机 ZCode（GLM 免费额度）执行：headless 调 B:\whale-girl\tools\zcode-dispatch.mjs，支持 plan/edit/yolo 模式、--resume 续接、账本与日志留痕。当用户说"派给 ZCode""用 GLM 跑""start plan 做这个""让 ZCode 改代码"，或要把耗时的探索/批处理外包出去省 DeepSeek token 时使用。
---

# 派活给 ZCode

本机 ZCode（`B:\zcode`）是 GLM 免费额度的另一个编码 agent。我做主、它当手：探索、批量改、跑长命令这类烧 token 的活派给它，我只看结论。

## 0. 前置事实（2026-10-25 实测）

| 项 | 值 |
| --- | --- |
| 可执行 | `B:\zcode\ZCode.exe` + `ELECTRON_RUN_AS_NODE=1` |
| CLI 脚本 | `B:\zcode\resources\glm\zcode.cjs`（**glm 版**，`providerFamilyDomain=bigmodel`） |
| 派活器 | `B:\whale-girl\tools\zcode-dispatch.mjs` |
| 账本 | `B:\whale-girl\memory\zcode\dispatch.jsonl` |
| 日志/摘要 | `B:\whale-girl\memory\zcode\logs\<时间>-<标签>.{log,md}` |
| **headless 默认模型** | **`deepseek/deepseek-v4-pro`**（新建会话与 `--resume` 两次自报一致；默认**不是** GLM） |
| 免费额度 | `glm-5.3-flash` 约 3 亿 token；`glm-5.3` 约 2 亿（真的切到 GLM 后才吃得到） |
| 可用模型 id | glm-5.3-flash / glm-5.3 / glm-5.2 / glm-5.1（provider 里还有 kimi-k3、deepseek-v4-pro 等） |

## 1. 用法（四条命令覆盖九成场景）

```bash
# 一句话任务（最常用）
node B:\whale-girl\tools\zcode-dispatch.mjs --text "任务" --cwd <绝对路径> --mode plan --label 短标签

# 长任务写成文件再派（推荐：任务可复用、可 review）
node B:\whale-girl\tools\zcode-dispatch.mjs --task B:\whale-girl\memory\zcode\tasks\xxx.md --cwd <绝对路径> --mode edit

# 续接上一次会话（改错了让它接着改，别重开）
node B:\whale-girl\tools\zcode-dispatch.mjs --resume sess_xxx --text "接着改 X"

# 看账 / 看队列
node B:\whale-girl\tools\zcode-dispatch.mjs --list
node B:\whale-girl\tools\zcode-dispatch.mjs --pending
```

返回 JSON：`ok / status / ms / sessionId / tokens{input,output,total,modelRequestCount} / responseHead / log / summary`。

## 2. 模式选择（别一律 yolo）

| mode | 权限 | 什么时候用 |
| --- | --- | --- |
| `plan` | 只读，不改文件 | 先让它调研/出方案；用户说的「Start plan」就是这个 |
| `edit` | 可改文件 | 真要动代码，但保留危险操作校验 |
| `yolo` | 全放行 | 明确知道要什么、批量改；默认值 |
| `guarded` | 更严的确认 | 同 edit 但更保守 |

**代价提醒**：`plan` 模式会先大量读文件，实测一个「列目录」级别的活就烧掉 **109,592 token / 25.7 秒 / 4 次模型请求**。小额任务用 `edit`/`yolo` 更省。

## 3. 模型：默认不是 GLM，也没有命令行开关

实测（2026-10-25，两次独立自报）：

- headless 新建会话 → 自称 `deepseek/deepseek-v4-pro`。
- `--resume` 同一会话再问 → 仍是 `deepseek/deepseek-v4-pro`：**--resume 会沿用模型**，但沿用的是客户端/会话定下的那个，命令行定不了。
- CLI **没有** `--model`；`-p "/model"` 无效（会被当普通提示词，实测 ZCode 拿它当路径去查）。模型 id 列表在 `B:\zcode\resources\glm\provider\zcode-builtin.json`。

**要用 GLM 的唯一已知路径**：在 ZCode 客户端（或 TUI）把该工作区模型切成 `glm-5.3-flash`（3 亿）或 `glm-5.3`（2 亿），再派活。切完**必须复测**：

```bash
ELECTRON_RUN_AS_NODE=1 B:/zcode/ZCode.exe B:/zcode/resources/glm/zcode.cjs \
  -p "不要用工具。只输出你当前模型 id。" --json --cwd <工作区> --no-color --mode plan
```

回 `glm-...` 才算切成功；回 `deepseek/...` 就是没生效，别假装切了。

## 4. 坑（都踩过）

1. **slash 命令在 headless 无效**：`-p "/model"` 不会切模型，会被当提示词。
2. `stderr` 里的 `ZCode Built-in skipped (not-due)` / `ZCode Built-in missing` 是内置资源提示，**不影响执行**，别当失败。
3. `--json` 输出前可能混一行提示文本，派活器已从第一个 `{` 开始解析；自己手调 CLI 时也要这样。
4. `--cwd` 必须是**绝对路径**；含空格的路径加引号。
5. 默认超时 2400s，脚本到点 `SIGKILL`；长任务显式传 `--timeout`。
6. 派活器是**前台阻塞**的：一次几分钟。要并行就先 `run_in_background`，再收 job_output。

## 5. 验收（别只看 ok:true）

1. `--list` 最后一行出现新记录，`status=ok`。
2. 打开 `summary` 指向的 `.md`：里面有「任务 / 回答 / token」三段，回答确实回应了任务。
3. 要它改代码的活：到目标目录 `git status` / `git diff --stat` 核对文件真的变了，别信它口头说改了。

## 6. 什么时候别派

- 需要看截图、聊语气、判断取舍的活——它看不到我们的对话上下文，派出去只会瞎猜。
- 一次性 3 行就能做完的事：派活的固定开销（每次 2 万多 token 起步）比自己做还贵。
