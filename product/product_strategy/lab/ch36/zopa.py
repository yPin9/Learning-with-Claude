"""15 號續約的協議區：雙方的替代方案一動，談得攏的範圍怎麼變。金額是 12 個月的合計，萬元。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, unit
from pslib.fmt import table

MRR, STORES = 42_000, 35                                   # 12 月月費；店數＝月費 ÷ 連鎖牌價 1,200
WEEK = data.load("finance_monthly").rd.iloc[-1] * 3 / data.CAPACITY          # 一人週的機會成本，同 Ch 25
SECOND, OUTSIDE = 10, 410_000                              # 補成自動串接的第二段：人週（Ch 25）與外部費用（Ch 34），都是假設
COST = SECOND * WEEK + OUTSIDE
HAND, FILE = 16, 3                                         # 總部每月把班表搬進薪資系統的時數：手動、用匯出檔（假設，要問）
HQ, SHOP = 400, 250                                        # 時薪：總部主管、店長（Ch 8 的假設）


def ours(share, months=12):
    """我們最多肯讓多少：留住這家的貢獻，扣掉第二段裡算在它頭上的那一份。負的代表要對方貼錢。"""
    a = data.load("ai_usage"); a = a[(a.customer_id == 15) & (a.month >= "2026-10")]
    if len(a) != 3: raise ValueError("15 號第四季的 AI 用量不完整")
    return ((unit.margin(MRR, "連鎖") - data.ai_cost(a).mean()) * months - share * COST) / 1e4


def theirs(rival_off=0.0, shop_hours=10, hq_hours=80):
    """對方至少要拿到多少才肯留下：留下來的麻煩，減掉搬家的麻煩，加上對手給的便宜。負的代表不補也會留。"""
    stay = (2 * HAND + 3 * FILE) * HQ                      # 一、二月手動，三到五月用匯出檔，六月起自動
    move = STORES * shop_hours * SHOP + hq_hours * HQ
    return (stay - move + rival_off * MRR * 12) / 1e4


def zone(low, high): return f"{low:.0f}～{high:.0f}（寬 {high - low:.0f}）" if high >= low else f"沒有（差 {low - high:.0f}）"


OURS = {"本來就要做": 0.0, "三家分攤": 1 / 3, "只為它做": 1.0}
THEIRS = {"自己搬去別家": {}, "對手派人來搬": dict(shop_hours=3, hq_hours=20), "派人搬，再打六折": dict(shop_hours=3, hq_hours=20, rival_off=.4)}


def main():
    m = unit.margin(MRR, "連鎖"); print(f"[我們] 月費 {MRR:,}，貢獻毛利 {m:,.0f}，再扣 AI 模型成本，12 個月留下 {ours(0):.0f} 萬；第二段 {SECOND} 人週加外部費用 ＝ {COST / 1e4:.0f} 萬")
    table([[k, f"{ours(s):.0f}"] for k, s in OURS.items()], ["第二段的錢算誰的", "最多肯讓（萬）"])
    print("[對方] 要補多少才肯留"); table([[k, f"{theirs(**v):.0f}"] for k, v in THEIRS.items()], ["它的替代方案", "至少要拿到（萬）"])
    print("[協議區] 我們讓給對方的價值，萬元／12 個月"); table([[k, *[zone(theirs(**v), ours(s)) for s in OURS.values()]] for k, v in THEIRS.items()], ["對方的替代方案＼我們", *OURS])
    print("[同一格，換個算法] 只為它做、對方要自己搬：" + "；".join(f"看 {n} 個月 {zone(theirs(), ours(1, n))}" for n in (12, 24, 36)))


if __name__ == "__main__": main()
