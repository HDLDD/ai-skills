---
name: uu-remote-file-transfer
description: |-
  在电脑与手机/平板（或另一台电脑）之间用「网易UU远程」互传文件：判势、唤出界面、驱动「文件传输」面板、剪贴板互传、对端落地核验。
  当用户说"用 UU 远程把文件发到手机""uu远程传文件""把这个文件传到另一台设备/家里电脑""从手机把录屏/录音/日志拉回电脑""agent 要交付 APK 但手边没数据线"时使用；
  用户只说"传到手机上""发到我手机那个 App 里"、没点名 UU 远程时也要先来这儿 —— 只要本机装了 UU 远程且设备在同一账号，这就是正路。
  ⚠️ 硬约束：UU 远程的命令行工具 uuyc-cli **没有文件传输命令**（官方只有 device/term/cloudpc/assist/status/user/echo）。凭自己想象 `uuyc-cli file/send/upload` 一定失败，本 skill 就是用来避免反复试错的。
---

# 用网易UU远程互传文件

**核心事实（实测于本机 UU 远程 v4.43.1.3614）**：文件传输只在 GUI 里，CLI 管不到。但界面是 WebView2，**UI Automation 能完整读到它的元素树**（Text/Button + Name + 坐标 + InvokePattern），所以不需要任何桌面自动化 MCP，纯 PowerShell 就能驱动。这就是本 skill 的主通道。

```
判势(uuyc-cli status) → 唤出界面(重启主程序) → UIA 驱动「文件传输」面板 → 对端确认落地
```

## 0. 先判势，别先动手

```powershell
pwsh -File scripts/uu-status.ps1 -Out B:\uu-transfer\status.json
```

它回答四件事：主程序在不在跑、账号登录了没、CLI 眼里有没有可连设备、有没有活动会话（含**别人正在控制这台电脑**）。

两个必须记住的口径问题：

| 现象 | 真相 |
|------|------|
| `device ls` 返回 `total: 0`，但界面「全部设备」里明明有手机和另一台电脑 | **CLI 的设备列表不可信**。实测：GUI 显示 2 台设备、且手机正在被控会话中，`device ls` 与 `device status` 仍然双双返回空。设备清单与在线状态一律以 UIA 读到的界面为准 |
| `echo` / `device` 一类命令静默失败 | 它们靠 IPC 找主程序要数据，**主程序没在跑就什么都拿不到**。先确认 `GameViewer.exe` 进程在 |

## 1. 按方向选通道

| 场景 | 走法 | 细节 |
|------|------|------|
| 本机 → 手机/另一台电脑（本机当主控） | 连上设备 → 远控窗口工具栏「文件传输」→「本机」页选文件 →「发送文件」 | §3 |
| 手机 → 本机（本机当主控去拉） | 同一个面板的「远端」页浏览对端存储 → 选中 → 发到本机 → 轮询接收目录核验 | §4 |
| 本机正被手机控制，要把文件反发给手机 | 被控端拖拽发送浮窗（需在设置里开「被控时拖拽文件显示发送浮窗」） | §5 |
| 只是应急、文件小、不想点界面 | 剪贴板文件互传：本机 `SetFileDropList` 上剪贴板 → 对端粘贴 | §6 |
| 远程协助（协助码/协助 ID 连进来的会话） | **换通道** | 见坑表第 1 条 |

## 2. 唤出界面的正确姿势

界面白屏 / 读不到元素，九成是这里翻车：

- **要显示主窗口，就再启动一次主程序**（单实例，第二次启动会让应用自己把窗口调出来并渲染）：
  ```powershell
  Start-Process (Join-Path $installDir 'GameViewer.exe'); Start-Sleep -Seconds 5
  ```
- **不要用 Win32 `ShowWindow` 强拆可见性**。实测：`ShowWindow(hwnd, SW_SHOW)` 后窗口 `vis=True`，但整片纯白 —— Chromium 系 WebView2 在"应用自己以为窗口是隐藏的"时不渲染，你骗过了窗口管理器，没骗过它。
- 窗口按 UIA 的 `Name` 认（`网易UU远程`）；**Win32 标题是乱码**（实测拿到 `QU`，Qt 把真名藏在 UIA 里），所以 `GetWindowText` / 按标题找窗口会扑空 —— 按进程 pid 枚举窗口才对。
- 界面 H5 来自 `https://uuyc.webapp.163.com`，加载失败会退回本地骨架屏 `bin/html/skeleton/`（也是白屏）。所以白屏先分两种：**网络/H5 挂了**，还是**你用 ShowWindow 骗了它**。

## 3. 发送：本机 → 手机（本机当主控）

```powershell
# 1) 看清现在有什么可点（结果写 UTF-8 文件，读文件，别信控制台）
pwsh -File scripts/uu-ui.ps1 -Mode dump -Out B:\uu-transfer\ui.txt
# 2) 按界面上的中文文案连设备（Name 支持子串匹配）
pwsh -File scripts/uu-ui.ps1 -Mode invoke -Name "Redmi" -Out B:\uu-transfer\ui.txt
# 3) 连上后重新 dump 远控窗口，找「文件传输」，再找「本机」页 → 选文件 → 「发送文件」
```

选文件那一步通常弹的是 Windows 原生文件选择框 —— **把完整路径放进剪贴板再 Ctrl+V 到文件名输入框，然后回车**，比在树里点导航可靠得多（`uu-stage.ps1 -AsText` 就是放这个路径文本的）。

发完**不许就此收工**，去 §7 核验。

## 4. 拉取：手机 → 本机

同一个「文件传输」面板切到「远端」页浏览手机存储，选中后发到本机。落盘位置由设置里的**接收路径**决定（内部是 `file_receive_path` / `RemoteDownloadPath.download_path` 这个配置项，CLI 读不到，只能去设置页看）。

拉完立刻用轮询脚本证明文件真的到了：

```powershell
pwsh -File scripts/uu-watch-recv.ps1 -Dir <接收路径> -Minutes 3 -Out B:\uu-transfer\recv.json
```

## 5. 被控时反发（本机被手机控制中）

被控端界面有拖拽发送区（文案：「拖拽到此处直接发送给主控端」），前提是设置里开着「被控时拖拽文件显示发送浮窗」。这条通道**要求真的把文件拖过去**，脚本模拟跨进程 OLE 拖放很脆，能走 §3/§4 就别走这条。

⚠️ 此时你在这台电脑上做的任何窗口动作，都会实时出现在用户手机屏幕上 —— 先报备。

## 6. 剪贴板通道（小文件 / 应急）

UU 远程实现了完整的剪贴板文件互传（`file_clipboard.cpp` + `ClipboardFileDescriptorList` 协议 + OLE 数据对象），所以"这边复制、那边粘贴"是真的能搬文件的：

```powershell
pwsh -File scripts/uu-stage.ps1 -Path "B:\NativeThink\release\app.apk" -Staging D:\uu-transfer\out
# 然后在会话另一端 Ctrl+V
```

剪贴板同一时刻只有一种负载：默认放**文件列表**（对端粘贴收文件）；要在原生文件选择框里 Ctrl+V 路径就加 `-AsText`，两者互斥，别指望同时都在。

限制：受"允许文件互传"开关和两端版本影响；大文件别走剪贴板（内存与超时都不友好）；粘贴动作在对端，agent 通常够不着。

## 7. 核验：什么叫"传成功了"

1. 面板「传输列表」里看 `成功接收 %1 个文件`，不是只看进度条走完；
2. **去对端确认落地**：手机端看 UU 远程的接收记录/文件管理，电脑端用 `uu-watch-recv.ps1` 比对**大小和哈希**；
3. 中文文件名、带空格路径、文件夹（面板支持"文件/文件夹"两类）各测一次；
4. 失败提示要读原文：`无法向该路径发送文件`、`无法传输快捷方式类型的文件`、`文件接收失败` 各是不同原因。

只报"界面显示成功"而没核对到对端文件，等于没验收。

## 8. 坑表

| 现象 | 原因 / 出路 |
|------|------|
| 用远程协助（协助 ID / 验证码）连过去后找不到文件传输 | 「**远程协助不支持文件传输**」。只有开关「被远程协助时允许文件互传」打开时，才能靠**复制粘贴/拖拽**双向传。要正经传文件就走同账号设备连接，别用协助 |
| `device ls` 空列表被当成"没配对手" | 见 §0，口径不可信，去界面看 |
| 拖文件没反应，提示 `暂不支持拖拽发送文件请先更新主控端` / `请先更新被控端` | 拖拽通道有版本门槛，任一端过旧就禁用；改用面板的「发送文件」按钮 |
| 传 `.lnk` 直接失败 | `无法传输快捷方式类型的文件` —— 传目标文件本体 |
| 连设备时提示 `该设备正在远程控制或文件传输中请先断开连接后重试` | 互斥：同一时刻一条链路只能有一个角色。手机正在控这台电脑时，本机没法同时去控手机 |
| 想暂停/续传却被拒 | `被控端版本较低 暂时不支持暂停任务` |
| 传文件时把无线副屏搞断了 | 会弹 `继续传输文件将会断开副屏连接`，先确认用户不在用副屏 |
| 老设备发起远控失败 | `Windows 7 设备暂不支持发起远控` |
| 界面白屏 | 见 §2 两种成因 |
| PowerShell 里中文全是乱码，或脚本参数莫名变空 | **`.ps1` 含中文必须存 UTF-8 带 BOM**（无 BOM 时 PS 5.1 按 ANSI 解码，能把 `param()` 的默认值搞坏）；结果一律 `Out-File -Encoding utf8` 写文件再读，别靠控制台 |
| 想在 Linux/macOS/手机侧脚本化 | 没有这条路。CLI 只在 Windows 客户端里，跨端只能靠对端 App 的人工动作 |

## 9. 未实测项（能配对了按这个清单验收）

本 skill 里**已实测**的是：CLI 命令面与 JSON 形状、`device ls` 的空列表口径、WebView2 白屏成因、UIA 能读到元素树并拿到坐标、`InvokePattern` 真的能点着、剪贴板文件通道在二进制里确实存在、各条界面文案；四个脚本在本机跑通（含中文带空格文件名、stage→watch-recv 的 SHA1 闭环）。

**未实测**（需要一台在线的、方向正确的对端设备）：§3/§4 的完整点击序列、原生文件框 Ctrl+V 选文件、接收路径默认值、剪贴板互传开关的实际默认状态、大文件与文件夹传输、传输列表的成功文案。

验收时就照 §7 的四条逐条跑，跑通后把确切的按钮顺序/文案补进 `references/labels.md`，并把对应条目从"未实测"里划掉 —— 别把猜测留在正文里。

## 10. 脚本与资料

| 文件 | 用途 |
|------|------|
| `scripts/uu-status.ps1` | 判势：安装目录探测、进程、CLI 四项 JSON、窗口状态 → JSON |
| `scripts/uu-ui.ps1` | UIA 驱动：`-Mode dump/invoke/click/shot`，结果写 UTF-8 文件 |
| `scripts/uu-stage.ps1` | 备文件：拷进暂存目录、算 SHA1、把文件放上剪贴板（`-AsText` 改放路径文本） |
| `scripts/uu-watch-recv.ps1` | 落地核验：轮询接收目录的新文件，比对大小/哈希 |
| `references/labels.md` | 已核实的界面文案、从二进制里挖出的「文件传输」面板词表、逐条标注实测/未实测 |

## 附：安装位置与 CLI

本机实测 `D:\uuyuancheng\GameViewer\`（`uu-status.ps1` 会按 进程路径 → 注册表卸载项 → 常见目录 三级探测，别把路径写死）。CLI 在 `GameViewer\bin\uuyc-cli.exe`，命令面：

```
version · status · user info|wallet · device ls|info|connect|disconnect|status
cloudpc ls|info|status|launch|shutdown|connect|disconnect
echo · assist id|reset-code|set-code|allow|start|status
term -d <id> new|attach|ls|has|rename|kill   （远端 shell）
lterm ...                                    （本机 shell）
```

`term` 能在对端开真终端 —— 传文件本身用不上它，但对端落地后要在对端跑命令验证（比如 `ls`、`md5sum`）时它是唯一免手操作的通道。
