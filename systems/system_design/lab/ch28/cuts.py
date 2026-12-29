"""六個刀口：月省多少、幾人日、多久回本。用量與單價來自案例；人日、開機時數、點開率、折扣是假設。"""
import sys

sys.path.insert(0, ".")
from ch28.drivers import MONTHS, kept
from sdlab import case, costs
from sdlab.stats import table

B, P = costs.bill("2026-12"), costs.price
OPEN = 14 * 5 / 168                              # 測試環境只在週一到週五開 14 小時
CLICK, OFF = .30, .30                            # 三成的人會點開照片；承諾一年打七折（虛構）
SAMPLE = .005                                    # 出錯的那一筆才存去掉個資的內容，留三天


def log_cost(month_after):
    """改成存取紀錄後第幾個月的日誌費用。舊的除錯日誌還在，照 180 天慢慢到期。"""
    n = case.PARCELS_PER_MONTH * (case.EVENTS_PER_PARCEL + case.VIEWS_PER_PARCEL + case.API_CALLS_PER_PARCEL)
    old, new, bad = n * case.LOG_KB / 1e6, n * 200 / 1e9, n * case.LOG_KB / 1e6 * SAMPLE
    return new * (P("log.ingest") + 12 * P("log.keep")) + bad * (P("log.ingest") + .1 * P("log.keep")) + old * P("log.keep") * max(0, case.LOG_MONTHS - month_after)


def cuts():
    raw = case.parcels_kept() * case.EVENTS_PER_PARCEL * 1_200 / 1e9; old_gb = kept("2026-06") * case.PHOTO_KB / 1e6
    return [("測試環境只在上班時間開", B["測試環境"] * (1 - OPEN), 4), ("除錯日誌換成存取紀錄", B["日誌與監控"] - log_cost(6), 8),
            ("原始訊息搬到物件儲存", raw * (P("db.storage") - P("object.standard")), 15), ("刪掉半年前的照片", old_gb * P("object.standard"), 3),
            ("查詢頁點了才載入照片", B["對外流量"] * case.PHOTO_KB / case.PAGE_KB * (1 - CLICK), 5)]


def show():
    rows, C = [], cuts(); total = sum(B.values()); print(f"[刀口] 帳單每月 {total:,}；人日 {case.PERSON_DAY:,}")
    for n, m, d in sorted(C, key=lambda c: c[2] * case.PERSON_DAY / c[1]): rows.append((n, f"{m:,.0f}", f"{m / total:.0%}", d, f"{d * case.PERSON_DAY / m:.1f}"))
    s, days = sum(c[1] for c in C), sum(c[2] for c in C); rows.append(("五項合計", f"{s:,.0f}", f"{s / total:.0%}", days, f"{days * case.PERSON_DAY / s:.1f}"))
    table(rows, ["做什麼", "月省", "占帳單", "人日", "幾個月回本"], right=(1, 2, 3, 4))
    print("  日誌不會馬上掉：第 1 個月付 " + "、第 ".join(f"{m} 個月 {log_cost(m):,.0f}" for m in (1, 3, 6)).replace("1 個月 ", "", 1) + f"（現在 {B['日誌與監控']:,}）")


def commit():
    """承諾一年打七折。先承諾再減量，會付錢給已經關掉的機器。"""
    hosts, test = B["資料庫主機"] + B["應用主機"], B["測試環境"]
    a, b = hosts * (1 - OFF) + test * OPEN, (hosts + test) * (1 - OFF); low = costs.price("db.16vcpu") * 2 + costs.price("app.server") * 2
    print(f"[順序] 主機與測試環境現在 {hosts + test:,}／月")
    table([("先減量，再承諾正式環境", f"{a:,.0f}", f"{(a - b) * 12:+,.0f}"), ("先承諾全部，再關測試環境", f"{b:,.0f}", "0")], ["順序", "每月付", "一年差"], right=(1, 2))
    print(f"  只承諾一定用得到的（資料庫 2 台、應用 2 台）：每月省 {low * OFF:,.0f}，一年綁住 {low * (1 - OFF) * 12:,.0f}")


if __name__ == "__main__": show(); commit()
