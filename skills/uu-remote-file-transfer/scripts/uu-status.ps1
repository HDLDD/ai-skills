<#
  uu-status.ps1 —— UU 远程传输前的"判势"
  回答四件事：装在哪、主程序在不在跑、CLI 看到什么、界面窗口状态。
  结果写 UTF-8 文件（控制台中文会乱码，一律读文件）。
  用法: powershell -File uu-status.ps1 -Out B:\uu-transfer\status.json
#>
param(
  [string]$Out = '',
  [int]$TimeoutMs = 8000
)

function Find-UuBin {
  # 1) 最可靠：从正在跑的主进程反查
  $proc = Get-Process GameViewer -ErrorAction SilentlyContinue | Where-Object { $_.Path } | Select-Object -First 1
  if ($proc) {
    $dir = Split-Path $proc.Path -Parent
    if (Test-Path (Join-Path $dir 'uuyc-cli.exe')) { return $dir }
  }
  # 2) 注册表卸载项的 InstallLocation
  $reg = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
  )
  foreach ($k in (Get-ItemProperty $reg -ErrorAction SilentlyContinue)) {
    foreach ($base in @($k.InstallLocation, ($k.DisplayIcon -replace ',.*$','' | ForEach-Object { Split-Path $_ -ErrorAction SilentlyContinue }))) {
      if (-not $base) { continue }
      foreach ($cand in @($base, (Join-Path $base 'bin'), (Join-Path $base 'GameViewer\bin'))) {
        if (Test-Path (Join-Path $cand 'uuyc-cli.exe')) { return $cand }
      }
    }
  }
  # 3) 常见目录兜底
  foreach ($c in @('D:\uuyuancheng\GameViewer\bin',
                   'C:\Program Files\Netease\UU远程\GameViewer\bin',
                   "$env:LOCALAPPDATA\Programs\uuyuancheng\GameViewer\bin")) {
    if (Test-Path (Join-Path $c 'uuyc-cli.exe')) { return $c }
  }
  return $null
}

function Run-Cli {
  param([string]$Exe, [string]$CliArgs = '', [int]$Ms = 8000)
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $Exe
  $psi.Arguments = $CliArgs
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.UseShellExecute = $false
  $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
  try {
    $p = [System.Diagnostics.Process]::Start($psi)
    if (-not $p.WaitForExit($Ms)) {
      try { $p.Kill() } catch {}
      return [pscustomobject]@{ ok = $false; out = ''; err = "TIMEOUT ${Ms}ms（主程序没在跑时 CLI 会拿不到 IPC 应答）" }
    }
    return [pscustomobject]@{ ok = $true; out = $p.StandardOutput.ReadToEnd(); err = $p.StandardError.ReadToEnd() }
  } catch {
    return [pscustomobject]@{ ok = $false; out = ''; err = $_.Exception.Message }
  }
}

function Parse-Json {
  param([string]$Text)
  try { return ($Text | ConvertFrom-Json) } catch { return $null }
}

$report = [ordered]@{
  checkedAt  = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
  installBin = $null
  cliPath    = $null
  process    = [ordered]@{ running = $false; pid = $null; path = $null }
  mainWindow = [ordered]@{ visible = $false; hwnd = $null; title = $null }
  cli        = [ordered]@{ status = $null; user = $null; deviceLs = $null; deviceStatus = $null; assistId = $null }
  verdict    = New-Object System.Collections.Generic.List[string]
  rawStdout  = [ordered]@{}
}

$bin = Find-UuBin
$report.installBin = $bin
if ($bin) { $report.cliPath = Join-Path $bin 'uuyc-cli.exe' }

$proc = Get-Process GameViewer -ErrorAction SilentlyContinue | Where-Object { $_.Path -and (Split-Path $_.Path -Parent) -like '*GameViewer*' } | Select-Object -First 1
if (-not $proc) { $proc = Get-Process GameViewer -ErrorAction SilentlyContinue | Select-Object -First 1 }
if ($proc) {
  $report.process.running = $true
  $report.process.pid = $proc.Id
  $report.process.path = $proc.Path
} else {
  $report.verdict.Add('主进程 GameViewer.exe 没在跑：CLI 的 device/echo/assist 全都拿不到应答，界面也没有。先启动主程序（再启动一次即为唤出窗口）。')
}

# 主窗口可见性（标题非空 + 宽度 > 200，Qt 类名被混淆，别按类名找）
Add-Type -TypeDefinition @'
using System;using System.Text;using System.Runtime.InteropServices;using System.Collections.Generic;
public class P{
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb,IntPtr l);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern int GetWindowTextW(IntPtr h,[Out]StringBuilder s,int c);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out RECT r);
 [StructLayout(LayoutKind.Sequential)] public struct RECT{public int l,t,r,b;}
 public delegate bool EnumProc(IntPtr h,IntPtr l);
 public static List<string> Wins(uint pid){ var o=new List<string>(); EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p); if(p!=pid||!IsWindowVisible(h)) return true; var sb=new StringBuilder(128); GetWindowTextW(h,sb,128); if(sb.Length==0) return true; RECT rc; GetWindowRect(h,out rc); if(rc.r-rc.l<200) return true; o.Add(((long)h)+"|"+sb.ToString()+"|"+(rc.r-rc.l)+"x"+(rc.b-rc.t)); return true;},IntPtr.Zero); return o; }
}
'@
if ($proc) {
  foreach ($w in [P]::Wins([uint32]$proc.Id)) {
    $parts = $w -split '\|'
    $report.mainWindow.visible = $true
    $report.mainWindow.hwnd = $parts[0]
    $report.mainWindow.title = $parts[1]
    break
  }
}

if ($bin) {
  $cli = Join-Path $bin 'uuyc-cli.exe'
  foreach ($item in @(
      @{ key = 'status';       args = 'status --json' },
      @{ key = 'user';         args = 'user info' },
      @{ key = 'deviceLs';     args = 'device ls --json' },
      @{ key = 'deviceStatus'; args = 'device status --json' },
      @{ key = 'assistId';     args = 'assist id' }
    )) {
    $r = Run-Cli -Exe $cli -CliArgs $item.args -Ms $TimeoutMs
    $report.rawStdout[$item.key] = if ($r.ok) { $r.out.Trim() } else { "ERR: $($r.err)" }
    $j = Parse-Json $r.out
    if ($j) { $report.cli[$item.key] = $j } else { $report.cli[$item.key] = if ($r.ok) { $r.out.Trim() } else { "ERR: $($r.err)" } }
  }

  $st = Parse-Json $report.rawStdout['status']
  if ($st -and $st.data) {
    if (-not $st.data.isLoggedIn) { $report.verdict.Add('未登录：同账号设备不会出现，先登录手机号账号。') }
    if ($st.data.serviceStatus -ne 'running') { $report.verdict.Add("后台服务状态 = $($st.data.serviceStatus)，不是 running。") }
    if ($st.data.networkStatus -ne 'connected') { $report.verdict.Add("网络状态 = $($st.data.networkStatus)，先解决网络再谈传输。") }
  }

  $dl = Parse-Json $report.rawStdout['deviceLs']
  if ($dl -and $dl.data -and $dl.data.total -eq 0) {
    $report.verdict.Add('device ls 返回空 —— 但这不代表没有设备。已核实：GUI 有 2 台设备、手机正在被控会话中时，device ls 与 device status 仍然都返回 total:0。设备清单以界面为准，跑 uu-ui.ps1 -Mode dump 去看。')
  }
} else {
  $report.verdict.Add('没探测到 uuyc-cli.exe：UU 远程可能未安装，或装在非常规位置。用 -Bin 手动指定 bin 目录。')
}

if (-not $report.mainWindow.visible) {
  $report.verdict.Add('主窗口当前不可见（在托盘里）。要驱动界面必须先让应用自己把窗口调出来：再启动一次 GameViewer.exe。切记别用 Win32 ShowWindow 强拆可见性 —— 那样窗口 vis=True 但 WebView2 不渲染，整片白屏。')
}

if (-not $Out) { $Out = 'B:\uu-transfer\status.json' }   # 与其他三个脚本同目录；产物不落进 skill 目录
$dir = Split-Path $Out -Parent
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
$report | ConvertTo-Json -Depth 8 | Out-File -FilePath $Out -Encoding utf8
Write-Output "wrote $Out"
