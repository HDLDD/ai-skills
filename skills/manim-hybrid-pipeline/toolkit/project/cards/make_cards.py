# -*- coding: utf-8 -*-
"""数据驱动卡片生成器(1920x1080 黑底):读 cards.json,自带缺字守卫。
守卫:卡面文字先过 GDI 字形检查,msyh 缺字形(tofu)直接报错不写卡。
注意:必须带 GGI_MARK_NONEXISTING_GLYPHS=1,否则缺字映射到 0 号字形查不出。"""
import ctypes
import json
from pathlib import Path
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1920, 1080


def glyph_missing(texts, font_name):
    gdi, user = ctypes.windll.gdi32, ctypes.windll.user32
    hdc = user.GetDC(0)
    hfont = gdi.CreateFontW(0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, font_name)
    old = gdi.SelectObject(hdc, hfont)
    gdi.GetGlyphIndicesW.argtypes = [wintypes.HDC,
                                     ctypes.POINTER(ctypes.c_ushort),
                                     ctypes.c_int,
                                     ctypes.POINTER(ctypes.c_ushort),
                                     ctypes.c_uint]
    missing = set()
    for text in texts:
        chars = [c for c in text if not c.isspace()]
        buf = (ctypes.c_ushort * len(chars))(*[ord(c) for c in chars])
        gi = (ctypes.c_ushort * len(chars))()
        gdi.GetGlyphIndicesW(hdc, buf, len(chars), gi, 1)  # 1=GGI_MARK_NONEXISTING_GLYPHS
        missing.update(c for c, g in zip(chars, gi) if g == 0xFFFF)
    gdi.SelectObject(hdc, old)
    gdi.DeleteObject(hfont)
    user.ReleaseDC(0, hdc)
    return sorted(missing)


def center(d, y, text, fnt, fill):
    box = d.textbbox((0, 0), text, font=fnt)
    d.text(((W - (box[2] - box[0])) / 2, y), text, font=fnt, fill=fill)


def main():
    cfg = json.loads((ROOT / "cards.json").read_text(encoding="utf-8"))
    colors = {k: tuple(v) for k, v in cfg["colors"].items()}
    fam = cfg["font_family"]

    all_texts = [t["text"] for c in cfg["cards"] for t in c["texts"]]
    miss = glyph_missing(all_texts, fam)
    if miss:
        raise SystemExit(f"缺字守卫:以下字符 {fam} 无字形(会渲染成 tofu):{miss}"
                         "——换字符或换字体,禁止带 tofu 出卡")

    fnt_cache = {}

    def font(path, size, bold=False):
        key = (path, size)
        if key not in fnt_cache:
            fnt_cache[key] = ImageFont.truetype(path, size)
        return fnt_cache[key]

    (ROOT / "cards").mkdir(exist_ok=True)
    for card in cfg["cards"]:
        im = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(im)
        for t in card.get("texts", []):
            path = cfg["font_bold"] if t.get("bold") else cfg["font_reg"]
            center(d, t["y"], t["text"], font(path, t["size"]),
                   colors[t.get("color", "white")])
        for r in card.get("rules", []):
            half = r["width"] / 2
            th = r.get("thickness", 4)
            d.rectangle([(W / 2 - half, r["y"]), (W / 2 + half, r["y"] + th)],
                        fill=colors[r.get("color", "amber")])
        im.save(ROOT / "cards" / card["file"])
    print(f"cards ok({len(cfg['cards'])} 张)")


if __name__ == "__main__":
    main()
