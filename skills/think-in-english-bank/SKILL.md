---
name: think-in-english-bank
description: 要取用、新增 NativeThink「母语思维」训练的题目，或查询学习进度/纠偏证据存在哪时使用——告诉 agent 题在哪个文件、字段长什么样、进度怎么存、改完跑什么验证。
---

# 题库与进度地图（/think 母语思维）

仓库 `B:\NativeThink`。本文所有字段名与数字均来自 2026-10-31 对源码的实读与实跑，未验证处已标注。

## 1. 数据文件职责（别混）

| 文件 | 导出 | 装什么 | 谁在取 |
|------|------|--------|--------|
| `src/data/think-patterns.ts` | `THINK_PATTERNS` 等（见 §2） | 15 个思维模式的识别题/迁移题，以及体检、改写、真实任务、口头任务、长文任务 | /think「模式训练」与「练习」两个 tab |
| `src/data/thinkexercises.ts` | `MOCK_THINK_EXERCISES`（200 条） | 场景翻译题。页面只取 `type:'translation'` 的 100 条（t1–t100）进「思维转译」tab；`type:'backTranslation'` 的 100 条（bt1–bt100）**无任何页面引用，是死数据，别往里加题** | `ThinkInEnglishPage.tsx:147` |
| `src/data/backtranslation.ts` | `MOCK_BACK_TRANSLATIONS`（200 条） | 反翻译题（关键词→完整句）。「反翻译」tab 的**真数据源是它，不是 thinkexercises**；/sentences 的 BuildPractice 也取它 | `ThinkInEnglishPage.tsx:150`、`SentenceLabPage/BuildPractice.tsx:41` |
| `src/data/nativetranslate.ts` | `MOCK_NATIVE_TRANSLATES`（250 条） | 思维还原题（英语思维写成的中文→还原英文） | `ThinkInEnglishPage.tsx:153` |
| `src/data/sentence-patterns.ts` | `SENTENCE_PATTERNS`、`PATTERN_CATEGORIES` | 句型骨架库。**属于 /sentences 句子学习页，/think 不取它的题** | `SentenceLabPage` 三个组件 |

页面还会把 AI 出的自定义题（id 前缀 `ai_`）合进三个练习 tab 的题池（`customTranslations/customBacks/customNatives`）；它们的缓存键名**未验证**。

## 2. 一条模式的字段（IThinkPattern，全部取自 think-patterns.ts）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 全局唯一，守卫查重 |
| `layer` | `'structure'\|'verb'\|'clarity'\|'pragmatics'` | 是 | 四层，定义在 `THINK_PATTERN_LAYERS` |
| `name` / `oneLiner` | string | 是 | 模式名 / 一句话原理 |
| `contrast.chineseThinking` / `.native` / `.note` | string | 是 | 中文默认 / 母语者说法 / 差异说明 |
| `cues` | string[] | 是 | 判定线索，喂给 AI 判分 prompt |
| `recognition` | `IThinkPatternChoice[]` | 是 | 运行时每模式恰 5 道 |
| `transfer` | `IThinkPatternTransfer[]` | 是 | 运行时每模式恰 5 个（3 个 scenario + 2 个 wording，实测全部 15 个模式均如此） |

- `IThinkPatternChoice`：`id` / `prompt` / `options`（恰好 3 元组）/ `answer`（0|1|2）/ `explanation`。
- `IThinkPatternTransfer`：`id` / `kind?`（`'scenario'|'wording'`，**缺省 = scenario**）/ `situation` / `rubricFocus`（给 AI 的判定重点，用户不可见）/ `thinkingSteps`（恰好 3 元组，「先想三步」）/ `why` / `modelAnswer`。

同文件的配套记录（字段均实读）：

- `THINK_PATTERN_OPTION_NOTES`：`Record<识别题id, [{tone,text}×3]>`；`tone: 'best'|'ok'|'off'`，`'best'` 必须落在 `answer` 对应项，覆盖全部 75 道识别题（守卫断言）。
- `THINK_PATTERN_DIAGNOSTIC`：`{patternId, choiceId}[]`，15 题（每模式抽 1 道识别题）。
- `THINK_PATTERN_REWRITES`：75 道，IIFE 从识别题派生（非最佳项→最佳项），**不要手写**。
- `THINK_REAL_TASKS` / `THINK_SPEAKING_PROMPTS`：各 2 条，字段含 `prompt`、`targetPatternIds`。
- `THINK_LONG_TASKS`：6 条，`kind: 'long-email'|'dialogue'|'no-chinese-source'` + `minWords`/`maxWords` + `targetPatternIds`，无中文源任务带 `chart` 或 `image`。

其余练习文件的 interface（字段实读）：`IThinkExercise` = `id/type/prompt/nativeExpression/explanation/difficulty/category`；`IBackTranslation` = `id/keyword/meaning/difficulty/referenceSentence/referenceTranslation/scenarioHint`；`INativeTranslate` = `id/chineseText/nativeEnglish/thinkingPattern/difficulty/category`；`ISentencePattern` = `id/name/frame[]/category/level/zhThinking/why/examples{en,zh}[]/slots{key,hint,sample}[]`。

## 3. 进度与证据存在哪 / 为什么不许直接改

- 模式训练进度：键 `__nativethink_think_pattern_progress`（常量 `THINK_PATTERN_STORAGE_KEY`，`src/lib/think-patterns.ts:21`），经 **safeStorage** 写 localStorage——实际键名带用户前缀，前缀随登录态变化，裸键名直接找（未验证前缀具体格式）。
- 值形状 `IThinkPatternState`：`progress`（patternId → `IThinkPatternProgress`，含 SM-2 全套字段）+ `daily`（YYYY-MM-DD → 当日已练 id[]）+ `dailyStats`（每日迁移/校准计数，31 天窗口）+ `diagnostic` + `diagnosticHistory`（≤10 次）+ `realTask`（`baseline`/`followUp`）。
- 纠偏证据：键 `__nativethink_correction_notes`（`src/lib/correction-notes.ts:20`，同样走 safeStorage）。`think-evidence.ts` 本身**不存任何东西**：它把纠偏条目（`wrong/right/note/chineseHint/source`）按 12 组关键词规则归到 12 个模式，输出候选（`patternId/hits/examples`），不写 SM-2。

不许直接改存储的四个理由（代码里都有对应机制）：

1. **读盘清洗会静默丢弃**：`sanitizeProgress` 丢掉形状不对、id 不在模式库、键与 `patternId` 不一致、缺任一数字字段的条目——手改格式错等于白改，界面无任何提示。
2. **内存态整体回写**：store 在评分后把整份 state 回写存储（last-write-wins），直接改存储的值会被内存态盖掉。
3. **云同步双写**：下行会重读覆盖本机；手改值可能被远端顶掉，或经上行队列污染远端。
4. **prune 窗口**：`daily`/`dailyStats` 只保留最近 31 天，未来日期键直接丢。

正确路径：页面内用 `useThinkPatterns()`（返回 `progress/stats/dueQueue/delayedQueue/diagnostic/trend/realTask`）；改进度走页面交互（评分/体检/重置），备份走「学习记录 → 导出」。agent 只做**只读**查询时，读键后解析 JSON 是安全的。

## 4. 新增一道题的完整步骤

**A. 模式训练题（think-patterns.ts）**——守卫把形状钉死了，直接 append 会红：

1. 先确认目标模式当前恰 5 识别 + 5 迁移（守卫断言：总 75+75、识别答案 0/1/2 各 25、改写 75、每选项有逐项说明）。
2. **替换式新增**：在同模式的 `recognition`/`transfer` 数组（base 或文件尾部 `THINK_PATTERN_EXTRA_RECOGNITION`/`_TRANSFER` 表——运行时被 push 合并进模式，效果相同）里换入新条目，保持每模式数量与 scenario/wording 分布不变。
3. 识别题必须同时在 `THINK_PATTERN_OPTION_NOTES` 补同 id 的三项说明（`'best'` 放在 `answer` 对应项）。
4. 想真正扩容（>75）属于改守卫基线，另开任务处理，不许只改数据把守卫跑红。
5. 验证命令：`node scripts/verify-think-patterns.mjs`，必须全绿（当前 1411 条断言）。

**B. 练习面题（thinkexercises / backtranslation / nativetranslate）**：

1. 按上表 interface append 对象，id 沿用文件内前缀（`t`/`b`/`n`）+ 未用序号。
2. 别加进 thinkexercises 的 `backTranslation` 死数据段；反翻译加到 `backtranslation.ts`。
3. 这三个文件**没有任何 verify 守卫覆盖**（已 grep 全 `scripts/`，零引用）；验证 = `npx tsc -p tsconfig.app.json` + 打开对应 tab 真做一题（运行时表现未验证，需人工）。

**C.** `sentence-patterns.ts` 属 /sentences，不在本 skill 的出题范围。

## 5. 已验证 / 未验证

- 已验证（2026-10-31 实跑实读）：守卫 `node scripts/verify-think-patterns.mjs` → 1411 通过 0 失败；运行时题量 15 模式 × (5 识别 + 5 迁移) + 15 体检 + 75 改写 + 2 真实任务 + 2 口头 + 6 长文；页面取题路径 `ThinkInEnglishPage.tsx:146-153`；thinkexercises 的 backTranslation 段无引用。
- 未验证：safeStorage 前缀具体格式；AI 自定义题（`ai_` 前缀）的缓存键名；无守卫覆盖文件改后的运行时表现。
