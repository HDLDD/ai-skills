$ErrorActionPreference = "Stop"

# study-agent skill 安装脚本：把本 skill 复制到各 agent 平台的 skills 目录
$SkillRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)   # scripts/ 的上一级 = skill 根

$targets = @(
    "$env:USERPROFILE\.agents\skills\study-agent",
    "$env:USERPROFILE\.claude\skills\study-agent",
    "$env:USERPROFILE\.Codex\skills\study-agent"
)

Write-Host "skill 源目录: $SkillRoot"
foreach ($t in $targets) {
    $parent = Split-Path -Parent $t
    if (Test-Path $parent) {
        if (Test-Path $t) { Remove-Item -Recurse -Force $t }
        Copy-Item -Recurse $SkillRoot $t
        Remove-Item -Recurse -Force "$t\scripts\__pycache__" -ErrorAction SilentlyContinue
        Write-Host "已安装: $t"
    } else {
        Write-Host "跳过（平台未安装）: $parent"
    }
}

Write-Host ""
Write-Host "完成。重启 agent 平台后生效。"
Write-Host "触发示例：'我想学 二叉树'、'复习一下'、'考考我'"
Write-Host "首次使用请提供 vault 路径（默认 D:\Study vault）。"
