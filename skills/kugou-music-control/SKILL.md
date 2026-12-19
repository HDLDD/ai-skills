---
name: kugou-music-control
description: 在 Windows 上用快捷键+OCR 操控酷狗音乐客户端（播放/暂停/切歌/音量/歌词/搜歌点播）。当用户要求「放某首歌」「下一首」「暂停」「音量大点」「桌面歌词」或酷狗没反应时使用。
---

# 酷狗音乐客户端操控

## 结论优先
- **控制类一律用酷狗自带全局快捷键**（Alt+F5 等），不要用系统媒体键：媒体键会被浏览器/其它播放器抢走。
- **按歌名点播**必须「先 OCR 找到搜索框和按钮的文字框，再点那个框」，**不要用固定百分比坐标**——酷狗是 CEF 自绘界面，控件位置随窗口大小/页面状态漂移，固定坐标会点到隔壁标签（实测点到过「歌词」「已购音乐」）。

## 快捷键表（设置 → 热键设置，默认「启用全局快捷键」已勾选）
| 动作 | 快捷键 |
|---|---|
| 播放/暂停 | `Alt+F5` |
| 上一首 / 下一首 | `Alt+Left` / `Alt+Right` |
| 快进 / 快退 | `Ctrl+Shift+Right` / `Ctrl+Shift+Left` |
| 音量 + / - | `Alt+Up` / `Alt+Down` |
| 静音 | `Ctrl+Alt+S` |
| 显示/隐藏桌面歌词 | `Ctrl+Alt+D` |
| 锁定/解锁桌面歌词 | `Ctrl+Alt+E` |
| 收藏 | `Ctrl+Alt+L` |
| 下载 | `Ctrl+Alt+X` |
| 听歌识曲 | `Shift+Alt+Z` |

PowerShell 发送：`(New-Object -ComObject WScript.Shell).SendKeys('%{F5}')`（`%`=Alt，`^`=Ctrl，`+`=Shift）。

## 宿主旁路（无需 UI）
插件 `dsh-coopanion-pet` 已提供 `POST /api/dsh-coopanion-pet/os/kugou`
`{action: now|start|play_pause|next|prev|volume_up|volume_down|mute|lyrics|favorite}`。
`now` 返回 `{running, title, song}`——歌名从窗口标题「歌手 - 歌名 - 酷狗音乐」解析。
> 注意：新增 action 后必须重启 DSH（宿主路由在启动时注册）。

## 按歌名点播（可靠流程）
1. **还原主窗口**：`Get-Process KuGou` 取 `MainWindowHandle` → `ShowWindow(h,9)` + `SetForegroundWindow(h)`。
   最小化时 `GetWindowRect` 返回 `-32000,-32000`，必须先还原。
2. **OCR 定位搜索框**：对窗口做 OCR，找占位文字「搜索」或当前歌名文本框，取其 `boundingBox` 中心点点击。
3. **输入歌名**：用 `sendinput`（Unicode 直打，clipboard 粘贴在 CEF 里不可靠）。
4. **回车**（必须，回车才会真正搜索）。
5. **等 2–3 秒**，截屏确认出现「综合/单曲/视频…」标签行。
6. **点「单曲」标签**（若停在综合/歌词页），再**点「播放全部」**（OCR 找「播放全部」文字框）。
7. **验证**：读窗口标题变成 `<歌手> - <歌名> - 酷狗音乐` 才算成功。

## 坑（都踩过）
- 一个进程有多个窗口（主窗口 + **桌面歌词**），按标题 `AppActivate` 可能激活歌词小窗抢走输入焦点 → 不要用 AppActivate，直接对主窗口 `SetForegroundWindow`。
- 截图 `bounds.origin + 图片坐标/imageScale` 才是屏幕物理坐标；150% DPI 下逻辑 1400×834 对应物理 2100×1251。
- 输入后必须**核对搜索框里真的是目标文字**再回车，否则会拿旧关键词再搜一次（表现为「搜了晴天却还在放稻香」）。
- 搜索结果页默认可能停在「综合」或「歌词」标签，那里没有「播放全部」。
- 别把「搜歌+点击」写进定时/自动流程：坐标会漂，失败会静默。

## 验证清单
- [ ] `now` 能读到非「酷狗音乐」的歌名
- [ ] `play_pause/next/prev` 后标题随之变化
- [ ] 点播后标题 = 目标歌名
