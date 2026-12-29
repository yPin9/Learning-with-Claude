"""把自己做過的決定攤開來數。decisions.csv 是從課文挑的，不是抽樣。"""
import csv
import sys
from pathlib import Path

HEARD, RESULT = ("事前談", "事後", "隨口說", "從別人那裡", "從檔案"), ("沒寫預測", "落空", "成立", "停損", "未到期")


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        rs = list(csv.DictReader(f))
    if not rs: raise ValueError("沒有任何一筆決定")
    for n, r in enumerate(rs, 2):
        if not all(r.values()): raise ValueError(f"第 {n} 行有空格")
        if r["heard"] not in HEARD or r["result"] not in RESULT: raise ValueError(f"第 {n} 行的分類不認得")
        if (r["predicted"] == "否") != (r["result"] == "沒寫預測"): raise ValueError(f"第 {n} 行：有沒有寫預測，前後對不上")
    return rs


if __name__ == "__main__":
    try: rs = load(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("decisions.csv"))
    except ValueError as e: sys.exit(f"✗ {e}")
    first = lambda xs: f"{sum(r['heard'] == '事前談' for r in xs)}/{len(xs)}"
    print(f"[{len(rs)} 個影響到別人的決定] 事前和最受影響的人談過：{first(rs)}")
    print("  坐哪個位子：" + "｜".join(f"{s} {first([r for r in rs if r['seat'] == s])}" for s in ("主管", "總監", "CTO")))
    print("  有寫預測的：" + first([r for r in rs if r["predicted"] == "是"]) + "｜沒寫預測的：" + first([r for r in rs if r["predicted"] == "否"]))
    done = [r["result"] for r in rs if r["result"] in ("落空", "成立", "停損")]
    print(f"  寫了預測而且到期 {len(done)} 筆：落空 {done.count('落空')}、停損 {done.count('停損')}、成立 {done.count('成立')}")
    print("[沒有事前談的]")
    for r in rs:
        if r["heard"] != "事前談": print(f"  {r['date']}  {r['decision']}｜{r['most_affected']}：{r['heard']}")
