# 本工程用 Manim 混合管线制作(模板工程)

方法/契约/坑清单:skill `manim-hybrid-pipeline` 的 SKILL.md(先读)。
本 README 只记运行顺序。

```bash
VENV="<setup_env.py 输出的 venv python 目录>"
PY="$VENV/python.exe"

"$PY" cards/make_cards.py            # 卡片(缺字守卫内置)
"$PY" scripts/gen_tts.py             # 逐段 TTS+词级时间戳 → assets/timing/sXX.json
"$PY" scripts/render_all.py          # 渲染(可按段过滤);布局自检随渲染跑
"$PY" scripts/audit_all.py           # QA 门(直接跑,勿用管道截断退出码)
"$PY" scripts/compose_all.py         # 硬门:自读 audit PASS 才合成
"$PY" scripts/contact_sheet.py       # 一张图目检 + 4 条清单
```

改过布局自检逻辑后,必跑回归:
```bash
cd manim_src && "$PY" -m manim -ql --disable_caching _selftest_overlap.py SelfTestOverlap --media_dir ../media
```
预期日志出现 `LAYOUT-FAIL selftest`;若出现 LAYOUT-OK 即守卫失效。

约定:教案先行(写 scenes.json 前先有教案);Manim 层纯 LaTeX 无中文;
频谱真算不许示意;两行字幕带按 190px 预留。
