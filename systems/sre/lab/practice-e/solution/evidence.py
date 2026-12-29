"""示範解答用到的依據。用法：uv run python practice-e/solution/evidence.py（看了就沒有第二次）"""
import sqlite3
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch02.text import pad                                               # noqa: E402
from ch29.gate import judge                                             # noqa: E402
from check import counts                                                # noqa: E402
from scene import BREAK, CLEANUP, HIT, Scene, clone                     # noqa: E402

sc = Scene()
c = counts(sc)
a, o, (n2, n1) = c["all"], c["others"], c["no_seat"]
print("[同一段時間、同一個判定器，三種數法] 14:20:07～14:41 看訂單頁")
for name, x in (("只數 500", a), ("數「沒看到自己座位」", (a[0], n2, a[2], n1)), ("只看座位沒被刪的訂單", o)):
    print(f"  {pad(name, 24)}新版 {x[1]:>2}／{x[0]:<4} 舊版 {x[3]:>2}／{x[2]:<4} → {judge(*x)}")

print("[日誌：誰動過 order_seats 的刪除]")
for (by, at), n in sorted(Counter((x["by"], x["at"][11:16]) for x in sc.log if x["op"] == "delete").items(), key=lambda x: -x[1]):
    print(f"  {pad(by, 18)}{at}　{n:,} 列")

clash, sold = set(sc.clash()), [x for x in sc.log if x["at"] > BREAK and x["op"] == "insert"]
print("[又賣給別人的座位] " + "、".join(
    f"{t} {len({x['row']['seat_id'] for x in sold if x['table'] == 'order_seats' and x['at'][11:16] <= t} & clash)} 個"
    for t in ("14:25", "14:35", "14:41", "14:50")))
hit = [x["row"] for x in sold if x["table"] == "orders" and x["row"]["event_id"] in HIT]
print(f"  這三場半小時賣了 {len(hit)} 筆，票款每分鐘約 {sum(r['amount'] for r in hit) / 30:,.0f} 元；全部八場 {sum(x['table'] == 'orders' for x in sold)} 筆")
want, both = sc.want(), sc.clash()
first = Counter(old for old, _ in both.values())
size = Counter(r[1] for r in want.values())
print(f"  {len(both)} 個座位＝原本 {len(first)} 筆訂單、後來 {len({n for _, n in both.values()})} 筆；"
      f"原本的訂單裡 {sum(first[k] == size[k] for k in first)} 筆全部的座位都被買走，{sum(first[k] < size[k] for k in first)} 筆只剩一部分")

print("[那一句 SQL] 條件一樣，先改成 SELECT 數數看")
ask = CLEANUP.replace("DELETE", "SELECT count(*)", 1)
empty = clone(sc.pre)
empty.execute("DELETE FROM refunds")
for name, db, q in (("原句", sc.pre, ask), ("測試環境（沒有退款資料）", empty, ask),
                    ("寫成 refunds.order_id", sc.pre, ask.replace("SELECT order_id FROM refunds", "SELECT refunds.order_id FROM refunds")),
                    ("寫成 refunds.order_ref", sc.pre, ask.replace("SELECT order_id FROM refunds", "SELECT refunds.order_ref FROM refunds"))):
    try:
        said = f"{db.execute(q).fetchone()[0]:,} 列"
    except sqlite3.OperationalError as e:
        said = f"報錯：{e}"
    print(f"  {pad(name, 28)}{said}")
