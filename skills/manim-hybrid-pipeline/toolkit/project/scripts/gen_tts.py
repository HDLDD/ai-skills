# -*- coding: utf-8 -*-
"""逐段 TTS:旁白 mp3 + 词级时间戳 → 句级 SRT + timing/sXX.json(场景时间轴契约)。
voice 取段级字段,缺省用 scenes.json 顶层 voice。"""
import asyncio
import json
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
PUNCT = set(" ,,。!?!?;;、::…——")


def ts(t):
    ms = round(t * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


async def tts_segment(seg, default_voice):
    text = "".join(seg["sentences"])
    comm = edge_tts.Communicate(text, seg.get("voice", default_voice),
                                boundary="WordBoundary")  # 词级时间戳,offset 单位 100ns
    audio = bytearray()
    words = []
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            words.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
    assert words, f"{seg['id']}: 未拿到词级时间戳"
    return bytes(audio), words


def sentence_cues(sentences, words):
    cues, starts, wi = [], [], 0
    for sent in sentences:
        need = len([c for c in sent if c not in PUNCT])
        start = end = None
        got = 0
        while wi < len(words) and got < need:
            st, du, tx = words[wi]
            if start is None:
                start = st
            end = st + du
            got += len(tx.replace(" ", ""))
            wi += 1
        starts.append(start)
        cues.append((start, end, sent))
    return cues, starts


async def main():
    cfg = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))
    for sub in ("voice", "srt", "timing"):
        (ASSETS / sub).mkdir(parents=True, exist_ok=True)
    for seg in cfg["segments"]:
        audio, words = await tts_segment(seg, cfg.get("voice"))
        (ASSETS / "voice" / f"{seg['id']}.mp3").write_bytes(audio)
        cues, starts = sentence_cues(seg["sentences"], words)
        for a, b_, txt in cues:
            if len(txt) > 70:
                print(f"[CUE-WARN] {seg['id']} 单条字幕 {len(txt)} 字 >70,"
                      "可能超过 2 行、越入内容区,请拆句")
        srt = "".join(f"{i + 1}\n{ts(a)} --> {ts(b_)}\n{t}\n\n"
                      for i, (a, b_, t) in enumerate(cues))
        (ASSETS / "srt" / f"{seg['id']}.srt").write_text(srt, encoding="utf-8")
        narr_dur = words[-1][0] + words[-1][1]
        lead, tail = seg["lead"], seg["tail"]
        timing = {"id": seg["id"], "kind": seg["kind"], "lead": lead,
                  "tail": tail, "narr_dur": round(narr_dur, 3),
                  "total": round(lead + narr_dur + tail, 3),
                  "s": [round(t + lead, 3) for t in starts]}
        (ASSETS / "timing" / f"{seg['id']}.json").write_text(
            json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{seg['id']}: narr={narr_dur:.2f}s total={timing['total']}s "
              f"beats={timing['s']}")


if __name__ == "__main__":
    asyncio.run(main())
