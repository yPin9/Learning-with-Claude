"""和真實資料對帳：流量對 hourly.csv，錢對 2026-12 的帳單。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table


def traffic():
    H = costs.read("hourly.csv"); normal = [r for r in H if r["day"] == "2026-11-10"]; peak = [r for r in H if r["day"] == "2026-11-12"]
    print("[流量] 把「平均 × 14.4」套在每一種流量上"); rows = []
    for name, col in (("物流事件", "events"), ("查詢頁", "page_views"), ("API", "api_calls")):
        avg = sum(int(r[col]) for r in normal) / 86_400; real = max(int(r[col]) for r in peak) / 3600
        rows.append((name, f"{avg:.1f}", f"{avg * 14.4:.0f}", f"{real:.0f}", f"{avg * 14.4 / real:.1f} 倍"))
    table(rows, ["", "平日平均", "估的尖峰", "實際尖峰", "估÷實際"], right=(1, 2, 3, 4))


def bytes_():
    n = case.parcels_kept() * case.EVENTS_PER_PARCEL; useful = case.ROW_BYTES - 1_200
    steps = [("會用到的欄位", useful), ("＋沒人讀的原始訊息", 1_200), ("＋索引", case.INDEX_BYTES)]; total = 0; rows = []
    for name, b in steps: total += n * b / 1e9; rows.append((name, total))
    rows.append(("＋唯讀副本", total * 2)); rows.append(("＋一份完整備份（假設）", total * 3))
    print(f"[位元組] {n / 1e8:.1f} 億筆事件，一層一層加上去")
    table([(a, f"{b:,.0f}", f"{b / rows[0][1]:.1f} 倍") for a, b in rows], ["", "累計 GB", "是第一列的"], right=(1, 2))


def money():
    real = costs.bill("2026-12"); app, db1 = real["應用主機"], costs.price("db.16vcpu")
    raw = case.parcels_kept() * case.EVENTS_PER_PARCEL * (case.ROW_BYTES - 1_200) / 1e9 * costs.price("db.storage")
    guess = db1 + app + raw; missed = {"唯讀副本主機": real["資料庫主機"] - db1, "原始訊息與索引的儲存": real["資料庫儲存與備份"] - raw}
    missed |= {k: v for k, v in real.items() if k not in ("資料庫主機", "應用主機", "資料庫儲存與備份")}
    total = sum(real.values()); assert abs(guess + sum(missed.values()) - total) < 1
    print(f"[錢] 白板上會寫的：主庫＋4 台應用＋會用到的欄位 ＝ {guess:,.0f}；帳單 {total:,.0f}，是 {total / guess:.1f} 倍")
    table([(k, f"{v:,.0f}", f"{v / total:.0%}") for k, v in sorted(missed.items(), key=lambda x: -x[1])], ["沒想到的", "NT$", "占帳單"], right=(1, 2))
    month = case.PARCELS_PER_MONTH; new = month * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES) / 1e9
    log = month * (case.EVENTS_PER_PARCEL + case.VIEWS_PER_PARCEL + case.API_CALLS_PER_PARCEL) * case.LOG_KB / 1e6
    print(f"  每月寫進資料庫 {new:,.0f} GB，為了它寫的除錯日誌 {log:,.0f} GB，{log / new:.0f} 倍")


if __name__ == "__main__": traffic(); bytes_(); money()
