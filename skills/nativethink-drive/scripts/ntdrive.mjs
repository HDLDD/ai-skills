#!/usr/bin/env node
/**
 * ntdrive.mjs — 命令行驾驶 Chrome 打开 NativeThink 并操作它（传输层见同目录 ntlib.mjs）
 *
 *   node ntdrive.mjs launch [--url U] [--headless] [--port 9333] [--profile DIR]
 *   node ntdrive.mjs open   <url>
 *   node ntdrive.mjs eval   "<JS>" | eval --file f.js
 *   node ntdrive.mjs click  "<可见文案>"
 *   node ntdrive.mjs wait   "<应出现的文案>" [--timeout 30000]
 *   node ntdrive.mjs key    Space|Enter|Digit1..Digit5|ArrowLeft|ArrowRight|Escape
 *   node ntdrive.mjs url
 *
 * 有浏览器 MCP 的平台优先用 MCP；这个脚本是给"只有 shell"的 agent 用的兜底通道。
 */
import { readFileSync } from 'node:fs';
import { launchChrome, cdpVersion, evaluate, navigate, currentUrl, waitForText, clickText, pressKey } from './ntlib.mjs';

const argv = process.argv.slice(2);
const cmd = argv[0];
const rest = argv.slice(1);
const flag = (name, dflt) => {
  const i = rest.indexOf('--' + name);
  if (i === -1) return dflt;
  const v = rest[i + 1];
  return (v === undefined || v.startsWith('--')) ? true : v;
};
const arg = () => rest.find((a, i) => !a.startsWith('--') && !rest[i - 1]?.startsWith('--'));
const PORT = Number(flag('port', 9333));
const fail = (m) => { console.error('✗ ' + m); process.exit(1); };

if (cmd === 'launch') {
  const profile = flag('profile', `${process.env.TEMP || process.env.TMP || '/tmp'}\\ntdrive-profile`);
  try {
    const info = await launchChrome({ port: PORT, url: flag('url', 'about:blank'), headless: !!flag('headless'), profile });
    console.log(`✓ Chrome 已起：port=${PORT} profile=${profile} headless=${!!flag('headless') ? 'yes' : 'no'}（可执行文件 ${info.exe}）`);
  } catch (e) { fail(e.message); }
  process.exit(0);
}
if (!(await cdpVersion(PORT))) fail(`端口 ${PORT} 没在听。先：node ntdrive.mjs launch --url <地址> --port ${PORT}`);

try {
  if (cmd === 'open') { const u = arg(); if (!u) fail('open 需要 URL'); await navigate(PORT, u); console.log('✓ 已导航 ' + u); }
  else if (cmd === 'url') console.log(String(await currentUrl(PORT)));
  else if (cmd === 'eval') {
    const f = flag('file'); const expr = f ? readFileSync(String(f), 'utf8') : arg();
    if (!expr) fail('eval 需要表达式或 --file');
    console.log(String(await evaluate(PORT, expr)));
  }
  else if (cmd === 'click') { const t = arg(); if (!t) fail('click 需要文案'); const r = await clickText(PORT, t); console.log(JSON.stringify(r)); if (!r.ok) process.exitCode = 2; }
  else if (cmd === 'wait') { const t = arg(); if (!t) fail('wait 需要文案'); console.log(`✓ ${t}（${await waitForText(PORT, t, Number(flag('timeout', 30000)))}ms）`); }
  else if (cmd === 'key') { const k = arg() || 'Space'; await pressKey(PORT, k); console.log('✓ 按键 ' + k); }
  else console.log('用法见文件头注释（launch/open/url/eval/click/wait/key）');
} catch (e) { fail(e.message); }
