"""每日統計的同一列，一秒會被改幾次？一列一次只能給一筆交易，等於只有一個位置（Ch 6）。
簡化：每筆事件改一次、改一次占住 hold 毫秒；等待用單一位置、固定時間的公式 s·ρ/(2(1−ρ))，到達當成隨機。"""
import sys

sys.path.insert(0, ".")
from ch15.keys import ELEPHANT, tenants
from sdlab import case
from sdlab.stats import table

HOLD = case.IMPORT_DB_MS                                 # 現況：交易一開頭就改統計，之後 5 ms 都握著那一列的鎖


def rate(parcels, peak_day=case.PEAK_DAY): return case.per_second(case.EVENTS_PER_PARCEL, parcels, peak_day)[1]


def wait(per_s, hold_ms):
    rho = per_s * hold_ms / 1000
    return rho, (float("inf") if rho >= 1 else hold_ms * rho / (2 * (1 - rho)))


def main():
    top = max(tenants().values()); biggest = rate(top); ele = rate(ELEPHANT, case.ELEPHANT["peak_day"])
    print("[同一列每秒被改幾次] 檔期最忙一小時，匯入器夠快、有多個工作者時")
    rows = []
    for who, r in ((f"最大租戶（每月 {top / 1e4:.1f} 萬件）", biggest), ("大象", ele), ("大象，量再多三成", ele * 1.3)):
        for tag, hold, b in (("現況：先改統計", HOLD, 1), ("拆 4 桶", HOLD, 4), ("拆 16 桶", HOLD, 16)):
            rho, w = wait(r / b, hold); rows.append((who, f"{r:.0f}", tag, f"{rho:.0%}", "追不上" if rho >= 1 else f"{w:.1f} ms"))
    table(rows, ["誰", "每秒", "做法", "這一列的占用", "平均多等"], right=(1, 3, 4))
    share = ele / (ele + rate(case.PARCELS_PER_MONTH)); cap = 1000 / HOLD / share
    print(f"[拖累整個匯入] 大象占尖峰事件的 {share:.0%}；那一列每秒 {1000 // HOLD} 次封頂，全部合計就封在每秒 {cap:.0f} 筆（三個工作者原本能做 {3 * 1000 // HOLD}）")
    print(f"一列的天花板：1000 ÷ {HOLD} ＝ 每秒 {1000 // HOLD} 次，和資料庫有幾顆 vCPU 無關")


if __name__ == "__main__": main()
