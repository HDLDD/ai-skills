#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抖音采集层：resolve / meta / manifest / acquire / status。

思路与 bilibili-obsidian-notes（现 video-course-obsidian-notes）一致：
manifest 建库骨架、acquire 幂等采集、status 看进度；平台中性的脚本
（transcribe_sensevoice / verify_course / fill_indexes / fix_course_md /
douyin_media / course_prep.cmd_manifest）一律引用兄弟 skill，不复制。

抖音与 B 站的唯一本质差别在采集：yt-dlp 直连要 cookie（Chrome 127+ DPAPI
解不开），所以 acquire 走降级链：
  A. video2text 的 yt-dlp→lux 自动链（偶尔能过）
  B. 浏览器播放后抓 DASH 地址写 media.json → douyin_media.fetch（稳）
详见 references/douyin-acquire.md。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent                      # D:\skills
VC = SKILLS / "video-course-obsidian-notes"      # 兄弟 skill（权威实现）
sys.path.insert(0, str(VC / "scripts"))
import douyin_media                              # noqa: E402
import course_prep                               # noqa: E402

V2T = Path(os.environ.get("VIDEO2TEXT_HOME", r"B:\主工作区\video2text"))


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save_json(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_resolve(a):
    res = douyin_media.resolve(a.url)
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["ok"] else 1


def cmd_meta(a):
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    entries = []
    if a.links:
        entries = load_json(a.links)
    elif a.url:
        entries = [{"url": a.url}]
    else:
        raise SystemExit("需要 --url 或 --links")
    pages = []
    for i, e in enumerate(entries, 1):
        r = douyin_media.resolve(e["url"])
        if not r["ok"]:
            raise SystemExit(f"短链解析失败：{e['url']}（检查链接是否过期）")
        pages.append({"index": i, "id": r["id"], "url": r["canonical"],
                      "part": e.get("title") or f"视频 {r['id']}",
                      "duration": e.get("duration")})
    title = a.title or (pages[0]["part"] if len(pages) == 1 else "抖音课程")
    meta = {"source": "douyin", "id": pages[0]["id"] if len(pages) == 1 else None,
            "title": title, "owner": a.author or "",
            "series_url": pages[0]["url"], "pages": pages}
    save_json(work / "meta.json", meta)
    print(f"{title}\n来源: douyin  作者: {meta['owner'] or '未知'}  条数={len(pages)}")
    for p in pages:
        print(f"  P{p['index']:>3}  {p['part']}  {p['url']}")
    print("\nNext: 写章节映射 json（单条可省略，manifest 自动生成），然后 manifest --vault <库>")
    return 0


def cmd_manifest(a):
    work = Path(a.work)
    meta = load_json(work / "meta.json")
    if a.map:
        map_path = Path(a.map)
    else:
        # 单条/未给映射：自动生成一章全包，避免单视频流程还要手写 map
        map_path = work / "map.auto.json"
        save_json(map_path, [{"chapter": "1", "topic": a.topic or "抖音转录",
                              "pages": [p["index"] for p in meta["pages"]],
                              "lesson_titles": {}}])
    ns = argparse.Namespace(work=str(work), map=str(map_path), vault=a.vault,
                            force_indexes=a.force_indexes)
    course_prep.cmd_manifest(ns)
    return 0


def _auto_audio(url, d):
    """链 A：video2text 的 yt-dlp→lux。失败返回 ''，不抛异常。"""
    try:
        sys.path.insert(0, str(V2T))
        from core.download import download_audio
        return download_audio(url, str(d)) or ""
    except Exception as e:
        print(f"  链A不可用/失败：{type(e).__name__}: {str(e)[:120]}")
        return ""


def _patch_duration(work, index, dur):
    mp = work / "meta.json"
    meta = load_json(mp)
    for p in meta["pages"]:
        if p["index"] == index:
            p["duration"] = dur
    save_json(mp, meta)
    mf = work / "manifest.json"
    if mf.exists():
        rows = load_json(mf)
        for r in rows:
            if r["part"] == index:
                r["duration_s"] = dur
                r["duration"] = course_prep.fmt(dur)
        save_json(mf, rows)


def cmd_acquire(a):
    work = Path(a.work).resolve()
    meta = load_json(work / "meta.json")
    pages = [p for p in meta["pages"] if a.page is None or p["index"] == a.page]
    pending, done, skipped = [], [], []
    for p in pages:
        idx = p["index"]
        d = work / f"e{idx:02d}"
        d.mkdir(parents=True, exist_ok=True)
        if (d / "transcript.txt").exists():
            skipped.append(idx)
            continue
        print(f"P{idx} {p['part']}")
        audio = "" if a.no_auto else _auto_audio(p["url"], d)
        if audio:
            print(f"  链A成功：{audio}")
        mj = d / "media.json"
        if not audio and mj.exists():
            m = load_json(mj)
            if m.get("audio"):
                r = douyin_media.fetch(m["audio"], str(d / "audio.m4a"))
                if r["ok"]:
                    audio = str(d / "audio.m4a")
                    print(f"  链B音频：{r['bytes']} bytes")
                else:
                    print(f"  链B音频失败（地址可能过期，重播再抓）：{r.get('err')}")
            if a.with_video and m.get("video"):
                rv = douyin_media.fetch(m["video"], str(d / "video.mp4"))
                print(f"  链B视频：{rv.get('bytes', rv.get('err'))}")
        if not audio:
            pending.append(idx)
            print("  待媒体：按 references/douyin-acquire.md 抓 DASH 地址写 media.json 后重跑 acquire")
            continue
        r = subprocess.run([sys.executable, str(VC / "scripts" / "transcribe_sensevoice.py"),
                            "--input", audio, "--out-dir", str(d),
                            "--threads", str(a.threads)], cwd=str(d))
        if r.returncode != 0 or not (d / "transcript.txt").exists():
            pending.append(idx)
            print("  转写失败，见上方日志")
            continue
        pr = douyin_media.probe(audio)
        if pr.get("ok"):
            _patch_duration(work, idx, int(pr["duration"]))
        if a.times and (d / "video.mp4").exists():
            douyin_media.frames(str(d / "video.mp4"), str(d / "frames"),
                                [t.strip() for t in a.times.split(",")], a.width)
        if (d / "video.mp4").exists():
            # 内容感知截帧（复用 video-course skill）；失败不挡采集，句末帧仍可用
            subprocess.run([sys.executable, str(VC / "scripts" / "smart_shots.py"),
                            "--video", str(d / "video.mp4"),
                            "--out", str(d / "frames" / "smart")], check=False)
        done.append(idx)
    print(f"\nacquire: done={done} skipped={skipped} pending={pending}")
    return 2 if pending else 0


def cmd_status(a):
    work = Path(a.work)
    meta = load_json(work / "meta.json")
    rows = {r["part"]: r for r in load_json(work / "manifest.json")} \
        if (work / "manifest.json").exists() else {}
    print(f"{'P':>3}  {'媒体':<4} {'音频':<4} {'转写':<4} {'笔记':<4}  标题")
    for p in meta["pages"]:
        d = work / f"e{p['index']:02d}"
        media = "Y" if (d / "media.json").exists() else "-"
        audio = "Y" if (d / "audio.m4a").exists() or list((d / "audio").glob("*")) else "-"
        tr = "Y" if (d / "transcript.txt").exists() else "-"
        note = "-"
        if a.vault and p["index"] in rows:
            lp = Path(a.vault) / rows[p["index"]]["lesson_path"]
            note = "Y" if list(lp.glob("01-*.md")) else "-"
        print(f"{p['index']:>3}  {media:<4} {audio:<4} {tr:<4} {note:<4}  {p['part']}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="抖音 → Obsidian 采集层")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("resolve", help="短链 -> 视频 ID + 规范地址")
    p.add_argument("url")

    p = sub.add_parser("meta", help="生成 meta.json（单条 --url / 多条 --links）")
    p.add_argument("--work", required=True)
    p.add_argument("--url")
    p.add_argument("--links", help="json: [{url, title?, author?, duration?}]")
    p.add_argument("--title")
    p.add_argument("--author")

    p = sub.add_parser("manifest", help="建库骨架+索引桩（复用 course_prep）")
    p.add_argument("--work", required=True)
    p.add_argument("--vault", required=True)
    p.add_argument("--map", help="章节映射 json；省略则自动生成单章")
    p.add_argument("--topic", help="自动映射的章主题")
    p.add_argument("--force-indexes", action="store_true")

    p = sub.add_parser("acquire", help="降级链下载+SenseVoice 转写（幂等）")
    p.add_argument("--work", required=True)
    p.add_argument("--page", type=int)
    p.add_argument("--threads", type=int, default=8)
    p.add_argument("--no-auto", action="store_true", help="跳过链A，直接用 media.json")
    p.add_argument("--with-video", action="store_true", help="链B同时下视频（抽帧用）")
    p.add_argument("--times", help="抽帧时间点，逗号分隔")
    p.add_argument("--width", type=int, default=1400)

    p = sub.add_parser("status", help="每页 媒体/音频/转写/笔记 进度")
    p.add_argument("--work", required=True)
    p.add_argument("--vault")

    a = ap.parse_args()
    return {"resolve": cmd_resolve, "meta": cmd_meta, "manifest": cmd_manifest,
            "acquire": cmd_acquire, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())