import argparse
import html
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ["PATH"]
a = argparse.ArgumentParser()
a.add_argument("source")
a.add_argument("--browser")
a.add_argument("--audio", action="store_true")
a.add_argument("--frames", action="store_true")
a.add_argument("--all", action="store_true")
a.add_argument("--out", type=Path, default=Path("视频学习"))
args = a.parse_args()
yt = [
    "yt-dlp",
    "--ignore-config",
    "--no-progress",
    "--no-playlist",
    "--socket-timeout",
    "25",
]
if args.browser:
    yt += ["--cookies-from-browser", args.browser]


def run(*cmd):
    return subprocess.check_output(cmd, text=True)


def stamp(s):
    n = round(s * 1000)
    return f"{n // 3600000:02}:{n // 60000 % 60:02}:{n // 1000 % 60:02},{n % 1000:03}"


def transcript(file):
    if file.suffix.lower() == ".srt":
        raw = file.read_text(encoding="utf-8-sig")
        for block in re.split(r"\n\s*\n", raw.strip()):
            m = re.search(
                r"(\d+:\d+:\d+[.,]\d+)\s*-->\s*(\d+:\d+:\d+[.,]\d+).*?\n([\s\S]+)",
                block,
            )
            if m:
                yield m[1], m[2], html.unescape(re.sub("<[^>]+>", "", m[3]))
    else:
        from faster_whisper import WhisperModel

        model = Path.home() / ".local/share/bilibili-learning/model"
        if not (model / "model.bin").exists():
            model = model.with_name("tiny")
        engine = WhisperModel(str(model), device="cpu", compute_type="int8")
        import numpy as np

        pcm = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(file),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "f32le",
                "pipe:1",
            ]
        )
        audio = np.frombuffer(pcm, dtype="<f4")
        segments, _ = engine.transcribe(
            audio, vad_filter=True, beam_size=3, condition_on_previous_text=False
        )
        for s in segments:
            yield stamp(s.start), stamp(s.end), s.text


def process(info, local=None):
    url = info.get("webpage_url", args.source)
    title = info["title"]
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)

        def fetch(fmt):
            path = run(
                *yt,
                "-f",
                fmt,
                "-o",
                str(root / "media.%(ext)s"),
                "--print",
                "after_move:filepath",
                "--",
                url,
            )
            return Path(path.strip().splitlines()[-1])

        file = local
        if not file and not args.audio:
            langs = [
                x
                for x in info.get("subtitles", {})
                if x != "danmaku" and re.fullmatch("[A-Za-z0-9_-]+", x)
            ]
            for lang in sorted(
                langs, key=lambda x: ("zh" not in x, x.startswith("ai"))
            ):
                try:
                    run(
                        *yt,
                        "--skip-download",
                        "--write-subs",
                        "--sub-langs",
                        lang,
                        "-o",
                        str(root / "sub.%(ext)s"),
                        "--",
                        url,
                    )
                    f = next(root.glob("*.srt"))
                    if list(transcript(f)):
                        file = f
                        break
                    f.unlink()
                except (StopIteration, subprocess.CalledProcessError):
                    continue
        if not file:
            file = fetch("bestaudio/best")
        rows = [
            (s, e, " ".join(t.split())) for s, e, t in transcript(file) if t.strip()
        ]
        if not rows:
            raise SystemExit("没有有效文字，请检查音频或使用 --audio")
        args.out.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[/\\:\x00-\x1f]", "_", title)[:55].strip(". ") or "视频"
        dest = Path(tempfile.mkdtemp(prefix=name + "-", dir=args.out))
        info_out = {
            k: info.get(k) for k in ("title", "uploader", "duration", "chapters", "id")
        }
        info_out.update(
            url=url,
            method="字幕" if file.suffix.lower() == ".srt" else "faster-whisper",
            segments=len(rows),
        )
        (dest / "来源.json").write_text(
            json.dumps(info_out, ensure_ascii=False, indent=2)
        )
        (dest / "原始字幕.srt").write_text(
            "".join(f"{i}\n{s} --> {e}\n{t}\n\n" for i, (s, e, t) in enumerate(rows, 1))
        )
        (dest / "文字稿.txt").write_text(
            "".join(f"[{s[:-4]}] {t}\n" for s, e, t in rows)
        )
        print(dest.resolve(), flush=True)
        if args.frames and (not local or local.suffix.lower() != ".srt"):
            video = local or fetch("bestvideo[height<=1080]/best")
            images = dest / "images"
            images.mkdir()
            step = max(15, int((info.get("duration") or 0) / 60))
            run(
                "ffmpeg",
                "-loglevel",
                "error",
                "-i",
                str(video),
                "-vf",
                f"select=isnan(prev_selected_t)+gte(t-prev_selected_t\\,{step}),settb=1/1",
                "-fps_mode",
                "passthrough",
                "-enc_time_base",
                "1:1",
                "-frame_pts",
                "1",
                "-frames:v",
                "64",
                str(images / "%06d.jpg"),
            )


if not args.source.startswith(("http://", "https://")) and Path(args.source).is_file():
    f = Path(args.source).resolve()
    process({"title": f.stem, "webpage_url": str(f)}, f)
else:
    u = urlsplit(args.source)
    if u.scheme not in ("http", "https") or u.hostname not in (
        "www.bilibili.com",
        "bilibili.com",
        "m.bilibili.com",
        "b23.tv",
    ):
        a.error("需要 B 站视频链接或本地文件")
    if args.all:
        yt[yt.index("--no-playlist")] = "--yes-playlist"
    meta = json.loads(run(*yt, "-J", "--", args.source))
    for item in meta.get("entries", [meta]):
        process(item)
