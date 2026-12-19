# -*- coding: utf-8 -*-
"""脚手架:把 toolkit/project 模板复制成新工程(拒绝覆盖已有目录)。
用法: python scaffold.py "A:/making video/<新工程名>" """
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "project"


def main():
    if len(sys.argv) < 2:
        sys.exit("用法: python scaffold.py <新工程目录>")
    dst = Path(sys.argv[1])
    if dst.exists() and any(dst.iterdir()):
        sys.exit(f"拒绝覆盖非空目录:{dst}")
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SRC, dst, dirs_exist_ok=True)
    print(f"工程已创建:{dst}")
    print("""下一步:
  1) 先写 教案.md(教案先行,旁白/节拍全部来自教案)
  2) 填 scenes.json(旁白句子/voice/manim_module/output)与 cards.json(卡片文案)
  3) 写 manim_src/scenes.py:from manim_hybrid import *,场景继承 HybridScene
  4) 用 setup_env.py 输出的 venv python 依次跑:
     cards/make_cards.py → scripts/gen_tts.py → scripts/render_all.py
     → scripts/audit_all.py → scripts/compose_all.py → scripts/contact_sheet.py""")
    print("方法/契约/坑清单:见 skill 的 SKILL.md")


if __name__ == "__main__":
    main()
