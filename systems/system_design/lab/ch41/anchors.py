"""檢查評分表的錨點。用法：uv run python -m ch41.anchors 檔案.md
看得到：空格、沒有看得到的行為、只換形容詞、和工作無關的條件。看不到：那個行為該不該算分。"""
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

SEEN = "說 問 算 畫 指出 回答 提 舉 確認 改掉 重述 排除 寫".split()                  # 錄音或白板上找得到的動作
VAGUE = r"優秀|良好|普通|不佳|概念|流暢|全面|很多|一些|深入|扎實|^差$|^好$"
UNRELATED = r"大公司|名校|學歷|年資|熱情|合得來|文化|自信|口音|氣質"
LEVELS = "1234"


def check(path):
    path = Path(path); r = doc.Report(path.name)
    rows = next((t for t in doc.tables(path.read_text(encoding="utf-8")) if "面向" in t[0]), []) if path.exists() else []
    for row in rows:
        cell = [row.get(k, "") for k in LEVELS]; name = row["面向"]
        for k, text in zip(LEVELS, cell):
            if not r.need(text, f"{name} {k} 分：空的"): continue
            far, soft, seen = re.search(UNRELATED, text), re.search(VAGUE, text), any(w in text for w in SEEN)
            why = f"「{far[0]}」和這一題的表現無關" if far else f"「{soft[0]}」兩個人會有兩種讀法" if soft else "找不到看得到的行為"
            r.need(seen and not far and not soft, f"{name} {k} 分「{text}」：{why}")
        close = [f"{a}、{b}" for a, b, x, y in zip(LEVELS, LEVELS[1:], cell, cell[1:]) if x and y and SequenceMatcher(None, x, y).ratio() > .6]
        r.need(not close, f"{name}：{'；'.join(close)} 分幾乎同一句話")
    return r


if __name__ == "__main__": doc.run(check)
