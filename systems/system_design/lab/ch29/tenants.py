"""每家店賺不賠錢？同一張帳單，換一種分攤規則，賠錢的名單就換一批。
通知是直接成本：每家自己的簡訊占比算自己的。雲端每月 135 萬是共用的，要選一種方法分。
簡化：每家每件都是 3 則通知、8 筆事件；沒算客服、業務與工程的人力。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import pct, table

FIXED = .64                                      # 雲端帳單裡，量變大也不會跟著長的比例（假設，同 sdlab.costs）


def load():
    return [dict(id=r["tenant_id"], n=int(r["parcels_per_month"]), fee=int(r["monthly_fee"]), sms=float(r["sms_share"])) for r in costs.read("tenants.csv")]


def notices(t): return t["n"] * case.NOTICES_PER_PARCEL * case.notice_cost(t["sms"])


PEOPLE = 35 * 20 * case.PERSON_DAY               # 全公司 35 人、一個月 20 天、都用工程人日單價估（粗略假設）


def spread(amount, how, T):
    """把一筆共用的錢分給每一家。加起來一定等於那筆錢。"""
    N, F = sum(t["n"] for t in T), sum(t["fee"] for t in T)
    f = {"件數": lambda t: t["n"] / N, "平均": lambda t: 1 / len(T), "營收": lambda t: t["fee"] / F}[how]
    return {t["id"]: amount * f(t) for t in T}


C = case.CLOUD_PER_MONTH
RULES = {"只算變動的": [(C * (1 - FIXED), "件數")], "雲端按件數": [(C, "件數")], "雲端固定的平均分": [(C * FIXED, "平均"), (C * (1 - FIXED), "件數")], "雲端按營收": [(C, "營收")],
         "加人力，按營收": [(C, "件數"), (PEOPLE, "營收")], "加人力，平均分": [(C, "件數"), (PEOPLE, "平均")], "加人力，按件數": [(C, "件數"), (PEOPLE, "件數")]}


def left(rule, T):
    """每一家剩下多少：月費 − 自己的通知 − 分到的共用成本。"""
    parts = [spread(a, how, T) for a, how in RULES[rule]]
    return {t["id"]: t["fee"] - notices(t) - sum(p[t["id"]] for p in parts) for t in T}


def losers(rule, T): m = left(rule, T); return [t for t in T if m[t["id"]] < 0]


def main():
    T = load(); N, F, S = sum(t["n"] for t in T), sum(t["fee"] for t in T), sum(notices(t) for t in T)
    print(f"[全部] {len(T):,} 家、{N:,} 件；每月營收 {F:,}、通知 {S:,.0f}、雲端 {C:,}；每件收 {F / N:.2f}、花 {(S + C) / N:.3f}")
    rows = []
    for r in RULES:
        m, L = left(r, T), losers(r, T); g = [m[t["id"]] / t["fee"] for t in T]
        rows.append((r, len(L), f"{pct([t['n'] for t in L], 50):,}" if L else "－", f"{pct(g, 50):.0%}", f"{min(g):.0%}", f"{m['T0835'] / 1e4:,.0f}", f"{sum(m.values()) / 1e4:,.0f}"))
    print("[同一家公司，七種分法]"); table(rows, ["怎麼分", "賠錢家數", "它們的件數 中位", "毛利率 中位", "最差的一家", "T0835 剩 萬", "全部剩 萬"], right=range(1, 7))
    A, B = ({t["id"] for t in losers(r, T)} for r in ("加人力，平均分", "加人力，按件數")); print(f"  最後兩種分法，兩份賠錢名單都有的：{len(A & B)} 家")
    m = left("雲端按件數", T); print("[件數最多的三家，與簡訊占比最高的三家] 雲端按件數分，不含人力"); rows = []
    for t in sorted(T, key=lambda t: -t["n"])[:3] + sorted(T, key=lambda t: -t["sms"])[:3]:
        rows.append((t["id"], f"{t['n']:,}", f"{t['sms']:.0%}", f"{t['fee'] / t['n']:.2f}", f"{(t['fee'] - m[t['id']]) / t['n']:.2f}", f"{m[t['id']] / t['fee']:.0%}"))
    table(rows, ["租戶", "每月件數", "簡訊占比", "每件收", "每件花", "毛利率"], right=range(1, 6))


if __name__ == "__main__": main()
