"""逛一圈工廠：每份資料對應一個真的會遇到的問題。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import txt, world  # noqa: E402

fee, _ = world.fee_change()
print("[降外送費] 全台每週單數（千單），┊＝第 80 週降價")
print(txt.line({"*": fee.y}, rows=9, cols=60, vline=80, fmt="{:>6.0f}"))
ab, _ = world.checkout_ab()
print("[訂單金額] 有下單的人，兩週花多少（NT$）")
paid = ab.spend[ab.spend > 0]
print(txt.hist(paid, bins=10, lo=0, hi=2000, cols=36, fmt="{:>6.0f}", mark={"平均": paid.mean(), "中位數": paid.median()}))
shop, _ = world.shops()
rate = shop.late / shop.orders
worst = shop.assign(rate=rate).sort_values("rate", ascending=False).head(5)
print("[遲到率最高的五家店]")
print(txt.table([[f"#{r.shop:.0f}", f"{r.orders:.0f}", f"{r.late:.0f}", f"{100 * r.rate:.0f}%"] for r in worst.itertuples()], ["店", "單數", "遲到", "遲到率"]))
print(f"  全部 {len(shop)} 家的單數中位數是 {shop.orders.median():.0f}")
