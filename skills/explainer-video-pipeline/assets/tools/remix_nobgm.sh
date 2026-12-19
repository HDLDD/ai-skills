#!/usr/bin/env bash
# Re-mix every episode without the bed, re-mux (video stream copy, no re-render),
# re-run technical acceptance, protect the verified cuts, rebuild the full film.
set -uo pipefail
cd "$(dirname "$0")/.."
L=out/logs/remix-nobgm.log
say(){ echo "[remix $(date +%H:%M:%S)] $*" | tee -a "$L"; }
for ep in 1 2 3 4 5 6 7 8; do
  say "EP$ep mix (voice only)"
  node tools/mix_audio.mjs --ep=$ep >>"$L" 2>&1 || { say "EP$ep MIX FAILED"; exit 1; }
  say "EP$ep remux + accept"
  node tools/finalize_scene_ep.mjs --ep=$ep >>"$L" 2>&1 || { say "EP$ep FINALIZE FAILED"; exit 1; }
  node tools/acceptance.mjs --ep=$ep >>"$L" 2>&1 || { say "EP$ep ACCEPT FAILED"; exit 1; }
  cp -p "out/ep$ep.mp4" "out/ep$ep-verified.mp4"
done
say "srt + chapters + full film"
node tools/make_srt.mjs >>"$L" 2>&1
node tools/make_chapters.mjs >>"$L" 2>&1
node tools/make_full.mjs >>"$L" 2>&1; say "make_full exit=$?"
say "ALL DONE"
