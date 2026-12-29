"""從「訂單 p95 超過 800 毫秒」走到一筆訂單，再走回全體。最後看標頭沒有傳下去時會怎樣。"""
from collections import defaultdict
from statistics import mean

from ch02.text import pad
from ch10.shop import run
from srelab.sim import pct

BAR = 36


def traces(lines):
    out = defaultdict(list)
    for x in lines:
        out[x["trace_id"]].append(x)
    return {k: sorted(v, key=lambda x: (x["start"], -x["ms"])) for k, v in out.items()}


def self_ms(row, rows):
    """自己花的時間：總長減掉被它包在裡面、下一層的時間。日誌沒有記父子關係，用時間的包含關係推。"""
    inside = lambda r, o: r["ms"] < o["ms"] and r["start"] >= o["start"] - 0.002 and r["ts"] <= o["ts"] + 0.002
    inner = [r for r in rows if inside(r, row)]
    direct = [r for r in inner if not any(inside(r, o) for o in inner)]
    return row["ms"] - sum(r["ms"] for r in direct)


def draw(rows):
    t0, total = min(r["start"] for r in rows), max(r["ts"] for r in rows) - min(r["start"] for r in rows)
    print("  " + pad("服務", 10) + pad("結果", 6) + pad("開始", 8, True) + pad("總長", 8, True) + pad("自己花的", 10, True))
    for r in rows:
        a, w = int((r["start"] - t0) / total * BAR), max(1, round(r["ms"] / 1000 / total * BAR))
        print("  " + pad(r["service"], 10) + pad(str(r["code"]), 6) + pad(f"{(r['start'] - t0) * 1000:.0f}", 8, True)
              + pad(f"{r['ms']:.0f}", 8, True) + pad(f"{max(0, self_ms(r, rows)):.0f}", 10, True) + "   " + " " * a + "█" * w)


def main():
    lines = run()
    edge = [x for x in lines if x["service"] == "edge"]
    bad = [x for x in edge if x["code"] != 200]
    good = [x for x in edge if x["code"] == 200]
    p95 = lambda rows: f"{round(pct([r['ms'] for r in rows], 95), -1):,.0f}"
    print(f"[1 告警] 訂單 p95 超過 800 毫秒：現在是 {p95(edge)}")
    print(f"[2 指標，按結果切開] 成功 {len(good)} 筆，p95 {p95(good)} 毫秒；失敗 {len(bad)} 筆（{len(bad) / len(edge):.0%}），p95 {p95(bad)} 毫秒")
    t = traces(lines)
    rows = t[bad[0]["trace_id"]]
    print(f"[3 追蹤] 挑一筆失敗的，編號 {bad[0]['trace_id'][:8]}…（毫秒）")
    draw(rows)
    mine = next(r for r in rows if r["service"] == "order")
    print("[4 日誌] 同一個編號、訂單服務那一行")
    print("  " + ", ".join(f"{k}={mine[k]}" for k in ("code", "version", "coupon", "error")))
    print("[5 回到全體] 這一筆能代表其他的嗎")
    for flag, name in ((True, "帶折扣碼"), (False, "沒有折扣碼")):
        group = [x for x in lines if x["service"] == "order" and x["coupon"] is flag]
        print(f"  {name}　{len(group):>3} 筆，失敗 {sum(x['code'] != 200 for x in group)}")

    skew = [dict(r, start=r["start"] - 0.2, ts=r["ts"] - 0.2) if r["service"] == "seat" else r for r in rows]
    print("[時鐘不準] 同一筆，座位服務的時鐘慢了 200 毫秒")
    draw(sorted(skew, key=lambda r: r["start"]))

    lines = run(forget=True)
    edge = [x for x in lines if x["service"] == "edge"]
    bad = [x for x in edge if x["code"] != 200]
    t = traces(lines)
    print("[入口沒有把編號傳下去]")
    print(f"  {len(edge)} 筆請求，追蹤系統看到 {len(t)} 條軌跡；{len(bad)} 筆失敗裡，從入口走得到訂單服務的有 "
          f"{sum(any(r['service'] == 'order' for r in t[b['trace_id']]) for b in bad)} 筆")
    order = [x for x in lines if x["service"] == "order"]
    near = mean(sum(o["start"] >= b["start"] and o["ts"] <= b["ts"] for o in order) for b in bad)
    print(f"  改用時間去猜：每一筆失敗，平均有約 {round(near, -1):.0f} 筆訂單日誌落在同一段時間裡")


if __name__ == "__main__":
    main()
