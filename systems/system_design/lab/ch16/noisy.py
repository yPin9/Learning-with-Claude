"""吵鬧鄰居：16 個資料庫位置、檔期最忙一小時，一家店的讀取變成 10 倍時，別人等多久？
簡化：只模擬讀取（查詢頁＋API）；寫入固定占掉 2 個位置；服務時間是平均 36 ms 的指數分布；沒有重試。"""
import random
import sys
from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush

sys.path.insert(0, ".")
from ch01.options import INDEX_FACTOR, PAGE_MS
from ch15.keys import tenants
from sdlab import case
from sdlab.stats import pct, table

SLOTS, SERVICE = case.DB_SLOTS - 2, PAGE_MS * INDEX_FACTOR / 1000
LIMIT_S = .250                                           # QS2：我們的入口 95% 在 250 ms 內
E, BIG = "大象", "T0835"
LOUD = 10                                                # 吵的那一家，流量變成幾倍


@dataclass
class Rule:
    turns: bool = False                                  # False：先來的先做。True：每家一條隊，輪流叫號
    cap: int = SLOTS                                     # 一般租戶最多同時占幾個位置
    elephant: int = SLOTS                                # 大象最多同時占幾個
    queue: int = 10 ** 9                                 # 每家最多幾個在等，超過就拒絕
    split: bool = False                                  # True：大象的位置只給大象，閒著也不借


RULES = {"共用一條隊伍": Rule(), "每家一條隊，輪流": Rule(turns=True), "硬切：大象 6、其他 8": Rule(elephant=6, split=True),
         "每家上限：一般 3、大象 8": Rule(cap=3, elephant=8, queue=20)}


def rates():
    """每家店每秒幾次讀取（查詢頁＋API），檔期最忙一小時。"""
    api = case.API_CALLS_PER_PARCEL / case.DAYS / 86_400
    r = {t: case.per_second(case.VIEWS_PER_PARCEL, v)[1] + v * case.PEAK_DAY * api for t, v in tenants().items()}
    n, peak = case.ELEPHANT["parcels_per_month"], case.ELEPHANT["peak_day"]
    return dict(r, **{E: case.per_second(case.VIEWS_PER_PARCEL, n, peak)[1] + n * peak * api})


def arrivals(r, seconds, rng):
    who, w = list(r), list(r.values()); total, t, out = sum(w), 0.0, []
    while (t := t + rng.expovariate(total)) < seconds: out.append(t)
    return list(zip(out, rng.choices(who, w, k=len(out))))


def simulate(trace, rule, rng):
    """回傳 {租戶: [延遲秒數，被拒絕的是 None]}。ready 裡是「有人在等，而且還沒到上限」的租戶，每家最多出現一次。"""
    free = {"象": rule.elephant, "共": SLOTS - rule.elephant} if rule.split else {"共": SLOTS}
    ready, busy, waiting, done, out, tick = {p: [] for p in free}, {}, {}, [], {}, 0

    def pool(w): return "象" if rule.split and w == E else "共"

    def line_up(w):
        nonlocal tick
        if waiting[w] and busy[w] < (rule.elephant if w == E else rule.cap): tick += 1; heappush(ready[pool(w)], (tick if rule.turns else waiting[w][0], w))

    def serve(now, p):
        while free[p] and ready[p]:
            _, w = heappop(ready[p]); at = waiting[w].popleft(); end = now + rng.expovariate(1 / SERVICE)
            free[p] -= 1; busy[w] += 1; heappush(done, (end, w)); out[w].append(end - at); line_up(w)

    def finish_until(t):
        while done and done[0][0] <= t:
            now, w = heappop(done); full = busy[w] == (rule.elephant if w == E else rule.cap); busy[w] -= 1; free[pool(w)] += 1
            if full: line_up(w)                          # 剛才因為到上限而離開 ready，現在排回去
            serve(now, pool(w))

    for at, w in trace:
        finish_until(at)
        if w not in waiting: waiting[w], busy[w], out[w] = deque(), 0, []
        if len(waiting[w]) >= rule.queue: out[w].append(None); continue
        waiting[w].append(at)
        if len(waiting[w]) == 1: line_up(w)
        serve(at, pool(w))
    finish_until(float("inf"))
    if any(waiting.values()): raise RuntimeError("還有人沒被服務")
    return out


def run(rule, loud=None, seconds=120, seed=case.SEED, times=LOUD):
    rng = random.Random(seed); r = rates()
    if loud: r[loud] *= times
    trace = arrivals(r, seconds, rng)
    out = simulate(trace, rule, rng); n = sum(len(v) for v in out.values())
    if n != len(trace): raise RuntimeError(f"進來 {len(trace)}，出去 {n}")
    return out


def group(out, who):
    """who：大象、T0835 或「其他」。被拒絕的算超過。"""
    v = [x for w, xs in out.items() for x in xs if (w == who if who in (E, BIG) else w not in (E, BIG))]
    ok = [x for x in v if x is not None]
    return dict(p95=pct(ok, 95) * 1000, good=sum(x <= LIMIT_S for x in ok) / len(v), refused=1 - len(ok) / len(v))


def show(x): return f"{x:,.0f}" if x < 10_000 else f"{x / 1000:.0f} 秒"


def main():
    r = rates(); total = sum(r.values())
    print(f"讀取每秒 {total:.0f} 次：大象 {r[E]:.0f}、{BIG} {r[BIG]:.0f}、其他 {total - r[E] - r[BIG]:.0f}；{SLOTS} 個位置，占用 {total * SERVICE / SLOTS:.0%}")
    print(f"{BIG} 變成 {LOUD} 倍：每秒 {total + (LOUD - 1) * r[BIG]:.0f} 次，占用 {(total + (LOUD - 1) * r[BIG]) * SERVICE / SLOTS:.0%}")
    rows = []
    for name, rule in RULES.items():
        for tag, loud in (("平常", None), ("吵", BIG)):
            o = run(rule, loud); g = [group(o, w) for w in (E, "其他", BIG)]
            rows.append((name if not loud else "", tag, *(show(x["p95"]) for x in g), *(f"{x['good']:.1%}" for x in g[:2]), f"{g[2]['refused']:.0%}"))
    print(f"[{BIG} 變成 {LOUD} 倍，兩分鐘] p95 毫秒；達標＝250 ms 內的比例")
    table(rows, ["規則", "", "大象", "其他店", BIG, "大象達標", "其他達標", f"{BIG} 被拒"], right=range(2, 8))
    print("[換大象吵] 大象變成 3 倍，大象的上限訂多少")
    rows = []
    for cap in (14, 10, 8, 7, 6, 5):
        rule = Rule(cap=3, elephant=cap, queue=20); quiet, loud = run(rule), run(rule, E, times=3)
        rows.append((cap, f"{group(quiet, E)['good']:.1%}", f"{group(quiet, E)['refused']:.1%}", f"{group(loud, '其他')['good']:.1%}", f"{group(loud, E)['refused']:.0%}"))
    table(rows, ["大象上限", "平常：大象達標", "平常：大象被拒", "大象吵：其他店達標", "大象吵：大象被拒"], right=range(5))


if __name__ == "__main__": main()
