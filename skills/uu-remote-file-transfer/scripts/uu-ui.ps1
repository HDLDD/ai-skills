<#
  uu-ui.ps1 —— 用 UI Automation 驱动 UU 远程界面（不需要任何桌面自动化 MCP）
  界面是 WebView2，UIA 能读到 Text/Button + Name + 物理像素坐标 + InvokePattern，实测 103 个元素全可枚举。

  模式：
    -Mode dump                       列出所有可见窗口 + 元素树（写 UTF-8 文件）
    -Mode invoke -Name "文件传输"     按 Name 精确→子串匹配，先 InvokePattern，失败则点矩形中心
    -Mode click  -X 1200 -Y 300      按物理像素点坐标
    -Mode shot   -Out x.png          全屏截图（-Out 给 .png 时）
  每个动作后会自动重新 dump，方便你逐跳确认。

  ⚠️ 两条本机硬坑：
    1) 本文件必须存成 UTF-8 带 BOM。无 BOM 时 PowerShell 5.1 按 ANSI 解码中文，能把 param 默认值弄坏。
    2) 别用 ShowWindow 强拆窗口可见性来"唤出"界面 —— WebView2 会整片不渲染（白屏）。要显示界面就再启动一次主程序。
  用法: powershell -File uu-ui.ps1 -Mode dump -Out B:\uu-transfer\ui.txt
#>
param(
  [ValidateSet('dump','invoke','click','shot')] [string]$Mode = 'dump',
  [string]$Name = '',
  [int]$X = 0,
  [int]$Y = 0,
  [int]$Max = 200,
  [string]$WinTitle = '网易UU远程',
  [int]$WaitMs = 1200,
  [string]$Out = 'B:\uu-transfer\ui.txt'
)

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms,System.Drawing -TypeDefinition @'
using System;using System.Text;using System.Runtime.InteropServices;using System.Collections.Generic;
public class Q{
 [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb,IntPtr l);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern int GetWindowTextW(IntPtr h,[Out]StringBuilder s,int c);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out RECT r);
 [DllImport("user32.dll",EntryPoint="mouse_event")] static extern void ME(uint f,uint x,uint y,uint d,IntPtr e);
 [StructLayout(LayoutKind.Sequential)] public struct RECT{public int l,t,r,b;}
 public delegate bool EnumProc(IntPtr h,IntPtr l);
 public static List<IntPtr> ByPid(uint pid){ var o=new List<IntPtr>(); EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p); if(pid!=0&&p!=pid) return true; if(!IsWindowVisible(h)) return true; var sb=new StringBuilder(128); GetWindowTextW(h,sb,128); if(sb.Length==0) return true; RECT r; GetWindowRect(h,out r); if(r.r-r.l<200) return true; o.Add(h); return true;},IntPtr.Zero); return o; }
 public static List<IntPtr> ByTitle(string t){ var o=new List<IntPtr>(); EnumWindows((h,l)=>{ if(!IsWindowVisible(h)) return true; var sb=new StringBuilder(256); GetWindowTextW(h,sb,256); if(sb.Length==0) return true; if(sb.ToString().Contains(t)) o.Add(h); return true;},IntPtr.Zero); return o; }
 public static string Title(IntPtr h){ var sb=new StringBuilder(256); GetWindowTextW(h,sb,256); return sb.ToString(); }
 public static void ClickAt(int x,int y){ System.Windows.Forms.Cursor.Position=new System.Drawing.Point(x,y); System.Threading.Thread.Sleep(150); ME(0x0002,0,0,0,IntPtr.Zero); ME(0x0004,0,0,0,IntPtr.Zero); }
}
'@

$lines = New-Object System.Collections.Generic.List[string]
function Flush-Out {
  $d = Split-Path $Out -Parent
  if ($d -and -not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
  $lines | Out-File -FilePath $Out -Encoding utf8
  Write-Output "wrote $Out"
}

$proc = Get-Process GameViewer -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*GameViewer*' } | Select-Object -First 1
if (-not $proc) { $proc = Get-Process GameViewer -ErrorAction SilentlyContinue | Select-Object -First 1 }
if (-not $proc) {
  $lines.Add('GameViewer.exe 没在跑。先启动主程序：Start-Process <安装目录>\GameViewer\GameViewer.exe（再启动一次即为唤出窗口，别用 ShowWindow 强拆可见性）')
  Flush-Out; return
}
$lines.Add("pid=$($proc.Id)  进程路径=$($proc.Path)")

# 远控会话窗口标题不一定含"网易UU远程"，所以两路都收：本进程全部窗口 + 全站按标题匹配
$wins = [Q]::ByPid([uint32]$proc.Id)
foreach ($h in [Q]::ByTitle($WinTitle)) { if (-not $wins.Contains($h)) { $wins.Add($h) } }
if ($wins.Count -eq 0) {
  $lines.Add('本进程没有"标题非空且宽>200"的可见窗口 —— 界面在托盘里。再启动一次主程序让它自己把窗口调出来。')
  Flush-Out; return
}

function Dump-Window($h, $tag) {
  $lines.Add("=== $tag hwnd=$h 标题='" + [Q]::Title($h) + "' ===")
  $root = $null
  try { $root = [System.Windows.Automation.AutomationElement]::FromHandle($h) } catch { $lines.Add('  取 UIA 根失败：' + $_.Exception.Message); return }
  $all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
  $lines.Add("  元素总数=" + $all.Count)
  $n = 0
  foreach ($e in $all) {
    $c = $e.Current
    if ([string]::IsNullOrEmpty($c.Name)) { continue }
    $r = $c.BoundingRectangle
    $inv = ''
    try { $tmp = $null; if ($e.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$tmp)) { $inv = ' [可Invoke]' } } catch {}
    $lines.Add("  [$n] " + $c.ControlType.ProgrammaticName.Replace('ControlType.','') + " '" + $c.Name + "' @" + [int]$r.X + "," + [int]$r.Y + " " + [int]$r.Width + "x" + [int]$r.Height + ' 离屏=' + $c.IsOffscreen + $inv)
    $n++
    if ($n -ge $Max) { $lines.Add('  ...(截断，用 -Max 放大)'); break }
  }
}

function Find-ByName($target) {
  foreach ($h in $wins) {
    $root = $null
    try { $root = [System.Windows.Automation.AutomationElement]::FromHandle($h) } catch { continue }
    $all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($e in $all) {
      if ($e.Current.Name -eq $target) { return @{ el = $e; hwnd = $h } }
    }
    foreach ($e in $all) {
      if ($e.Current.Name -and $e.Current.Name -like "*$target*") { return @{ el = $e; hwnd = $h } }
    }
  }
  return $null
}

switch ($Mode) {
  'dump' { $i = 0; foreach ($h in $wins) { Dump-Window $h "窗口 $i"; $i++ } }
  'shot' {
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size)
    $png = if ($Out -match '\.png$') { $Out } else { "$Out.png" }
    $bmp.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Output "saved=$png"
    $lines.Add("截图已保存 $png")
    $Out = if ($Out -match '\.png$') { "$Out.txt" } else { $Out }
  }
  'click' {
    if ($X -eq 0 -or $Y -eq 0) { $lines.Add('click 模式要 -X -Y（物理像素，UIA dump 出来的坐标可直接用）'); Flush-Out; return }
    $lines.Add("点击 ($X,$Y) 之前 —— 先记录点完变成了什么")
    [Q]::ClickAt($X, $Y)
    Start-Sleep -Milliseconds $WaitMs
    $wins = [Q]::ByPid([uint32]$proc.Id)
    $i = 0; foreach ($h in $wins) { Dump-Window $h "点击后窗口 $i"; $i++ }
  }
  'invoke' {
    if (-not $Name) { $lines.Add('invoke 模式要 -Name "界面上的中文文案"'); Flush-Out; return }
    $hit = Find-ByName $Name
    if (-not $hit) {
      $lines.Add("没找到 Name 含 '$Name' 的元素。先 -Mode dump 看清单，再来。")
      $i = 0; foreach ($h in $wins) { Dump-Window $h "窗口 $i"; $i++ }
      Flush-Out; return
    }
    $c = $hit.el.Current
    $r = $c.BoundingRectangle
    $lines.Add("命中: " + $c.ControlType.ProgrammaticName + " '" + $c.Name + "' @" + [int]$r.X + "," + [int]$r.Y)
    $did = $false
    try {
      $pat = $null
      if ($hit.el.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pat)) {
        $pat.Invoke(); $did = $true; $lines.Add('  已用 InvokePattern 触发')
      }
    } catch { $lines.Add('  Invoke 异常：' + $_.Exception.Message) }
    if (-not $did) {
      $cx = [int]($r.X + $r.Width / 2); $cy = [int]($r.Y + $r.Height / 2)
      $lines.Add("  退化为坐标点击 ($cx,$cy)")
      [Q]::ClickAt($cx, $cy)
    }
    Start-Sleep -Milliseconds $WaitMs
    $wins = [Q]::ByPid([uint32]$proc.Id)
    $i = 0; foreach ($h in $wins) { Dump-Window $h "动作后窗口 $i"; $i++ }
  }
}
Flush-Out
