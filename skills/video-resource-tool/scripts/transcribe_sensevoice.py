#!/usr/bin/env python3
"""Offline SenseVoice transcripts. Timestamps describe chunks, not word boundaries."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave

RATE = 16000
TAG = re.compile(r"<\|([^|<>]+)\|>")


def resolve_model_dir(cli_value):
    for value in (cli_value, os.getenv("SENSEVOICE_MODEL_DIR"), "~/models/sensevoice"):
        raw = (value or "").strip().strip('"').strip("'")
        if raw:
            folder = Path(raw).expanduser()
            if all((folder / name).is_file() for name in ("model.int8.onnx", "tokens.txt")):
                return folder
    raise SystemExit("Missing model.int8.onnx or tokens.txt. Set --model-dir or "
                     "SENSEVOICE_MODEL_DIR, or place both in ~/models/sensevoice.")


def timestamp(seconds):
    minutes, ms = divmod(round(seconds * 1000), 60000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{ms // 1000:02},{ms % 1000:03}"


def transcribe(rec, wav, chunk_seconds):
    import numpy as np

    rows, events = [], []
    with wave.open(str(wav), "rb") as audio:
        while frames := audio.readframes(chunk_seconds * RATE):
            stop = audio.tell()
            span = {"start": (stop - len(frames) // 2) / RATE, "end": stop / RATE}
            samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768
            event = lang = text = ""
            # Very short tails can be too small for feature extraction.
            if len(samples) >= RATE // 10 and samples.any():
                stream = rec.create_stream()
                stream.accept_waveform(RATE, samples)
                rec.decode_stream(stream)
                result = stream.result
                event = TAG.sub(r"\1", getattr(result, "event", "") or "").strip()
                lang = TAG.sub(r"\1", getattr(result, "lang", "") or "").strip()
                text = " ".join(TAG.sub("", result.text or "").split())
            events.append({**span, "event": event or None, "lang": lang or None})
            if event and event.casefold() != "speech":
                continue
            if lang.casefold() == "nospeech" or not any(c.isalnum() for c in text):
                continue
            rows.append({**span, "text": text})
            print(f"[{timestamp(span['start'])}] {text}", flush=True)
    return rows, events


def outputs(rows, events):
    txt, srt = [], []
    for i, row in enumerate(rows, 1):
        start, end, text = row["start"], row["end"], row["text"]
        minutes, secs = divmod(int(start), 60)
        txt.append(f"[{minutes:02}:{secs:02}] {text}\n")
        srt.append(f"{i}\n{timestamp(start)} --> {timestamp(end)}\n{text}\n\n")
    return {
        "transcript.json": json.dumps(rows, ensure_ascii=False, indent=2),
        "speech_events.json": json.dumps(events, ensure_ascii=False, indent=2),
        "transcript.srt": "".join(srt),
        "transcript.txt": "".join(txt),
    }


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--chunk-seconds", type=int, default=15)
    parser.add_argument("--threads", type=int, default=os.getenv("SENSE_THREADS", "2"))
    parser.add_argument("--language", choices=("auto", "zh", "en", "ja", "ko", "yue"), default="auto")
    parser.add_argument("--model-dir", help="Folder with model.int8.onnx and tokens.txt")
    args = parser.parse_args()
    if args.chunk_seconds < 1 or args.threads < 1:
        parser.error("--chunk-seconds and --threads must be positive")
    source = args.input.expanduser().resolve()
    if not source.is_file():
        parser.error(f"Input not found: {source}")
    out = args.out_dir.expanduser().resolve()
    models = resolve_model_dir(args.model_dir)
    try:
        import sherpa_onnx
        import numpy
    except ImportError as exc:
        raise SystemExit(f"{exc}. Install sherpa-onnx and numpy.") from exc
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix=".sensevoice-") as tmp:
        wav = Path(tmp) / "audio.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(source),
                        "-map", "0:a:0", "-ac", "1", "-ar", str(RATE),
                        "-c:a", "pcm_s16le", str(wav)], check=True)
        rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(models / "model.int8.onnx"), tokens=str(models / "tokens.txt"),
            num_threads=args.threads, use_itn=True, language=args.language, debug=False)
        rows, events = transcribe(rec, wav, args.chunk_seconds)
        files = outputs(rows, events)
        for name, data in files.items():
            dest = out / name
            if dest.exists() and dest.samefile(source):
                parser.error(f"Refusing to overwrite input: {dest}")
            (Path(tmp) / name).write_text(data, encoding="utf-8")
        for name in files:
            (Path(tmp) / name).replace(out / name)
    print(f"Saved {len(rows)} speech segments from {len(events)} chunks to {out}")


if __name__ == "__main__":
    main()
