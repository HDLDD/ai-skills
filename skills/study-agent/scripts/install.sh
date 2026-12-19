#!/usr/bin/env bash
# study-agent skill 安装脚本：把本 skill 复制到各 agent 平台的 skills 目录
set -euo pipefail

SKILL_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "skill 源目录: $SKILL_ROOT"

install_to() {
  local target="$1"
  local parent
  parent="$(dirname "$target")"
  if [ -d "$parent" ]; then
    rm -rf "$target"
    cp -R "$SKILL_ROOT" "$target"
    rm -rf "$target/scripts/__pycache__"   # 不把运行缓存带过去
    echo "已安装: $target"
  else
    echo "跳过（平台未安装）: $parent"
  fi
}

install_to "$HOME/.agents/skills/study-agent"
install_to "$HOME/.claude/skills/study-agent"
[ -d "$HOME/.Codex" ] && install_to "$HOME/.Codex/skills/study-agent" || true

echo ""
echo "完成。重启 agent 平台后生效。"
echo "触发示例：'我想学 二叉树'、'复习一下'、'考考我'"
echo "首次使用请提供 vault 路径（默认 D:\\Study vault）。"
