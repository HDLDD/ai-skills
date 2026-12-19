<#
  uu-watch-recv.ps1 —— 证明文件"真的落地了"
  对端 UI 显示成功不等于收到。这个脚本先给目录拍快照，再轮询新出现 / 变大的文件，
  稳定（连续两次大小不变）后输出大小与 SHA1，供与 uu-stage.ps1 的哈希比对。
  接收路径去哪找：UU 远程 设置 里的文件接收路径（内部项 file_receive_path / RemoteDownloadPath.download_path，CLI 读不到，只能看设置页）。
  用法: powershell -File uu-watch-recv.ps1 -Dir "D:\uu-transfer\in" -Minutes 3 -Match "*.apk"
#>
param(
  [Parameter(Mandatory = $true)][string]$Dir,
  [int]$Minutes = 3,
  [string]$Match = '*',
  [int]$PollSeconds = 2,
  [string]$Out = 'B:\uu-transfer\recv.json'
)

if (-not (Test-Path $Dir)) {
  New-Item -ItemType Directory -Force -Path $Dir | Out-Null
  Write-Output "目录原本不存在，已创建：$Dir（如果这不是 UU 的接收路径，去设置页确认真实接收路径）"
}

function Snap {
  $h = @{}
  Get-ChildItem -LiteralPath $Dir -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object { $h[$_.FullName] = $_.Length }
  return $h
}

$before = Snap
$deadline = (Get-Date).AddMinutes($Minutes)
$found = New-Object System.Collections.Generic.List[object]
$seen = @{}
$log = New-Object System.Collections.Generic.List[string]
$log.Add("起始快照文件数=" + $before.Count)

while ((Get-Date) -lt $deadline) {
  Start-Sleep -Seconds $PollSeconds
  $now = Snap
  foreach ($k in $now.Keys) {
    if ($k -notlike $Match) { continue }
    if (-not $before.ContainsKey($k) -and -not $seen.ContainsKey($k)) {
      $seen[$k] = $now[$k]
      $log.Add("发现新文件 $k ($($now[$k]) 字节)")
    } elseif ($seen.ContainsKey($k) -and $seen[$k] -ne $now[$k]) {
      $seen[$k] = $now[$k]
      $log.Add("仍在增长 $k -> $($now[$k]) 字节")
    }
  }
  # 稳定判定：连续两轮大小不变才算传完
  $done = @()
  foreach ($k in $seen.Keys) {
    if ($now[$k] -eq $seen[$k]) { $done += $k }
  }
  if ($seen.Count -gt 0 -and $done.Count -eq $seen.Count) {
    $log.Add('全部候选文件尺寸已稳定')
    break
  }
}

foreach ($k in $seen.Keys) {
  $item = Get-Item -LiteralPath $k -ErrorAction SilentlyContinue
  if (-not $item) { continue }
  $found.Add([ordered]@{
      path      = $item.FullName
      sizeBytes = $item.Length
      sha1      = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA1).Hash
      mtime     = $item.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')
    })
}

$result = [ordered]@{
  watchedDir = $Dir
  pattern    = $Match
  elapsedMin = [math]::Round(((Get-Date) - $deadline.AddMinutes(-$Minutes)).TotalMinutes, 2)
  newFiles   = $found
  log        = $log
  verdict    = if ($found.Count -gt 0) { '收到新文件，把 sha1 与 uu-stage.ps1 的输出逐条比对' } else { '超时内没有新文件 —— 别当成成功：先核对接收路径、会话是否还活着、对端有没有报"无法向该路径发送文件"' }
}
$d = Split-Path $Out -Parent
if ($d -and -not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
$result | ConvertTo-Json -Depth 6 | Out-File -FilePath $Out -Encoding utf8
Write-Output ("newFiles=" + $found.Count + "  wrote $Out")
