"""一位設計師服務三個小隊的排隊模擬。時數、件數、往返次數全部是假設，請換成你自己的。
用法：uv run python ch24/queue_sim.py [curve|ways|hire ...]"""
import heapq
import sys
import numpy as np

WEEKS = 40_000        # 模擬很長的時間，讓平均值穩定；不是預測四萬週
JOB = 6.0             # 一件設計平均 6 小時；時數用指數分布，多數較短、少數很長


def simulate(streams, hours, designers=1, seed=24):
    """先到先做的一條隊伍。hours＝每位設計師每週真正能做設計的時數，所有時間都換算成工作天。
    streams：每一種工作 (哪一隊, 每週幾件, 平均時數, 做完後平均被問幾次, 每次回答幾小時)"""
    rng = np.random.default_rng(seed)
    day = hours / 5                                   # 一個工作天有幾小時能做設計
    heap, n = [], 0
    for team, rate, size, asks, ask_h in streams:
        k = rng.poisson(rate * WEEKS)
        for at in rng.uniform(0, WEEKS * 5, k):
            heap.append((at, n, team, rng.exponential(size) / day, asks, ask_h)); n += 1
    heapq.heapify(heap)
    free, busy, first, blocked = [0.0] * designers, 0.0, {}, {}
    while heap:
        at, _, team, dur, asks, ask_h = heapq.heappop(heap)
        start = max(at, heapq.heappop(free))
        heapq.heappush(free, start + dur)
        busy += dur
        if asks is None:                              # 開發中跑回來問的問題：等待＋回答，開發都停著
            blocked[team] = blocked.get(team, 0) + start - at + dur
            continue
        first.setdefault(team, []).append(start - at)
        blocked.setdefault(team, 0)
        for _ in range(rng.poisson(asks)):            # 設計做完後五天內，開發陸續發現要問的事
            heapq.heappush(heap, (start + dur + rng.uniform(0, 5), n, team, ask_h / day, None, 0)); n += 1
    return busy / (WEEKS * 5 * designers), first, {t: blocked[t] / len(first[t]) for t in first}


def curve():
    print("[利用率與等待] 一位設計師、每件平均 6 小時、每週能做設計 25 小時")
    print("  利用率   公式算的平均等待   模擬的平均等待   十件裡最久的一件至少等")
    for u in (0.5, 0.7, 0.8, 0.9, 0.95):
        _, first, _ = simulate([("全部", u * 25 / JOB, JOB, 0, 0)], 25)
        w = np.array(first["全部"])
        theory = u / (1 - u) * JOB / 5                # M/M/1：等待＝ρ/(1−ρ)×平均時數；25/5＝每天 5 小時
        print(f"  {u:>5.0%} {theory:>12.1f} 天 {w.mean():>14.1f} 天 {np.percentile(w, 90):>16.1f} 天")


T, LOW = ("作業隊", "資源隊", "系統隊"), 0.4           # 每隊每週提 1 件；四成是低風險畫面
HANDOFF = [(t, 1.0, JOB, 2.0, 0.75) for t in T]        # 交接：做完丟過牆，平均被問 2 次、每次 45 分鐘
TOGETHER = [(t, 1.0, JOB + 1, 0.5, 0.75) for t in T]   # 一起做：先和工程師談 1 小時，往返降到 0.5 次
TRIAGE = [(t, 1 - LOW, JOB + 1, 0.5, 0.75) for t in T] + [(t, LOW, 0.5, 0, 0) for t in T]  # 低風險的只諮詢 0.5 小時
EMBED = [("作業隊", 1.0, JOB + 1, 0.5, 0.75)] + [(t, 1 - LOW, JOB, 2.0, 0.75) for t in T[1:]]
EMBED_H = 40 - 6 - 3 - 3                               # 共用工作 6、跟一隊的會議 3（Ch 35 的假設），再留 3 小時給另外兩隊諮詢低風險畫面


def line(name, streams, hours, designers=1):
    u, first, blocked = simulate(streams, hours, designers)
    w = np.concatenate([first[t] for t in T])
    b = np.average([blocked[t] for t in T], weights=[len(first[t]) for t in T])
    print(f"  {name}｜{u:.0%}｜{w.mean():.1f}｜{np.percentile(w, 90):.1f}｜{b:.1f}")
    return blocked


def ways():
    paper = 3 * JOB / 25
    print(f"[四種做法] 每隊每週提 1 件；只算畫稿，利用率看起來是 {paper:.0%}")
    print("  做法｜實際利用率｜開工前平均等幾天｜最久的一成至少等幾天｜每件開發中停工幾天")
    line("交接：畫完丟過牆", HANDOFF, 25)
    line("一起做：先談 1 小時", TOGETHER, 25)
    line("一起做＋低風險不排隊", TRIAGE, 25)
    b = line("嵌入作業隊，另兩隊只收高風險", EMBED, EMBED_H)
    print(f"  「一起做」多花 1 小時；往返要從 2 次降到 {(2 * 0.75 - 1) / 0.75:.2f} 次以下，設計師的總時數才會變少")
    print("  嵌入時各隊每件停工：" + "、".join(f"{t} {b[t]:.1f} 天" for t in T))


def hire():
    print("[加人還是改做法]")
    line("交接，一位設計師", HANDOFF, 25)
    line("交接，兩位設計師共用一條隊伍", HANDOFF, 25, 2)
    line("一起做＋低風險不排隊，一位設計師", TRIAGE, 25)
    print("[同樣的做法，需求多兩成]")
    more = lambda s: [(t, r * 1.2, *rest) for t, r, *rest in s]
    u = sum(r * (z + a * h) for _, r, z, a, h in more(HANDOFF)) / 25
    print(f"  交接：每週需要的時數是能用時數的 {u:.0%}，隊伍只會越排越長，沒有平均值可報")
    line("一起做＋低風險不排隊", more(TRIAGE), 25)


for f in sys.argv[1:] or ["curve", "ways", "hire"]:
    {"curve": curve, "ways": ways, "hire": hire}[f]()
