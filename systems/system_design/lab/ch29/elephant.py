"""大象：每件收 0.6 元，多接一件要花多少？什麼條件下打平？
變動成本＝通知＋雲端變動部分（現在帳單的 36% 會跟著量長，假設）。沒算人力、客服、升級。"""
import sys

sys.path.insert(0, ".")
from ch28.cuts import log_cost
from sdlab import case, costs
from sdlab.stats import table

E = case.ELEPHANT; N, PRICE = E["parcels_per_month"], E["price_per_parcel"]
CLOUD = costs.cost_per_parcel()["cloud_variable"]
LOG = (costs.bill("2026-12")["日誌與監控"] - log_cost(6)) / case.PARCELS_PER_MONTH      # 每件省下的日誌錢（Ch 28，半年後）


def marginal(sms, cloud=CLOUD, per_parcel=case.NOTICES_PER_PARCEL): return per_parcel * case.notice_cost(sms) + cloud


def even(price=PRICE, cloud=CLOUD, per_parcel=case.NOTICES_PER_PARCEL):
    """簡訊占比多少時，變動成本剛好等於收入。"""
    other = case.notice_cost(0); return ((price - cloud) / per_parcel - other) / (case.NOTICE_PRICE["sms"] - other)


def month(x): return f"{x * N:+,.0f}"


def main():
    s = E["sms_share"]; print(f"[一則通知] 現在（簡訊 5%）{case.notice_cost():.3f} 元；大象（簡訊 {s:.0%}）{case.notice_cost(s):.3f} 元")
    print(f"[多接一件] 通知 {3 * case.notice_cost(s):.3f} ＋ 雲端變動 {CLOUD:.3f} ＝ {marginal(s):.3f} 元；收 {PRICE} 元；每件 {PRICE - marginal(s):+.3f}，每月 {month(PRICE - marginal(s))}")
    print(f"[打平點] 簡訊占比 {even():.1%}；每多 1 個百分點，每月多付 {(marginal(.21) - marginal(.20)) * N:,.0f}")
    shares, ks = (.05, .10, .15, .20, .30), (2, 3, 4); print("[每月剩多少，萬元] 橫的是簡訊占比，直的是每件幾則通知")
    table([(f"{k} 則", *(f"{(PRICE - marginal(x, per_parcel=k)) * N / 1e4:+.0f}" for x in shares)) for k in ks], ["", *(f"{x:.0%}" for x in shares)], right=range(1, 6))
    sms_part = 3 * s * case.NOTICE_PRICE["sms"]; half = 3 * (s / 2 * case.NOTICE_PRICE["sms"] + s / 2 * case.NOTICE_PRICE["line"] + (1 - s) * case.notice_cost(0))
    ways = [("照附件原文", PRICE - marginal(s)), ("先做完日誌那一刀（Ch 28）", PRICE - marginal(s, CLOUD - LOG)), ("一半的簡訊改走 LINE", PRICE - half - CLOUD),
            ("簡訊費由大象自己付", PRICE - marginal(s) + sms_part), ("三則裡只有一則用簡訊（仍是二成的人）", PRICE - case.notice_cost(s) - 2 * case.notice_cost(0) - CLOUD),
            ("簡訊文案超過 70 字，一則算兩則", PRICE - marginal(s) - sms_part)]
    print("[改一個條件]"); table([(n, f"{x:+.3f}", month(x)) for n, x in ways], ["", "每件剩", "每月剩"], right=(1, 2))

    print("[最沒把握的假設] 現在的雲端帳單，有多少不會跟著量長？")
    table([(f"{f:.0%}", f"{case.CLOUD_PER_MONTH * (1 - f) / case.PARCELS_PER_MONTH:.3f}", f"{marginal(s, case.CLOUD_PER_MONTH * (1 - f) / case.PARCELS_PER_MONTH):.3f}", month(PRICE - marginal(s, case.CLOUD_PER_MONTH * (1 - f) / case.PARCELS_PER_MONTH))) for f in (.5, .64, .8, .9)],
          ["不變的比例", "雲端變動", "每件成本", "每月剩"], right=range(4))


if __name__ == "__main__": main()
