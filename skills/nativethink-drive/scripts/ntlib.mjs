/**
 * ntlib.mjs — NativeThink 浏览器驾驶核心（零依赖，Node 18+）
 *
 * 只做三件事：确保有一个连着调试端口的 Chrome → 在页面里求值 → 等文案出现。
 * 传输层只这一份，`ntdrive.mjs` 与两个灌数据 CLI 都 import 它，避免各写一套 CDP。
 *
 * 前置：本机有 Chrome 或 Edge（找不到时用环境变量 CHROME_PATH 指定）。
 */
import { existsSync, mkdirSync } from 'node:fs';
import { spawn } from 'node:child_process';

const CHROME_CANDIDATES = [
  process.env.CHROME_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  process.env.LOCALAPPDATA ? process.env.LOCALAPPDATA + '/Google/Chrome/Application/chrome.exe' : null,
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
].filter(Boolean);

export class NotReady extends Error {}

export async function cdpVersion(port) {
  try {
    const r = await fetch(`http://127.0.0.1:${port}/json/version`, { signal: AbortSignal.timeout(1500) });
    return await r.json();
  } catch { return null; }
}

/** 拉起 Chrome（默认有头，能看到界面）；headless 用于自动化自测 */
export async function launchChrome({ port, url = 'about:blank', profile, headless = false }) {
  const exe = CHROME_CANDIDATES.find((p) => existsSync(p));
  if (!exe) throw new NotReady('找不到 Chrome/Edge —— 设 CHROME_PATH 指向可执行文件后重试');
  // profile 兜底：调用方没传时也必须落到一个独立目录，绝不能碰用户日常浏览器的 profile
  const dir = profile || `${process.env.TEMP || process.env.TMP || '/tmp'}\\ntdrive-profile`;
  mkdirSync(dir, { recursive: true });
  const args = [
    `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`,
    '--no-first-run', '--no-default-browser-check',
  ];
  if (headless) args.push('--headless=new');
  args.push(url);
  const child = spawn(exe, args, { detached: true, stdio: 'ignore' });
  child.unref();
  for (let i = 0; i < 60; i++) {
    if (await cdpVersion(port)) return { exe, profile: dir, port };
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new NotReady(`Chrome 起来了但 CDP 端口 ${port} 没监听 —— 多半是该 profile 已被另一个 Chrome 实例占用（同 profile 只能一个实例开调试端口），换一个 profile 或让用户完全退出 Chrome`);
}

async function pickTarget(port) {
  const r = await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(3000) });
  const pages = (await r.json()).filter((t) => t.type === 'page');
  if (!pages.length) throw new NotReady(`端口 ${port} 上没有 page 目标`);
  const app = pages.find((p) => /nativethink|127\.0\.0\.1|localhost/i.test(p.url || ''));
  return app || pages[pages.length - 1];
}

/** 连上页面跑一次；调用完自动关 socket */
async function session(port, fn) {
  const t = await pickTarget(port);
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  let seq = 0;
  const pending = new Map();
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  ws.addEventListener('message', (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { resolve, reject } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? reject(new Error(JSON.stringify(m.error))) : resolve(m.result);
    }
  });
  await new Promise((res, rej) => { ws.addEventListener('open', res, { once: true }); ws.addEventListener('error', rej, { once: true }); });
  try { return await fn(send, t); } finally { ws.close(); }
}

/**
 * 在页面里求值。expr 可以是表达式或 async IIFE；返回值统一成字符串。
 */
export async function evaluate(port, expr) {
  return session(port, async (send) => {
    const r = await send('Runtime.evaluate', {
      expression: `(async () => { const v = await (${expr}); return typeof v === 'string' ? v : JSON.stringify(v); })()`,
      returnByValue: true, awaitPromise: true, timeout: 120000,
    });
    if (r.exceptionDetails) {
      throw new Error('页面里抛错：' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text || '').split('\n')[0]);
    }
    return r.result?.value;
  });
}

export const navigate = (port, url) => session(port, async (send) => {
  await send('Page.enable');
  await send('Page.navigate', { url });
  return url;
});

export const currentUrl = (port) => evaluate(port, 'location.href');

export async function waitForText(port, text, timeout = 30000) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const hit = await evaluate(port, `(() => { const n = (s) => (s || '').replace(/\\s+/g, ''); return n(document.body.innerText).includes(n(${JSON.stringify(text)})); })()`);
    if (hit === 'true') return Date.now() - started;
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new NotReady(`${timeout}ms 内页面上没出现「${text}」`);
}

/** 等页面表达式返回真值（比"等文案"更适合做启动就绪判定） */
export async function waitForExpr(port, expr, timeout = 30000, label = expr) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const hit = await evaluate(port, expr).catch(() => 'false');
    if (hit === 'true' || hit === true) return Date.now() - started;
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new NotReady(`${timeout}ms 内条件不成立：${label}`);
}

/** 按可见文案点元素；点不到时把候选文案带回来，便于修正选择器 */
export async function clickText(port, text) {
  const out = await evaluate(port, `(() => {
    const norm = (s) => (s || '').replace(/\\s+/g, '');
    const want = norm(${JSON.stringify(text)});
    const pool = [...document.querySelectorAll('button, a, [role="button"], summary, label, [class*="cursor-pointer"]')];
    const hit = pool.find(e => norm(e.innerText || e.textContent).includes(want))
             || pool.find(e => norm(e.getAttribute('aria-label') || e.getAttribute('title')).includes(want));
    if (!hit) return JSON.stringify({ ok: false, candidates: pool.map(e => (e.innerText || e.textContent || '').replace(/\\s+/g, ' ').trim()).filter(Boolean).slice(0, 40) });
    hit.scrollIntoView({ block: 'center' });
    hit.click();
    return JSON.stringify({ ok: true, clicked: (hit.innerText || hit.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 60), tag: hit.tagName });
  })()`);
  return JSON.parse(out);
}

export async function pressKey(port, key) {
  const map = { Space: ' ', Enter: '\r', Escape: 'Escape', ArrowRight: 'ArrowRight', ArrowLeft: 'ArrowLeft' };
  const isDigit = /^Digit\d$/.test(key);
  // Digit4：CDP 的 key/text 要用字符 '4'，只有 code 用 'Digit4'（以前 key/text 发 'Digit4' →
  // 页面里 e.key === 'Digit4'，且 text 校验报 Invalid 'text' parameter，数字键其实按不下去）
  const k = isDigit ? key.slice(5) : (map[key] !== undefined ? map[key] : key);
  const code = isDigit ? key : (k === ' ' ? 'Space' : k === '\r' ? 'Enter' : key);
  await session(port, async (send) => {
    for (const type of ['keyDown', 'keyUp']) {
      await send('Input.dispatchKeyEvent', { type, key: k, code, text: type === 'keyDown' && !['Escape', 'ArrowRight', 'ArrowLeft'].includes(key) ? k : undefined });
    }
  });
}

/** 确保目标 origin 上有个页面：没有就 launch/开标签并导航，等 React 挂载完 */
export async function ensureAppPage({ port, url, waitText, autoLaunch = true, headless = false, profile }) {
  if (!(await cdpVersion(port))) {
    if (!autoLaunch) throw new NotReady(`端口 ${port} 没在听。跑一次 launch，或让用户用 --remote-debugging-port=${port} 启动 Chrome`);
    await launchChrome({ port, url, headless, profile });
  }
  let here = '';
  try { here = String(await currentUrl(port)); } catch { /* 没有 page 目标 */ }
  const want = new URL(url).origin;
  if (!here.startsWith(want)) await navigate(port, url);
  // 就绪判据用 DOM 而不是文案：应用名只出现在 <title>，正文里没有「NativeThink」
  await waitForExpr(port, `!!(document.querySelector('#root') && document.querySelector('#root').children.length && /NativeThink/i.test(document.title))`, 40000, 'React 已挂载');
  if (waitText) await waitForText(port, waitText, 30000);
  return { from: here, to: url };
}
