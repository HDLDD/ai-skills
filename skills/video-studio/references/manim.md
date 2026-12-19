# Manim 引擎速查（本机）

权威流程走 `/manim-composer`（分镜）+ `manimce-best-practices`（写场景）。本文件只补本机事实与实测坑。

## 环境（已验证，勿重装）

- venv：`A:\making video\manim-hybrid-spike\.venv\Scripts\python.exe`（Manim CE 0.22.1，cairo CPU 渲染）
- 备用：`D:\skill-sources\manim-venv311`（同版本）
- LaTeX：TinyTeX 在 `C:\Users\31037\AppData\Roaming\TinyTeX`，venv 的 `sitecustomize.py` 已把它加进 PATH——MathTex 直接可用，不要另配
- 渲染命令：
  ```bash
  "$VENV/Scripts/python.exe" -m manim render -qh --fps 30 --disable_caching --media_dir media scene.py SceneName
  ```

## 实测坑（都真实返工过）

1. **最坏相位边距**：旋转链/向量链类场景，先算所有向量同向时的极值位置（如 epicycle 链 Σr 全指向左），锚点按极值留 margin，否则中途出画。傅里叶 demo 的修法：半径缩放与坐标 y 单位缩放用同一个常数（EPI_SCALE），保证水平连接线仍然水平。
2. **中文 Text**：`Text(..., font="Microsoft YaHei")` 显式指定，否则默认字体不出中文。
3. **抽帧 QA**：每个时间戳单独一次 `ffmpeg -ss T -i v.mp4 -frames:v 1 out.png`；一条命令里多个 `-ss/-i` 对而不加 `-map` 时，所有输出都映射输入 0（会抽出一堆相同帧）。或用 `../../scripts/qa-frames.sh`。
4. cairo CPU 渲染没有 GPU 加速，长片（>2min）不要用 Manim 主力制作——那是 pipeline 的地盘（见 SKILL.md 路由表）。

## 与另两引擎的接口

零件导出规范见 SKILL.md §3：纯色/透明底、30fps、无旁白、时长可裁。
