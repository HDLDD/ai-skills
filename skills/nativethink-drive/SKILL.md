---
name: nativethink-drive
description: 在任何 agent 平台里拉起浏览器驱动 NativeThink（网页版或本地构建产物）：打开页面、在页面里跑 JS、按中文文案点按钮、等文案、模拟按键、读 localStorage。当需要在 NativeThink 界面上做真实操作或读取其运行时状态，而手头没有浏览器 MCP（Codex / ZCode / Claude Code / 纯 shell 环境），或需要真机 WebView 之外的本机端到端自测时使用它 —— 用户说"打开背单词看看""确认界面上真的出现了""别只看存储要说 UI"也算。
---

# 驱动浏览器跑 NativeThink

NativeThink 是纯前端 SPA（Web + Electron + Capacitor 共用一份产物），所以"用 agent 操作它"= 用 CDP 驱动一个 Chrome 打开站点或本地构建，在页面里跑 JS。

本 skill 只做一件事：**提供一条不依赖任何 npm 包的浏览器通道**。灌数据/背单词/读文章的具体流程在 `nativethink-inject`。

## 三档通道，按手头有什么选

| 档 | 条件 | 用法 |
|---|---|---|
| ① 平台自带浏览器 MCP | 有 `browser-use` 一类工具（Qoder/部分客户端） | 直接 `navigate_page` / `evaluate_script`；**但指针点击在 in-app 浏览器常不可用（视口 0×0）→ 一律用 evaluate_script 在页面里 `.click()`** |
| ② 本 skill 的脚本 | 只有 shell + Node 18+ + 本机 Chrome/Edge | `node scripts/ntdrive.mjs …`（下面全套命令） |
| ③ 都没有 | 用户在浏览器前 | 把要执行的 JS 交给人贴到 DevTools Console（`nativethink-inject` 的 `--dry-run` 就是干这个的） |

MCP 优先：它通常已连着一个可见窗口，用户能看到你在干什么。只有 MCP 不存在或其指针操作不可用时，才走 ②。

## 命令（`scripts/ntdrive.mjs`）

```bash
# 起一个带调试端口的 Chrome（默认独立 profile，绝不动用户日常浏览器的数据）
node scripts/ntdrive.mjs launch --url https://nativethink.pages.dev --port 9333
node scripts/ntdrive.mjs launch --url http://127.0.0.1:4173 --headless     # 自测/CI 用无头

node scripts/ntdrive.mjs url
node scripts/ntdrive.mjs open   <url>
node scripts/ntdrive.mjs eval   "<JS 表达式，可 async>"      # 返回值统一成字符串打印
node scripts/ntdrive.mjs eval   --file payload.js
node scripts/ntdrive.mjs click  "复习检测"                    # 按可见文案（含 aria-label/title）
node scripts/ntdrive.mjs wait   "还有 3 个单词待复习" --timeout 30000
node scripts/ntdrive.mjs key    Space|Digit1..Digit5|ArrowRight|Escape     # 背单词的键盘通路
```

`ntlib.mjs` 是可 import 的核心（`evaluate` / `clickText` / `waitForText` / `waitForExpr` / `ensureAppPage` / `pressKey`），`nativethink-inject` 就建在它上面 —— 写新自动化时 import 它，别再抄一份 CDP 传输。

## 五条实测出来的硬事实

1. **独立 profile ≠ 用户的数据。** `launch` 用的是 `%TEMP%\ntdrive-profile`，那里是**全新匿名用户**：`setupDone=false`、进度为空、没登录。要在用户真实数据上操作，只有两条路：让他自己的 Chrome 以 `--remote-debugging-port=9333` 启动（先完全退出 Chrome），或在被驱动的那个 profile 里登录他的账号。
2. **就绪判据别用文案。** 应用名只出现在 `<title>`，正文里没有「NativeThink」字样 —— 等文案必然超时。用 `waitForExpr`：`#root` 有子节点且 title 含 NativeThink（`ensureAppPage` 已是这么做的）。
3. **背单词页要先过"首设门"。** `__nativethink_vocab_setup_done` 不为 `'1'` 时**不预载任何词库**，进任何模式都停在「词库加载中…」（`DeepVocabularyPage.tsx:431`）。
4. **「全部」词书要预载九本 ≈40MB**，本机首载约 20–40 秒，线上取决于网络。别把这个当成卡死 —— 等 `waitForText('选择一个模式开始')` 给足 60 秒。
5. **零 `data-testid`、全站只有 2 个 `aria-label`。** 能用的稳定信号是**中文可见文案**（模式卡名、按钮文案）。`click` 失败时会把当前可点元素的文案清单打回来 —— 先照着清单纠正文案，再重试，别硬猜 CSS 选择器。

## 本地构建通道（跑未上线的版本 / 不碰线上数据）

```bash
cd <NativeThink 仓库>
npm run build:web            # 产 dist/client
node scripts/serve.cjs 4173  # 起静态服务（自带 SPA 兜底）
```

⚠️ 本地形态下 `/api/*` 不通（`serve.cjs` 不代理）：**云同步、AI 搭配与文章生成、整书翻译、云端 TTS 全不可用**；离线 sherpa TTS 在 headless 下也不出声音。要验这些能力只能指向线上站 `https://nativethink.pages.dev`。

## 存储读取（诊断用）

数据都挂在带用户前缀的键上：`__miaoda_<appId>_<userId>__:__nativethink_xxx`。反解前缀**不要照抄算法猜 userId**，直接从既有键里找（`nativethink-inject` 的做法）：

```js
// 页面里执行：找出当前生效的 safeStorage 前缀
let prefix = null;
for (let i = 0; i < localStorage.length; i++) {
  const k = localStorage.key(i), at = k.indexOf('__:__nativethink_');
  if (at > 0) { prefix = k.slice(0, at + 3); break; }
}
JSON.stringify({ prefix, keys: Object.keys(localStorage).filter(x => x.includes('__nativethink_')) });
```

匿名 ID 存在**无前缀**的 `__miaoda_anon_id_v1`；登录 token 也存在**无前缀**的 `__nativethink_auth_token`（`api-client.ts:3,12`）。裸 `localStorage` 键（如 `__nativethink_level_memory`）不参与前缀，也不参与云同步。

## 收尾

自动化自测完，把 Chrome 关掉再交付（`taskkill //F //IM chrome.exe` 会连用户窗口一起杀 —— 不要用它）。正确做法是记下 `launch` 时用的 `--user-data-dir`，只杀那个实例：

```bash
node scripts/ntdrive.mjs eval "window.close()" --port 9333   # 只有它自己一个标签时有效
```

或在 `launch` 时用 `-WindowStyle Hidden` 之类的可见提示，跑完明确告诉用户"我起的浏览器还在，地址是 …"。
