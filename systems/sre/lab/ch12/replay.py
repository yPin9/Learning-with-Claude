"""把二月重放一次：當天真正響的告警，對照三組燃燒率規則。"""
import csv
from pathlib import Path

from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import rows
from srelab.slo import Series, burn

DATA = Path(__file__).resolve().parent.parent / "data"
ZH = {"fast": "快", "medium": "中", "slow": "慢"}
INC = {"INC-24": "checkout", "INC-25": "checkout", "INC-26": "browse"}


def old_rule():
    """事故紀錄只寫「10 分鐘平均超過 20%」。假設它平均的是每分鐘的失敗比例，再持續 5 分鐘才響。"""
    with open(DATA / "inc25" / "metrics.csv", encoding="utf-8") as f:
        minutes = list(csv.DictReader(f))
    rate = [0.0] * 9 + [int(r["bad"]) / max(1, int(r["good"]) + int(r["bad"])) for r in minutes]
    out, since = [], None
    for i, r in enumerate(minutes):
        avg = sum(rate[i:i + 10]) / 10
        since = i if since is None and avg > 0.2 else since
        out.append((r["time"], int(r["bad"]), rate[i + 9], avg, since is not None, since is not None and i - since >= 5))
    return out


def clock(m, base=None):
    t = T.when(m)
    return f"{t:%m/%d %H:%M}" if base is None else f"{t:%H:%M}"


def main():
    print("[舊規則為什麼 12:09 才響] 每分鐘結束時算一次")
    s = Series(*T.load("checkout"))
    print("  " + "".join(pad(h, w, r) for h, w, r in (("這一分鐘", 10, False), ("失敗", 8, True), ("10 分鐘平均", 14, True), ("舊規則", 20, True), ("一小時燃燒率", 16, True))))
    lost = 0
    for t, bad, _, avg, hot, rings in old_rule()[:10]:
        lost += bad
        m = T.minute(f"2027-02-19 {t}") + 1
        word = "響" if rings else "超過 20%，等 5 分鐘" if hot else "還沒"
        print("  " + pad(t, 10) + pad(f"{bad:,}", 8, True) + pad(f"{avg:.0%}", 14, True) + pad(word, 20, True) + pad(f"{burn(*s.window(m, 60), .995):.0f}", 16, True))
        if rings:
            break
    first = {a["incident"]: a for a in reversed(rows("alerts")) if a["incident"]}
    log = {r["id"]: r for r in rows("incidents")}
    print("[三起事故] 從開始算起幾分鐘")
    print("  " + pad("", 8) + "".join(pad(h, 14, True) for h in ("當天", "快（叫人）", "中（叫人）", "慢（開票）")))
    for inc, j in INC.items():
        a = T.minute(log[inc]["start"])
        z = a + int(log[inc]["mitigate_min"])
        ev = slo.evaluate(Series(*T.load(j)), T.TARGET[j])
        cells = [f"{T.minute(first[inc]['time']) - a} 分" if inc in first else f"客戶 {log[inc]['detect_min']} 分"]
        for name in ZH:
            hit = next((x for x, y in ev[name][1] if x < z and y > a), None)
            cells.append("沒響" if hit is None else f"{hit - a} 分")
        print("  " + pad(inc, 8) + "".join(pad(c, 14, True) for c in cells))
    print("[2/19 中午，一場事故響了幾次]")
    a = T.minute("2027-02-19 12:01")
    noon = sorted((x, y, T.NAMES[j], ZH[n], act) for j in ("checkout", "browse") for n, (act, f) in slo.evaluate(Series(*T.load(j)), T.TARGET[j]).items()
                  for x, y in f if a <= x <= a + 60)
    for x, y, j, n, act in noon:
        print(f"  {clock(x, a)}～{clock(y, a)}　{pad(j, 9)}{n}　{'叫人' if act == 'page' else '開票'}")
    print("[INC-26] 查活動，目標 99.9%")
    b = Series(*T.load("browse"))
    start = T.minute("2027-02-23 20:15")
    total = b.all()[0]
    for label, m in (("慢的那條響", T.minute("2027-02-23 23:25")), ("中的那條響", T.minute("2027-02-23 23:41")), ("客戶來說", start + 1730)):
        lost = b.window(m, m - start)[1]
        print(f"  {pad(label, 12)}{clock(m)}　一小時燃燒率 {burn(*b.window(m, 60), .999):4.1f}　這起事故已用掉 {lost / slo.budget(total, .999):.1%} 的月預算")
    cold = slo.evaluate(b, .999)["slow"][1][0]
    t, k = b.window(cold[0], 4320)
    print(f"[誤報] {clock(cold[0])} 查活動的慢規則響了 {cold[1] - cold[0]} 分鐘：資料才 {cold[0]} 分鐘，{t} 次裡失敗 {k} 次")


if __name__ == "__main__":
    main()
