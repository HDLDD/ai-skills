---
name: vocab-session-and-cards
description: 背单词/卡片式学习产品的会话流程与卡片契约：多模式共用一套进度时的入口状态机（设置完成 / 向导遮罩 / 沉浸态三个正交开关）、预载门、会话队列与断点续学、滑动手势决策表、卡面字号档位、练习界面反馈口径（零 toast 白名单）、以及只在真机暴露的四类 React 坑。当用户在做一个背单词/闪卡/刷题类界面，或反馈"点了没反应""选完书没进模式""滑了不动""切换下一张很慢""练到一半进度没了""练习界面弹窗太多"时使用 —— 不需要用户说出"状态机"这个词。
---

# 背单词的会话流程与卡片契约

参考实现：`B:\NativeThink` 的 `/vocabulary`（`src/pages/DeepVocabularyPage/`，页面 + 5 个组件约 7,700 行）。
本篇是**移植指南**：这套流程里哪些是设计选择、哪些是踩过真机才换来的硬约束。行号按 2026-10-05 逐条回源核对；§6（滑动评分开关）、§7（手机档/词排）2026-10-13 复核更新。
SM-2 排期本身（评分/EF/到期/回声护栏）见姊妹篇 `sm2-vocab-progress`。

## 0. 心智模型：六套玩法共用一份进度

先接受一件事：**模式是"入口"，进度是"底座"**。六个模式读写同一份 SM-2 状态，所以任何"我这个模式自己存一份副本"的做法都会在另一个模式里露馅（角标不刷新、进度互相覆盖）。

| 模式 key | 名称 | 组件 | 是不是"练习态" |
|---|---|---|---|
| `daily` | 每日学习 | `components/DailyLearningMode.tsx` | 是（内含 6 小题型：闪卡/选择/拼写/听写/配对/填空） |
| `quickcard` | 快速闪卡 | `components/QuickCardMode.tsx` | 是（只看词形，认识/不认识两键） |
| `flashcard` | 复习检测 | `components/FlashcardMode.tsx` | 是（SM-2 五档评分） |
| `browse` | 词库浏览 | 内联在 `DeepVocabularyPage.tsx` | 否 |
| `collocations` | 搭配学习 | `components/CollocationsTab.tsx` | 否 |
| `vocabtest` | 词汇量测试 | `components/VocabTestTab.tsx`（挂载点 `DeepVocabularyPage.tsx:1757`） | 否 |

模式清单：`DeepVocabularyPage.tsx:82-89`。

"是不是练习态"决定 §8 的反馈口径 —— 练习态要静默，非练习态才可以解释性提示。

## 1. 三个正交开关（这个模块最容易出事的地方）

**别把它们混成一个状态**：

| 开关 | 含义 | 位置 |
|---|---|---|
| `setupDone` | 是否完成过首启设置（持久，键 `__nativethink_vocab_setup_done`） | `DeepVocabularyPage.tsx:402-405` |
| `showWizard` | 向导遮罩此刻是否显示（首启自动为 `true`） | `:408` |
| `immersed` | 是否已经进入某个模式（会话内） | `:913` |

再加一个数据门 `dataReady`（`:420`）。四者的渲染门是**对称写死**的：

```tsx
{!immersed && !showWizard && ( /* 六张模式卡列表 */ )}        // :997
{showWizard && ( /* 向导 */ )}                                 // :1052
{!showWizard && !dataReady && immersed && ( /* 加载中 */ )}     // :1063
{!showWizard && immersed && dataReady && ( /* Tabs 模式内容 */ )} // :1077
```

为什么必须这样而不是"一个 status 枚举"：`showWizard` 与 `immersed` 各自有独立的进入/退出路径（换书时向导开、`immersed` 已经为 true；退出模式回列表时 `immersed` 关、向导不开）。合并成枚举会在每个入口多写一遍条件，漏一个就是 bug。

**两条真实事故，都来自漏掉其中一半门**：

1. 只改 `tab` 不改 `immersed` → 用户"选完了却停在列表上"（内容块永远不渲染）。所以完成路径必须 `handleTabChange(mode)` + `setImmersed(true)` 成对出现（`:476`、`:508`）。
2. 模式卡列表少了 `!showWizard` → 向导被渲染在六张卡**下面**。真机 393×851 上从 y≈809 才开始，视口内只剩 42px —— 用户的原话是「点了切换词书没反应」。**逻辑没错，坏在看不见有东西弹出来。**

因此"向导能用"其实是三件事，缺一不可：打开时列表让位、`window.scrollTo` + `main.scrollTo` 归零、向导里带「当前」标记与「关闭」出口。

## 2. 三条完成路径走的是三套代码

| 路径 | 函数 | 行为契约 |
|---|---|---|
| 首次设置（词书 → 方式 → 开始） | `handleWizardComplete` `:467-484` | 落进所选模式（`setImmersed(true)`）+ 标 `setupDone` |
| 换书（已设过的人） | `handleSwitchBook` `:495-499` | **点一本就切**：学习方式/每日量/复习模式全部不动，**刻意不清**该书今日配额 |
| 继续上次 | `handleWizardContinue` `:502-511` | 同首次，进上次的模式 |

换书口径值得单独记：**"一步生效"是用户要求的**（以前点完书还要再点确认，被当成"切不动"）。而不清配额的理由是：换书不是重置，清了等于偷偷丢进度。

`onSwitchBook={setupDone ? handleSwitchBook : undefined}`（`:1057`）—— 没设置过的人不给"换书"入口，避免绕过首设流程。

## 3. 预载门：没选书之前一本都别下载

```ts
useEffect(() => {
  if (!setupDone) return;           // :431  ← 关键
  ... 预载 selectedLevel ...
}, [selectedLevel, setupDone]);
```

九本词书 ≈40MB。新人还没选书就全预载，等于用一次冷启动换一次流量告警。

失败路径必须 `catch` + `finally` 都放开 `dataReady`（`:432`、`:437`）：`setLoaded(true)` 写在 `try` 里，一旦出错就永远卡在"加载中"（这是全站通用的坑）。

## 4. `dataReady` 与 memo：模式子树要等数据到位才挂载

`filteredWords` 的 memo deps 里带着 `dataReady, dataVersion`（`:566`）；而模式组件内部"本书进度"的 memo 只依赖一个计数（`DailyLearningMode.tsx:74,83` 的 `progressKeyCount`）。

结论：**模式子树必须在 `dataReady` 之后才挂载**（§1 第 4 条门就是为它服务的）。否则数据晚到时 memo 不重算，症状是"选了书、进度条整块消失"—— 因为进度分母算成了 0/undefined。

任何"依赖异步数据的 memo"都要在 deps 里放一个**数据到位信号**（版本号、计数、ready 标志），别指望数据对象本身变化。

## 5. 会话队列与断点续学

会话顺序必须是**显式 key 数组并在本轮冻结**（每评一次分就重算的话，当前题会漂）。断点键全部按 level 分：

| 键 | 用途 | 位置 |
|---|---|---|
| `__nativethink_vocab_session_<level>` | 复习检测断点（`order` + `index`，读时**下标越界即作废**） | `use-word-learning.ts:144-172` |
| `__nativethink_daily_session_<level>` | 每日学习断点 | `DailyLearningMode.tsx:806` |
| `__nativethink_quickcard_session_<level\|'all'>` | 快速闪卡断点（含作答/翻面/暂停） | `quickcard-history.ts:249-253` |
| `__nativethink_quickcard_runs` / `_pending` | 留档（≤`MAX_RUNS` 20 轮、单轮 ≤`MAX_WORDS_PER_RUN` 300 词）与余数桶 | `quickcard-history.ts:19-26,106-112,138` |

作废比错着继续好：续学回来发现队列对不上时，提示「上次的进度已失效，请重新开始」（`FlashcardMode.tsx:464`）。断点里**不存"待重排"状态**，续学从干净状态开始（`:473`），换轮同样清空（`:448`）。

⚠️ **答错重排在 NativeThink 里有三套并行实现**（`vocab-session.ts` 纯函数 / `DailyLearningMode.tsx:541-548` 自写 splice 且**不去旧位置** / `QuickCardMode.tsx:386-396` queue 与 results **两个数组同步** splice）。改一处参数不会同步另两处 —— 新项目要么统一走纯函数，要么把这句话写进三处注释。快速闪卡那份必须同步两个数组，因为它每张卡挂一条作答记录，只动队列会错位。

## 6. 滑动手势决策表（把它抽成纯函数）

手势分支有五个维度（位移是否够 / 是否翻面 / 是否已评分 / 方向 / **该模式允不允许"滑动评分"**）。写在组件里只能真机手点，抽成纯函数就能把**整张表**测掉 —— `src/lib/vocab-swipe.ts:24-46`：

| 状态 | 左滑 | 右滑 |
|---|---|---|
| 位移 < 80px | 视为点击，不处理 | 同 |
| 未翻面、未评分 | `flip` | `flip` |
| 已翻面、未评分，`allowRate: false`（复习检测） | `none`（回弹：不评也不切） | 同 |
| 已翻面、未评分，允许评分（短语闪卡） | `rate-unknown`（SM-2 quality **2**） | `rate-known`（quality **4**） |
| **已评分**（回看 / 重排再现） | `prev` | `next` |

三条设计理由，别在重构时丢掉：

1. **未翻面时滑动只翻面**（`:43`）：否则用户可以"盲滑"刷进度，自评数据全废。
2. **已评分即导航，不再要求先翻面**（`:42`）：重排词再现时是正面朝上的回看态，旧表在这里返回 `flip`，手机上表现为"滑了没反应"，会和"评分后卡死"叠成同一个体感投诉。
3. **复习检测不许用左右滑表达"熟悉/不熟悉"**（`:44`，用户口径 2026-10-13）：翻面后误滑一下就把卡评掉并直接换词（CDP 实测：拖一下 `rated=1`、下一张已上屏）。评分只认五档按钮/数字键；翻面与已评分后的导航不受影响。开关是 `allowRate?: boolean`，**缺省即旧表** —— 短语闪卡（第 7 个模式，`PhraseFlashcardMode.tsx:495`）不传该参，保留滑动评分，同时也是"默认表没被破坏"的正对照。

阈值 80px 是为了区分"点卡翻面"和"滑动翻页"，393px 宽的手机上 80 足够；别设到 120+，用户会觉得滑不动。

调用点：复习检测 `FlashcardMode.tsx:548` 显式 `allowRate: false`。

## 7. 卡面单词字号：按词长三档；手机档统一过，别再按桌面估算

**这条是被用户否掉过一次换来的**（原话：「单词卡片大小不一，有得太大有得太小还有的会后面变小，都回退到之前的模样」）。

三模式都是 `break-words` 的 h2 + 三档（分界 >14 / 11–14 / ≤10）：

```tsx
// 复习检测（FlashcardMode.tsx:903）：桌面短词档就到 4xl
word.length > 14 ? 'text-2xl sm:text-3xl' : word.length > 10 ? 'text-3xl sm:text-4xl' : 'text-4xl'
// 每日学习（DailyLearningMode.tsx:1223）/ 快速闪卡（QuickCardMode.tsx:958）：sm: 多一档
word.length > 14 ? 'text-2xl sm:text-3xl' : word.length > 10 ? 'text-3xl sm:text-4xl' : 'text-4xl sm:text-5xl'
```

- **手机(<sm)档 2026-10-13 统一到 24/30/36 基准 px** —— 复习检测先有真机实证（真机 `telecommunications` 实渲 28.8px、单行），每日学习/快速闪卡跟进对齐（用户报「telecommunications 和 compatible 都分行」）。
- **`sm:` 段仍各不相同、不许"顺手统一"**：复习检测以 `text-4xl` 收尾（30/36/36），每日学习/快速闪卡是 `text-4xl sm:text-5xl`（30/36/48）。桌面像素各自钉住过。
- 短语闪卡按短语长度自己一套四档（`PhraseFlashcardMode.tsx:818`，上限收到 4xl），也是"档位不许顺手改"的正对照。

**为什么手机档必须按 393 而不是 428 排**：真机布局视口是 **393 CSS**（旧的 428 是按 1283 物理像素÷3 粗估，错），且 `MainActivity.java:22` 的 `settings.setTextZoom(120)` 让全站字号实渲再 ×1.2（36px→43.2px、24px→28.8px）。几何/字号核验要用 **393×852 + `document.documentElement.style.webkitTextSizeAdjust='120%'`** 仿真（只缩字号、不动盒模型，与 Android textZoom 同语义；**每次页面导航后必须重施**）。本机按 428 看"没折行"≠ 真机没折行。

**禁止 `canvas.measureText` + `ResizeObserver` 那类按容器宽解算字号的自适应组件**（历史上叫 `FitWord`，已删）。两个致命观感问题：① 同一轮里每个词一个字号 —— 短词被容器宽撑大、长词缩很小，同屏忽大忽小；② 首帧后重算，用户看到"先大后小"的跳变。`nowrap` 也不是必须 —— `break-words` 配三档已经解决折行。

词排 = 单词 h2 + 朗读/收藏钮（同一 flex 行），**必须 `flex-wrap`，且一行多个按钮要包进 `shrink-0` 组整组换行**：卡片 `w-full`、393 视口下词排只 ~301px、按钮固定吃 ~86px，不给按钮让位的长词会被挤进 ~215px 窄列、从词中间折成两截。快速闪卡是两个钮（朗读+收藏，`QuickCardMode.tsx:952,960`；卡内边距 `p-7` `:939` —— p-8 会只剩 293px，正好差 `recommendation` 手机档需要的 298px）；复习检测/每日学习/短语闪卡是单朗读钮 + `shrink-0`（`FlashcardMode.tsx:900`、`DailyLearningMode.tsx:1217`、`PhraseFlashcardMode.tsx:815`）。短词并排版式不变，长词时按钮组**整组**落到下一行，不许逐项换行拆成「词+🔊 / ⭐」的碎排。

留一个**无样式锚点**给自动化：`data-fit-box`（`FlashcardMode.tsx:900`、`DailyLearningMode.tsx:1217`、`QuickCardMode.tsx:952`、`PhraseFlashcardMode.tsx:815`）。它不带任何 CSS，只让脚本能在卡片正面稳定抓到词面元素做量测/截图。守卫会钉"这个属性不许带样式"。

## 8. 练习界面反馈：零 toast 白名单

用户两次加码后的硬口径：**「不要在练习界面有任何提示」**。三个练习模式（复习检测 / 每日学习 / 快速闪卡）里 `toast` 只剩 **5 类 6 处**，全都是"不解释就等于坏了"的：

| 文案 | 位置 |
|---|---|
| 「上次的进度已失效，请重新开始」 | `FlashcardMode.tsx:464` |
| 「暂时没有可学的单词，请稍后再试」 | `DailyLearningMode.tsx:367` |
| 「收藏的词在词库里找不到了」 | `QuickCardMode.tsx:573` |
| 「搭配翻译失败，请稍后重试」 | `DailyLearningMode.tsx:174` |
| 「已把「x」移出学习队列」（**带撤销按钮**） | `FlashcardMode.tsx:499`、`DailyLearningMode.tsx:851` |

最后一条要特别注意：**撤销入口只挂在这条提示上**，撤掉提示等于撤掉功能。

被撤掉的清单（都是曾经存在、后来判定为噪音的）：档位名播报、答错重排播报、连对里程碑、整轮完成、接着上次继续、自动发音开关、收藏/取消收藏、到期堆积、每日目标已设为、从生词本移除、切换练法、重练 N 个词、今日目标已完成、已恢复 N 个词。

反馈改由**界面**承担：卡面序号、顶部「已评」/ Flame 连对数 /「今天新学 x/y」、★ 实心态、按钮选中态、进度条走满。**音效刻意保留**（`sfxTick`/`sfxComplete` 是声音不是弹窗；要一起安静得另说）。

给这类口径写守卫时的一个实测坑：判"某个函数体里有没有 toast"要用**声明 → deps 锚点切片**，别用定长正则 —— 函数体多 80 字符就把窗口撑爆、抓空之后反向断言变成真空通过（假绿灯）。

## 9. 会清空进度的控件：只撤"过程中入口"

快速闪卡的每轮数量档位（`ROUND_SIZES = [10,20,50,100]` + 全部，`QuickCardMode.tsx:50-52`，非法值兜 20 `:79`）**只出现在起跑页**（`if (paused)` 块，`:708` 起，按钮组 `:716-747`）。

原因不是美观：`changeRoundSize` → `roundSize` 变 → 重建队列的 effect 会**重新随机抽一轮**，本轮已作答的认识/不认识整轮清空。以前训练页顶栏也铺着同一排按钮，用户练到第 15 张改主意点一下，进度就没了。

训练页现在只留一块只读标签：`本轮 {uniqueTotal} 词 · 换数量请返回`（`:820`）—— 分母与进度条同源（`roundSize === ROUND_ALL ? allWords.length : min(...)`，`:204`、`:263`），断点续学回来不会报成档位数字。

**通用口径**：选择能力留在开跑前，过程中只撤"会毁掉进度的入口"，不要连着把功能一起删了（守卫要带"起跑页档位仍可点"的正对照，防止它被实现成"删功能"）。

## 10. 四类只有真机/重挂载才会暴露的 React 坑

| 坑 | 症状 | 修法与位置 |
|---|---|---|
| **ref 不随组件重挂载归零** | "第二轮起第一张卡不出声" | 每轮开始显式清空 `lastSpokenKey`（`FlashcardMode.tsx:173,447,472`；`DailyLearningMode.tsx:266,297,309,345,404`） |
| **`setState` updater 里有副作用** | StrictMode 双调用 → toast 弹两次 / 落盘两次 / 同一个词插两遍 | 副作用提到事件层，updater 保持纯。实证与注释：`QuickCardMode.tsx:380-385`（"此前在 updater 里再调 setState + 改 ref，StrictMode 下会把词插两遍、results 错位"）；正例写法：`DailyLearningMode.tsx:224-228`（开关在事件处理函数里落盘） |
| **完成判定读闭包里的 `queue.length`** | 最后一张答错被直接判完成（重排插入后闭包是旧值） | 读 `queueRef.current.length`（`QuickCardMode.tsx:363`） |
| **Esc 监听阶段不一致** | 按 Esc 退出弹窗时连带退出当前练习流程 | Radix 在 document **冒泡**阶段同步 flush 关弹窗 → 键盘监听用捕获阶段 `addEventListener('keydown', fn, true)`（`QuickCardMode.tsx:487`、`DailyLearningMode.tsx:891`）。⚠️ `FlashcardMode.tsx:281` 仍是冒泡 + `!document.querySelector('[role="dialog"]')` 守卫，那个守卫挡不住 —— 新代码照捕获阶段那两处写。 |

另外两条本模块特有的：

- **收藏同一个词存两种 type**：词库浏览用 `'vocabulary'`（`DeepVocabularyPage.tsx:908`），每日学习与快速闪卡用 `'word'`（`DailyLearningMode.tsx:427`、`QuickCardMode.tsx:176`）。判重/统计必须同时看两个 type，否则"收藏了但收藏页没有"。
- **卡内嵌套按钮一律 `span` + `stopPropagation`**（`DeepVocabularyPage.tsx:1319,1332` 等）：`<button>` 套 `<button>` 既触发 React 告警，父级 `onClick` 还会重复执行。

## 11. 自动发音开关：一个键要被所有出卡路径读

键 `__nativethink_vocab_autospeak`，**默认开**（只有显式存 `'0'` 才算关，`FlashcardMode.tsx:32,66,91`）。历史 bug：快速闪卡完全不读它、出卡无条件朗读 —— 用户关了开关只在两个模式生效。

口径：**任何"出卡即发声"的路径都必须过同一个门**，并且新增模式时把它接上（这里是四处：复习检测 / 每日学习 / 快速闪卡 / 语块训练页）。写守卫钉"每个出卡路径都读这个键"比写文档管用。

## 12. 落地检查清单（每条都是可证伪问句）

| 问句 | 期望 |
|---|---|
| 首次打开：向导是不是**第一眼可见**、能一步关、有「关闭」出口？ | 是（窄视口真机看，不是桌面 DevTools） |
| 选完词书 + 方式 + 点开始，有没有直接落进该模式？ | 有（不需要再点一次卡） |
| 已设置过的人点另一本书，是否一步切换、其它设置原封不动？ | 是，且该书今日配额没被清 |
| 未选过书的新人有没有触发 40MB 预载？ | 没有（Network 面板看请求数） |
| 数据晚到时进度条会不会整块消失？ | 不会（memo deps 有 ready 信号） |
| 卡片正面未翻面时左右滑，会不会评分？ | 只翻面 |
| 复习检测翻面后、未评分时左右滑，会不会被评掉/跳词？ | 不会（回弹；评分只认五档按钮/数字键） |
| 已评分的回看卡左右滑，会不会翻页？ | 会（不再要求翻面） |
| 一个 16 字母的长词（如 telecommunications），手机档会不会折行？ | 不会（词排 flex-wrap + 手机档按 393+textZoom 仿真核，不是 428） |
| 答 30 张卡，练习界面出现几条 toast？ | 0 条（除白名单触发条件） |
| 训练中途改每轮数量，会不会清掉本轮进度？ | 入口根本不在训练页 |
| 第二轮起第一张卡有没有自动发声？ | 有（ref 已复位） |
| 弹窗打开时按 Esc，会不会连带退出练习？ | 不会（捕获阶段） |
| 关掉自动发音后进快速闪卡，还朗读吗？ | 不朗读（同一个门） |

## 13. 参考实现坐标（`B:\NativeThink`，只读；行号 = 2026-10-05，swipe/字号相关 = 2026-10-13）

| 能力 | 位置 |
|---|---|
| 模式清单 | `src/pages/DeepVocabularyPage/DeepVocabularyPage.tsx:82-89` |
| 三个开关与四道渲染门 | `DeepVocabularyPage.tsx:402-405,408,913,420`；`:997,1052,1063,1077` |
| 三条完成路径 | `DeepVocabularyPage.tsx:467-484`（首设）、`:495-499`（换书）、`:502-511`（继续） |
| 预载门与 dataReady | `DeepVocabularyPage.tsx:431-438` |
| memo 的 ready 信号 | `DeepVocabularyPage.tsx:566`；`components/DailyLearningMode.tsx:74,83` |
| 手势决策表（含 `allowRate:false` 档） | `src/lib/vocab-swipe.ts:24-46`；调用点 `FlashcardMode.tsx:548`（禁滑评）、`PhraseFlashcardMode.tsx:495`（保留，正对照） |
| 断点键与越界作废 | `src/lib/use-word-learning.ts:144-172`；`components/DailyLearningMode.tsx:806`；`src/lib/quickcard-history.ts:249-253` |
| 重排三套实现 | `src/lib/vocab-session.ts:14-53`；`DailyLearningMode.tsx:541-548`；`QuickCardMode.tsx:386-396` |
| 字号三档 + 词排换行 + `data-fit-box` | `FlashcardMode.tsx:900,903`；`DailyLearningMode.tsx:1217,1223`；`QuickCardMode.tsx:939,952,958,960`；`PhraseFlashcardMode.tsx:815,818` |
| toast 白名单 6 处 | `FlashcardMode.tsx:464,499`；`DailyLearningMode.tsx:174,367,851`；`QuickCardMode.tsx:573` |
| 每轮数量只在起跑页 | `QuickCardMode.tsx:50-52,79,708-747,820` |
| 自动发音门 | `FlashcardMode.tsx:32,66,91` |
| 回归守卫 | `scripts/verify-vocab-cards.mjs`（390 断言：决策表（含 `allowRate:false` + 短语闪卡正对照）/ 排卡 / 换卡节奏数值锁 / 重排延后 / 回看出口 / 断点 / 静默契约 / 换书一步生效 / 预载门 / 档位字号字面量锁（FitWord 不许复活）/ 词排按钮组整组换行 / 每日学习卡片几何） |

体感类问题（"点了没反应""切下一张很慢"）静态检查看不见：要么真机点，要么本机无头 Chrome + CDP 按帧量"下一张词进 DOM 的毫秒数"。
