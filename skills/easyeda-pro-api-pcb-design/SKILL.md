---
name: easyeda-pro-api-pcb-design
description: 用 EasyEDA Pro（嘉立创EDA专业版）API 从零完成 PCB 设计：环境接通、元器件摆放规则、45° 手工布线、DRC 读取与修复、GND 铺铜重建。当用户要求"操作嘉立创EDA画PCB/画板子/复刻开源工程"时使用，含本机踩坑与可复用脚本。
---

# EasyEDA Pro API 画 PCB 全流程（本机实操沉淀）

## 0. 环境（本机固定事实）
- EDA：嘉立创EDA(专业版) 3.2.166，`B:\lceda-pro\lceda-pro.exe`，半离线模式，工程目录 `B:\eda project`。
- 技能与桥：`D:\skills\easyeda-api-skill`（GitHub easyeda/easyeda-api-skill，`npm install` 装 ws）。
- 启动桥：`node D:\skills\easyeda-api-skill\scripts\bridge-server.mjs`（后台跑，端口 49620 起）。
  默认请求超时 30s：`scripts/bridge-server.mjs` 里 `REQUEST_TIMEOUT_MS=30_000`，批量脚本务必先调大（如 280_000）。
- 扩展：EasyEDA 内「高级→扩展管理器→API Gateway→配置」勾选「允许外部交互」「显示在顶部菜单」，**改完必须重启 EDA**，/health 才 edaConnected=true。
- **从 DSH 启动 lceda-pro 必须清环境变量**：`cmd /c "set ELECTRON_RUN_AS_NODE=&& set NODE_OPTIONS=&& start /d B:\lceda-pro lceda-pro.exe"`；否则 Electron 以 Node 模式秒退（无窗口、无日志）。
- 调用：`POST http://127.0.0.1:49620/execute`，body `{code}`，code 是 async 函数体，必须 `return`；控制台不采集，全部靠返回值。
- 每次执行前先校验文档：`eda.dmt_SelectControl.getCurrentDocumentInfo()`，`documentType`：3=PCB、1=原理图页；PCB API 在非 PCB 文档下会报 `Cannot read properties of null`。

## 1. 流程（标准顺序，不可跳步）
1) 摆放元器件 → 2) 布线 → 3) 调整 → 4) DRC → 5) 铺铜 GND → 6) 再 DRC。

### 1.1 摆放（最重要）
- 先定板框尺寸，再按功能分区：连接器贴边（USB 开口朝外）、电源区（USB→输入电容→LDO→输出电容）一组、去耦电容贴电源脚（≤2-3mm）、EN/BOOT 的 RC 与按键贴对应引脚、LED+限流电阻成对、排针在边缘对齐。
- 间距：0603 之间本体间隙 ≥ 0.8-1.3mm（50 mil 起）；模块/QFP 边到小件 ≥ 50 mil；两个按键/连接器之间 ≥ 60 mil；元件离板边 ≥ 40 mil。
- 统一方向：所有 0603/0805 同向（0°），极性件方向一致便于焊接。
- 重叠判定：用 pad bbox + 每类封装本体外扩（0603 x=10/y=15 mil；SOT-223 x=26/y=0；模块 x=26/y=51；排针 x=20/y=50；按键 x=25/y=25；micro-USB x=25/y=15），两两检查 + 板内检查。
- 生成坐标后**先跑重叠/间距脚本**再继续，避免返工。

### 1.2 布线
- 线宽：信号 6 mil，电源 12 mil，GND 用铺铜不走线；DCR 默认最小间距 6 mil（rule copperThickness1oz/Safe Spacing）。
- 过孔：信号 12/24 mil，电源/GND 16/32 mil；孔到孔 ≥11.8 mil，线到孔 ≥6.9 mil，过孔不要压 THT 焊盘孔。
- **只用 45° 拐角**：八方向 A*（对角步进只在两正交邻格都空时允许）。
- 0.5mm 间距连接器（USB-C 16P 等）无法从焊盘间穿线，必须从焊盘长边垂直引出再散开；同一差分对（D+/D-）并行、等长、尽量同层少过孔。
- 不允许用 EDA 自带「自动布线」：3.2.166 半离线 `eda.pcb_Document.autoRouting()` 直接返回 success:false（不可用）；也不要按用户要求使用自动布线功能。用 Python 生成线段/过孔坐标 + API 创建。
- 布线器核心数据结构（踩坑）：必须用**位掩码占位**模型，不能单一 netName 覆盖：
  - `pad_margin[layer][cell]`（bitmask：所有焊盘按 net 的间距禁区，半径=间距+线半宽），
  - `pad_owner[layer][cell]`（焊盘铜皮内归属，仅本 net 可进），
  - `trace_mask[layer][cell]`（已布铜皮 bitmask）。
  - `blocked = owner==net ? False : (owner!=None or margin&~bit or trace&~bit)`。
- 焊盘朝向：`getAllPinsByPrimitiveId` 返回 x/y/rotation；`pad` 形状是 `[RECT,w,h,round]`，**旋转要按 pad.rotation 交换 w/h**（模块 0.8mm 引脚是 33.5x21.7 且 rot0；micro-USB 是 15.7x51.2 rot90）。THT 焊盘 `hole=['ROUND',dia]` 或 `['SLOT',w,h]`（单位 mil）。
- 关键顺序：先手布线宽敏感/位置敏感网络（USB 差分对、电源主干），再让布线器跑其余网；铺铜负责 GND，不布 GND 线（SMD GND 焊盘用 via-in-pad 或额外小过孔接地铺铜）。

### 1.3 DRC
- `eda.pcb_Drc.check(false, false, true)` 返回层级数组，遍历 `node.list`，收集带 `errorType` 的项：`Clearance Error`（obj1/obj2/explanation.errData.minDistance/clearance）、`Connection Error`（net+obj1.suffix）、`Netlist Error`。
- 单位坑：错误里 `pos`、`minDistance`、`clearance` 的量级是 **10 mil 单位**（clearance≈0.59843 ↔ 6 mil），别按 mm 解读。
- 修复套路：先看 obj1/obj2 的 primitiveId，再用 `pcb_PrimitiveLine.get`/`pcb_PrimitiveVia.get` 取真实坐标判断；常见原因：焊盘禁区别被同 net 焊盘覆盖（用 owner/margin 分离）、过孔尺寸过大、45° 斜线贴焊盘角、槽孔（USB 外壳 SLOT）需额外间距、同网络 GND 焊盘在模块中间只能靠过孔+铺铜。

### 1.4 GND 铺铜（必须做，最易踩坑）
- **MathPolygon 的 'R' 矩形模式 y 轴是反的**：`createPolygon(['R',x,y,w,h,rot,r])` 画出来的板框/铜皮会跑到板外（表现为铺铜"重建成功"但填充为空、DRC 仍报 GND 未连接）。正解：用显式闭合折线 `[x0,y0,'L',x1,y0,x1,y1,x0,y1,x0,y0]`。
- 创建：`pcb_PrimitivePour.create(net='GND', layer, polygon, 'solid', false, name, priority, width, false)`，顶层/底层各一块；随后 `await pour.rebuildCopperRegion()`；`pcb_PrimitivePoured.getAllPrimitiveId().length` 应为 2。
- 也可靠 UI：工具→铺铜器管理→重建所有（对话框按钮坐标要按区域截图精确点，容易点空）。
- 铺铜后重跑 DRC：若个别 SMD GND 焊盘仍悬空（被周围焊盘/走线隔离），在该焊盘内加 via-in-pad（小过孔 12/24）再重建铺铜。
- 铺铜重建会按间距避让所有走线/过孔，所以先完成布线再做铜皮。

## 2. 可复用脚本（本项目）
- `B:\dsh office\eda\router2.py`：45° 八方向布线器 + 手工关键网络 + GND via pass；输入 `pads_full.json`，输出 `routes.json`。
- `B:\dsh office\eda\gap_check.py` / `overlap_check2.py`：元件本体间距/重叠检查。
- 常用取数：`pcb_PrimitiveComponent.getAllPrimitiveId` → 逐个 `get` 拿 designator/x/y/rotation；`getAllPinsByPrimitiveId` 拿焊盘；`pcb_PrimitivePad.get` 拿 shape/hole/layer。
- 批量创建：遍历 routes.json 调 `pcb_PrimitiveLine.create(net, layer, x1,y1,x2,y2, w, false)` / `pcb_PrimitiveVia.create(net, x,y,hole,dia, undefined, null, null, false)`；170 个图元约 20-40s。

## 3. 验收清单
- 元件无重叠、距板边≥40mil、成对器件对齐、连接器贴边。
- 全部网络连通（DRC 无 Connection Error），无 Clearance Error。
- 顶层/底层 GND 铜皮已填充（poured=2），GND 全部焊盘连通。
- 仅剩 `Netlist Error`（原理图未同步）= 已知可接受项；要彻底消除必须把原理图画成与 PCB 一致（用 netflag/netport 按网标连接，再 importChanges 反向核对）。