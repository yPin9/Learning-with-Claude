"""INC-24：6% 的訂單失敗 102 分鐘，三條規則都沒有響。拆開看為什麼，再比較三種補法。

重抽：沿用二月每分鐘的送出次數，只重抽哪幾筆失敗。這樣才分得出「規則抓不到」和「這次運氣不好」。
"""
import random
from concurrent.futures import ProcessPoolExecutor
from statistics import median

from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import rows
from srelab.slo import RULES, Series, burn, factor, firing

GOAL, BASE, SICK = T.TARGET["checkout"], T.BASE_BAD["checkout"], 0.06
A, Z = T.minute("2027-02-05 15:10"), T.minute("2027-02-05 16:52")
SHIP = T.minute("2027-02-05 15:04")                              # changes.csv 的 C-249
GATES = [T.minute(t) for t, _, _ in T.ONSALES]
TRIALS = 120
INSIDE = {m for g in GATES for m in range(g, g + 60)}            # 大型開賣第一小時，另有目標


def weekday(row):
    """拿掉開賣第一小時：分母和「平日下單 99.5%」這個目標用同一個。"""
    return [0 if m in INSIDE else n for m, n in enumerate(row)]


def redraw(total, rng, sick=True):
    return [sum(rng.random() < (SICK if sick and A <= m < Z else BASE) for _ in range(n)) for m, n in enumerate(total)]


def three(s, start, stop):
    """三條規則裡最早在 [start, stop) 響的那一分鐘。"""
    found = [a for f in slo.evaluate(s, GOAL).values() for a, b in f[1] if a < stop and b > start]
    return min(found, default=None)


def lower(s, start, stop):
    return min([a for a, b in firing(s, GOAL, 60, 5, 6, min_bad=3) if a < stop and b > start], default=None)


def release(total, bad, ship, stop):
    """上版後兩小時內，新版累積三次失敗，而且比例超過平常的五倍。"""
    n = k = 0
    for m in range(ship, min(ship + 120, stop, len(total))):
        n, k = n + total[m], k + bad[m]
        if k >= 3 and k / n > 5 * BASE:
            return m + 1


def groups(found, gap=60):
    """相隔一小時內的算同一次。"""
    n, last = 0, None
    for a, b in found:
        n, last = n + (last is None or a - last > gap), b
    return n


def trial(seed):
    """一個重抽的二月：三種做法各在第幾分鐘抓到；再抽一個沒有事故的二月，數誤報。"""
    rng = random.Random(seed)
    raw = T.load("checkout")[0]
    total = weekday(raw)
    bad = redraw(raw[:Z], rng)                                    # 算到事故結束
    s = Series(total[:Z], [b if n else 0 for n, b in zip(total, bad)])
    found = three(Series(raw[:Z], bad), A, Z), three(s, A, Z), lower(s, A, Z), release(total, bad, SHIP, Z)
    calm = redraw(total, rng, sick=False)
    c = Series(total, calm)
    ships = [T.minute(r["time"]) for r in rows("changes") if r["service"] == "order" and r["kind"] == "code" and r["time"] >= "2027-02-01"]
    paged = groups(sorted(x for act, f in slo.evaluate(c, GOAL).values() if act == "page" for x in f))
    noise = (None, paged,
             groups(firing(c, GOAL, 60, 5, 6, min_bad=3)), sum(release(total, calm, x, T.MINUTES) is not None for x in ships))
    return [f and f - A for f in found], noise, len(ships)


def outage(at, split):
    """把一段四小時的全停放進 2/5，看叫人的兩條規則幾分鐘後響。"""
    total, bad = map(list, T.load("checkout"))
    m0 = T.minute(at)
    for m in range(m0, m0 + 240):
        bad[m] = total[m]
    s = Series(weekday(total), weekday(bad)) if split else Series(total, bad)
    hits = [a for act, f in slo.evaluate(s, GOAL).values() if act == "page" for a, b in f if b > m0 and a < m0 + 240]
    return min(hits) - m0


def main():
    total, bad = T.load("checkout")
    mixed, split = Series(total, bad), Series(weekday(total), weekday(bad))
    print(f"[天花板] 失敗 6% 的燃燒率是 {SICK / (1 - GOAL):.0f}；最快那條要超過 {factor(.02, 1):.2f}，也就是失敗 {factor(.02, 1) * (1 - GOAL):.2%}")
    print(f"[INC-24 那 102 分鐘] 送出 {sum(total[A:Z])} 次，失敗 {sum(bad[A:Z])} 次；照 6% 平均應該有 {SICK * sum(total[A:Z]):.0f} 次")
    print("[每條規則最接近門檻的一刻] 長窗裡的失敗 ÷ 送出")
    print("  " + pad("長窗", 8) + "".join(pad(h, 24, True) for h in ("含開賣第一小時", "不含開賣第一小時")) + pad("門檻", 8, True))
    for _, lo, _, sp, _ in RULES:
        cells = []
        for s in (mixed, split):
            t, b = max((s.window(m, lo) for m in range(A, Z + 1)), key=lambda x: burn(*x, GOAL))
            cells.append(f"{b} ÷ {t:,} → {burn(t, b, GOAL):.2f}")
        print("  " + pad(f"{lo // 60} 小時", 8) + "".join(pad(c, 24, True) for c in cells) + pad(f"{factor(sp, lo / 60):.2f}", 8, True))

    with ProcessPoolExecutor(3) as ex:
        out = list(ex.map(trial, range(TRIALS), chunksize=10))
    ships = out[0][2]
    print(f"[重抽 {TRIALS} 個二月] 訂單服務二月上版 {ships} 次")
    print("  " + pad("做法", 34) + "".join(pad(h, w, True) for h, w in (("抓到", 8), ("多久抓到", 12), ("每月誤報", 12))))
    for i, name in enumerate(("現在的三條，含開賣第一小時", "現在的三條，不含", "快規則門檻 6，至少 3 次失敗，不含", "上版後兩小時內，新版 3 次失敗")):
        hit = [f[i] for f, _, _ in out if f[i] is not None]
        print("  " + pad(name, 34) + pad(f"{len(hit) / len(out):.0%}", 8, True)
              + pad(f"{median(hit):.0f} 分" if hit else "—", 12, True) + pad("" if out[0][1][i] is None else f"{sum(n[i] for _, n, _ in out) / len(out):.2f}", 12, True))
    got = [three(mixed, A, Z), three(split, A, Z), lower(split, A, Z), release(weekday(total), weekday(bad), SHIP, Z)]
    print("  真正發生的那一次，照上面的順序：" + "、".join("沒響" if g is None else f"{g - A} 分" for g in got) + "（當天是 58 分）")

    print("[開賣之後的盲區] 2/5 某個時刻訂單全部失敗，幾分鐘後叫人")
    print("  " + pad("全停開始", 12) + pad("含開賣第一小時", 18, True) + pad("不含", 8, True))
    for at in ("13:00", "13:15", "13:30", "14:00", "15:00"):
        print("  " + pad(at, 12) + "".join(pad(f"{outage('2027-02-05 ' + at, x)} 分", w, True) for x, w in ((False, 18), (True, 8))))


if __name__ == "__main__":
    main()
