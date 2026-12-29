"""Local Apple Silicon transcription and visual subtitle alignment."""

import json
import re
import subprocess
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

HOME = Path.home() / ".local/share/bilibili-learning"
DOMAINS = {
    "消息队列|Kafka|RabbitMQ|RocketMQ": "消息队列 Kafka RocketMQ RabbitMQ Pulsar ActiveMQ Broker Producer Consumer Topic Partition Offset ACK 幂等性 原子性 事务消息 JMS AMQP RPC TCC 2PC Exactly Once",
    "Redis|缓存": "Redis RDB AOF 缓存穿透 哨兵 主从复制 持久化",
    "MySQL|数据库": "MySQL InnoDB SQL MVCC 索引 事务隔离级别",
    "JVM|Java": "Java JVM GC 垃圾回收 类加载器 堆内存",
}


def terms(title, extra=""):
    words = extra.replace("，", " ").replace(",", " ").split()
    for pattern, value in DOMAINS.items():
        if re.search(pattern, title, re.IGNORECASE):
            words.extend(value.split())
    return list(dict.fromkeys(words))[:55]


def recognize(audio, words, dest):
    import mlx.core as mx
    import mlx_whisper

    model = HOME / "turbo"
    if not (model / "weights.npz").exists():
        raise SystemExit("缺少 MLX Turbo 权重，请按 README 安装或用 --mode fast")
    prompt = "以下为简体中文讲解。" + (
        "术语包括：" + "、".join(words) + "。" if words else ""
    )
    print(mx.default_device(), model, flush=True)
    result = mlx_whisper.transcribe(
        str(audio),
        path_or_hf_repo=str(model),
        language="zh",
        initial_prompt=prompt,
        condition_on_previous_text=False,
        temperature=(0.0, 0.2),
        verbose=False,
    )
    rows = [
        (float(s["start"]), float(s["end"]), s["text"].strip())
        for s in result["segments"]
        if s["text"].strip() and s["end"] > s["start"]
    ]
    if not rows:
        raise ValueError("未识别到有效语音")
    (dest / "ASR.json").write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def vision(video, words, dest, band):
    y, h = map(float, band.split(","))
    if not (0 <= y < 1 and 0 < h <= 1 - y):
        raise ValueError("字幕区域格式为 顶部比例,高度比例")
    with tempfile.TemporaryDirectory() as d:
        filt = f"fps=2,scale=1280:-2,crop=iw:ih*{h}:0:ih*{y},mpdecimate=hi=4000:lo=800:frac=0.04"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(video),
                "-vf",
                filt,
                "-fps_mode",
                "passthrough",
                "-enc_time_base",
                "1:2",
                "-frame_pts",
                "1",
                d + "/%06d.png",
            ],
            check=True,
        )
        with (dest / "OCR.tsv").open("w") as out:
            subprocess.run(
                ["swift", str(Path(__file__).with_name("ocr.swift")), d, *words],
                stdout=out,
                check=True,
            )


def norm(s):
    return re.sub(r"[\W_]+", "", s.lower())


def stamp(n):
    ms = round(n * 1000)
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def align(dest, rows, words):
    from opencc import OpenCC

    cc = OpenCC("t2s")
    mq = "Kafka" in words

    def clean(text):
        text = cc.convert(text).strip()
        if mq:
            for pattern, value in [
                ("卡[夫福]卡|kafka", "Kafka"),
                ("rocket ?mq", "RocketMQ"),
                ("rabbit ?mq", "RabbitMQ"),
                ("消息[对兑堆][列裂炼练链]", "消息队列"),
                ("[密幂]等([性机制设计])", r"幂等\1"),
                ("事物消息", "事务消息"),
                ("本地事物", "本地事务"),
                ("消息的原则性", "消息的原子性"),
            ]:
                text = re.sub(pattern, value, text, flags=re.IGNORECASE)
        return text

    ocr = []
    if (dest / "OCR.tsv").exists():
        for line in (dest / "OCR.tsv").read_text().splitlines():
            tick, _score, t = line.split("\t", 2)
            t = clean(t)
            if norm(t) and (
                not ocr or ocr[-1][1] != t or int(tick) / 2 - ocr[-1][0] > 4
            ):
                ocr.append((int(tick) / 2, t))
        (dest / "画面字幕.txt").write_text(
            "".join(f"[{stamp(s)[:-4]}] {t}\n" for s, t in ocr)
        )
    fixed = []
    review = []
    changes = []
    # Only apply a candidate if the canonical term appears on screen nearby.
    candidates = (
        [
            ("事物", "事务"),
            (r"\brelease\b", "Redis"),
            (r"\bpow\b", "Pull"),
            ("重视", "重试"),
            ("轮巡", "轮询"),
            ("死心队列", "死信队列"),
            ("消息堆垫", "消息队列"),
            ("一部刷盘", "异步刷盘"),
            ("卡夫嘎|cafca|kafuka", "Kafka"),
            (r"\bposer\b", "Pulsar"),
            ("flower", "Follower"),
            ("GMS", "JMS"),
            ("字盘", "磁盘"),
            ("通配服", "通配符"),
            ("分布[室施时]事务", "分布式事务"),
            ("唯一件", "唯一键"),
            ("路由件", "路由键"),
            ("文件巨饼", "文件句柄"),
            ("[薛削]风", "削峰"),
            ("捷偶", "解耦"),
            ("云圆[声生]", "云原生"),
            ("密等", "幂等"),
            ("原则性", "原子性"),
            (
                r"布洛克|布罗克|布洛可|布鲁克|布洛卡|布罗卡|布鲁卡|布洛格|\bbrokers?\b",
                "Broker",
            ),
            ("rocket ?m[kgq]|洛克特MQ", "RocketMQ"),
            ("rabbit ?m[kgq]|rabitmq", "RabbitMQ"),
            ("普尔萨|普萨|帕萨|普尔沙", "Pulsar"),
            ("[堆对兑队][裂列练猎链]", "队列"),
            ("肖峰|消峰", "削峰"),
            ("接偶|解偶|解构", "解耦"),
        ]
        if mq
        else []
    )
    for s, e, raw in rows:
        t = clean(raw)
        window = [v for at, v in ocr if s - 2 <= at < e + 1]
        evidence = norm("".join(window))
        for pattern, term in candidates:
            if norm(term) in evidence:
                t = re.sub(pattern, term, t, flags=re.IGNORECASE)
        if t != raw:
            changes.append(f"{stamp(s)}\t{raw}\t{t}")
        # Compare speech against a contiguous span, not the entire slide.
        a, b = norm(t), norm("".join(window))
        match = SequenceMatcher(None, a, b, autojunk=False)
        ratio = sum(m.size for m in match.get_matching_blocks()) / max(1, len(a))
        if window and ratio < 0.83:
            review.append(f"{stamp(s)}\t{ratio:.2f}\t{t}\t{' / '.join(window)}")
        fixed.append((s, e, t))
    (dest / "对照复核.tsv").write_text(
        "时间\t语音字符匹配比例\t转写\t邻近画面文字\n" + "\n".join(review)
    )
    (dest / "校对记录.tsv").write_text("时间\t原文\t校对稿\n" + "\n".join(changes))
    (dest / "识别质量报告.md").write_text(
        f"# 自动检查\n\n语音或字幕共 {len(rows)} 段，非空去重画面字幕 {len(ocr)} 条。简繁、术语等调整 {len(changes)} 段，待对照 {len(review)} 段。\n\n"
        "邻近字幕与语音的字符匹配比例仅用于筛选，不能解释为准确率。没有画面文字时无法交叉验证。\n"
    )
    return fixed


def export(dest, rows):
    (dest / "校对后字幕.srt").write_text(
        "".join(
            f"{i}\n{stamp(s)} --> {stamp(e)}\n{t}\n\n"
            for i, (s, e, t) in enumerate(rows, 1)
        )
    )
    (dest / "校对后完整文字稿.md").write_text(
        "# 中文转写稿\n\n"
        + "\n\n".join(f"**{stamp(s)[:-4]}** {t}" for s, e, t in rows)
        + "\n"
    )
