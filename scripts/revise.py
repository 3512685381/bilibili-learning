"""Re-export a reviewed SRT and matching Markdown with identical timing."""

import argparse
import json
import re
from pathlib import Path

from precision import export


def revise(folder, changes):
    path = folder / "校对后字幕.srt"
    original = path.read_text()
    blocks = re.split(r"\n\s*\n", original.strip())
    rows = []

    def seconds(t):
        h, m, s = t.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    unknown = set(changes)
    for i, block in enumerate(blocks, 1):
        key, timing, text = block.split("\n", 2)
        start, end = map(seconds, timing.split(" --> "))
        text = changes.get(key, text)
        if (
            key != str(i)
            or not isinstance(text, str)
            or not text.strip()
            or "\n" in text
            or start >= end
        ):
            raise ValueError(f"无效的字幕段 {i}")
        unknown.discard(key)
        rows.append((start, end, text))
    if unknown:
        raise ValueError(f"找不到对应序号 {unknown}")
    backup = folder / "自动校对初稿.srt"
    if not backup.exists():
        backup.write_text(original)
    export(folder, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("edits", type=Path)
    args = parser.parse_args()
    revise(args.folder, json.loads(args.edits.read_text()))
