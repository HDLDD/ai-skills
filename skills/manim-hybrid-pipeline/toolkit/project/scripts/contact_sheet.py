# -*- coding: utf-8 -*-
"""一张图目检:每段 88% 帧拼 contact sheet + 打印 4 条定向清单。
人工注意力只花在这一张图、四条清单上。"""
import json
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
CHECKLIST = """
目检清单(只看这张图,逐格过):
  [1] 遮挡:公式/文字 与 图形/stems 是否压叠(盯每格文字的底边)
  [2] 字幕带:字幕(一到两行)是否压到图形(字幕带约从 890px 起,两行时)
  [3] 卡片段(第 1 格):有无方框 tofu、标题与字幕是否重叠
  [4] 贴边:各格右缘/顶缘有无元素被裁切
"""


def main():
    cfg = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    out_name = cfg.get("output", "final_1080p.mp4")
    offs, acc = {}, 0.0
    for s in cfg["segments"]:
        d = float(json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", str(OUT / "seg" / f"{s['id']}.mp4")],
            capture_output=True, text=True).stdout)["format"]["duration"])
        offs[s["id"]] = (acc, d)
        acc += d
    tiles = []
    for s in cfg["segments"]:
        o, d = offs[s["id"]]
        t = o + d * 0.88
        f = OUT / "audit_frames" / f"g_{s['id']}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i",
                        str(OUT / out_name), "-frames:v", "1", "-y", str(f)],
                       check=True)
        tiles.append(Image.open(f).resize((640, 360)))
    cols = 3 if len(tiles) > 3 else len(tiles)
    rows = (len(tiles) + cols - 1) // cols
    grid = Image.new("RGB", (640 * cols, 360 * rows))
    for i, tile in enumerate(tiles):
        grid.paste(tile, ((i % cols) * 640, (i // cols) * 360))
    grid.save(OUT / "contact_sheet.png")
    print(f"contact sheet → out/contact_sheet.png(总时长 {acc:.1f}s)")
    print(CHECKLIST)


if __name__ == "__main__":
    main()
