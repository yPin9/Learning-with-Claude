"""重送的檔案怎麼認出來：檔名、整份內容、每一行的指紋、每一筆的自然鍵。每一種都有認不出與誤殺的情況。"""
import hashlib
import random
import sys
from datetime import datetime, timedelta

sys.path.insert(0, ".")
from sdlab import case, db
from sdlab.stats import table

START = datetime(2026, 10, 20, 9)


def original():
    """山羌的一個檔案，1,000 筆：單號、狀態、時間、站名。300 件在早上十點前後「配送中」，其餘是別的狀態。"""
    rng = random.Random(case.SEED); out = []
    for i in range(1_000):
        s = "out_for_delivery" if i < 300 else rng.choice(["picked_up", "line_haul", "at_dest_hub", "delivered"])
        t = START + timedelta(seconds=rng.randrange(7200) if i < 300 else rng.randrange(40_000))
        out.append((f"TW{i:09d}", s, f"{t:%Y-%m-%d %H:%M:%S}", f"站{rng.randrange(120):03d}"))
    return out


def slash(rows): return [(a, s, t.replace("-", "/"), w) for a, s, t, w in rows]        # 山羌的第二種時間格式
def second_try(rows): return [(a, s, f"{START + timedelta(hours=8, seconds=i):%Y-%m-%d %H:%M:%S}", w) for i, (a, s, t, w) in enumerate(rows[:30])]  # 下午第二次配送


def digest(x): return hashlib.sha256(repr(x).encode()).hexdigest()
def norm(t): return t.replace("/", "-")


FILE = {"檔名（D15 現在的做法）": lambda name, rows: name, "整份內容的指紋": lambda name, rows: digest(rows)}
ROW = {"每一行的指紋": digest, "單號＋狀態＋時間，照抄": lambda r: r[:3],
       "單號＋狀態＋時間，先統一格式": lambda r: (r[0], r[1], norm(r[2])), "單號＋狀態＋日期": lambda r: (r[0], r[1], norm(r[2])[:10])}


def load(files, way):
    """照順序吃檔案，看過的就跳過。回傳寫進去的列。"""
    seen, kept = set(), []
    for name, rows in files:
        if way in FILE:
            k = FILE[way](name, rows)
            if k not in seen: seen.add(k); kept += rows
        else:
            for r in rows:
                k = ROW[way](r)
                if k not in seen: seen.add(k); kept.append(r)
    return kept


def main():
    a = original(); more = [(f"TW9{i:08d}", "delivered", f"{START + timedelta(hours=12, seconds=i):%Y-%m-%d %H:%M:%S}", "站001") for i in range(20)]
    second = {"同檔名重送": ("1020.csv", a), "換檔名重送": ("1020-2.csv", a), "換檔名，多 20 筆": ("1020-2.csv", a + more),
              "換檔名又換時間格式": ("1020-2.csv", slash(a)), "下午第二次配送": ("1020-pm.csv", second_try(a))}
    rows = []
    for way in (*FILE, *ROW):
        cells = [way]
        for name, rs in second.values():
            real = {(r[0], r[1], norm(r[2])) for r in a + rs}; got = load([("1020.csv", a), (name, rs)], way)
            keys = {(r[0], r[1], norm(r[2])) for r in got}; extra, lost = len(got) - len(keys), len(real - keys)
            cells.append("✓" if not extra and not lost else "、".join(x for x in (f"多 {extra:,}" * bool(extra), f"漏 {lost}" * bool(lost)) if x))
        rows.append(cells)
    print("[先收一個 1,000 筆的檔案，再收第二個] ✓＝剛好；多＝重複寫入；漏＝真的新事件被當成重複")
    table(rows, ["怎麼認", *second], right=range(1, 6))


if __name__ == "__main__": main()
