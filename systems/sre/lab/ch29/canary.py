"""小量放行：給多少流量、看多久、和誰比、漏掉多少、誤停多少。"""
import random
from math import exp
from statistics import median, quantiles

from ch02.text import pad
from ch29.gate import WORST, judge, need
from srelab import traffic as T

OK = T.BASE_BAD["checkout"]
QUIET = 2.4                                        # 平日下午三點，每分鐘送出幾筆訂單


def draw(n, p, rng):
    return rng.binomialvariate(n, p)


def arrivals(lam, rng):
    """平均 lam 筆，實際來幾筆。"""
    if lam > 30:
        return max(0, round(rng.gauss(lam, lam**.5)))
    n, left = 0, rng.random()
    while left > (stay := exp(-lam)):
        n, left = n + 1, left * rng.random()
    return n


def split(rate, share, rng):
    """這一分鐘，新版與舊版各收到幾筆。"""
    return arrivals(rate * share, rng), arrivals(rate * (1 - share), rng)


def watch(rate, share, p_new, minutes, rng, rule, p_old=lambda m: OK):
    """每分鐘判定一次。回傳 (第幾分鐘停, 到那時新版失敗幾筆)；沒有停是 (None, 失敗數)。"""
    a = b = c = d = 0
    for m in range(1, minutes + 1):
        n, o = split(rate, share, rng)
        a, b, c, d = a + n, b + draw(n, p_new(m), rng), c + o, d + draw(o, p_old(m), rng)
        if rule(a, b, c, d):
            return m, b
    return None, b


def stop(a, b, c, d):
    return judge(a, b, c, d) == "停"


def hm(m):
    return "—" if m is None else f"{m:.0f} 分" if m < 120 else f"{m / 60:.1f} 小時"


def shares():
    print(f"[要看幾筆] 一次失敗都沒看到時，要 {need()} 筆才能說「沒有壞到 6%」；看到 1 次要 {need(1)} 筆；想抓 1% 的壞，要 {need(0, .01)} 筆")
    print("[給多少流量] 新版壞 6%，每分鐘判定一次，各跑 300 遍，取中位數")
    for rate, name in ((100, "每分鐘 100 筆的服務"), (QUIET, "開演的送出訂單，平日下午每分鐘 2.4 筆")):
        print(f"  {name}")
        print("    " + pad("新版的比例", 12) + "".join(pad(x, w, True) for x, w in (("湊滿樣本", 11), ("判定要停", 11), ("那時失敗", 10), ("再拖 44 分鐘", 14))))
        for share in (.01, .05, .10, .25, .50):
            rng = random.Random(1)
            got = [watch(rate, share, lambda m: WORST, 30_000, rng, stop) for _ in range(300)]
            at, hurt = median(g[0] for g in got), median(g[1] for g in got)
            print("    " + pad(f"{share:.0%}", 12) + pad(hm(need() / rate / share), 11, True) + pad(hm(at), 11, True)
                  + pad(f"{hurt:.0f} 筆", 10, True) + pad(f"＋{44 * rate * share * WORST:.1f} 筆", 14, True))
    n = QUIET * .05 * 10
    print(f"  A-39 的草稿：5%、看十分鐘 → 新版平均收到 {n:.1f} 筆；壞 6% 的版本，{(1 - WORST) ** n:.0%} 的機會一次失敗都看不到")


def compare():
    """放行到第 30 分鐘，付安開始不穩，新舊兩版一起失敗 4%。"""
    shaky = lambda base: lambda m: base + (.04 if m > 30 else 0)
    rules = {"看固定的線：失敗超過 1%": lambda a, b, c, d: b >= 3 and b / a > .01,
             "和昨天的同一時間比": lambda a, b, c, d: judge(a, b, 9000, 11) == "停",
             "和同時間的舊版比": stop}
    print("[和誰比] 每分鐘 100 筆、新版 10%、看兩小時，各 300 遍")
    print("  " + pad("判定方式", 28) + pad("好版本，平靜", 14, True) + pad("好版本，付安不穩", 18, True) + pad("壞版本，平靜", 14, True) + pad("壞版本，付安不穩", 18, True))
    for name, rule in rules.items():
        cells = []
        for p in (OK, WORST):
            for f in (lambda base: lambda m: base, shaky):
                rng = random.Random(2)
                cells.append(sum(watch(100, .1, f(p), 120, rng, rule, f(OK))[0] is not None for _ in range(300)) / 300)
        print("  " + pad(name, 28) + "".join(pad(f"停 {c:.0%}", w, True) for c, w in zip((cells[0], cells[1], cells[2], cells[3]), (14, 18, 14, 18))))


def nervous():
    """門檻太敏感的代價：好版本被冤枉。這裡讓舊版本來就有 1% 失敗，比較看得出差別。"""
    from ch29.gate import by_luck
    rules = {"看到 1 次失敗就停": lambda a, b, c, d: b >= 1,
             "機率 5% 以下就停，每分鐘看": lambda a, b, c, d: b > 0 and by_luck(a, b, c, d) < .05,
             "機率 5% 以下就停，只在最後看一次": None,
             "至少 3 次，而且機率 1% 以下": stop}
    print("[多敏感] 平常就有 1% 失敗的服務，每分鐘 100 筆、新版 10%、看兩小時，各 300 遍")
    print("  " + pad("停的條件", 36) + pad("冤枉好版本", 12, True) + pad("抓到壞 6%", 12, True) + pad("多久", 10, True))
    for name, rule in rules.items():
        cells = []
        for p in (.01, WORST):
            rng, at = random.Random(3), []
            for _ in range(300):
                if rule:
                    m, _ = watch(100, .1, lambda m: p, 120, rng, rule, lambda m: .01)
                else:
                    a, c = split(12000, .1, rng)
                    m = 120 if by_luck(a, draw(a, p, rng), c, draw(c, .01, rng)) < .05 else None
                at.append(m)
            hit = [m for m in at if m]
            cells.append((len(hit) / 300, median(hit) if hit else None))
        print("  " + pad(name, 36) + pad(f"{cells[0][0]:.0%}", 12, True) + pad(f"{cells[1][0]:.0%}", 12, True) + pad(hm(cells[1][1]), 10, True))


def rollout(total, ship, steps, auto, rng, p=WORST, blind=102):
    """steps：[(比例, 最少幾分鐘, 要不要等判定)]。回傳 (失敗幾筆, 幾分鐘後停或全量, 結局)。"""
    i = since = hurt = 0
    a = b = c = d = 0
    # 全量之後沒有同時間的舊版可以比，改拿放行前兩小時當對照
    past = sum(total[ship - 120:ship])
    halt = None
    for m in range(ship, len(total)):
        share, least, gated = steps[i]
        new = draw(total[m], share, rng) if share < 1 else total[m]
        bad = draw(new, p, rng)
        a, b, c, d, hurt, since = a + new, b + bad, c + total[m] - new, d + draw(total[m] - new, OK, rng), hurt + bad, since + 1
        if halt is None and auto and judge(a, b, *((c, d) if share < 1 else (past + c, d))) == "停":
            halt = m + 2                                       # 自動停：兩分鐘切回舊版
        if halt is None and not auto and m - ship + 1 >= blind:
            halt = m
        if halt is not None and m >= halt:
            return hurt, m - ship + 1, "停"
        if halt is None and i < len(steps) - 1 and since >= least and (not gated or judge(a, b, c, d) == "放大"):
            i, since = i + 1, 0
            if gated:
                a = b = c = d = 0
        elif i == len(steps) - 1 and (p == OK or since >= 1440):       # 全量之後最多再看一天
            return hurt, m - ship + 1, "全量"
    return hurt, None, "沒有結束"


PLANS = {
    "一次全換，照當天的反應": ([(1, 0, False)], False),
    "滾動四批，每批隔 2 分鐘，沒有人看": ([(.25, 2, False), (.5, 2, False), (.75, 2, False), (1, 0, False)], False),
    "5% 看十分鐘，再全量（草稿）": ([(.05, 10, False), (1, 0, False)], False),
    "一次全換，自動判定": ([(1, 0, False)], True),
    "5% → 50% → 全量，樣本夠才放大": ([(.05, 10, True), (.5, 10, True), (1, 0, False)], True),
    "50% → 全量，樣本夠才放大": ([(.5, 10, True), (1, 0, False)], True),
}


def replay():
    total = T.load("checkout")[0]
    whens = {"2/5 下午 3:04（真的那一次）": T.minute("2027-02-05 15:04"), "2/12 上午 11:50（開賣前十分鐘）": T.minute("2027-02-12 11:50")}
    print("[INC-24 換六種做法] 同一個壞 6% 的版本；失敗的訂單是中位數（最差的二十分之一）")
    for name, ship in whens.items():
        print("  " + pad(name, 38) + pad("失敗的訂單", 18, True) + pad("多久停", 10, True))
        for plan, (steps, auto) in PLANS.items():
            rng = random.Random(4)
            got = [rollout(total, ship, steps, auto, rng) for _ in range(200)]
            hurt = [g[0] for g in got]
            print("    " + pad(plan, 36) + pad(f"{median(hurt):,.0f}（{quantiles(hurt, n=20)[-1]:,.0f}）", 18, True) + pad(hm(median(g[1] for g in got)), 10, True))
    print("  好版本走完要多久（2/9 週二下午 2 點開始）")
    ship = T.minute("2027-02-09 14:00")
    for plan in list(PLANS)[-2:]:
        rng = random.Random(5)
        got = [rollout(total, ship, *PLANS[plan], rng, p=OK) for _ in range(200)]
        print("    " + pad(plan, 36) + pad(hm(median(g[1] for g in got if g[2] == "全量")), 28, True) + f"　被冤枉 {sum(g[2] == '停' for g in got) / 200:.1%}")


if __name__ == "__main__":
    shares()
    compare()
    nervous()
    replay()
