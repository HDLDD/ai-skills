---
name: nativethink-inject
description: 把 AI 整理出来的单词表灌进 NativeThink 的生词本、让它按 SM-2 排期背；把 AI 写好的英文文章灌进它的 AI 文章库、用它的阅读器读（含复习词高亮、朗读、全书对照翻译）。当用户说"这些词导入背单词/发到我的 NativeThink""把这篇阅读文章放进 App 里读""生成的词和文章我要在手机上背""让 agent 用 NativeThink 的功能而不是自己造轮子"时使用。依赖 nativethink-drive 提供的浏览器通道。
---

# 把词和文章灌进 NativeThink，用它的功能来学

一句话：**别在聊天里背，把数据交给 App。** Agent 负责写存储 + 拉起界面 + 验证真的出卡/真的能读，作答归用户。

```bash
cd D:/Skills/nativethink-inject/scripts      # 或对应平台上该 skill 的实际路径
node inject.mjs words   --file words.json   --url https://nativethink.pages.dev --open
node inject.mjs article --file article.json --url https://nativethink.pages.dev --open
node inject.mjs status
node inject.mjs undo --snapshot nt-snapshot-words-<ts>.json
```

选项：`--url`（默认线上站；本地构建 `http://127.0.0.1:4173`）、`--port 9333`、`--profile DIR`、`--headless`、`--ensure-setup`、`--push`、`--open`、`--dry-run`。
`--open` 会真的点进界面并回报**界面读数**（不是只看存储），这是判断"灌成功了"的唯一硬证据。

## 灌词：先懂三个事实再动手

生词本 = `__nativethink_custom_words`（`src/lib/custom-words.ts:19-30`），进度另存一份在 `__nativethink_word_learning_custom`。三条实测出来的硬约束：

1. **必须让词书停在「全部」**。单本词书的 `state.progress` 里根本没有 custom 词（`FlashcardMode.tsx:49,147-150`），切到六级/考研就看不见生词本。脚本会把 `__nativethink_level_memory` 的最后一键指成 `all`（该页初始 level 取的是这个映射的最后一个键，`wordbank.ts:475-487`）。
2. **生词本的词自己就能进队列，不需要任何词库进度。**（2026-10-05 之前不是这样：空队列判据只认词库能解析的两支，纯生词本账号点进去是空态而角标照样报"能复习" —— 该缺陷已修并由 `verify-vocab-cards` 钉住。若你在旧版本 APK/旧部署上跑，看到空态请先确认产物版本。）
3. **灌完只在"被驱动的那个浏览器"里生效。** 要进用户真机/真浏览器，要么驱动他自己的 Chrome（`--remote-debugging-port`），要么加 `--push` 用登录态把数据 POST 上云（见 §云同步）。

`words.json` 每条：

```json
{ "word": "persnickety", "meaning": "过分讲究的、吹毛求疵的",
  "phonetic": "/pəˈsnɪkəti/", "partOfSpeech": "adj.", "source": "AI 灌入" }
```

`word` 与 `meaning` 必填，其余可省。幂等：按小写词去重，**已存在的词只更新释义、不动 `addedAt`；已有 SM-2 进度的词绝不覆盖**（回报里的 `seeded` / `keptProgressUntouched` 就是这个数）。

### 灌进去的词会不会混进无关词？会

队列顺序是 `[生词本词…, 到期词(截 30), 其它已学词, 随机新词补到 20]`（`FlashcardMode.tsx:117-162`），补量 `fillCount = 20 − 到期 − 其它已学 − 生词本词数`。所以灌 3 个词、又没别的到期词时，一轮是 **20 张 = 你这 3 个 + 17 个随机新词**（"补到 20 张"是产品本意，不是 bug）。

给用户的正确说法：**你要背的这批恒在队首**，评完前 N 张就可以按返回退出；想少混随机词，就一次把这批词做到 ≥ 20 个（那样 `fillCount` 自然为 0）。别承诺"只练这批"——界面没有这个入口（生词本的「查看 / 管理」只能朗读和移除）。

## 灌文章

存进 `__nativethink_ai_articles`（`ArticlePage.tsx:177-187`），上限 **50 篇，超出静默丢最旧**。读它的正是原生阅读器：查词点读、朗读、全书对照翻译、复习词高亮全都可用。

`article.json`：

```json
{
  "title": "How to Read a River", "zhTitle": "如何读一条河",
  "author": "AI 灌入", "topic": "science", "difficulty": "intermediate",
  "paragraphs": [ { "en": "……", "zh": "……（可省，省了点「翻译全书」补）" } ],
  "highlightWords": ["persnickety"], "rvWords": ["persnickety"], "rvGenre": "说明文"
}
```

- 脚本自动按 ~300 词/页切 `pages`（与应用 `buildPages` 同口径，`reading.ts`），并算 `totalWords`。
- 带 `id` 则**原位替换**（与 App 的「重写这篇」同语义，`replaceAiArticle`）；不带就生成新 id 插到最前。**替换前请先 `status` 拿回原 id**，否则会产生重复文章。
- ⚠️ `rvWords` 有副作用：这些词会被「用复习词汇生成文章」当成"已排进文章"而从待生成词表里**扣掉**，删掉这篇文章才回到词表（派生逻辑 `src/lib/rv-articles.ts:22-33`）。只是想让词高亮 → 只写 `highlightWords`，别写 `rvWords`。
- 打开方式：`--open` 会走 `/articles?open=<id>&source=ai` 深链（`ArticlePage.tsx:408-453`）。**深链只到封面/目录层，还要点一次「开始阅读」才进正文** —— 脚本已包含这一步，并回报正文里的高亮命中数。

高亮是否真生效，看这个数：`document.querySelectorAll('[style*="184, 148"]').length`（默认青绿 `#00B894` 写成内联 style，`reader-highlight.ts:22-30`）。颜色可被用户改，改过色就换对应 RGB。

## 云同步：让手机也拿到这批数据

`--push` 会在有登录态时直接打后端：

```
POST /api/data/sync     Authorization: Bearer <localStorage.__nativethink_auth_token>
body: { "upserts": { "__nativethink_custom_words": "<json字符串>", "__nativethink_word_learning_custom": "<json字符串>" } }
```

（键名是**去掉用户前缀**的应用级键 —— 与 `use-cloud-sync.ts:77-91` 的 `syncUp` 口径一致。）成功回报 `cloud.result.synced`。

- 没有 token 就如实回报 `cloud.skipped`，别假装同步了。
- 手机侧：打开 App 且已登录 → 自动 `syncDown` → 生词本与进度都到位（生词本的下行会作废模块缓存后重读，`custom-words.ts:54-56,103-106`）。
- **顺序很重要**：登录后 App 会先下行再全量补推。若你在它下行**之前**写本地、**之后**才 `--push`，你写的值会被云端旧值盖掉的窗口很小但存在 —— 稳妥做法是：先让页面加载完（`--open` 或 `status`），再 `--push`。KV 是无冲突覆盖，后写者赢。

## 回报与回滚

```bash
node inject.mjs status              # 生词本数 / custom 到期数 / 已存文章清单 / 是否登录
node inject.mjs undo --snapshot nt-snapshot-words-<ts>.json
```

每次写操作前自动落一份快照文件（`status` 不落）。快照记的是**完整 localStorage 键 → 旧值**，值为 `null` 表示"灌之前这个键不存在"，回滚就是删除。

- 多份快照叠加时**只有最早那份代表原始状态**：undo 请按时间正序（最早那份）回滚，或用 `status` 看现状后手动处理。
- 回滚后需要刷新页面，React 才会重读存储（脚本会回报 `reloadNeeded: true`）。
- 用户说"撤掉"而你又拿不到快照（比如换了 profile）：用 `--dry-run` 生成删除脚本交给用户在 Console 执行，别裸猜键名。

## 收尾纪律

1. 灌完必须**看到界面真出卡/真出正文**才算完成（`--open` 的回报）。只读存储证明不了 React 已经用上它。
2. **不要代答。** 评分写的是用户真实 SM-2 数据；`ntdrive.mjs key Digit1..Digit5` 只为"演示界面会响应"而存在，正式使用不许自动评分。
3. 明确告诉用户数据落在哪个 origin、哪个 profile，以及有没有上云：`线上站 + 独立 profile + 未登录` 意味着**他自己打开 App 时看不到这批词**，这种情况要么让他登录，要么改推 `--push`。
4. 用完把起的浏览器关掉（见 `nativethink-drive` 的收尾一节），并在回报里说清关了没有。
