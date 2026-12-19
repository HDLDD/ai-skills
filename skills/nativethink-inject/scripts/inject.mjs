#!/usr/bin/env node
/**
 * inject.mjs — 把 AI 产出的单词与文章灌进 NativeThink，用它的背单词 / 阅读器来学
 *
 *   node inject.mjs words   --file words.json   [--url https://nativethink.pages.dev] [选项]
 *   node inject.mjs article --file article.json [...]
 *   node inject.mjs status    [...]
 *   node inject.mjs undo    --snapshot nt-snapshot-*.json
 *
 * 公共选项：
 *   --url <地址>      目标前端，默认线上站；本地构建用 http://127.0.0.1:4173
 *   --port 9333       CDP 端口（端口没人听就自动 launch 一个独立 profile 的 Chrome）
 *   --headless        无头跑（自测/CI 用；默认有头，用户能看见界面）
 *   --push            有登录态时直接 POST /api/data/sync，让数据上云 → 手机能拿到
 *   --open            灌完跳到对应界面并回报界面真实读数（不是只看存储）
 *   --ensure-setup    没做过首设时补上 setupDone（否则背单词页不预载词库）
 *
 * words.json：[{ "word":"...", "meaning":"中文释义", "phonetic?":"/…/", "partOfSpeech?":"n.", "source?":"来源" }, …]
 * article.json：{ "title","zhTitle"?,"author"?,"topic"?,"difficulty"?,"paragraphs":[{"en","zh"?}], "highlightWords"?[], "rvWords"?[], "rvGenre"? }
 */
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { evaluate, ensureAppPage, clickText, waitForText, navigate, NotReady } from '../../nativethink-drive/scripts/ntlib.mjs';

const DEFAULT_URL = 'https://nativethink.pages.dev';
const argv = process.argv.slice(2);
const mode = argv[0];
const opt = (name, dflt) => { const i = argv.indexOf('--' + name); return i === -1 ? dflt : argv[i + 1]; };
const has = (name) => { const kebab = '--' + name.replace(/([A-Z])/g, (m) => '-' + m.toLowerCase()); return argv.includes('--' + name) || argv.includes(kebab); };
const url = opt('url', DEFAULT_URL);
const port = Number(opt('port', 9333));

const fail = (m) => { console.error('✗ ' + m); process.exit(1); };

/**
 * 页面内执行的核心逻辑。前缀、合并、快照、进度种子、云推送都在一次求值里完成 ——
 * 分多次求值会让中间态暴露给 React 的自动落盘，可能被应用的内存副本盖回去。
 */
function payload(params) {
  return `(async () => {
  const P = ${JSON.stringify(params)};
  const APP = '__nativethink_';
  const raw = { get: (k) => localStorage.getItem(k), set: (k, v) => localStorage.setItem(k, v) };

  // ── 1. 反解 safeStorage 前缀：优先从既有键里取（与 app 算法一致，但不用猜 userId）──
  let prefix = null;
  for (let i = 0; i < localStorage.length; i++) {
    const k = localStorage.key(i);
    const at = k ? k.indexOf('__:' + APP) : -1;
    if (at > 0) { prefix = k.slice(0, at + 3); break; }
  }
  if (!prefix) {
    const appId = window.appId || '__global__';
    let uid = (window._userInfo && window._userInfo.user_id) || (window.__PLATFORM_USER__ && window.__PLATFORM_USER__.user_id) || localStorage.getItem('__miaoda_anon_id_v1');
    if (!uid) { uid = 'anon_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 10); localStorage.setItem('__miaoda_anon_id_v1', uid); }
    prefix = '__miaoda_' + appId + '_' + uid + '__:';
  }
  const K = (k) => prefix + k;
  const readJson = (k, dflt) => { try { const v = localStorage.getItem(K(k)); return v == null ? dflt : JSON.parse(v); } catch { return dflt; } };
  /** 快照：完整 localStorage 键 → 旧值；null 表示"本来没有这个键"，回滚时要删除 */
  const snap = {};
  const grab = (k) => grabFull(K(k));
  const grabFull = (fk) => { if (!(fk in snap)) snap[fk] = localStorage.getItem(fk); };

  const out = { prefix, mode: P.mode };
  const today = (() => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); })();

  // ── 2. 首设标记（不做首设就不预载词库，背单词页会一直「词库加载中」）──
  grab('__nativethink_vocab_setup_done');
  const setupDone = localStorage.getItem(K('__nativethink_vocab_setup_done')) === '1';
  out.setupDone = setupDone;
  if (!setupDone && P.ensureSetup) { raw.set(K('__nativethink_vocab_setup_done'), '1'); out.setupDoneApplied = true; }

  // ── 3. 词库进度现状（只报告，不写）：生词本的词现在自己就能进队列（2026-10-05 修复）──
  const LEVELS = ['zhongkao','gaokao','cet4','cet6','ielts','toefl','postgraduate','professional','advanced'];
  let anchor = null;
  for (const lv of LEVELS) {
    const st = readJson('__nativethink_word_learning_' + lv, null);
    if (st && st.progress && Object.keys(st.progress).length) { anchor = lv + ' · ' + Object.keys(st.progress).length + ' 词'; break; }
  }
  out.wordbankAnchor = anchor;

  // ── 4. 词：生词本 + 独立的 custom 进度 ──
  if (P.mode === 'words') {
    const cwKey = '__nativethink_custom_words';
    grab(cwKey); grab('__nativethink_word_learning_custom');
    const list = Array.isArray(readJson(cwKey, [])) ? readJson(cwKey, []) : [];
    const index = new Map(list.map((x, i) => [String(x.word || '').toLowerCase(), i]));
    let added = 0, updated = 0;
    for (const w of P.words) {
      const word = String(w.word || '').trim();
      if (!word || !String(w.meaning || '').trim()) continue;
      const k = word.toLowerCase();
      const e = { word, phonetic: w.phonetic || '', partOfSpeech: w.partOfSpeech || '', meaning: String(w.meaning).trim(), source: w.source || 'AI 灌入', addedAt: Date.now() };
      if (index.has(k)) { const i = index.get(k); list[i] = { ...list[i], ...e, addedAt: list[i].addedAt }; updated++; }
      else { list.unshift(e); index.set(k, list.length - 1); added++; }
    }
    raw.set(K(cwKey), JSON.stringify(list));

    const pk = '__nativethink_word_learning_custom';
    const st = readJson(pk, { progress: {}, todayLearned: [], todayReviewed: [], lastActiveDate: today });
    st.progress = st.progress || {};
    let seeded = 0, kept = 0;
    const now = Date.now();
    for (const w of P.words) {
      const k = String(w.word || '').trim().toLowerCase();
      if (!k) continue;
      if (st.progress[k]) { kept++; continue; }   // 已有进度：绝不动它（真实 SM-2 数据优先）
      st.progress[k] = { wordKey: k, status: 'learning', easeFactor: 2.5, interval: 1, repetitions: 0, nextReview: now - 1000, lastReview: now, wrongCount: 1 };
      seeded++;
      if (!st.todayLearned.includes(k)) st.todayLearned.push(k);
    }
    st.lastActiveDate = today;
    raw.set(K(pk), JSON.stringify(st));
    out.words = { added, updated, total: list.length, seeded, keptProgressUntouched: kept };

    // 让背单词页下次挂载停在「全部」：单本词书的 state 里没有 custom，只有全部看得见生词本
    const lmRaw = raw.get('__nativethink_level_memory');
    let lm = {};
    try { lm = lmRaw ? JSON.parse(lmRaw) : {}; } catch { lm = {}; }
    if (!lm.all) { grabFull('__nativethink_level_memory'); lm.all = { word: '', scrollTop: 0 }; raw.set('__nativethink_level_memory', JSON.stringify(lm)); }
  }

  // ── 5. 文章：AI 文章库（阅读器直接读这份；深链 ?open=<id>&source=ai 会自动打开）──
  if (P.mode === 'article') {
    const ak = '__nativethink_ai_articles';
    grab(ak);
    const paras = (P.article.paragraphs || []).filter((p) => String(p.en || '').trim());
    if (!paras.length) return JSON.stringify({ ok: false, error: 'paragraphs 里没有任何非空 en 段' });
    const wc = (s) => String(s).trim().split(/\\s+/).length;
    const max = Number(P.article.maxWordsPerPage || 300);
    const pages = [];
    let cur = [], curW = 0;
    for (const p of paras) {
      cur.push({ en: String(p.en).trim(), zh: String(p.zh || '').trim() });
      curW += wc(p.en);
      if (curW >= max) { pages.push({ paragraphs: cur, pageNumber: pages.length + 1 }); cur = []; curW = 0; }
    }
    if (cur.length) pages.push({ paragraphs: cur, pageNumber: pages.length + 1 });
    const art = {
      id: P.article.id || ('ai_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 7)),
      type: 'ai',
      title: String(P.article.title || '未命名文章').trim(),
      zhTitle: String(P.article.zhTitle || P.article.title || '未命名文章').trim(),
      author: P.article.author || 'AI 生成',
      source: P.article.source || 'AI 生成',
      topic: P.article.topic || 'tech',
      difficulty: P.article.difficulty || 'intermediate',
      pages,
      totalWords: paras.reduce((n, p) => n + wc(p.en), 0),
    };
    if (P.article.highlightWords?.length) art.highlightWords = P.article.highlightWords.map((w) => String(w).trim()).filter(Boolean);
    if (P.article.rvWords?.length) {
      art.rvWords = P.article.rvWords.map((w) => String(w).trim().toLowerCase()).filter(Boolean);
      out.rvWordsSideEffect = 'rvWords 会被「用复习词汇生成文章」视为已排进文章 → 这些词暂时不再出现在待生成词表里；删掉本文即回到词表';
    }
    if (P.article.rvGenre) art.rvGenre = P.article.rvGenre;
    const list = Array.isArray(readJson(ak, [])) ? readJson(ak, []) : [];
    const at = list.findIndex((a) => a && a.id === art.id);
    if (at >= 0) list[at] = art; else list.unshift(art);          // 同 id 原位替换（与 app 的 replaceAiArticle 同语义）
    const trimmed = list.slice(0, 50);                            // 上限 50：超出会静默丢最旧的
    raw.set(K(ak), JSON.stringify(trimmed));
    out.article = { id: art.id, title: art.title, zhTitle: art.zhTitle, pages: pages.length, words: art.totalWords, replaced: at >= 0, total: trimmed.length, droppedByCap: Math.max(0, list.length - 50) };
    out.openUrl = new URL('/articles?open=' + encodeURIComponent(art.id) + '&source=ai', location.origin).href;
  }

  // ── 6. status：只读回，什么也不写 ──
  if (P.mode === 'status') {
    out.words = readJson('__nativethink_custom_words', []).length;
    const st = readJson('__nativethink_word_learning_custom', { progress: {} });
    const now = Date.now();
    out.customDue = Object.values(st.progress || {}).filter((p) => p && !p.suspended && p.status !== 'new' && p.nextReview <= now).length;
    out.articles = readJson('__nativethink_ai_articles', []).map((a) => ({ id: a.id, title: a.zhTitle || a.title, pages: (a.pages || []).length }));
    out.loggedIn = !!raw.get('__nativethink_auth_token');
  }

  // ── 7. 云推送（可选）：登录态下把改过的键直接 POST 上云，手机下次打开就能拿到 ──
  if (P.push && Object.keys(snap).length) {
    const token = raw.get('__nativethink_auth_token');
    if (token) {
      const upserts = {};
      for (const fk of Object.keys(snap)) {
        if (!fk.startsWith(prefix)) continue;
        const appKey = fk.slice(prefix.length);
        if (!appKey.startsWith(APP) || appKey === '__nativethink_vocab_setup_done') continue;
        const v = localStorage.getItem(fk);
        if (v != null) upserts[appKey] = v;
      }
      try {
        const r = await fetch('/api/data/sync', { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + token }, body: JSON.stringify({ upserts }) });
        out.cloud = { status: r.status, result: await r.json().catch(() => null), keys: Object.keys(upserts) };
      } catch (e) { out.cloud = { error: String(e && e.message || e) }; }
    } else out.cloud = { skipped: '没有登录 token（__nativethink_auth_token 为空）—— 只在当前浏览器生效，手机拿不到' };
  } else if (P.push) out.cloud = { skipped: '本次没有改动可推' };

  out.ok = true;
  out._snapshot = { url: location.origin, prefix, values: snap };
  return JSON.stringify(out);
})()`;
}

async function main() {
  const params = { mode, push: has('push'), ensureSetup: has('ensureSetup') };
  if (mode === 'words') {
    const f = opt('file'); if (!f) fail('words 需要 --file words.json');
    const data = JSON.parse(readFileSync(f, 'utf8'));
    params.words = Array.isArray(data) ? data : (data.words || fail('words.json 应该是数组或 {words:[…]}'));
    if (!params.words.length) fail('词表是空的');
  } else if (mode === 'article') {
    const f = opt('file'); if (!f) fail('article 需要 --file article.json');
    params.article = JSON.parse(readFileSync(f, 'utf8'));
  } else if (!['status', 'undo'].includes(mode)) {
    fail('用法：words|article|status|undo（详见文件头注释）');
  }

  if (mode === 'undo') {
    const s = opt('snapshot'); if (!s) fail('undo 需要 --snapshot <文件>');
    const snap = JSON.parse(readFileSync(s, 'utf8'));
    const P = JSON.stringify(snap);
    await ensureAppPage({ port, url, headless: has('headless'), profile: opt('profile') });
    const r = await evaluate(port, `(async () => {
      const S = ${P};
      let restored = 0, removed = 0;
      for (const [fullKey, v] of Object.entries(S.values)) {
        if (v === null) { localStorage.removeItem(fullKey); removed++; }
        else { localStorage.setItem(fullKey, v); restored++; }
      }
      return JSON.stringify({ restored, removed, reloadNeeded: true, note: '快照里 null 表示灌之前该键不存在 → 回滚即删除。回滚后刷新页面让 React 重读存储' });
    })()`);
    console.log(r);
    return;
  }

  console.log(`· 连接/启动 Chrome（port=${port}）并打开 ${url}`);
  if (has('dry-run')) {
    // 一个浏览器工具都没有时的兜底：把页面内 JS 打出来，让人在 DevTools Console 里粘
    console.log('/* ===== 在目标页面的 DevTools Console 里整段粘贴执行 ===== */\n' + payload(params));
    return;
  }
  try {
    await ensureAppPage({ port, url, headless: has('headless'), profile: opt('profile') });
  } catch (e) {
    if (e instanceof NotReady) fail(e.message);
    throw e;
  }

  const raw = await evaluate(port, payload(params));
  const res = JSON.parse(raw);
  const snapFile = path.resolve(`nt-snapshot-${mode}-${Date.now()}.json`);
  if (mode !== 'status' && res._snapshot && Object.keys(res._snapshot.values || {}).length) { writeFileSync(snapFile, JSON.stringify(res._snapshot, null, 2)); }
  delete res._snapshot;
  res.snapshotFile = existsSync(snapFile) ? snapFile : null;
  console.log(JSON.stringify(res, null, 2));
  if (res.setupDone === false) console.log(res.setupDoneApplied ? '· 已补上首设标记（刷新后生效，词库会开始预载）' : '⚠ 该浏览器没做过首设：加 --ensure-setup 才会放开词库预载，否则背单词页停在「加载中」');
  if (mode === 'words') console.log('· 该浏览器词库进度：' + (res.wordbankAnchor || '无（生词本的词仍会自己进队列 —— 2026-10-05 已修，见 SKILL.md）'));

  if (has('open')) {
    if (mode === 'words') {
      await navigate(port, new URL('/vocabulary', url).href);
      await waitForText(port, '选择一个模式开始', 60000);
      const c = await clickText(port, '复习检测');
      let first = null;
      try {
        await waitForText(port, '待复习', 15000);
        await clickText(port, '开始复习');
        await waitForText(port, '点击翻转', 15000);
        first = await evaluate(port, `(() => { const e = document.querySelector('[data-fit-box]'); return e ? e.innerText.trim() : (document.body.innerText.match(/\\d+\\/\\d+/)||[''])[0]; })()`);
      } catch (e) { first = '（没进到卡片：' + e.message + '）'; }
      console.log(JSON.stringify({ 进入复习检测: c.ok, 首张卡片: first }, null, 2));
    } else if (res.openUrl) {
      // 深链打开的是**封面/目录层**，还要点一次「开始阅读」才进正文（实测）
      const probe = [];
      await navigate(port, res.openUrl);
      const shown = await waitForText(port, res.article?.zhTitle || res.article?.title || '阅读', 20000).catch(() => false);
      probe.push(['封面出现(ms/false)', shown]);
      const go = await clickText(port, '开始阅读');
      probe.push(['点进正文', go.ok]);
      await new Promise((r) => setTimeout(r, 900));
      const inBody = await evaluate(port, `(() => { const ov = [...document.querySelectorAll('div')].find(e => /fixed inset-0/.test((e.className || '').toString())); return JSON.stringify({ overlayHead: ov ? (ov.innerText || '').replace(/\\n+/g, ' | ').slice(0, 90) : null, highlights: document.querySelectorAll('[style*="184, 148"]').length }); })()`);
      console.log(JSON.stringify({ 打开: res.openUrl, 过程: probe, 正文: JSON.parse(inBody) }, null, 2));
    }
  }
}

main().catch((e) => fail(e && e.stack ? e.stack.split('\n').slice(0, 3).join(' / ') : String(e)));
