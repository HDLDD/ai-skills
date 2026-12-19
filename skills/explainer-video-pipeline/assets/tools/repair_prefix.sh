#!/usr/bin/env bash
# 指纹审计发现 4 个 clip 过期：e1s09/e1s10 是真实内容漂移（EP1 交付版缺 E1s10 的修改），
# e2s15/e3s15 只是时间轴前缀漂移（EP1 改口播后全局帧区间平移，画面内容不变但闸门按设计拒绝）。
# 本脚本：重出证据 -> 重签 -> 只重渲这 4 个 clip -> 八集纯人声重混 -> 重封装/验收/保护 -> 重拼合集。
set -uo pipefail
cd "$(dirname "$0")/.."
L=out/logs/repair.log
say(){ echo "[repair $(date +%H:%M:%S)] $*" | tee -a "$L"; }
die(){ say "FAILED: $*"; exit 1; }

for ep in 1 2 3; do
  say "EP$ep beat stills (fresh evidence)"
  node tools/qa_beats.mjs --episode=$ep >>"$L" 2>&1 || die "qa_beats.mjs ep$ep"
  python -I tools/qa_beats.py --episode=$ep >>"$L" 2>&1 || die "qa_beats.py ep$ep"
done
for ep in 1 2 3; do
  say "EP$ep re-sign approval"
  node tools/approve_episode.mjs --ep=$ep --targeted=e1s09,e1s10,e2s15,e3s15 \
    --note="指纹审计：EP1 缺 E1s10 修改（窗口锚点唯一化/模场纯度/100km 功率账），EP2/EP3 仅前缀漂移；重签后只重渲 4 个 clip" >>"$L" 2>&1 || die "approve ep$ep"
done
say "relay render EP1-3 (only the 4 stale clips)"
NODE_OPTIONS=--max-old-space-size=8192 node tools/render_scene_relay.mjs --episodes=1,2,3 --workers=1 >>"$L" 2>&1 || die "relay"
say "voice-only remix + finalize + accept for all 8"
bash tools/remix_nobgm.sh >>"$L" 2>&1 || die "remix_nobgm"
say "ALL REPAIRED"
