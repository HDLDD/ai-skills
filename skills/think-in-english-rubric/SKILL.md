---
name: think-in-english-rubric
description: 要判定「母语思维」训练的回答过不过、或给英文产出做通过判定时使用——从 NativeThink 代码里收拢的二元判分口径：逐条判，任一条不过即不过。
---

# 母语思维训练 · 过关尺子

判据全部抄自以下文件的实际代码（2026-10-31 实读），无外推：`src/lib/think-pattern-ai.ts`（AI 判分 prompt 与返回校验）、`src/lib/think-patterns.ts`（SM-2 记账口径）、`PatternDiagnostic.tsx`（识别对错口径）、`PatternReviewSession.tsx`（三稿与自评分界）、`SpeakingPractice.tsx`（口头不造分）。

## 0. 这把尺子量什么、不量什么

**量（全部二元，只有过/不过两个值）：**
- 一句迁移稿：目标模式的结构线索是否在句中出现（判据 1–3）。
- 一次识别：是否选中数据里预定的答案下标（判据 4）。
- 一轮三稿：改写稿与新场景稿是否双过（判据 5–6）；真实任务逐个目标模式「用上/还缺」（判据 10）。
- AI 判定返回体只有 `pass`(布尔) / `feedback` / `evidence` 三样（`validatePatternJudgeResult` 校验），**没有任何分数字段**；quality 5/4/3/2 是内部 SM-2 记账，不是给用户的分。

**不量：**
- **发音不评分**：口头任务写明「不上传、不接 ASR、不生成发音分——没有识别通道时不假造分数」；两键自检只是组件内 state，不落盘、不进 SM-2。
- **体检不生成思维分**：原文「不计分、不排名」「不会生成思维分数」「这不是分数，只说明哪些模式这次还没抓住」；体检结果只存汇总与建议，不写进度。
- AI 额外出题「只用于防背诵，不进入掌握判定」（`buildGeneratedPracticePrompt` 注释）。
- 反馈不许整句重写（单稿 prompt「Do not rewrite the whole sentence」、任务 prompt「Do not rewrite the whole email」）。

**自评与 AI 评的分界：**
- AI 评是默认通道：配了 Key 就发请求；没配 Key / 空串 / 坏 JSON / 15 秒超时一律返回 null，**本轮起全部转自评**（`judgeUnavailableRef` 置位，不再逐稿等 15 秒）。
- 两条通道记分位不同：AI 判过的稿计入 `aiTransferPasses`；自评的「过」quality 封顶 3，进不了掌握线（判据 8）。反馈页标明来源「AI 点评 / 自评」。

**豁免条款（不扣分）：** 句首小写 i 仍算主语 I（"a lowercase 'i' at the start still counts as the pronoun I"）。

## 1. 判据（11 条）

### 1. 结构线索必须清晰出现在句中
- 判据：目标模式的结构线索清晰出现才算用上；只是把场景的意思说了不算（"Count a pattern only when its structural cue is clearly present, not merely because the idea is mentioned"）。
- 过关：模式「让主语站出来」，场景「这份报告我周五之前能交」；答 "I can hand in the report by Friday."——句首主语 I + 谓语，线索在 → 过。
- 不过：同场景答 "This report, I can hand it in by Friday."——「这份报告」仍占句首当话题，线索不在 → 不过。

### 2. 语法正确但没用上目标模式 = 不过
- 判据：原文 "A grammatically correct sentence that ignores the target pattern is pass=false"。
- 过关：模式「请求要有台阶」，场景「请同事发一份文件」；答 "Could you send me the file when you get a chance?"——could you + 时间缓冲在 → 过。
- 不过：同场景答 "You need to send me the file."——语法无误，但是命令句，could/would 线索不在 → 不过。

### 3. 换词不扣分，前提是换上的词仍符合场景
- 判据：原文 "Different verbs/objects that fit the scenario are fine (submit vs hand in, record vs report). The native reference is an example, not the only acceptable answer."——参考表达只是示例。
- 过关：场景「这份报告我周五之前能交」，参考 "I can hand in the report by Friday."；答 "I can submit the report by Friday."——submit 在此场景与 hand in 等价 → 不因换词扣分。
- 不过：同场景答 "I can handle the report by Friday."——handle 不完成「交报告」这个场景动作，换词脱离场景 → 不过。

### 4. 识别题对错 = 所选下标是否等于数据里的 `answer`
- 判据：`answers[item.choiceId] === choice.answer`（体检与会话内识别同一口径）；正确答案由题目作者在数据里预定，不是 AI 判的。
- 过关：题「你想说“这个问题我们明天再讨论”」，选项 "We'll discuss this problem tomorrow." 是 `answer` 下标 → 选它 = 对。
- 不过：同题选 "This problem we'll discuss tomorrow."（中文话题句直译）→ 不等于 `answer` = 不对。

### 5. 一个模式的迁移「过」= 改写稿过 且 新场景稿过；首稿过了不算
- 判据：`pass = rewrite?.pass && all[2]?.pass`；注释原文「改写与新场景都通过才算过，避免一稿蒙对」。
- 过关：改写稿过，新场景（换一个情境、不给三步提示）也过 → 本次迁移过。
- 不过：首稿就过，但新场景稿退回话题前置 → 新场景未过 → 本次迁移不过。

### 6. 改写同一版最多两稿：第 2 版仍未过 → 本模式终局不过
- 判据：`terminalRewrite = round === 1 && !entry.pass && rewriteAttempts + 1 >= 2`，触发即终局记 `transferPassed = false`。
- 过关：第 1 版改写未过 → 允许再改一版。
- 不过：第 2 版改写仍未过 → 不再有第三版，本模式记不过。

### 7. 自评只在 AI 不可用时发生；判据 = 对照参考表达与检查点，两键二元
- 判据：fallback 界面给出参考表达 + 「检查点：rubricFocus」，问题「你用上这个模式了吗？」，两键「我用上了这个模式 / 还没做到」（`finishSelf`）。
- 过关：模式「请求要有台阶」，检查点「是否用 could/would + 时间缓冲」；答 "Could you send me the report when you have a moment?"——对照检查点成立 → 自评「用上了」。
- 不过：同检查点答 "Send me the report when you have a moment."——could/would 不在 → 自评「还没做到」。

### 8. 自评的「过」不是 AI 通过：不计入掌握线
- 判据：`aiTransferPasses` 只在 `source === 'ai' && transferPassed` 时 +1；`mastered` 要求 `aiTransferPasses >= 2`；注释原文「纯自评不能把模式刷成已掌握」。
- 过关：同一模式 ≥2 稿由 AI 判过 → 满足掌握线的 AI 部分。
- 不过：十次全靠自评「过」→ `aiTransferPasses` 仍为 0 → 掌握线永远不满足。

### 9. 校准：提交前自评三档，只有两端计入；命中 = 有把握且过，或没把握且不过
- 判据：`calibrated = confidence === 1 || confidence === 3`；「一般」不计入（原文「一般不计入校准」）；命中定义 `(confidence === 3 && pass) || (confidence === 1 && !pass)`。
- 过关：标「有把握」→ 三稿过 → 界面记「判断准确」。
- 不过：标「有把握」→ 新场景未过 → 界面记「这次判断偏了」。

### 10. 真实任务逐个目标模式二元判「用上 / 还缺」，两组 id 不得重叠
- 判据：原文 "Count a pattern only when its structural cue is clearly present"（同判据 1 的结构线索口径）+ "patternsUsed and patternsMissing must use the ids above and must not overlap"。
- 过关：周报任务目标含「把逻辑说清楚」；正文 "We didn't finish this week because the supplier was late, but we've already found an alternative."——because 与 but 都在 → 该模式「用上」。
- 不过：正文只写 "The supplier was late. We didn't finish this week."——两句并列、连接词不在 → 该模式「还缺」。

### 11. 口头任务无评分：自检两键 + 回听三问
- 判据：无识别通道不造分（见 §0）；自检只有「说顺了 / 还差一点」两键；检查点是回听对照的三个具体问题——「主语清不清楚？重点有没有落到句尾？请求有没有给台阶？」；时长 60–90 秒，90 秒自动停。
- 过关：60 秒说完延迟通知，回听三问都成立 → 「说顺了」。
- 不过：回听发现请求全是指令句（第三问不成立）→ 「还差一点」。

## 2. 代码未定义，需人工裁定

1. AI prompt 原文要求 "the sentence is natural enough" 才 pass，但全代码没给「natural」的可判定边界——只能人工裁，裁定结果仍只有过/不过两个值。
2. 结构线索出现、但句中有语法错误：代码只规定了「语法对但没用模式 = 不过」，没规定这个反方向——人工裁。
3. 反馈质量词 "concrete and actionable"、"no generic praise" 无边界（只约束反馈文案，不影响过/不过）。

## 3. 怎么用这把尺子

1. **定靶**：一句迁移稿只考一个模式（所属 transfer 的模式）；真实任务考 `targetPatternIds` 里的每一个，逐个判。
2. **逐条过**：判每一稿用判据 1→3；判识别用判据 4；判整轮用判据 5→6；判真实任务用判据 10；口头按判据 11 的三问。
3. **任一条不过 = 不过**。不算平均分、不打折扣、没有「基本过关」；通过永远只有过/不过两值。
4. **通道分界**：AI 可用走 AI 判；AI 不可用转自评两键（判据 7），但自评的「过」不等于 AI 过（判据 8）。
5. **反馈格式**：1–2 句中文 + 用户句中的证据短语；不整句重写。
6. 拿不准的只有 §2 列出的三处——人工裁定，且裁完仍是二元结果。
