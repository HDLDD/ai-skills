<#
  uu-stage.ps1 —— 把要传的文件备好并放上剪贴板
  做三件事：
    1) 拷进暂存目录（默认 D:\uu-transfer\out），避免源文件被占用 / 路径含中文空格时出问题
    2) 算大小与 SHA1，供对端核验（"传成功了"的唯一凭据是对端那份哈希一致）
    3) 放上剪贴板 —— UU 远程实现了剪贴板文件互传（file_clipboard + ClipboardFileDescriptorList），
       所以"这边复制、那边粘贴"是真通道。默认放文件列表(CF_HDROP)；
       加 -AsText 则改放路径文本，供原生文件选择框里 Ctrl+V 用（两者互斥，剪贴板同一时刻只有一种负载）。
  拒绝：快捷方式 .lnk（界面会直接报"无法传输快捷方式类型的文件"）
  用法: powershell -File uu-stage.ps1 -Path B:\NativeThink\release\x.apk
#>
param(
  [Parameter(Mandatory = $true)][string]$Path,
  [string]$Staging = 'D:\uu-transfer\out',
  [string]$Out = 'B:\uu-transfer\stage.json',
  [switch]$NoClipboard,
  [switch]$KeepOriginal,
  [switch]$AsText
)

Add-Type -AssemblyName System.Windows.Forms

$ErrorActionPreference = 'Stop'
$src = (Resolve-Path -LiteralPath $Path).Path
$fi = Get-Item -LiteralPath $src

if ($fi.PSIsContainer) {
  Write-Output '目录暂不支持整体备料：请压缩成 zip 再传（面板虽支持"文件/文件夹"两类，但脚本核验按单文件算哈希）'
}
if ($src -match '\.lnk$') {
  Write-Output '拒绝：.lnk 快捷方式传不过去（UU 远程明确报"无法传输快捷方式类型的文件"），请传目标文件本体'
  exit 2
}

if (-not (Test-Path $Staging)) { New-Item -ItemType Directory -Force -Path $Staging | Out-Null }
$dst = Join-Path $Staging $fi.Name
if ($KeepOriginal) {
  $dst = Join-Path $Staging ($fi.BaseName + '.stage' + $fi.Extension)
}
if ((Test-Path -LiteralPath $dst) -and ((Get-Item -LiteralPath $dst).Length -ne $fi.Length)) {
  Remove-Item -LiteralPath $dst -Force
}
if ($src -ne $dst -and -not (Test-Path -LiteralPath $dst)) {
  Copy-Item -LiteralPath $src -Destination $dst -Force
}

$sha = (Get-FileHash -LiteralPath $dst -Algorithm SHA1).Hash
$size = (Get-Item -LiteralPath $dst).Length

# 剪贴板同一时刻只能有一种负载：文件列表(CF_HDROP) 与 路径文本 二选一，别指望两个都在。
$clipNote = 'skipped'
if (-not $NoClipboard) {
  if ($AsText) {
    Set-Clipboard -Value $dst
    $clipNote = 'text-path（给原生文件选择框 Ctrl+V 用）'
  } else {
    $coll = New-Object System.Collections.Specialized.StringCollection
    $coll.Add($dst) | Out-Null
    [System.Windows.Forms.Clipboard]::SetFileDropList($coll)
    $clipNote = 'file-drop（对端 Ctrl+V 收文件；要改成放路径文本就加 -AsText）'
  }
}

$result = [ordered]@{
  source      = $src
  staged      = $dst
  sizeBytes   = $size
  sha1        = $sha
  mtime       = $fi.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')
  clipboard   = $clipNote
  nextStep    = '在 UU 远程「文件传输」面板的"本机"页选这个 staged 路径；原生文件框里直接 Ctrl+V 路径后回车。发完去对端核对 sha1。'
}
$d = Split-Path $Out -Parent
if ($d -and -not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
$result | ConvertTo-Json -Depth 5 | Out-File -FilePath $Out -Encoding utf8
Write-Output "staged=$dst size=$size sha1=$sha"
Write-Output "wrote $Out"
