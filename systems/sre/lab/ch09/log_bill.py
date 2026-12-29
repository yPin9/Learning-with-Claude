"""日誌帳單拆成寫入與保存，再試四種省法：省多少、弄丟什麼。

只有「每月 14.8 萬、保留 90 天」來自 costs.csv；量、單價、組成都是本章的假設，請換成你們帳單上的數字。
"""
import random

from ch02.text import pad
from ch09.explode import ORDERS_A_DAY, PAY, RESULT
from srelab.data import rows

GB, WRITE, KEEP = 800, 80, 35                       # 每月寫入 GB；寫入每 GB 元；保存每 GB 每月元
LINE, LINES_PER_ORDER = 500, 6                      # 一行幾個位元組；一筆訂單留下幾行
MIX = {"健康檢查": 0.30, "活動頁成功": 0.40, "除錯": 0.15, "訂單": 0.10, "錯誤": 0.03, "稽核": 0.02}
FAIL = 0.004                                        # 訂單失敗的比例
W = (32, 10, 14, 14, 14)


def cost(gb, days):
    """一種日誌每月多少錢：寫入一次，加上隨時都有 days 天份放在那裡。"""
    return gb * WRITE + gb * days / 30 * KEEP


def bill(keep=None, days=None):
    """keep: 各類留多少比例（沒寫的全留）；days: 各類保留幾天（沒寫的 90）。"""
    return sum(cost(GB * share * (keep or {}).get(k, 1), (days or {}).get(k, 90)) for k, share in MIX.items())


def by_line(rng, p):
    """每一行各自擲骰子。整筆訂單的每一行都在，才算查得到經過。"""
    return lambda failed: all(rng.random() < p for _ in range(LINES_PER_ORDER))


def by_order(rng, p, keep_failed=False):
    """整筆一起決定；keep_failed 表示失敗的一定留。"""
    return lambda failed: (keep_failed and failed) or rng.random() < p


def found(rng, rule, n=200_000):
    """回傳 (失敗的訂單, 成功的訂單) 各有多少比例查得到完整經過。"""
    hit, all_ = [0, 0], [0, 0]
    for _ in range(n):
        failed = rng.random() < FAIL
        all_[failed] += 1
        hit[failed] += rule(failed)
    return hit[1] / all_[1], hit[0] / all_[0]


def pct(x):
    return f"{x:.0%}" if x == 0 or x >= 0.01 else "不到 1%"


def show(title, money, rule, days, rng):
    bad, good = found(rng, rule)
    print("  " + "".join(pad(c, w, i > 0) for i, (c, w) in enumerate(zip(
        (title, f"{money:,.0f}", pct(bad), pct(good), f"{days} 天"), W))))


def main():
    now = int(next(r["monthly_ntd"] for r in rows("costs") if r["item"] == "日誌"))
    if round(bill()) != now:
        raise SystemExit(f"假設湊不出帳單：算出 {bill():,.0f}，帳單 {now:,}")
    print(f"[現在的帳單] 每月 {now:,} 元＝寫入 {GB * WRITE:,}＋保存 90 天 {GB * 3 * KEEP:,}")
    print("  " + "　".join(f"{k} {bill() * s:,.0f}" for k, s in MIX.items()))
    rng, everything = random.Random(9), lambda failed: True
    print("[四種省法] 查得到完整經過的訂單")
    print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate(zip(
        ("做法", "每月", "失敗的訂單", "成功的訂單", "訂單留多久"), W))))
    show("現在", bill(), everything, 90, rng)
    tenth = dict.fromkeys(MIX, 0.1)
    show("每一行隨機留一成", bill(tenth), by_line(rng, 0.1), 90, rng)
    show("每一筆隨機留一成", bill(tenth), by_order(rng, 0.1), 90, rng)
    show("全部只保留 14 天", bill(days=dict.fromkeys(MIX, 14)), everything, 14, rng)
    show("照用途分級", bill({"健康檢查": 0, "除錯": 0, "活動頁成功": 0.1}, {"活動頁成功": 14}), everything, 90, rng)
    print("[同一個問題放在哪裡] 想知道「哪一筆、哪一場出事」")
    orders, cells = ORDERS_A_DAY * 30, len(RESULT) * len(PAY)
    text = GB * MIX["訂單"] * 22 / LINE
    print(f"  指標加「訂單編號」標籤，30 天　{orders * 9:>9,} 條時間序列，而且每天多 {ORDERS_A_DAY * 9:,} 條")
    print(f"  指標加「場次」標籤，120 場　　 {120 * cells * 9:>9,} 條時間序列，不會再長")
    print(f"  訂單日誌加「訂單編號」欄位　　每行多 22 位元組，每月多 {cost(text, 90):,.0f} 元")


if __name__ == "__main__":
    main()
