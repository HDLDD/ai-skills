#!/usr/bin/env bash
# One command, one episode, unattended: relay-render -> merge -> srt -> accept -> protect.
#
# Prerequistes (both are the human/agent step and are enforced by the tools):
#   1) node tools/gate_episode.mjs --ep=N          zero-credit gate green
#   2) out/qa/approval-epN.json                    layout+content signed with the CURRENT fingerprint
#
# Usage: tools/post_ep.sh --ep=5 [--workers=1]
# Runs detached-friendly: every step logs to out/logs/, is resumable, and the
# verified cut is copied the moment acceptance passes so a later re-run cannot
# overwrite a delivered episode (skill §10.3).
set -euo pipefail
cd "$(dirname "$0")/.."
EP=""
WORKERS=1
for a in "$@"; do
  case "$a" in
    --ep=*) EP="${a#--ep=}" ;;
    --workers=*) WORKERS="${a#--workers=}" ;;
    *) echo "unknown arg $a" >&2; exit 2 ;;
  esac
done
[ -n "$EP" ] || { echo "--ep=N required" >&2; exit 2; }
mkdir -p out/logs
LOG="out/logs/post-ep${EP}.log"
say() { echo "[post_ep $EP] $(date +%H:%M:%S) $*" | tee -a "$LOG"; }

say "gate re-check (cheap, catches a source edit made after approval)"
node tools/gate_episode.mjs --ep="$EP" >>"$LOG" 2>&1

say "relay render (skips clips whose sceneFingerprint+range still match)"
NODE_OPTIONS=--max-old-space-size=8192 node tools/render_scene_relay.mjs --episodes="$EP" --workers="$WORKERS" >>"$LOG" 2>&1

say "mix audio"
node tools/mix_audio.mjs --ep="$EP" >>"$LOG" 2>&1

say "merge scene clips into the episode (six gates inside)"
node tools/finalize_scene_ep.mjs --ep="$EP" >>"$LOG" 2>&1

say "srt + technical acceptance"
node tools/make_srt.mjs >>"$LOG" 2>&1
node tools/acceptance.mjs --ep="$EP" >>"$LOG" 2>&1

say "protect the verified cut"
cp -p "out/ep${EP}.mp4" "out/ep${EP}-verified.mp4"
grep -o '"pass": *true' "out/accept/ep${EP}.json" >/dev/null 2>&1 || grep -E "PASS|ALL PASS" "$LOG" | tail -3

say "bundle temp cleanup"
node tools/clean_temp.mjs >>"$LOG" 2>&1 || true
say "EP${EP} SHIPPED -> out/ep${EP}.mp4"
