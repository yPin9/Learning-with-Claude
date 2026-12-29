"""統計與輸出小工具。"""
import hashlib
import math


def pct(values, q):
    """最近序位百分位數：排序後第 ceil(q/100·n) 個。空的就報錯，不回傳 0。"""
    if not values: raise ValueError("沒有資料，算不出百分位數")
    if not 0 < q <= 100: raise ValueError(f"q 要在 (0, 100]，拿到 {q}")
    s = sorted(values)
    return s[math.ceil(q / 100 * len(s)) - 1]


def mean(values):
    if not values: raise ValueError("沒有資料，算不出平均")
    return sum(values) / len(values)


def stable_hash(key):
    """跨執行穩定的 64 位元雜湊。內建 hash() 對字串每次執行都會變，不能拿來分割資料。"""
    return int.from_bytes(hashlib.blake2b(str(key).encode(), digest_size=8).digest(), "big")


def width(text):
    """終端機欄寬：中文算兩格。"""
    return sum(2 if ord(c) > 0x2E7F else 1 for c in text)


def table(rows, head=None, right=()):
    """印對齊的純文字表。right 是要靠右的欄位編號。"""
    rows = [[str(c) for c in r] for r in rows]
    if not rows: raise ValueError("表格沒有任何一列")
    all_rows = ([list(head)] if head else []) + rows
    w = [max(width(r[i]) for r in all_rows) for i in range(len(all_rows[0]))]
    for r in all_rows:
        cells = [(" " * (w[i] - width(c)) + c) if i in right else (c + " " * (w[i] - width(c))) for i, c in enumerate(r)]
        print("  " + "  ".join(cells).rstrip())


def human(n):
    for unit, size in (("億", 1e8), ("萬", 1e4)):
        if abs(n) >= size: return f"{n / size:.1f} {unit}"
    return f"{n:,.0f}"
