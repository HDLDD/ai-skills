# 界面文案与协议词表（逐条标注来源）

图例：`[实测]` = 本机跑出来的；`[二进制]` = 从 `GameViewer.exe` 的 UTF-16 字符串里挖出来的（说明功能与文案存在，但没在界面上走通过）；`[未验]` = 需要在线对端才能确认。

## 主窗口 `[实测]`

标题按 UIA `Name` 是 `网易UU远程`；**Win32 `GetWindowText` 拿到的是乱码 `QU`**（Qt 混淆），所以找窗口要按进程 pid 枚举 + "标题非空且宽>200"过滤，别按标题匹配。内容为 WebView2（H5 域 `https://uuyc.webapp.163.com`，失败退本地骨架屏 `bin/html/skeleton/`）。
UIA 可枚举 87~103 个元素（随页面变），全部带物理像素坐标，Text 类也带 InvokePattern（实测 `Invoke()` 能真的切页）。

| 元素 | 类型 | 说明 |
|------|------|------|
| 我的设备 / 全部设备 | Text [可Invoke] | 左侧导航 |
| 远程协助 / 开始协助 / 收藏设备 | Text [可Invoke] | 左侧导航；**协助会话不能传文件** |
| 设置 | Text [可Invoke] | 左侧导航底部（接收路径在这里，具体项 `[未验]`） |
| 添加你的其他设备 | Text | 空态提示 |
| 在其他设备登录网易UU远程后，即可进行远程办公、远程游戏以及文件传输。 | Text | 同账号即互通 |
| 如何添加设备 | Button | 出扫码页 |
| 电脑 1 / 手机/平板 1 | Text | 设备分组计数 |
| KIMYA `本机` / Redmi25053RT47C | Text | 设备条目（点它发起远控） |

## 被控态页面 `[实测]`

手机正在控制这台电脑时，主窗口会切到这一页：

`本机被控中` · `当前有 1 台设备正在控制此电脑` · `连接时长 00:01:31` · 设备名 + `远程控制` · `断开远控` · `断开所有远控`

→ 判"有没有活动会话"读这几条文案比 CLI 准（CLI 的 `device status` 在这种状态下仍返回 `total:0`）。

## 「文件传输」面板 `[二进制]`

从 `GameViewer.exe` 的 UTF-16 串里挖到的词表，走通后请回填成 `[实测]` 并补上点击顺序：

| 词 | 用途推测 |
|----|----------|
| `文件传输` `本机` `远端` | 面板标题 + 左右两个页签（本机侧 / 对端侧） |
| `发送文件` | 主按钮 |
| `状态` `发送路径` `接收路径` `操作` `传输列表` | 传输列表的表头 |
| `文件来源` `存放路径` `打开所在文件夹` | 列表行的定位入口 —— **核验落地就点这个** |
| `已发送 %1 个` `成功接收 %1 个文件` `失败 %2 个` `接收设备` | 结果统计文案，认这个而不是进度条 |
| `开始传输` | 多选后确认发送 |
| `确认取消当前文件传输` `确认取消全部文件传输` `清除全部已完结任务` `已完结任务` | 队列操作 |
| `文件` `文件夹` | 两类可传对象（目录可整体传） |

## 错误与前置条件文案 `[二进制]`

| 文案 | 含义 |
|------|------|
| `无法向该路径发送文件` | 接收路径不可写 / 不存在 |
| `无法在当前目录下进行此操作` | 当前浏览位置不支持 |
| `无法传输快捷方式类型的文件` | `.lnk` 直接拒 |
| `远程协助不支持文件传输` | 协助通道没有面板；只有开了「被远程协助时允许文件互传」才能靠复制粘贴/拖拽 |
| `暂不支持拖拽发送文件请先更新主控端` / `暂不支持拖拽文件传输请先更新被控端` | 拖拽有版本门槛 |
| `被控端版本较低 暂时不支持暂停任务` | 暂停/续传要新版本 |
| `该设备正在远程控制或文件传输中请先断开连接后重试` | 角色互斥 |
| `当前设备正在使用无线副屏功能 继续传输文件将会断开副屏连接` | 副屏冲突 |
| `Windows 7 设备暂不支持发起远控` | 老系统 |
| `文件传输功能已经上线啦` | 首次使用的引导浮层，可能挡点击 |
| `开始传输退出将会中断正在进行的文件传输` | 传输中关窗口的二次确认 |

## 被控端拖拽发送区 `[二进制]`

`拖拽到此处直接发送给主控端` · `把文件拖到这儿即可发` · 设置项 `被控时拖拽文件显示发送浮窗`（说明：`开启后可在被控时向主控端发送文件`）。

## 剪贴板文件通道 `[二进制]`

源文件 `src/client_core/clipboard/model/file_clipboard.cpp`，日志角色名 `clipboard_file_transfer` / `clipboard_file_ole`，阶段 `create_data_object`，状态 `unblocked` / `blocked`（`clearing stale fi...`）。协议消息：`ClipboardFileDescriptor`（`file_name` `file_attributes` `last_write_time` `file_size`）、`ClipboardFileDescriptorListRequest/Response`、`ClipboardFileContentsRequest/Response`、`ClipboardFileCancelRequest`。
→ 结论：跨端复制粘贴文件是一等公民（OLE 数据对象桥接），不是巧合能用。
→ 未验：默认开关状态、体积上限、手机端粘贴落点。

## 接收路径 `[二进制]`

IPC 操作名 `operation=file_receive_path`，protobuf `gv_pb.RemoteDownloadPath{ download_path }`，随 `CaptureSettingSync` 同步。
→ 是配置项，CLI 读不到；`D:\uuyuancheng\GameViewer\Download\` 这个空目录**不能**当成接收目录（它更像更新/下载缓存）。真实默认值 `[未验]`，去 设置 页读。

## 配对与身份 `[实测]`

- 加设备：另一台设备（手机/平板 App）用**同一手机号登录**，再扫本机 `如何添加设备` 页的二维码。
- 本机协助 ID：`uuyc-cli assist id` → `738558083`（协助通道，**不用于传文件**）。
- 账号：`user info` 给 userId / 脱敏手机号；`isVip:false` 不影响文件传输（未验是否有会员限速）。

## CLI 命令面 `[实测 v4.43.1.3614]`

```
version · status [--json] · echo [msg]
user info | user wallet
device ls|info <id>|connect <id>|disconnect [id]|status
cloudpc ls|info|status|launch|shutdown|connect|disconnect
assist id|reset-code|set-code|allow|start|status
term  -d <id> new [name] [--shell cmd] | attach | ls | has | rename | kill
lterm ...
legacy: -d | --list-devices | -c <code> | -n <id> | -b <mbps> | -l | input-diag
```

**没有** file / transfer / send / upload / download / pull / push / fs / sftp / share —— 逐个试过，全部回落到主帮助页。官方 CLI 文档同样没有。

`status --json` 形状：
```json
{"success":true,"data":{"appVersion":"4.43.1.3614","osVersion":"Windows 11 64-bit",
 "isLoggedIn":true,"serviceStatus":"running","networkStatus":"connected","lastError":null},
 "error":null,"timestamp":"..."}
```
`device ls --json` → `{"success":true,"data":{"items":[],"total":0}}`（**即使有设备也这样**）。
