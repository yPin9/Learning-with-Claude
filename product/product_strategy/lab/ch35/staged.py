"""一次投入對分段投入：期望值、最壞情況，以及訊號分不出好壞的時候。金額單位是萬元。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table

COST = (80, 110, 180)                 # 三段的投入（第 34 章的拆法，含本來就在付的薪水）
GAIN, YEARS, CARE = 470, 3, 185       # 成了以後一年的毛利（中間值）、算三年、三年維護費（第 23 章粗算）
P0, WAIT = .575, 3                    # 成功率中間值；分段多等的月數（等兩次發薪、等兩個月串接，假設）
# 訊號：（真的有用時會過關的機率，其實沒用時也會過關的機率），兩道門各一組。全部是假設
SIGNALS = {"分得很清楚": ((.95, .10), (.95, .10)), "示範的判讀表": ((.90, .24), (.85, .30)), "勉強分得出": ((.80, .60), (.80, .60)), "完全分不出": ((.70, .70), (.70, .70))}


def update(p, hit, false):
    """看到過關（或沒過關）之後，成功率變成多少。回傳：過關的機率、過關後的 p、沒過關後的 p。"""
    y = p * hit + (1 - p) * false
    return y, p * hit / y, p * (1 - hit) / (1 - y) if y < 1 else p


def payoff(p, wait):
    return p * GAIN * (YEARS - wait / 12) - CARE


def at_once(p):
    """回傳（期望值, 每種結局 [(機率, 淨值)]）。做完才發現沒用，維護費照付（難以回頭，第 23 章）。"""
    bad = -sum(COST) - CARE
    return payoff(p, 0) - sum(COST), [(p, bad + GAIN * YEARS), (1 - p, bad)]


def staged(p, signal, wait=WAIT, stage=0, spent=0, w=1.0):
    """每道門前重新算一次：接下去的期望值大於零才做。只看以後的錢，已經花掉的不算。"""
    if stage == 2:                                                  # 最後一段，後面沒有門了
        go = payoff(p, wait) - COST[2]
        if go <= 0: return 0.0, [(w, -spent)]
        end = -spent - COST[2] - CARE
        return go, [(w * p, end + GAIN * (YEARS - wait / 12)), (w * (1 - p), end)]
    y, up, down = update(p, *signal[stage])
    a, b = (staged(q, signal, wait, stage + 1, spent + COST[stage], w * r) for q, r in ((up, y), (down, 1 - y)))
    go = -COST[stage] + y * a[0] + (1 - y) * b[0]
    return (go, a[1] + b[1]) if go > 0 else (0.0, [(w, -spent)])


def even(f):
    """期望值剛好是零的成功率。"""
    lo, hi = .0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2; lo, hi = (lo, mid) if f(mid) > 0 else (mid, hi)
    return hi


if __name__ == "__main__":
    ev, ends = at_once(P0)
    lose = lambda e, k: f"{sum(w for w, v in e if v < -k):.0%}"
    row = lambda n, v, e: [n, f"{v:.0f}", lose(e, 0), lose(e, 300), f"{min(x for _, x in e):.0f}"]
    print("[同一筆投資，兩種下法] 成功率 57.5%，三年，萬元；分段多等 3 個月")
    table([row("一次投入 370", ev, ends)] + [row("分三段：" + n, *staged(P0, s)) for n, s in SIGNALS.items()], ["", "期望值", "賠錢的機會", "賠超過 300 萬", "最壞"])
    print("[成功率沒那麼高的時候] 期望值，萬元；0 代表不該開始")
    ps = (.575, .50, .45, .40, .35, .30)
    table([["一次投入"] + [f"{max(at_once(p)[0], 0):.0f}" for p in ps]] + [[n] + [f"{staged(p, SIGNALS[n])[0]:.0f}" for p in ps] for n in ("示範的判讀表", "完全分不出")], [""] + [f"{p:.1%}" for p in ps])
    print(f"  打平的成功率：一次投入 {even(lambda p: at_once(p)[0]):.0%}、示範的判讀表 {even(lambda p: staged(p, SIGNALS['示範的判讀表'])[0]):.0%}")
    print("[等待的代價] 示範的判讀表，期望值，萬元：" + "、".join(f"多等 {m} 個月 {staged(P0, SIGNALS['示範的判讀表'], m)[0]:.0f}" for m in (0, 1, 3, 6, 9)))
    base, good = GAIN, SIGNALS["示範的判讀表"]
    print("[一年毛利沒那麼多的時候] 成功率 57.5%，期望值，萬元；0 代表不該開始")
    rows = []
    for g in (470, 400, 350, 300, 240):
        GAIN = g; rows.append([g, f"{max(at_once(P0)[0], 0):.0f}", f"{staged(P0, good)[0]:.0f}"])
    GAIN = base; table(rows, ["一年毛利", "一次投入", "示範的判讀表"])
