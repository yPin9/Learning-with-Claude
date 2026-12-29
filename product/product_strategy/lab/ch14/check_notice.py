"""檢查漲價通知有沒有寫到該寫的七件事，以及離生效日夠不夠久。用法：python ch14/check_notice.py 通知檔... [--days 60]"""
import re, sys
from datetime import date
from pathlib import Path

NEED = {"通知日": r"通知日[：:]\s*(\d{4}-\d\d-\d\d)", "生效日": r"生效日[：:]\s*(\d{4}-\d\d-\d\d)", "現在付多少": r"現在[^\n]*?[\d,]+ 元", "之後付多少": r"(調整後|之後)[^\n]*?[\d,]+ 元",
        "為什麼": r"原因[：:]\s*\S{10,}", "不要的話怎麼辦": r"(不需要|不想要|可以停用|可以解約)", "找誰": r"聯絡[^\n]*?(\d{2,4}-\d{3,}|@)"}


def check(text, days=60):
    """回傳缺少的項目；空的清單代表通過。"""
    if not text.strip(): return ["整份是空的"]
    bad = [f"沒有寫{k}" for k, p in NEED.items() if not re.search(p, text)]
    a, b = (re.search(NEED[k], text) for k in ("通知日", "生效日"))
    if a and b and (gap := (date.fromisoformat(b[1]) - date.fromisoformat(a[1])).days) < days: bad.append(f"通知離生效只有 {gap} 天，少於 {days} 天")
    if re.search(r"無限|永久|保證不", text): bad.append("出現「無限／永久／保證不」這種之後會收不回來的字")
    return bad


if __name__ == "__main__":
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 60; files = [a for a in sys.argv[1:] if a.endswith(".txt")]
    if not files: sys.exit("沒有給通知檔")
    fail = 0
    for f in files:
        bad = check(Path(f).read_text(encoding="utf-8"), days); fail += bool(bad); print(f"{Path(f).name}：" + ("通過" if not bad else "不通過")); [print("  - " + x) for x in bad]
    sys.exit(1 if fail else 0)
