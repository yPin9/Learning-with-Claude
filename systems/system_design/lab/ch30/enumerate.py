"""單號能不能猜、猜到了看得到什麼。只對自己產生的 SQLite 合成資料計算，不連任何外部系統。
假設：試的人用一台電腦，每秒送 20 次；查詢頁沒有限流；正式環境有 1.18 億件、單號是 9 位數字。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, db
from sdlab.stats import table

PER_SECOND = 20; TRIES = PER_SECOND * 3600; KEPT = case.parcels_kept(); SPACE = 10 ** 9; HOURS_PER_YEAR = 24 * 365

con = db.build(); con.row_factory = None
numbers = {int(t[2:]) for (t,) in con.execute("SELECT tracking_no FROM parcels")}


def learn_step(seed, own=5):
    """寄五個自己的包裹，拿到五個單號，看差值的最大公因數。"""
    mine = sorted(random.Random(seed).sample(sorted(numbers), own))
    return mine[0], math.gcd(*[b - a for a, b in zip(mine, mine[1:])])


def main():
    start, step = learn_step(case.SEED); right = sum(learn_step(s)[1] == step for s in range(200))
    rng = random.Random(case.SEED); n = 1_000
    walk = sum(start + k * step in numbers for k in range(1, n + 1))
    blind = sum(rng.randrange(SPACE) in numbers for _ in range(n))
    print(f"[單號的規律] 五個自己的單號，差值的公因數是 {step}；換 200 組樣本，{right} 組算出同一個數")
    print(f"  照規律往後試 {n:,} 個：猜中 {walk:,}；隨機亂猜 {n:,} 個：猜中 {blind}（庫裡只有 {len(numbers):,} 件）")
    density = KEPT / SPACE
    print(f"  正式環境有 {KEPT / 1e8:.2f} 億件，占 9 位數空間的 {density:.0%}：亂猜每 {1 / density:.0f} 次就中一次")

    print(f"[每小時試 {TRIES:,} 次，看得到幾個人的姓名、電話與簽收照片]")
    tail = TRIES / 1_000; token = TRIES * KEPT / 2 ** 64
    rows = [("A 現況", f"{TRIES:,}", "沒有上限", "0"),
            ("B 每個來源每分鐘 10 次", "600", f"換 {TRIES // 600} 個來源就回到 A", "同一個網路出口的人會互相擋到"),
            ("C 加問手機末三碼", f"{tail:.0f}", "每件最多錯 5 次：總共 0.5% 的包裹", "每次查詢多打三個數字"),
            ("D 通知裡放 64 位元亂數連結", f"{token:.0e}", f"平均 {1 / token / HOURS_PER_YEAR:,.0f} 年中一次", "拿到連結的人都能看"),
            ("E 頁面不放個資", "0", "仍看得到單號在哪一站", "核對身分改走客服後台")]
    table(rows, ["做法", "每小時", "上限", "代價"], right=(1,))
    calls = case.PARCELS_PER_MONTH / 1_000 * case.TICKET_COST
    print(f"  C 若每 1,000 件有 1 件因此找客服：每月 {case.PARCELS_PER_MONTH / 1_000:,.0f} 張單，NT${calls:,.0f}")


def sms():
    """連結變長，簡訊可能從一則變兩則。含中文時一則 70 字，超過後每則 67 字。範本是示範用的，刻意寫到剛好卡在 70 字。"""
    base = "【到哪了】您的包裹已經抵達水獺店到店 站045，請於 7 日內攜帶證件取件。https://tw.example/t/"
    monthly = case.PARCELS_PER_MONTH * case.NOTICES_PER_PARCEL * case.NOTICE_MIX["sms"]
    print("[簡訊長度]")
    for bits, chars in ((64, 11), (128, 22)):
        n = len(base) + chars; parts = 1 if n <= 70 else math.ceil(n / 67)
        print(f"  {bits} 位元（{chars} 個字元）：{n} 字，{parts} 則，每月 NT${monthly * parts * case.NOTICE_PRICE['sms']:,.0f}")


if __name__ == "__main__": main(); sms()
