---
name: sm2-vocab-progress
description: 给背单词/复习类产品落地 SM-2 排期与"进度权威源"：五档评分、EF 与间隔、到期队列与"待复习 N"角标、每日配额与新词采样、答错重排、'all' 视图聚合，以及最容易被漏掉的三条护栏（本地日历日、落盘幂等、云同步下行后"重读但不回写"）。当用户要做间隔重复/复习提醒/词汇进度持久化，或排查"到期数不对""熟练度乱跳""换台设备进度被覆盖""复习队列每次都不一样""凌晨每日量归零"等问题时使用它 —— 即使没提"SM-2"这个词。
---

# SM-2 复习排期与进度权威源

参考实现：`B:\NativeThink`（React 19 + Vite + localStorage，Web / Electron / Capacitor 三形态共用一份数据层）。
本篇是**移植指南**：把这套东西搬到任何新工程时要照搬什么、必须一起搬的三条护栏、以及只有真机才会暴露的坑。
行号按 2026-10-05 的源码逐条回源核对过（工程内文档 `docs/modules/vocabulary.md` 的行号已漂移，以本篇为准）。

## 0. 先明确"权威源"是谁

进度这份数据只有一个权威源：**localStorage（经带用户前缀的封装）**。内存 state 只是它的一个实例，多个组件/页面实例之间靠自定义事件广播后重读。

一旦把权威源放到内存（或反过来让每个组件各自持有可写副本并落盘），就会出现两类只有用户能发现的事故：

- 在 A 页复习完，回首页角标还是旧数字（没订阅广播）；
- B 实例的旧副本落盘，把 A 实例刚写的新进度整份盖回去（写回竞态）。

所以顺序是：**先定字段 → 再定读写与广播规则 → 最后才写算法**。算法本身（下面 §2）只有 30 行，反而最不容易出错。

## 1. 数据形状：字段决定后面所有坑

```ts
interface IWordProgress {
  wordKey: string;                     // 一律 word.toLowerCase()
  status: 'new' | 'learning' | 'reviewing' | 'mastered';
  easeFactor: number;                  // SM-2：默认 2.5，下限 1.3
  interval: number;                    // 距下次复习的天数
  repetitions: number;                 // 连续成功次数
  nextReview: number;                  // 时间戳（ms），不是日期字符串
  lastReview: number;                  // 时间戳
  wrongCount?: number;                 // 连续答错累计（quality<=2 时 +1，答对清零）
  suspended?: boolean;                 // 用户主动「不再出现」
}

interface ILearningState {
  progress: Record<string, IWordProgress>;
  todayLearned: string[];
  todayReviewed: string[];
  lastActiveDate: string;              // 本地 YYYY-MM-DD
  history?: Record<string, { learned: number; reviewed: number; good: number }>;
}
```

每个字段的存在理由（删字段前先读这段）：

| 字段 | 为什么必须有 |
|---|---|
| `suspended` | 没有「不再出现」这个出口，熟练用户会被简单词反复占用时间而流失。有了它就必须同时改**到期口径**（§3）和**新词采样**（§4），否则屏蔽形同虚设。 |
| `wrongCount` | 驱动"错词重练"入口。语义是**连续**答错（答对即清零），别改成累计 —— 累计会让老词永远错很多。 |
| `history` | `todayLearned/todayReviewed` 只保今天，跨天就没了，任何"本周学习量/正确率"趋势都需要按日分桶回溯。 |
| 后两个字段带 `?` | **可选字段 = 免迁移**。老数据不用扫盘补齐，读取时靠 `|| 0` 兜住。新增字段一律走这条路，不要写迁移脚本。 |
| `nextReview` 用 ms 时间戳 | 存 `"2026-10-08"` 这类日期字符串会在跨时区/本地日边界上翻车；用时间戳 + 本地日分桶（§5.1）就好。 |

## 2. SM-2 内核（可以整段照抄）

`src/lib/use-word-learning.ts:192-228`：

```ts
function sm2Update(prev: IWordProgress, quality: number): IWordProgress {
  // quality: 0-5（0=完全忘了，5=轻松答对）
  let { easeFactor, interval, repetitions } = prev;

  if (quality >= 3) {
    if (repetitions === 0) interval = 1;
    else if (repetitions === 1) interval = 3;
    else interval = Math.round(interval * easeFactor);
    repetitions += 1;
  } else {
    repetitions = 0;
    interval = 1;
  }

  easeFactor = easeFactor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02));
  if (easeFactor < 1.3) easeFactor = 1.3;

  const now = Date.now();
  const nextReview = now + interval * 24 * 60 * 60 * 1000;

  return {
    ...prev,
    status: repetitions >= 5 ? 'mastered' : repetitions > 0 ? 'reviewing' : 'learning',
    easeFactor, interval, repetitions, nextReview, lastReview: now,
  };
}
```

契约清单（改动前逐条对照）：

1. **阈值是 3**，不是 4。`quality >= 3` 算"记住"，`0/1/2` 都重置 `rep=0, interval=1`。
2. **评分档位是 0/2/3/4/5 五档**：键盘 1-5 经 `[0, 2, 3, 4, 5][parseInt(e.key, 10) - 1]` 映射（`FlashcardMode.tsx:519`、`DailyLearningMode.tsx:914`）。UI 上"不认识/认识"两键的滑动手势映射成 **2 / 4**（`vocab-swipe.ts:17-18`，调用点 `FlashcardMode.tsx:551`），不是 0/5 —— 极端档会把 EF 拉爆。
3. **EF 公式在答对时也会降**：`quality=3`（"勉强想起"）算出 `-0.14`，EF 下降；只有 `quality>4` 才涨。这不是 bug，是 SM-2 的原意（难度感受要进 EF），别"顺手"改成只在 `<3` 时才降。
4. **`mastered` 判据取 `repetitions >= 5`**，不是教科书的 `interval >= 21`。理由：产品要的是"连续答对 5 次就给他看'已掌握'"，间隔口径会让不同词性的词进度不齐、用户看不懂。换判据可以，但**状态与间隔解耦**。
5. `interval` 用 `Math.round` —— 不 round 会出现 1.6 天这种间隔，到期时间戳跟着漂移，用户体感是"说好明天复习却今天又冒出来"。

## 3. 到期口径与"待复习 N"角标

到期判定**三个条件缺一不可**（`use-word-learning.ts:324-329`）：

```ts
p.nextReview <= now && p.status !== 'new' && !p.suspended
```

入口角标（"待复习 12"是主流背单词 App 的回访钩子）**不要挂在页面 hook 上**，直接扫存储（`use-word-learning.ts:106-142`）：

```ts
let _dueCache = 0, _dueCacheAt = 0;
export function getGlobalDueCount(force = false): number {
  const t = Date.now();
  if (!force && t - _dueCacheAt < 800) return _dueCache;   // 800ms 结果缓存
  // 遍历所有等级（含生词本）… 逐条判上面那三个条件
}
export function useGlobalDueCount(): number { /* 订阅广播 + 400ms 节流；首帧 force=true */ }
```

为什么要缓存 + 节流：每次评分都会 `saveState` → 广播一次，而这里要反序列化最多 10 份状态（每份数千词）。不缓存的话**每张卡都全量解析，直接掉帧**。首帧必须 `force=true`，否则显示的是上一次会话的陈旧数字。

## 4. 每日配额与新词采样

- 配额**按词书分键**：`__nativethink_daily_quota_<level>`，另有一个全局默认键 `__nativethink_daily_vocab_count`（向导里设的），首次读全局值时顺手迁到本级（`use-word-learning.ts:174-189`）。都没有则默认 20。
- 新词采样（`use-word-learning.ts:347-361`）：**单轮只抽 200 条样本，凑不齐就再抽一轮，最多 5 轮**：

```ts
for (let round = 0; round < 5 && out.length < count; round++) {
  const batch = getRandomWords(200, level === 'all' ? undefined : level);
  for (const w of batch) {
    const k = wordKey(w);
    if (knownKeys.has(k) || seen.has(k)) continue;   // 跳过已学 / 本轮已取
    ...
  }
}
```

两个理由：① 从 7.5 万词池子里全量洗牌一次会卡主线程；② **学到后期大部分样本都是旧词**，一轮 200 条常常凑不齐当日目标 —— 只抽一轮的表现是"今天只能学 6 个"，用户以为是词书见底了。

底层 `getRandomWords` 在 `count < pool.length` 时用"随机下标 + seen 去重"而不是复制整表再 Fisher-Yates（`wordbank.ts:418-441`），也是为了这条。

## 5. 三条必搬的护栏（漏一条就有隐性事故）

这三条都不是算法问题，而是**持久化 + 多端**问题；只写 SM-2 内核而漏掉它们的产品，症状都要等用户报告才发现。

### 5.1 日期一律用本地日历日

```ts
function todayKey(): string {                       // :58-62
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
```

**禁止 `toISOString().slice(0,10)`**。东八区用户在 00:00–08:00 之间学习，UTC 还是昨天 → 每日配额跨天判定错乱、日历热力图错天、"今天已学 x" 归零或翻倍。这类 bug 只在凌晨复现，几乎不会出现在自测里。

### 5.2 落盘幂等（同值不写）

```ts
function saveState(level: string, state: ILearningState) {   // :86-96
  const json = JSON.stringify(state);
  if (safeStorage.getItem(storageKey(level)) === json) return;   // 一字不差就别写
  safeStorage.setItem(storageKey(level), json);
  try { window.dispatchEvent(new CustomEvent(STATE_EVENT)); } catch { /* ignore */ }
}
```

挂载/重读时 `setState` 一次就会触发回写 effect。不判等的话每次进页面都产生一次"看起来什么都没做"的写入 —— 而写入在带云同步的工程里会**顺着双写通道 POST 到云端**（见 5.3 的成因）。

### 5.3 跨设备下行后"重读，但不回写"

如果这个应用有云同步（localStorage ↔ 远端 KV），`syncDown` 落地后必须让进度 hook 重读；但重读本身又会被回写 effect 原样写回去，形成回声。完整模板（`use-word-learning.ts:272,301-316`）：

```ts
const loadedFromStorageRef = useRef<ILearningState | null>(null);   // 「这份 state 是从存储原样读进来的」标记

useSyncDown(() => {                                    // 下行广播后重读
  const next = isAllLevels ? aggregateAllLevels() : loadState(level);
  loadedFromStorageRef.current = next;                 // ① 记下引用
  setState(next);
  setDailyQuota(loadDailyQuota(level));
});

useEffect(() => {                                      // 回写 effect
  if (isAllLevels) return;
  if (loadedFromStorageRef.current === state) {        // ② 见到同一引用 → 跳过，并清空（一次性）
    loadedFromStorageRef.current = null;
    return;
  }
  saveState(level, state);
}, [level, state, isAllLevels]);
```

**两道判据都要**，且 ① 才是主力。原因（真浏览器实测出来的）：`loadState` 会补齐缺省字段，重读后重新序列化出来的字节可能与存储里那份**不同**（键序、新增字段），于是 §5.2 的字符串判等挡不住，"逻辑上没变"的写入照样发生。对象引用一致才是"确实没有任何改动"的硬判据。

不接订阅的后果分两级：轻则"别的设备复习完，这台要重开页面才更新"；重则**这台设备的陈旧实例下一次评分把刚拉下来的云端进度整份盖回去**（真丢数据）。

顺带两条口径：

- 订阅回调里重读**模块级缓存**的库之前，必须先作废缓存（`invalidate*Cache()`）。直接 `read()` 会命中 `let _cache`，"重读"就成了摆设。
- 周期补推要**按需**（有过失败或未落云写入才做），不要每 5 分钟无条件全量推。

## 6. 队列冻结与答错重排（体感正确性的来源）

### 6.1 会话一开始就冻结顺序

会话顺序必须是**显式的 key 数组**，而不是从 `state.progress` 派生的 queue：后者每评一次分就重算一次，当前题会漂 —— 用户看到的现象是"我刚点的那张卡换成了别的词"。

### 6.2 `scheduleRelearn`：三个边界都要写（`src/lib/vocab-session.ts:14-53`）

```ts
export const RELEARN_GAP = 4;    // 答错隔 4 张再出现
export const MAX_RELEARN = 2;    // 同一轮最多重排 2 次
export function scheduleRelearn(session, currentIndex, key, opts = {}) {
  const gap = opts.gap ?? RELEARN_GAP;
  const maxRelearn = opts.maxRelearn ?? MAX_RELEARN;
  const used = session.relearnCounts[key] ?? 0;
  if (used >= maxRelearn) return session;                      // ① 封顶：答错不停增长
  const rest = session.order.filter((k) => k !== key);          // ② 先删所有旧位置
  const insertAt = Math.min(currentIndex + gap, rest.length);   // ③ 超队尾就排队尾，不回绕
  const next = [...rest.slice(0, insertAt), key, ...rest.slice(insertAt)];
  return { order: next, relearnCounts: { ...session.relearnCounts, [key]: used + 1 } };
}
```

- ② 不去旧位置 → 同一张卡在一轮里存在两份（重排两次就是三份）。
- ③ 回绕到开头 → 用户立刻又看到同一个词，等于惩罚他答错。
- 封顶之后靠 SM-2 的下次复习兜住，不要为了"多练"取消封顶。

⚠️ **NativeThink 里重排有三份平行实现**，这是它欠的债，搬的时候二选一：要么统一走纯函数，要么在每处写死"改参数不会同步另两处"。三份分别是：`vocab-session.ts`（复习检测）、`DailyLearningMode.tsx:541-548`（自写 splice，**不去旧位置**）、`QuickCardMode.tsx:386-396`（queue 与 results 两个数组同步 splice —— 它每张卡挂着一条作答记录，只动一个数组会错位）。

### 6.3 重排必须"延后到前进"，不能在评分那一刻做

这是真机上最难自己想到的一条（`FlashcardMode.tsx:257-263`、`:349-356`、`:390-397`）：

```ts
const pendingRelearnRef = useRef<string | null>(null);   // 评分时只记 key
// markWithQuality: if ((session.relearnCounts[key] ?? 0) < MAX_RELEARN) pendingRelearnRef.current = key;
// advance:          const pending = pendingRelearnRef.current; if (pending) { pendingRelearnRef.current = null; setSession(scheduleRelearn(session, currentIdx, pending)); }
```

链条：当前卡的 key 取自 `session.order[currentIdx]`。如果在评分那一刻同步重排，该位置当场被换成下一张 → `currentKey` 变 → `justRated`（`ratedNow === currentKey`）立刻为 false → 自动跳转定时器永远排不上，屏幕还直接翻成下一个词的背面。**用户看到的原话是「点完全忘了卡死在本张」**。延后之后，评分那一刻队列不动，"刚评分"成立 → 300ms 自动前进，重排词隔 4 张如约再现（CDP 实测 `trip → … → trip` 落在第 5 张，与 `RELEARN_GAP=4` 吻合）。

配套三件事，缺一个就会有别的路径卡住：

1. **回看态要有出口**：再现的重排词已在 `ratedKeys` 里 → 渲染成回看态（不给评分按钮，提示"滑动/→ 继续"，`FlashcardMode.tsx:73,186,197-199`）。滑动手势表必须**已评分即导航**（`vocab-swipe.ts:36`）—— 旧表在"正面朝上的已评卡"上返回 `flip`，手机上就是"滑了没反应"，和上面的卡死叠成同一个体感。
2. **换轮/续学/屏蔽词时清空 pending**（`FlashcardMode.tsx:448,473,489`）。断点里不存"待重排"，续学从干净状态开始。
3. **完成判定不能读闭包里的 `queue.length`**：重排插入后它是旧值，最后一张答错会被直接判完成 → 用 `queueRef.current.length`（`QuickCardMode.tsx:363`）。

### 6.4 换卡节奏按数值锁，别锁字面量

评分到"下一张词进 DOM"的耗时由三处叠加：停留时长 + 换卡前的干等 + 退场动画。NativeThink 现值：停留 **120ms（答对）/ 300ms（答错）**（`FlashcardMode.tsx:434-435`、`DailyLearningMode.tsx:769-770`），一次批量换卡（不先翻回正面再换下标），动画用定长 `tween 0.18s`（`FlashcardMode.tsx:872`）。

**`AnimatePresence mode="wait"` 里不要用慢弹簧**：退场动画要衰减到亚像素才算完成，`spring(260/24)` 的尾巴就有 ≈400ms，`mode="wait"` 会把这段尾巴整段加进换卡延迟。守卫按**数值关系**锁（答对 < 答错、答错 ≤ 400ms），不锁字面量，这样调参不会被守卫误伤。

体感类问题只能按帧量：点真实评分按钮、采样卡片 DOM 进 DOM 的毫秒数。静态检查看不见这类 bug。

## 7. 'all' 视图：只读聚合 + 写入回落源级

`aggregateAllLevels()`（`use-word-learning.ts:230-256`）把各等级合并成一份视图：

- 同一个词在多本词书里都有进度时，取 **`repetitions` 更大的那份**（而不是"最后加载的那本"）。
- `todayLearned/todayReviewed` 走 Set 去重。
- **`history` 必须逐日相加** —— 漏了的话概览页（默认就是 'all'）的"本周学习量"恒为空。

写的时候反过来：`recordReview` 在 'all' 模式下要把这条评分**落到该词的来源等级**（`word.level`，是 `custom` 就留 `custom`，取不到则兜到 `'cet4'`），再更新内存（`use-word-learning.ts:407-437`，判据在 `:409`）。这样每本书的数据始终自洽，'all' 只是投影 —— **不要在 'all' 上 bulk 写整份聚合结果**，那会把每本书的键污染成一份大杂烩。

生词本（`level: 'custom'`，词库里不存在的词）**和正式词书同构**，一起进 `SUB_LEVELS` 聚合，这样 'all' 视图能看到它；但它不在词库里，所以任何"从词库取词"的路径都要跳过它。

## 8. 迁移与重置的口径

- 旧的单一全局键 → 每等级一键：只在 `'all'` 这条路径上兜迁移，迁完删旧键（`use-word-learning.ts:68-78`）。
- 重置某本书时**连配额键一起删**（`use-word-learning.ts:451-463` 的 `resetLevelProgress`），否则"重置后默认每日 200 个"这种残留会让用户以为没重置干净。
- 断点续学的键**按 level 分**，读的时候要**校验下标越界即作废**（`use-word-learning.ts:159-168` 的 `loadSession`）—— 词书换了、队列重排规则改了，都会让旧 `order` 里的下标指向错词；宁可提示"上次的进度已失效，请重新开始"也不要静默错着继续。
- 新增字段一律可选，靠读取侧兜默认值。写迁移脚本的代价远大于多一个 `|| 0`。

## 9. 落地检查清单（每条都是可证伪的问句）

| 问句 | 期望现象 | 怎么测 |
|---|---|---|
| 凌晨 00:30（东八区）学 10 个词，配额会不会算到昨天？ | 归到今天 | 改系统时间或注入 `todayKey`；`toISOString` 版必错 |
| 同一个词连点两次"认识"，EF 变了两次吗？ | 变两次（幂等不是要求，但队列不许漂） | 记 state 快照比对 |
| 只答对不答错，第 5 次是否显示"已掌握"？ | 是 | 连评 5 次 |
| 答错的词是否**恰好**隔 4 张再现、最多 2 次？ | 第 5 张再现 | CDP/自动化按序抓卡面词 |
| 答错后卡片会不会卡在本张？ | 300ms 自动前进 | 真机或按帧实测，别只看单测 |
| 点"不再出现"后，这个词还出现在到期数 / 新词采样里吗？ | 都不出现 | 看角标数变化 + 采样 20 轮 |
| 换台设备复习完，这台不刷新页面能看到新进度吗？ | 能，且**本机存储键零次回写** | 派发下行事件 + 记账替身 |
| 页面重进一次，有没有产生一次同值写入？ | 没有 | 记账替身 |
| 'all' 视图里学一个四级词，四级书的进度动了、六级书的没动吗？ | 是 | 分别读两本存储 |

## 10. 参考实现坐标（`B:\NativeThink`，只读；行号 = 2026-10-05）

| 能力 | 位置 |
|---|---|
| 字段与状态形状 | `src/lib/use-word-learning.ts:28-56` |
| SM-2 内核 | `src/lib/use-word-learning.ts:192-228` |
| 到期口径（三条件） | `src/lib/use-word-learning.ts:324-329` |
| 全局待复习角标（缓存 + 节流） | `src/lib/use-word-learning.ts:106-142` |
| 每日配额（分键 + 迁移 + 默认 20） | `src/lib/use-word-learning.ts:174-189` |
| 新词采样（5 轮 × 200 条） | `src/lib/use-word-learning.ts:347-361` |
| 本地日 / 落盘幂等 / 回声两判据 | `use-word-learning.ts:58-62` / `:86-96` / `:272,301-316` |
| 'all' 聚合与回落源级写 | `use-word-learning.ts:230-256`、`:407-437` |
| 断点续学（含越界作废） | `use-word-learning.ts:144-172` |
| 答错重排纯函数与三边界 | `src/lib/vocab-session.ts:14-53` |
| 未来 7 天到期预测（本地日分桶） | `src/lib/vocab-session.ts:61-77` |
| 延后重排（防卡死） | `src/pages/DeepVocabularyPage/components/FlashcardMode.tsx:257-263,358-365,399-406` |
| 滑动手势决策表 | `src/lib/vocab-swipe.ts:20-39` |
| 换卡节奏数值 | `FlashcardMode.tsx:434-435,872`、`DailyLearningMode.tsx:769-770,1201` |
| 回归守卫 | `scripts/verify-vocab-cards.mjs`（310 断言）、`scripts/verify-cloud-sync-hygiene.mjs`（70 断言） |

搬到自己工程时，**至少把 §5 三条护栏和 §6.3 那条"延后重排"一起搬过去** —— 它们都是踩过真机才换来的结论，而这三处在代码里读起来都像"可有可无的额外判断"。
