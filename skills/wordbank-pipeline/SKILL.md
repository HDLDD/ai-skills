---
name: wordbank-pipeline
description: 大词库（考试词汇、术语表、分级读物词表）的数据流水线与加载层：core/detail 字段拆分、两层去重、IndexedDB 主缓存 + localStorage 兜底、缓存版本换代、派生索引与就地补齐、只增不减缓存的封顶策略、改数据后必跑的脚本与守卫。当用户要接入/生成/清洗上万条词条数据，或反馈"词书写 7,404 但只出 2,127 张卡""详情页空白无报错""加载卡一下""换设备数据形态混杂""池子每次数字都不一样""刷新后数据没了"时使用；做背单词、四六级、考研、词表类 App 时尤其适用。
---

# 词库数据流水线（万级词条 → 可用加载层）

参考实现：`B:\NativeThink` 的 `src/data/wordbank/`（9 个等级、75,113 条词条、21,736 个唯一单词）+ `src/lib/` 的缓存基建。
本篇是**移植指南**：数据怎么摆、口径怎么定、加载层每段代码在防什么。行号按 2026-10-05 逐条回源核对。

## 0. 问题的量级

单个等级的全字段 JSON 是 **3~12MB**，而 localStorage 配额只有约 5MB。所以"一个数组导出完事"在这个量级上不成立：既撑爆兜底存储，也拖慢首屏。

整套设计就是为了解决这一句话，分成四件事：

1. **字段拆分**（核心 vs detail）→ 让"能出卡"和"有例句"分两级加载；
2. **口径唯一**（可学词数 ≠ 词条数）→ 让界面数字与真实池子严格相等；
3. **缓存换代**（IDB 主 + LS 兜底 + 版本号）→ 让重复访问瞬时；
4. **派生索引 + 就地补齐** → 让 detail 晚到也能穿透到已建好的索引。

## 1. 数据是怎么摆的

每个等级两个文件：

```
data/<level>.ts          export const <LEVEL>_WORDS: IWordEntry[]      // 核心字段，detail 三字段是空占位
data/<level>.detail.ts   export const <LEVEL>_DETAIL: IWordDetailMap   // key = word.toLowerCase()
```

- 主文件的空占位由拆分脚本写死：`collocations:[],examples:[],deepExplanation:""`（`scripts/split-wordbank-detail.mjs:69`）。
- detail 文件**只收录真有内容的词条**（`:76-98`，判据 `hasContent = !!(collocations.length || examples.length || deepExplanation)` 在 `:90`）—— 不收录空壳，否则 detail 文件本身又是几 MB。
- 主文件每条额外带一个布尔 `hasCollocations`（`schema.ts:28-29`）。它的唯一作用是让"只看有搭配的词"这类过滤**不依赖 detail 的加载时机**。别删它，也别把它理解成"collocations 的缓存"。

## 2. 四个口径，绝对不要混用

`src/data/wordbank/meta.ts`（这个文件**不 import 任何词数据**，所以可以随便在 UI 里用）：

| 常量 | 含义 | 能用来干什么 |
|---|---|---|
| `WORD_COUNTS[level]`（`:13-23`） | 该书**可学的去重单词数** | 词书卡显示数、任何进度分母 —— 必须与 `queryWords({level}).length` 严格相等 |
| `WORD_ENTRIES[level]`（`:26-36`） | 该书**词条数**（同词不同词性/词频各一条） | 只用于说明规模，**不作任何分母** |
| `TOTAL_ENTRIES` = 75,113（`:39`） | 各书词条相加 | 文案里的"数据规模" |
| `TOTAL_UNIQUE_WORDS` = 21,736（`:42`） | 跨书唯一单词数 | "全部"模式的真实池子 |

`TOTAL_WORDS` 已 `@deprecated`（`:44-45`，语义既不是词条数也不是唯一词数）。

**永远不要把各本书的数字相加成"全部"** —— 词书是累积式的（同一个 `book` 同时在中考、四级、六级里都有），相加得到 62,633，而真正能出的卡是 21,736 张。要总数用 `getTotalLearnableCount()`（`wordbank.ts:335-338`）。

两个数字都由脚本从数据里实测得到，`verify-wordbank-loading.mjs` 会把它们钉住不许漂移。注意有的书两个数相等（`cet6: 7404/7404`、`cet4: 4542/4542`、`toefl/ielts` 同样），有的差很多（`zhongkao: 1987/3223`、`postgraduate: 5047/9602`）—— **相等不代表口径错**，只代表那本书没有同词多条的词条。

## 3. 去重是两层，不是一层（本模块最贵的一个教训）

`ensureIndexes()`（`wordbank.ts:117-137`）同时建两个池子：

```ts
const globalSeen = new Set<string>();          // 跨书：一词只留一个对象
const all: IWordEntry[] = [];
for (const lvl of ALL_LEVELS) {
  const words = _levelCache[lvl];
  if (!words) continue;
  const deduped: IWordEntry[] = [];
  const bookSeen = new Set<string>();          // 书内：只防同一本书里的同形词条重复出卡
  for (const w of words) {
    const key = w.word.toLowerCase();
    if (bookSeen.has(key)) continue;
    bookSeen.add(key);
    deduped.push(w);
    if (!globalSeen.has(key)) { globalSeen.add(key); all.push(w); }
  }
  _levelIndex.set(lvl, deduped);
}
_allWordsCache = all;
```

- `_levelIndex[level]` = **书内去重** → 与词书卡上显示的数字一致；一个词合理地同时属于中考和六级，两本书里都能出卡。
- `_allWordsCache` = **全局去重** → "全部"模式一词一卡，不重复出。

历史事故（一定要理解，因为这形状的错误会重复出现）：曾经只用**一个** `seen` 贯穿所有等级 → 谁先被遍历到谁独占该词。后果是**考研的池子 = 0**（九本全载时它的词全被前面的书抢走）、六级只剩 2,127，而且**池子大小随"哪几本被加载"漂移** —— 侧边栏鼠标划过触发预取，用户看到的数字就会变。

判据：**加载顺序的任意排列，各书池子数字必须不变。** 这条可以写成随机顺序跑三遍的测试。

## 4. 加载层：每一段在防什么

以下行号都在 `src/data/wordbank/wordbank.ts`：

```
preloadLevels(levels)   核心 + detail（默认；卡片要例句）      :295-299
preloadCoreOnly(levels) 只核心（搜索/查词够用）                :302-304
preloadDetail(levels)   只 detail（展开某词时补）              :307-309
isLevelReady(level)     核心就绪  :291      isDetailReady(level)  detail 就绪 :311
```

### 4.1 `loadCore`（`:139-179`）

四段结构，顺序不能变：① `if (_loaded.has(level)) return;` ② **在途去重** `if (_loading.has(level)) { await _loading.get(level); return; }`（并发调用同一等级不能触发两次 import）③ 快路径查缓存，命中就**提前 return** ④ 慢路径 `import('./data/<level>')` 后 fire-and-forget 写缓存。

### 4.2 `loadLevel` 是包装，不是"在 `loadCore` 末尾追加 detail"

```ts
async function loadLevel(level: string, withDetail = true): Promise<void> {   // :270-275
  await loadCore(level);
  if (withDetail) { try { await loadDetail(level); } catch { /* detail 失败不阻断核心可用 */ } }
}
```

因为 `loadCore` 在缓存命中时**提前 return** —— 把 detail 加载写在它内部末尾，缓存命中路径就永远不加载 detail。症状：第二次打开 App 才出现的设备，例句/搭配整块空白；第一次访问的设备反而正常。**这类"只在部分设备出现"的 bug 基本都是缓存路径与网络路径行为不一致**。

### 4.3 `preloadLevels` 必须写显式箭头函数

```ts
return Promise.all(levels.map((l) => loadLevel(l, true))).then(() => {});     // :298
```

写成 `levels.map(loadLevel)` 会把**数组索引当第二参数**传入，索引 0 是 falsy → **第一个等级永远不加载 detail**。这条由静态守卫直接扫源码钉住（`verify-wordbank-split.mjs:218-221`），因为单测里很容易谁都测不到"第一本的例句没了"。

### 4.4 `loadAll` 串行加载（`wordbank.ts:278-287`）

九本各 3k–18k 词条，并行 import ≈75k 对象有标签页崩溃风险。**串行、每本 try/catch 跳过失败** —— 一本挂了不许拖垮其余八本。

### 4.5 只加载核心能省多少

全站搜索走 `preloadCoreOnly`：9 级合计 gzip **≈2.8MB**，而全字段是 **9.66MB**（`src/components/GlobalWordSearch.tsx:67-80`，先载用户等级+相邻两本，剩下的后台补）。派生这种"分级的加载策略"时，先把两档的实际字节量测出来再决定默认值。

## 5. 缓存与换代

| | IndexedDB（主） | localStorage（兜底） |
|---|---|---|
| 核心 | `wb_<level>` | `__nativethink_wb_<level>` |
| detail | `wb_detail_<level>` | `__nativethink_wbd_<level>` |

库名 `nativethink-wordbank`、store `wordbank`（`src/lib/idb.ts:6,29`）。存的值是 `{ v: CACHE_VERSION, d: ... }`，读取时 `v !== CACHE_VERSION` 一律视为未命中、回落网络，下次写用同键覆盖（当前 `CACHE_VERSION = 3`，`wordbank.ts:22`）。**旧版本条目不会被主动删** —— 换代只保证"不读到旧形态"，不承诺回收空间；词条结构再变大时要考虑加清扫。

两条硬规则：

1. **改了词条结构必须递增 `CACHE_VERSION`。** 否则部分设备命中旧缓存 → 数据形态混杂（例如旧结构有 detail 值但缺 `hasCollocations`），而且**只在部分设备上出现**，几乎无法复现。
2. **IDB 写成功就不再镜像 localStorage**（`saveToCache`，`:72-86`）。

第 2 条的代价很具体：以前无条件双写，每次加载词书都要先付一次几 MB 的**同步 `JSON.stringify`**，再吃一发注定失败的 `QuotaExceeded`（被 `catch` 吞掉，看不见）。实测选「高阶词汇」到数据可用要 **1.8s**（4× CPU 节流下），这一下是其中的固定开销。隐私模式 / 无 IDB 的老 WebView 仍然有 localStorage 兜底 —— 两个方向都由守卫真跑测掉（`verify-wordbank-loading.mjs:195-221`）。

## 6. `applyDetail` 必须就地改，不许重建对象

```ts
function applyDetail(level: string, map: IWordDetailMap): void {   // :189-199
  const words = _levelCache[level];
  if (!words) return;
  for (const w of words) {
    const d = map[w.word.toLowerCase()];
    if (!d) continue;
    w.collocations = d.collocations ?? [];
    w.examples = d.examples ?? [];
    w.deepExplanation = d.deepExplanation ?? '';
  }
}
```

因为 `ensureIndexes` 推入 `_levelIndex` / `_allWordsCache` / `_wordIndex` 的是**同一批对象引用**（`wordbank.ts:114-115,130-131`），就地补齐会自动对三个索引生效。

改成 `w = {...w, ...d}` 重建对象 → 三个索引仍指向旧对象 → **detail 永远不可见，不报错，界面只是空着**。消费端也依赖这一点：detail 是原地改的，React 看不出引用变了，所以用 tick 计数触发重渲染，而不是 `setState(新对象)`（`QuickCardMode.tsx:332-334` 的注释就是讲这件事）。

**移植时的取舍**：就地改换来的是"一套索引不用维护两份"，代价是"数据不是不可变的"。如果你的工程里有人对词条做浅比较来决定重渲染，务必先确认它比较的是引用还是字段。

## 7. 两条"看起来没报错其实坏了"的判据

| 症状 | 错误判据 | 正确判据 |
|---|---|---|
| 死循环重试加载 detail | `if (word.examples.length === 0) 再加载一次` —— 有些词本来就没例句，于是每 tick 重试一次 | `isDetailReady(level)`（`QuickCardMode.tsx:310-311,338-339`） |
| 详情页空白且控制台干净 | —— | `loadLevel` 里 `try { await loadDetail() } catch {}` 是**故意静默**的（`wordbank.ts:273`：detail 失败不许阻断核心可用）。要看得见就得自己补一次 `isDetailReady` 上报，别指望它抛 |

还有一条相关的、只有真点才会遇到的：**失败的动态 import 会被 JS 模块表缓存**，原地再调一次 `import(同一 specifier)` **不会重新求值**。所以"加载失败，点此重试"这类 UI 在 detail 上其实是假的 —— 只能给「刷新页面」，新的 JS realm 才会重新拉那个 chunk（`GlobalWordSearch.tsx:118-123`）。

## 8. 只增不减的派生缓存一律走封顶

词库本身之外，还有一批 AI 派生缓存（例句、搭配释义、深度解析、译文）。统一走 `src/lib/capped-cache.ts`：

| 函数 | 位置 | 用在哪 |
|---|---|---|
| `readJson` / `persistJson` | `:18` / `:32`（返回布尔） | 所有 JSON 缓存的读写入口 —— **写失败必须可见** |
| `warnStorageFull` | `:48` | 全站 60s 去抖一条提示，别每条写入都弹 |
| `cappedPut` | `:74` | **可重算**的 AI 派生缓存：合并后按 FIFO 封顶 |
| `appendCapped` | `:64` | **用户创作不可重算**：超限时**只拒绝新增，绝不裁剪**已有条目 |
| `trimOldest` | `:90` | 双封顶（条数 + 字节）滚动窗口 |
| `migrateStorageKey` | `:106` | 键改名时的一次性迁移 |

三个约束，都是踩过的：

1. **FIFO 而非 LRU** —— 对象键序 = 插入序，淘汰零成本；这些缓存本来就是"新写入优先保留"（`:6-8`）。
2. **键不能是纯数字** —— 纯数字键在 JS 对象里按数值排序排到最前，会破坏插入序语义（`:11-12`）。加前缀（`w_123`）即可。
3. **`cappedPut` 是纯函数、不落盘** —— 落盘交给 persist effect。在 `setState` updater 里写存储，StrictMode 双调用会翻倍（`:72`）。

现网上限（写在这里是为了让你按同样的量级思考，不是照抄）：AI 例句 200、搭配释义 300、深度解析 300、搭配 AI 译文 400；译文缓存的**单点归属**在 `src/lib/colloc-ai-cache.ts`（含旧拼写键 `tranlations` 的自动迁移）。

配额满的真实症状是**"刷新后数据没了"** —— 所以写用户清单的 effect 一律 `if (!persistJson(k, x)) warnStorageFull()`。历史上 `setItem` 返回 `void` + `catch {}`，写失败唯一的表现就是数据消失。

## 9. 改了词库之后必须跑什么

```bash
npm run wordbank:split                       # 幂等：detail 已存在且主文件已含 hasCollocations 就跳过
node scripts/verify-wordbank-loading.mjs     # 运行时集成：真跑 loadCore / loadDetail / applyDetail
node scripts/verify-wordbank-split.mjs --baseline /tmp/wb.json   # 采基线（拆分前后都能采）
node scripts/verify-wordbank-split.mjs --check  /tmp/wb.json     # 比对基线
node scripts/clean-wordbank-mojibake.mjs     # 清 U+FFFD 乱码（幂等）
```

**任何词库生成器都会重新写出"全字段主文件"**（`gen-wordbank.mjs` / `gen-wordbank-full.mjs` / `parse-wordbank.mjs` / `real-wordbank.mjs` / `generate-wordbank.ts`），所以生成之后必须再跑一次拆分 —— 这是"改完词库忘记跑 split"最常见的表现：文件突然变大、detail 与主文件字段重复。

基线的语义（被重做过一次，别再退回旧行为）：基线取"当前数据里最权威的那个来源"（有 `hasCollocations` 标记就用标记，否则用核心数组），所以**任何时刻都能重建**；同时把「标记 ↔ detail 真值」的分歧清单钉进基线并逐条比对 —— 多一条、少一条、换了谁都是红。现存 3 条历史分歧（`postgraduate` 的 `transistor` ×2、`advanced` 的 `dexterity`）根因是：**同级重复词条在按词键控的 detail 映射里只能留一份**。这是数据形状决定的固有损失，不是 bug —— 承认它、把它列出来，比让它随机漂移好。

生词本（词库里没有、用户在阅读时收集的词）**不进这套流水线**：它自己是一个键值库、`level: 'custom'`，只在进度聚合时和正式等级并列（`use-word-learning.ts:13-15` 把 `custom` 放进 `SUB_LEVELS` 但从 `WORDBANK_LEVELS` 滤掉）。任何"遍历词库等级"的代码都不该把它算进去。

## 10. 落地检查清单（每条可证伪）

| 问句 | 期望 |
|---|---|
| 把加载顺序随机打乱三次，每本词书的池子数字一样吗？ | 一样（两层去重做对了） |
| 词书卡上写 N，进那本书能出 N 张卡吗？ | 是（`WORD_COUNTS` 与池子同源） |
| "全部"模式显示的是各书相加还是唯一词数？ | 唯一词数 |
| 第二次冷启动（已命中缓存）detail 还在吗？ | 在（`loadLevel` 是包装而非追加） |
| 第一等级的 detail 有没有莫名其妙缺失？ | 没有（`map` 索引没被当参数） |
| 改一个词条字段后，老设备的缓存会被读成旧形态吗？ | 不会（`CACHE_VERSION` 已递增） |
| IDB 可用时，localStorage 里还有镜像吗？ | 没有（不镜像）；隐私模式下要有兜底 |
| detail 加载失败时，核心功能还可用吗？ | 可用（静默不阻断），但界面要有 `isDetailReady` 兜底显示 |
| 一个本来没例句的词，会不会被反复重试加载？ | 不会（判据是 `isDetailReady`） |
| 派生缓存写到配额上限时，用户已有条目会被裁掉吗？ | 可重算的会 FIFO 淘汰；用户创作的一条不裁，只拒绝新增并提示 |
| 跑一次词库生成器之后，主文件是不是又变回全字段了？ | 是 → 立刻重跑 `wordbank:split` |

## 11. 参考实现坐标（`B:\NativeThink`，只读；行号 = 2026-10-05）

下表中标 `:NNN` 而未重复写文件名的行，都属于 `src/data/wordbank/wordbank.ts`。

| 能力 | 位置 |
|---|---|
| 口径常量（四个数各自的含义） | `src/data/wordbank/meta.ts:13-45` |
| 缓存前缀与版本 | `src/data/wordbank/wordbank.ts:22-34` |
| IDB/LS 读写与换代 | `:40-61`（读，含 LS→IDB 迁移）、`:72-86`（写，IDB 成功不镜像） |
| 两层去重 | `:117-137`（注释 `:101-116` 记着历史事故） |
| `loadCore` / `loadDetail` / `loadLevel` / `loadAll` | `:139-179` / `:202-260` / `:270-275` / `:278-287` |
| 预载 API 与 ready 判定 | `:291-314` |
| 就地补齐 detail | `:189-199` |
| 池子大小与总数 | `:335-351`（`getTotalLearnableCount` / `getWordCounts`） |
| 采样（避免全表洗牌） | `:418-441` |
| 分级预载策略（用户等级 + 相邻） | `:475-518` |
| IDB 封装（库名/store） | `src/lib/idb.ts:6,14-29` |
| 封顶缓存全家桶 | `src/lib/capped-cache.ts:18,32,48,64,74,90,106` |
| 拆分脚本 | `scripts/split-wordbank-detail.mjs:69,76-98` |
| 乱码清理 | `scripts/clean-wordbank-mojibake.mjs` |
| 守卫 | `scripts/verify-wordbank-loading.mjs`（45 项，含 `:195-221` 双向兜底）、`scripts/verify-wordbank-split.mjs`（基线比对 + `:218-221` 的 `levels.map(loadLevel)` 静态守卫） |
| 消费侧判据 | `src/pages/DeepVocabularyPage/components/QuickCardMode.tsx:310-311,332-339`、`src/components/GlobalWordSearch.tsx:67-80,118-123` |

如果只允许搬三样东西，搬这三样：**两层去重（§3）**、**`CACHE_VERSION` 换代规则（§5）**、**detail 就地补齐 + `isDetailReady` 判据（§6 §7）** —— 它们对应的 bug 都是"不报错、只在部分用户身上数据不对"，最难定位。
