"""檢查寫給非技術主管的一頁。用法：uv run python -m ch38.onepager_lint 檔案.md
看得到：行話、少了選項或「不做」、沒有金額、沒有期限、沒有依據。
看不到：選項是不是陪襯、數字有沒有挑過、該說的有沒有說。結束碼：0 通過、1 有問題、2 沒檢查到。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

JARGON = "佇列 解耦 耦合 非同步 同步化 重構 技術債 吞吐量 雪崩 冪等 微服務 工作者 主庫 索引 架構 最佳實踐 outbox queue worker importer notify p99 p95 events/s blocking API SLA PostgreSQL".split()
SCARE = "非常嚴重 災難 必死 後果不堪設想 一定會倒 盡快支持".split()
DATE = r"(?<!\d)(?:1[0-2]|[1-9])/(?:3[01]|[12]\d|[1-9])(?!\d)"
MONEY = r"\d[\d,.]*\s*萬?元"
RANGE = r"\d[\d,.]*\s*萬?元?\s*(?:到|～|至)\s*\d[\d,.]*\s*萬?元"
PARTS = {"請你決定": DATE, "發生什麼事": r"\d", "把握有多大": "依據", "還不知道": DATE, "晚決定會怎樣": DATE, "怎麼知道有用": DATE}


def check(path):
    path = Path(path); r = doc.Report(path.name); need = r.need
    if not path.exists() or not path.read_text(encoding="utf-8").strip(): return r
    text = path.read_text(encoding="utf-8"); low = text.lower()
    bad = [w for w in JARGON if w.lower() in low]; need(not bad, f"行話 {len(bad)} 個：{'、'.join(bad)}")
    bad = [w for w in SCARE if w in text]; need(not bad, f"用形容詞嚇人：{'、'.join(bad)}")
    n = len(re.sub(r"[\s|*#-]", "", text)); need(n <= 900, f"{n} 個字，超過一頁（900）")
    part = {k: v for k, v in re.findall(r"^\*\*(.+?)\*\*：(.+)$", text, re.M)}
    for k, pat in PARTS.items():
        if need(k in part, f"少了「{k}」"): need(re.search(pat, part[k]), f"「{k}」裡沒有{'日期' if pat == DATE else '依據' if pat == '依據' else '數字'}")
    rows = next((t for t in doc.tables(text) if "選項" in t[0]), [])
    if need(len(rows) >= 2, "沒有選項表，或只有一個選項"):
        col = "要花多少"; need(any(x["選項"].startswith("不做") for x in rows), "選項裡沒有「不做」"); need(sum("建議" in x["選項"] for x in rows) == 1, "要剛好建議一個")
        for x in rows:
            need(re.search(MONEY, x.get(col, "")), f"「{x['選項']}」沒有金額")
            need(re.search(r"\d", x.get("檔期那天會怎樣", "")) or "不晚" in x.get("檔期那天會怎樣", "") or "一樣" in x.get("檔期那天會怎樣", ""), f"「{x['選項']}」沒說檔期那天會怎樣")
        need(any(re.search(RANGE, "".join(x.values())) for x in rows if x["選項"].startswith("不做")), "「不做」的損失沒有範圍，只有一個數字或沒有數字")
    return r


if __name__ == "__main__": doc.run(check)
