# -*- coding: utf-8 -*-
"""合成硬门:自读 audit_report.json,PASS 才执行。
段落 concat → 旁白混音(loudnorm,默认 -14 LUFS)+ 48k → 烧字幕(偏移=段偏移+lead)
→ out/<cfg.output>。"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "out"


def probe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, cwd=ROOT)
    return float(json.loads(r.stdout)["format"]["duration"])


def shift_srt(segments, offsets):
    """各段 srt 平移到全局时间轴合并:段偏移 + 段内 lead(旁白在段内延迟 lead 才响)。"""
    out = []
    for seg in segments:
        sid = seg["id"]
        text = (ASSETS / "srt" / f"{sid}.srt").read_text(encoding="utf-8")
        off = offsets[sid] + seg["lead"]

        def rep(m):
            t = (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
                 + int(m[4]) / 1000 + off)
            h = int(t // 3600)
            mn = int(t % 3600 // 60)
            s = int(t % 60)
            ms = round((t - int(t)) * 1000)
            return f"{h:02d}:{mn:02d}:{s:02d},{ms:03d}"

        out.append(re.sub(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})", rep, text).strip())
    blocks = "\n\n".join(out).split("\n\n")
    final = []
    for i, blk in enumerate(blocks):
        lines = blk.split("\n")
        final.append(f"{i + 1}\n" + "\n".join(lines[1:]))
    return "\n".join(final) + "\n"


def run(cmd, **kw):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print((r.stderr or "")[-3000:], file=sys.stderr)
        sys.exit("ffmpeg failed: " + " ".join(map(str, cmd[:6])))
    return r


def main():
    gate = json.loads((OUT / "audit_report.json").read_text(encoding="utf-8"))
    if not gate.get("PASS"):
        sys.exit("compose 拒绝执行:audit_report.json PASS != true")
    cfg = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    ln = cfg.get("loudnorm", {"I": -14, "TP": -1.5, "LRA": 11})
    out_name = cfg.get("output", "final_1080p.mp4")
    font = cfg.get("subtitle_font", "Microsoft YaHei")
    segs = cfg["segments"]
    seg_files = [OUT / "seg" / f"{s['id']}.mp4" for s in segs]
    offsets, acc = {}, 0.0
    for f, s in zip(seg_files, segs):
        offsets[s["id"]] = acc
        acc += probe_dur(f)
    total = acc

    # 1) 视频 concat(统一重编码)。三分区:manim 段挂常驻标题(0-110px)+ 分区线
    n = len(seg_files)
    FONTFILE = r"C\:/Windows/Fonts/msyh.ttc"
    ep_title = cfg.get("episode_title", "")
    pre = []
    for i, s in enumerate(segs):
        # 顶栏所有段常驻:左上=集标题(琥珀);内容标题(白)仅讲解段
        bar = (f"drawtext=fontfile='{FONTFILE}':text='{ep_title}':"
               "fontsize=34:fontcolor=0xF5A623:x=60:y=24,"
               "drawbox=x=0:y=106:w=iw:h=2:color=white@0.18:t=fill,"
               "drawbox=x=0:y=944:w=iw:h=2:color=white@0.12:t=fill")
        if s["kind"] == "manim":
            bar += (f",drawtext=fontfile='{FONTFILE}':text='{s.get('title', '')}':"
                    "fontsize=38:fontcolor=white:x=w-text_w-60:y=22")
        pre.append(f"[{i}:v]{bar}[v{i}]")
    run(["ffmpeg", "-y", "-v", "error",
         *sum([["-i", str(f)] for f in seg_files], []),
         "-filter_complex",
         f"{ ';'.join(pre) };"
         f"{ ''.join(f'[v{i}]' for i in range(n)) }concat=n={n}:v=1:a=0,"
         "format=yuv420p,fps=30[v]",
         "-map", "[v]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         str(OUT / "video_concat.mp4")])

    # 2) 旁白混音:各段延迟到全局偏移 → loudnorm → 48k
    voices = [ASSETS / "voice" / f"{s['id']}.mp3" for s in segs]
    a_in = sum([["-i", str(f)] for f in voices], [])
    chains = "".join(f"[{i}:a]adelay={int(offsets[s['id']] * 1000)}:all=1[a{i}];"
                     for i, s in enumerate(segs))
    mix = "".join(f"[a{i}]" for i in range(n))
    run(["ffmpeg", "-y", "-v", "error", *a_in, "-filter_complex",
         chains + f"{mix}amix=inputs={n}:normalize=0,"
         f"loudnorm=I={ln['I']}:TP={ln['TP']}:LRA={ln['LRA']},"
         "aresample=48000[a]",
         "-map", "[a]", "-c:a", "aac", "-b:a", "192k",
         str(OUT / "audio.m4a")])

    # 3) 字幕合并 + 烧录 + 封装
    srt = shift_srt(segs, offsets)
    (ASSETS / "captions_final.srt").write_text(srt, encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error",
         "-i", str(OUT / "video_concat.mp4"), "-i", str(OUT / "audio.m4a"),
         "-vf", (f"subtitles=assets/captions_final.srt:"
                 f"force_style='FontName={font},FontSize=13,Outline=1,MarginV=10'"),
         "-map", "0:v", "-map", "1:a", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         str(OUT / out_name)])

    dur = probe_dur(OUT / out_name)
    print(f"total planned={total:.3f}s final={dur:.3f}s → {out_name}")
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(OUT / out_name),
                        "-filter_complex", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, cwd=ROOT)
    sums = re.findall(r"I:\s*(-?\d+\.?\d*) LUFS", e.stderr or "")
    if sums:
        print(f"integrated loudness ≈ {sums[-1]} LUFS")


if __name__ == "__main__":
    main()
