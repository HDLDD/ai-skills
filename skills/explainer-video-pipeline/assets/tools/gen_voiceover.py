# -*- coding: utf-8 -*-
"""Build narration + caption timeline from src/script.json.

Engines (pick with --engine, default baidu):
  baidu   free key-less web TTS (16 kHz mono). Microsoft's Edge read-aloud
          endpoint answers 403 for mainland-China IPs, so edge-tts is out.
  piper   offline ONNX VITS, e.g. zh_CN-huayan-medium
  sherpa  offline ONNX via sherpa-onnx (matcha / vits / kokoro Chinese models)

All engines go through the same path: one sentence per synthesis (keeps
prosody natural), measure each clip with ffprobe, split subtitle chunks
inside a sentence proportionally to their character counts.

Writes public/voiceover/<id>.mp3 and src/timeline.generated.json
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, "out", "tts-tmp")
FPS = 30
LEAD_S = 0.8
TAIL_S = 1.8
MAX_CHUNK = 20

# ---- engine configuration ---------------------------------------------------
ENGINE = "baidu"
SPD = 5  # baidu speech rate 0-9; 5 ~= 4.1 chars/s, calm documentary pace
PIPER_MODEL = os.environ.get("PIPER_MODEL", "")  # <path>.onnx + <path>.onnx.json
SHERPA_DIR = os.environ.get("SHERPA_DIR", "")  # unpacked model directory
SHERPA_SPEAKER = int(os.environ.get("SHERPA_SPEAKER", "0"))
SHERPA_SPEED = float(os.environ.get("SHERPA_SPEED", "0.95"))
EDGE_VOICE = os.environ.get("EDGE_VOICE", "zh-CN-XiaoxiaoNeural")
EDGE_RATE = os.environ.get("EDGE_RATE", "-8%")
TTS_PROXY = os.environ.get("TTS_PROXY", "")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

SENT_SPLIT = re.compile(r"(?<=[。！？!?])")
MID_SPLIT = re.compile(r"(?<=[，、；：,;:])")
DROP = re.compile(r"[\s。，、；：！？,;:!?\.—·\-–]")


def chunks_of(sent):
    if len(sent) <= MAX_CHUNK:
        return [sent]
    out, buf = [], ""
    for frag in [p for p in MID_SPLIT.split(sent) if p]:
        if len(buf) + len(frag) <= MAX_CHUNK:
            buf += frag
        else:
            if buf:
                out.append(buf)
            buf = frag
    if buf:
        out.append(buf)
    return out


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _ffmpeg_to_mp3(src, dst):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", "22050",
                    "-ac", "1", "-b:a", "96k", dst], check=True)


def synth_piper(text, path):
    """Offline VITS through the piper Python API; falls back to its CLI."""
    import wave
    from piper import PiperVoice
    global _PIPER_VOICE
    try:
        _PIPER_VOICE
    except NameError:
        _PIPER_VOICE = PiperVoice.load(PIPER_MODEL)
    wav = path + ".wav"
    with wave.open(wav, "wb") as f:
        _PIPER_VOICE.synthesize(text, f)
    _ffmpeg_to_mp3(wav, path)


def synth_sherpa(text, path):
    global _SHERPA_TTS
    try:
        _SHERPA_TTS
    except NameError:
        import sherpa_onnx
        _SHERPA_TTS = sherpa_onnx.OfflineTts.from_dir(
            SHERPA_DIR, num_threads=max(1, (os.cpu_count() or 4) // 2))
    wav = path + ".wav"
    audio = _SHERPA_TTS.generate(text, SHERPA_SPEED, sid=SHERPA_SPEAKER)
    _SHERPA_TTS.write_wav(wav, audio.sample_rate, audio.samples) if hasattr(_SHERPA_TTS, "write_wav") else __import__("wave").open(wav, "wb").writeframes(
        __import__("array").array("h", [int(max(-1, min(1, v)) * 32767) for v in audio.samples]).tobytes())
    _ffmpeg_to_mp3(wav, path)


def synth_baidu(text, path):
    url = "https://fanyi.baidu.com/gettts?" + urllib.parse.urlencode(
        {"text": text, "lan": "zh", "spd": SPD})
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Referer": "https://fanyi.baidu.com/"})
    with urllib.request.urlopen(req, timeout=25) as r:
        body = r.read()
    if len(body) < 1500:
        raise RuntimeError("short body %d" % len(body))
    open(path, "wb").write(body)
    time.sleep(0.45)  # the endpoint rate-limits bursts with 503


def synth_edge(text, path):
    """Microsoft Edge read-aloud (zh-CN-XiaoxiaoNeural). Needs a non-mainland
    egress: the endpoint answers 403 for CN IPs. Set HTTPS_PROXY / pass --proxy."""
    import asyncio
    import edge_tts
    proxy = TTS_PROXY or os.environ.get("TTS_PROXY") or os.environ.get("HTTPS_PROXY") or None

    async def run():
        comm = edge_tts.Communicate(text, EDGE_VOICE, rate=EDGE_RATE, proxy=proxy)
        buf = bytearray()
        async for ch in comm.stream():
            if ch["type"] == "audio":
                buf.extend(ch["data"])
        if len(buf) < 1500:
            raise RuntimeError("edge-tts returned %d bytes" % len(buf))
        open(path, "wb").write(bytes(buf))

    asyncio.run(run())


SYNTH = {"baidu": synth_baidu, "piper": synth_piper, "sherpa": synth_sherpa, "edge": synth_edge}


def fetch_sentence(text, idx):
    """Synthesize one sentence, backing off on transient failures."""
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, f"sent-{idx:04d}.mp3")
    last = None
    for attempt in range(6):
        try:
            SYNTH[ENGINE](text, path)
            return path
        except Exception as e:
            last = e
            time.sleep(0.6 + 1.4 * attempt)
    raise RuntimeError("TTS failed for %r -> %s" % (text[:24], last))


def build_scene(scene, counter):
    """Returns (audio_path, duration, scene-local caption chunks)."""
    sentences = [s for s in SENT_SPLIT.split(scene["narration"]) if s.strip()]
    files, caps, offset = [], [], 0.0

    for sent in sentences:
        path = fetch_sentence(sent, counter[0])
        counter[0] += 1
        dur = probe_duration(path)
        files.append((path, sent))

        chunks = chunks_of(sent)
        weights = [max(1, len(DROP.sub("", c))) for c in chunks]
        total_w = float(sum(weights))
        w0, w1 = 0.10, max(0.35, dur - 0.30)  # trim clip lead/tail silence
        acc = 0.0
        for c, w in zip(chunks, weights):
            st = w0 + (acc / total_w) * (w1 - w0)
            acc += w
            en = w0 + (acc / total_w) * (w1 - w0)
            caps.append({"text": c,
                         "start": round(offset + st, 3),
                         "end": round(offset + en, 3)})
        offset += dur

    for i in range(len(caps) - 1):
        caps[i]["end"] = min(caps[i]["end"], caps[i + 1]["start"])

    out_dir = os.path.join(ROOT, "public", "voiceover")
    os.makedirs(out_dir, exist_ok=True)
    mp3 = os.path.join(out_dir, scene["id"] + ".mp3")
    lst = os.path.join(TMP, scene["id"] + ".txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p, _ in files:
            f.write("file '%s'\n" % p.replace("\\", "/"))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", mp3], check=True)

    return mp3, offset, caps


def main():
    scenes = json.load(open(os.path.join(ROOT, "src", "script.json"),
                            encoding="utf-8"))["scenes"]
    results, counter = [], [0]
    for sc in scenes:
        mp3, dur, caps = build_scene(sc, counter)
        real = probe_duration(mp3)
        if abs(real - dur) > 0.25:
            print("  note: %s concat %.2fs vs summed %.2fs" % (sc["id"], real, dur))
            dur = real
        results.append({"id": sc["id"], "audio": "voiceover/%s.mp3" % sc["id"],
                        "audioDuration": round(dur, 3), "lead": LEAD_S,
                        "tail": TAIL_S, "captions": caps})
        n_sent = len([x for x in SENT_SPLIT.split(sc["narration"]) if x.strip()])
        print("%-14s %6.1fs  %2d sentences  %2d chunks"
              % (sc["id"], dur, n_sent, len(caps)), flush=True)

    out = os.path.join(ROOT, "src", "timeline.generated.json")
    json.dump({"fps": FPS, "scenes": results},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    total = sum(r["lead"] + r["audioDuration"] + r["tail"] for r in results)
    print("\nnarration+gaps: %.1fs = %.2f min -> %s" % (total, total / 60, out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=sorted(SYNTH), default="baidu")
    ap.add_argument("--voice", default="", help="edge voice, e.g. zh-CN-XiaoxiaoNeural")
    ap.add_argument("--proxy", default="", help="http proxy for edge, e.g. http://127.0.0.1:7897")
    ap.add_argument("--model", default="", help="piper .onnx path, or sherpa model dir")
    ap.add_argument("--speaker", type=int, default=SHERPA_SPEAKER)
    ap.add_argument("--speed", type=float, default=SHERPA_SPEED)
    ap.add_argument("--only", default="", help="just this scene id (smoke test)")
    a = ap.parse_args()
    global_engine = a.engine
    ENGINE = a.engine
    globals()["ENGINE"] = a.engine
    if a.model:
        if a.engine == "piper":
            globals()["PIPER_MODEL"] = a.model
        else:
            globals()["SHERPA_DIR"] = a.model
    globals()["SHERPA_SPEAKER"] = a.speaker
    globals()["SHERPA_SPEED"] = a.speed
    if a.voice:
        globals()["EDGE_VOICE"] = a.voice
    if a.proxy:
        globals()["TTS_PROXY"] = a.proxy
    if a.only:
        scenes = json.load(open(os.path.join(ROOT, "src", "script.json"), encoding="utf-8"))["scenes"]
        sc = [x for x in scenes if x["id"] == a.only]
        if not sc:
            sys.exit("no such scene id")
        mp3, dur, caps = build_scene(sc[0], [0])
        real = probe_duration(mp3)
        if abs(real - dur) > 0.25:
            print("  note: %s concat %.2fs vs summed %.2fs" % (sc[0]["id"], real, dur))
            dur = real
        entry = {"id": sc[0]["id"], "audio": "voiceover/%s.mp3" % sc[0]["id"],
                 "audioDuration": round(dur, 3), "lead": LEAD_S, "tail": TAIL_S,
                 "captions": caps}
        out = os.path.join(ROOT, "src", "timeline.generated.json")
        book = json.load(open(out, encoding="utf-8"))
        book["fps"] = FPS
        book["scenes"] = [entry if s["id"] == entry["id"] else s for s in book["scenes"]]
        json.dump(book, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("%s: %.1fs, %d chunks -> %s (timeline patched)"
              % (a.only, dur, len(caps), mp3))
    else:
        main()
