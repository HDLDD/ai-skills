#!/usr/bin/env bash
#===============================================================================
# sync-template.sh — 把 A 盘模板源同步到技能目录
#
# 模板源(工作区):   A:\akeil5xm\模板_标准库\
# 技能目录(副本):   ~/.claude/skills/stm32-new-project\
#
# 在模板源里新增/修改了 hardware、system 等驱动文件后运行本脚本,
# 让技能使用的模板副本保持最新。注意: 同步方向是 A盘 → 技能目录,
# 技能目录内的改动会被模板源覆盖。
#===============================================================================
set -e

SRC="/a/akeil5xm/模板_标准库"
DST="$(cd "$(dirname "$0")" && pwd)"

if [ ! -d "$SRC" ]; then
  echo "[错误] 模板源不存在: $SRC"
  exit 1
fi

echo "同步模板: $SRC → $DST"
for d in library start user system hardware; do
  if [ -d "$SRC/$d" ]; then
    rm -rf "$DST/$d"
    cp -r "$SRC/$d" "$DST/$d"
    echo "  ✓ $d/ ($(ls "$DST/$d" | wc -l) 个文件)"
  fi
done
cp -u "$SRC/new_project.py" "$DST/" 2>/dev/null && echo "  ✓ new_project.py"
cp -u "$SRC/使用说明.md" "$DST/" 2>/dev/null && echo "  ✓ 使用说明.md"
echo "同步完成"
