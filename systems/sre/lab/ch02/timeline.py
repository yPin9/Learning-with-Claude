"""INC-25：把聊天室的發言和同一分鐘的指標並排。加 --all 印出每一則。"""
import sys

from ch02.text import pad
from srelab.data import rows

KEY = ("11:59", "12:03", "12:04", "12:09", "12:12", "12:17", "12:21", "12:26", "12:31", "12:33", "12:39", "12:41", "12:46",
       "12:48", "13:20", "14:02")
MOMENTS = (("12:01", "第一筆訂單開始失敗"), ("12:03", "客服轉述使用者的反映"), ("12:09", "第一張告警"), ("12:12", "值班的人接手"),
           ("12:31", "有了指揮"), ("12:41", "有人去看座位服務的隊伍"), ("12:46", "候位室降到 10%，清掉隊伍"))


def load():
    return {r["time"]: {k: float(v) for k, v in r.items() if k != "time"} for r in rows("inc25/metrics")}


def cells(m):
    """一分鐘的指標。沒有那一分鐘的資料就明講，不補 0。"""
    if m is None:
        return pad("沒有指標資料", 40)
    done = m["good"] + m["bad"]
    rate = f"{m['good'] / done:.0%}" if done else "—"
    return (pad(f"{m['offered']:,.0f}", 8, True) + pad(rate, 8, True) + pad(f"{m['held'] / m['offered']:.0%}", 10, True)
            + pad(f"{m['seat_per_order']:.1f}", 10, True) + "    ")


def main():
    met, chat = load(), rows("inc25/chat")
    print("  " + pad("時間", 6) + pad("訂單／分", 8, True) + pad("成功率", 8, True) + pad("被擋在外", 10, True)
          + pad("打座位", 10, True) + "    聊天室")
    seen = 0
    for r in chat:
        if "--all" in sys.argv or r["time"] in KEY:
            seen += 1
            print("  " + pad(r["time"], 6) + cells(met.get(r["time"])) + f"{r['who']}：{r['text']}")
    if "--all" not in sys.argv:
        print(f"  （{len(chat)} 則裡的 {seen} 則；成功率只算放進來的訂單，「打座位」是每筆訂單讓座位服務被打幾次）")
    order = sorted(met)
    print("[每拖一段，多了多少次失敗的送出]")
    fails = 0
    for (a, name), (b, _) in zip(MOMENTS, MOMENTS[1:] + (("13:30", ""),)):
        span = [t for t in order if a <= t < b]
        n = sum(met[t]["bad"] for t in span)
        fails += n
        if b == "13:30":
            print(f"  {a} {name}：之後只剩 {n:,.0f} 次，累計 {fails:,.0f} 次")
        else:
            print(f"  {a} {pad(name, 26)}到下一步 {len(span):2} 分鐘　失敗 {n:7,.0f} 次")
    print("[什麼時候算恢復] 三種說法")
    ok = lambda t: met[t]["good"] / max(1, met[t]["good"] + met[t]["bad"])
    after = [t for t in order if t >= "12:46"]
    first = lambda cond: next(t for i, t in enumerate(after) if all(cond(x) for x in after[i:]))
    print(f"  放進來的訂單幾乎都成功：{first(lambda t: ok(t) > 0.99)}")
    print(f"  想買的人有一半以上進得來：{first(lambda t: met[t]['held'] < 0.5 * met[t]['offered'])}")
    print(f"  不再擋任何人：{first(lambda t: met[t]['held'] == 0)}")
    print(f"  12:46 到 13:19 被擋在排隊頁的次數：{sum(met[t]['held'] for t in after):,.0f}")


if __name__ == "__main__":
    main()
