"""Compare timed text fragments against SRT tracks in one common time window."""

import argparse
import re
from pathlib import Path

from opencc import OpenCC

cc = OpenCC("t2s")


def norm(t):
    return re.sub(r"[\W_]+", "", cc.convert(t).lower())


def sec(s):
    h, m, x = s.replace(",", ".").split(":")
    return 3600 * int(h) + 60 * int(m) + float(x)


def read(p):
    data = []
    for block in re.split(r"\n\s*\n", p.read_text(encoding="utf-8-sig").strip()):
        _, time, t = block.split("\n", 2)
        s, e = map(sec, time.split(" --> "))
        if s < 0 or e <= s or (data and s < data[-1][0]):
            raise ValueError(f"时间轴异常 {p.name} {time}")
        data.append((s, e, norm(t)))
    return data


def hit(rows, t, v):
    text = "".join(txt for s, e, txt in rows if e >= t - 3 and s <= t + 4)
    return bool(norm(v)) and norm(v) in text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="每行：秒数 空格 参考短语")
    parser.add_argument("tracks", type=Path, nargs="+")
    args = parser.parse_args()
    tracks = [read(p) for p in args.tracks]
    totals = [0] * len(tracks)
    lines = args.reference.read_text().strip().splitlines()
    for line in lines:
        t, v = line.split(maxsplit=1)
        scores = [int(hit(track, float(t), v)) for track in tracks]
        print(line, *scores, sep="\t")
        totals = [x + y for x, y in zip(totals, scores, strict=True)]
    for path, score in zip(args.tracks, totals, strict=True):
        print(f"{path} {score}/{len(lines)}")


if __name__ == "__main__":
    main()
