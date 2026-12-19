# -*- coding: utf-8 -*-
"""渲染全部段落:Manim 场景(-qh --fps 30,场景内布局自检随渲染跑)+ 卡片(ffmpeg loop)。
输出 out/seg/sXX.mp4。可按段过滤:render_all.py s03 s05"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "media"
SEG = ROOT / "out" / "seg"


def probe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate:format=duration",
         "-of", "json", str(path)], capture_output=True, text=True, cwd=ROOT)
    d = json.loads(r.stdout)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    return {"width": st["width"], "height": st["height"],
            "fps": float(num) / float(den),
            "duration": float(d["format"]["duration"])}


def main():
    only = set(sys.argv[1:])
    cfg = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    module = cfg.get("manim_module", "scenes")
    SEG.mkdir(parents=True, exist_ok=True)
    for seg in cfg["segments"]:
        if only and seg["id"] not in only:
            continue
        T = json.loads((ROOT / "assets" / "timing" / f"{seg['id']}.json")
                       .read_text(encoding="utf-8"))
        dst = SEG / f"{seg['id']}.mp4"
        if seg["kind"] == "card":
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-loop", "1",
                 "-i", str(ROOT / "cards" / seg["card"]),
                 "-t", f"{T['total']:.3f}",
                 "-vf", "scale=1920:1080,setsar=1,format=yuv420p",
                 "-r", "30", "-c:v", "libx264", "-crf", "18",
                 "-preset", "medium", str(dst)],
                cwd=ROOT, check=True)
        else:
            cmd = [sys.executable, "-m", "manim", "-qh", "--fps", "30",
                   "--disable_caching",
                   str(ROOT / "manim_src" / f"{module}.py"), seg["cls"],
                   "--media_dir", str(MEDIA)]
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            out_all = (r.stdout or "") + (r.stderr or "")
            for line in out_all.splitlines():
                if "LAYOUT-" in line:
                    print(line)  # 版面自检结果透出
            if r.returncode != 0 or "LAYOUT-FAIL" in out_all:
                print(r.stdout[-1200:])
                print(r.stderr[-2500:], file=sys.stderr)
                sys.exit(f"{seg['id']}: manim render failed"
                         + ("(版面自检 LAYOUT-FAIL)"
                            if "LAYOUT-FAIL" in out_all else ""))
            src = MEDIA / "videos" / module / "1080p30" / f"{seg['cls']}.mp4"
            shutil.copyfile(src, dst)
        meta = probe(dst)
        ok = abs(meta["duration"] - T["total"]) <= 0.25
        print(f"{seg['id']}: {meta['width']}x{meta['height']}@{meta['fps']:.0f} "
              f"dur={meta['duration']:.3f} planned={T['total']} "
              f"{'OK' if ok else 'DRIFT!'}")


if __name__ == "__main__":
    main()
