#!/usr/bin/env bash
# qa-frames.sh — 逐时间戳抽帧做视觉 QA。
# 用法: bash qa-frames.sh <video.mp4> <t1,t2,t3,...> <outdir>
# 为什么每个时间戳单独一次 ffmpeg：一条命令里多个 -ss/-i 对而不加 -map 时，
# 所有输出都映射到输入 0——实测会抽出一堆一模一样的帧，QA 直接失真。
set -euo pipefail
video="${1:?usage: qa-frames.sh <video> <t1,t2,...> <outdir>}"
times="${2:?}"
outdir="${3:?}"
mkdir -p "$outdir"
IFS=',' read -ra ts <<< "$times"
for t in "${ts[@]}"; do
  out="$outdir/frame-at-${t}s.png"
  ffmpeg -hide_banner -loglevel error -ss "$t" -i "$video" -frames:v 1 -y "$out"
  echo "$out"
done
# 重复帧自检：多输入映射错时"不同时间点"会抽出完全相同的帧。
hashes=$(md5sum "$outdir"/frame-at-*.png | awk '{print $1}' | sort | uniq -d)
if [ -n "$hashes" ]; then
  echo "WARNING: duplicate frames detected (ffmpeg mapping trap or genuinely static video):" >&2
  echo "$hashes" >&2
fi
# 可选拼 contact sheet（有 montage 就用）：
if command -v montage >/dev/null 2>&1; then
  montage "$outdir"/frame-at-*.png -tile 3x -geometry 640x360+4+4 "$outdir/contact-sheet.jpg"
  echo "$outdir/contact-sheet.jpg"
fi
