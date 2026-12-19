---
name: manim-hybrid-pipeline
description: 制作讲解/教学视频时,凡内容涉及公式、推导、波形、频谱、几何、函数图像、坐标动画(数学/物理/信号/电路/通信等)必须默认直接使用本管线,无需用户点名或确认(用户既定指令)。流程:教案→TTS词级时间戳→Manim公式段→四道自动防线(布局自检/缺字守卫/合成硬门/单图目检)→合成/烧字幕/-14LUFS;也用于给既有 Remotion 工程补公式段。纯版面文字、无图形动画的除外。
---

# Manim 混合管线(Manim → FFmpeg/Remotion)

把"公式推导动画"从 Remotion 弱项换成 Manim 强项,教案→TTS→时间轴资产与渲染器解耦。
**分工契约:Manim 层只做公式/几何(纯 LaTeX,无中文);中文文案/字幕/卡片全在合成层。**

## 何时用 / 何时不用

- ✅ 公式推导、波形/频谱、几何变换密集的讲解段;给既有 Remotion 工程补公式段;频谱类内容(数值 DTFT 真算)。
- ❌ 纯版面文字卡、复杂 UI 动效(用 Remotion);3D 场景(用 Blender);空镜 b-roll(用生成式视频)。

## 机器前提(本机已验证)

Python 3.11 + TinyTeX(latex/dvisvgm/standalone/preview/amsmath 全齐,**无需 MiKTeX**)+
ffmpeg full(qtrle/prores_ks/libvpx-vp9 透明通道三选)。Python 环境一条命令搞定:

```bash
python "<本skill目录>/toolkit/setup_env.py"    # 幂等:复用已有 venv 或建 ~/.manim-hybrid/venv
```

## 五步流程(新项目)

```bash
# 0. 脚手架:复制 toolkit/project 模板到新工程(拒绝覆盖已有目录)
python "<skill>/toolkit/scaffold.py" "A:/making video/<新工程名>"

# 1. 教案先行(先于一切代码):scenes.json 的旁白/句子/节拍全部来自教案
# 2. 填 scenes.json(旁白句子、voice、manim_module、output)与 cards.json(卡片文案)
# 3. 写 manim_src/scenes.py:from manim_hybrid import *,场景类继承 HybridScene
# 4. 跑链(全部用 venv python,VENV 由 setup_env.py 输出):
"$VENV/python.exe" cards/make_cards.py          # 缺字守卫内置,tofu 拒写卡
"$VENV/python.exe" scripts/gen_tts.py           # 逐段词级时间戳 → timing/sXX.json + srt
"$VENV/python.exe" scripts/render_all.py        # 场景内布局自检随渲染跑;可按段过滤
"$VENV/python.exe" scripts/audit_all.py         # 段级帧审计(直接跑,勿用管道截断退出码)
"$VENV/python.exe" scripts/compose_all.py       # 硬门:自读 audit PASS 才合成
"$VENV/python.exe" scripts/contact_sheet.py     # 一张图 + 4 条定向清单
```

非 ZCode 的 agent(有 shell 即可)直接读本文件按上述命令执行,toolkit 全为普通 Python + ffmpeg。

## 长片/剧集脚本规范(详细版,20-40 分钟/集)

3-6 分钟的短讲解按上面五步走即可;做**课程级长片**必须加三条,否则观众看到的是散装知识点:

1. **三种骨架段必配**:开场「章节关系·承上」(上一章讲了什么、留下什么问题)、
   结尾「章节关系·启下」(本章留下什么、下一章接什么)、中段「地图回扣」。
2. **段落四型,推导段 ≥40%**:概念段(是什么/为什么)、推导段(口播逐行代数动作,每段 40-70 秒)、
   例题段(完整算例)、**习题段(每集 3-5 道,题目+完整解答)**。
3. **例题/习题数字必须二次实算**——写完通读重算一遍(实测踩过:帕塞瓦尔例题 X[3] 算错、
   循环卷积 y0 算错)。教材课程错一个数就是事故。

**时长校准(小晓语速实测 250-305 汉字/分钟,含标点;规划用 280)**:
- 30 分钟 ≈ 8400 字 ≈ 50-60 段;15-20 分钟 ≈ 4500 字 ≈ 30-35 段;单段 30-60 秒(3-6 句)。
- 估算式:目标分钟 × 280 ÷ 170(字/段) ≈ 段数。
- **写完必须 TTS 实测,不许估**;低于目标 10% 以上就补段(见下节)。允许例外:与已有专题高度
  重复的集数可收在 15-20 分钟(如 FIR 窗法集,窗账表已在泄漏专题讲透)。

## 脚本生成工作流(长片别手改 JSON)

几百段旁白,直接编辑 scenes.json 改一处错一处。标准做法(参考实现
`A:\making video\dsp-course-gxq\scripts\`):

1. `write_epN_data.py`:Python 数据文件,`SEGS = [C(...), M(...), ...]`、`CARDS = [...]`,
   `main()` 写出 scenes.json/cards.json;**emit 时自动重编号** `seg["id"]=f"s{i+1:02d}"`
   (卡片同步 `card=f"s{i+1:02d}.png"`),插段不用手改编号。
2. `deepen_epN.py`:只写 `ADD = [("锚点段id", M(...)), ...]`,main() 按锚点插入(同 id 存在则替换)。
   补密度只动这个文件,不碰主文件。
3. 闭环:写基座 → TTS 实测 → 差额大就 deepen 插 8-15 段 → 再测;2-3 轮收敛(CUE-WARN 同步清零)。

**这步反复踩的 Python 坑(症状固定,照修即可)**:
- `TypeError: M() takes 5 positional arguments but 6 were given` 两种成因:
  ① `SEGS` 与 `CARDS` 之间误写 `], [`(两个列表被拼成元组)→ 必须 `]` + 空行 + `CARDS = [`;
  ② 单个 M() 内句子列表被 `"],\n       ["` 断成两列。
- `NameError: name 'card'/'T'/'C' is not defined` → 生成脚本头部缺助手,每个脚本自带
  `M/C/card/T` 四个助手。
- 改完先验语法:`python -c "import ast; ast.parse(open(p, encoding='utf-8').read())"` 再跑;
  含 LaTeX 反斜杠的替换**不要用 bash heredoc**(会被吃),用 Edit 工具或写 .py 再跑。

## 契约(不改就不许过审计)

| 项 | 契约 |
|---|---|
| 分辨率/帧率 | 1920x1080 @ **30fps**(manim 0.22 `-qh` 默认 60fps,**必须显式 `--fps 30`**) |
| 底色/音轨 | 纯黑 #000000;**无音轨**(旁白由合成层负责) |
| 语言分层 | 公式/符号=MathTex(LaTeX);**屏幕名词术语一律中文**=Text(cn() 助手,雅黑);字幕/卡片/标题=合成层。禁用英文词替代中文术语(EP1 曾用 Linearity/causal/flip 被用户指出);教材缩写(DFT/FFT/IIR/FIR)可跟在中文名后 |
| 版面 | 安全框 x±6.40 / y −2.85..3.50 单位(96/64px 顶、150px→**两行字幕留 190px**) |
| 时长 | 段长 = lead + 旁白 + tail,timing.json 契约,容差 ±0.25s |
| 响度 | 旁白 loudnorm(默认 I=-14/TP=-1.5/LRA=11)+ aresample=48000 + aac 显式 -b:a |

## 四道防线(自动、零额外渲染时长;人工只看一张图)

1. **场景内布局自检**:`finish(T, b, 组1, 组2, ...)` 对声明组做 AABB 自检——进顶部
   公式带(顶边>2.2)的组与其它组重叠深度 >0.12 单位、或越安全框 → `LAYOUT-FAIL`,
   render_all 见之即拦段。**分组规则**:同组内允许重叠(标签进面板/点在线上);
   **一个连通的框图(框+箭头+标注)= 一组**——框被箭头组包络横跨是正常构图,
   拆开声明会误报(EP1 s08 实测);回归测试 `manim_src/_selftest_overlap.py`(改自检逻辑必跑)。
2. **缺字守卫**:make_cards 用 GDI GetGlyphIndicesW(**必须带
   GGI_MARK_NONEXISTING_GLYPHS=1**,否则缺字映射到 0 号字形查不出)。
3. **合成硬门**:compose 自读 audit_report.json,PASS≠true 拒跑——审计退出码
   **永远不许用管道截断后判断**。
4. **一张图目检**:contact_sheet 出拼图 + 清单(遮挡/字幕带/tofu/贴边)。

## 坑清单(每条都真实踩过,带 why)

1. manim 0.22 `wait_until` 只收 callable;节拍用 `self.wait(d)`+`renderer.time` 校正(Beat 类已封装,漂移 0.013s)。
2. `axes.plot` 窄特征(σ<0.1rad、高振荡核)**必须显式 x_range 步长**(如 [0,2π,0.004]),默认约 200 点会混叠出假振荡。
3. 烧字幕偏移 = **段全局偏移 + 段内 lead**(旁白在段内延迟 lead 才响),漏加 lead 每段字幕抢跑 0.7-0.9s。
4. 雅黑只有 ←↑→↓,**↔⇄⇌(U+2194/21C4/21CC)是 tofu**;PIL 卡片用 ←→。
5. 带分数的 MathTex 高 ~1.05-1.2 单位,顶边 buff ≥0.55,与内容区净距 ≥0.2;公式带压 stems 曾被 88% 帧目检放过——所以有防线①。
6. 小图表用面板式:实底 Rectangle+边框+标签内置,曲线映射进面板(0dB 留 5% 头部余量),不用 Axes(轴线悬在 y_range 顶端误读)。
7. 频谱必须数值 DTFT 真算(侧瓣 −13/−31/−57 dB 由数据涌现),不许示意曲线。
8. loudnorm 后 `aresample=48000`,否则音轨 192k/96k;ebur128 校验取 **Summary 最后一个 I:**。
9. Manim 段嵌 Remotion:`<OffthreadVideo src={staticFile(...)} />` 放 `<Sequence from={round(LEAD*fps)}>`;黑底黑底相叠无缝。透明通道:manim `--transparent`(mov/qtrle)或转 prores_ks/vp9(yuva420p)。
10. `-qh` 输出在 `media/videos/<module>/1080p60/`;锁 30fps 后才是 `1080p30/`(render_all 已处理)。
11. edge-tts 词级时间戳:`Communicate(..., boundary="WordBoundary")`,offset 单位 100ns。
12. **图不许省略横轴(用户既定要求)**:所有序列/波形 stem 图必须画横轴白线(stroke 2.5)+
    轴端标注(n/k/t;工具:n_axis / ax_end_label);行会平移时,横轴要覆盖平移后的范围;
    用 Axes 的图也要加轴端标注(x/y 轴都要带箭头,base_axes 已内置)。裸 stems=返工。
13. **三分区版面(用户既定要求)**:标题区 0-110px——**双标题**:左上=集标题
    (scenes.json 顶层 `episode_title`,琥珀色),右上=内容标题(每段 `title` 字段,白色),
    compose drawtext 自动挂载,**所有段常驻(含卡片)**;内容区 110-950px——所有公式/图形限制在内,
    顶部公式 `to_edge(UP, buff=0.9)`(内容顶 ≤3.10 单位),审计安全框顶界 120px 强制;
    字幕区 ≥950px——**字幕生成区硬保证**:FontSize=13 + MarginV=10 + gen_tts 单条字幕
    ≤70 字符(CUE-WARN 守卫)→ 最多 2 行 ≈100px,整块必然在 944 线以下,数学保证而非抽帧运气。
    顶栏双标题+分区线**所有段常驻(含卡片)**,别只挂讲解段(EP1 用户抽查卡片段"没看到"的教训)。
14. **屏幕名词一律中文(用户既定)**:Manim 层标注用 `cn(text, size, color)`(Pango Text+雅黑,
    库已内置),MathTex 只放数学;禁 `\text{英文}` 当术语标签;**EP 缩写一律改"第N集"**
    (卡片/集标题/教案同步)。组合标注(cn+MathTex 横排/旁挂)整体边界要重算并**多留 0.05
    余量**——S05 加宽撞右框、S13 组合组顶 3.11 超界 0.01,都是自检拦下的实测。
15. **公式解剖配色(用户认可)**:正文公式 MathTex 多段染色,每段用它所指对象的颜色——
    输入/模拟=青、离散样本=绿、系统/算子(h、T、Σ、z)=紫、结果/强调=琥珀;公式与图形
    同色可读(h 的 stems 用紫、x 用绿)。正文不要全白。
16. **长片脚本用生成器 + after() 插段,别手改 JSON**;时长以 TTS 实测为准(规划 280 字/分钟);
    例题习题数字二次实算。详见上文「长片/剧集脚本规范」与「脚本生成工作流」。

## 完成标准

**短片**:QA 审计 9 项全 PASS → contact_sheet 四条清单逐条过 → 响度 −14 LUFS ±0.5 →
成片 + captions_final.srt + timing/ 一起交付。

**长片/剧集**另加:① 每集 TTS 实测时长落在目标档(允许 15-20 分钟例外须有理由);
② 每集至少 3 道习题含完整解答、推导段 ≥40%、「承上/启下」骨架段齐;
③ 每集的公式/例题/习题数字通读复算一遍;
④ 全课程时长表(`scripts/course_duration_table.py` 式汇总)随每集更新进教案。

参考实现:短片 `A:\making video\dsp-manim-pilot\`(4:42);长片八集
`A:\making video\dsp-course-gxq\`(EP1 成片 + EP2-EP8 脚本,286 段约 3 小时,含生成器全家)。
