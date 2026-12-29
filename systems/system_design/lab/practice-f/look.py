"""三份逐字稿的外表：講多少字、連續講多久、幾句是主動往下講的。先打完分再看。用法：uv run python practice-f/look.py"""
import re
import sys
from pathlib import Path

sys.path[:0] = [".", "practice-f"]
from ch39 import tape
from sdlab.stats import table

WORDS = "微服務 閘道 事件平台 事件驅動 分散式快取 一致性雜湊 副本 跨區 解耦 水平擴充 CAP 最終一致 機器學習 儀表板 多區域 單點故障 高可用 佇列".split()


def look(path):
    _, turns, end = tape.load(path); text = Path(path).read_text(encoding="utf-8")
    said = [re.sub(r"（.*?）", "", s) for s in re.findall(r"^\[\d+:\d+\] 候選人：(.*)$", text, re.M)]
    sizes = [len(re.sub(r"\W", "", s)) for s in said]; body = "".join(said)
    alone = sum(a[1] == b[1] == "候選人" for a, b in zip(turns, turns[1:]))
    return sum(sizes), sum(sizes) / len(sizes), dict(tape.signals(turns, end, "候選人"))["連續講最久"], alone, sum(w in body for w in WORDS)


if __name__ == "__main__":
    rows = [(w, *look(f"practice-f/tape-{w}.md")) for w in ("13", "14", "15")]
    print("[逐字稿的外表]"); table([(w, a, f"{b:.0f}", c, d, e) for w, a, b, c, d, e in rows], ["候選人", "總字數", "一句平均幾字", "連續講最久", "沒人問就往下講", "用到幾個架構名詞"], right=range(1, 6))
