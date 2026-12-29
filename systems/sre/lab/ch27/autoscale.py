"""自動擴充追得上開賣嗎？用 Kubernetes 文件的 HPA 公式做的模擬，不是真的叢集。

需要的台數 ＝ ceil(已就緒的台數 × 目前使用率 ÷ 目標使用率)，每 15 秒算一次，每次最多加倍或加 4 台（取多的）。
還沒就緒的機器，使用率當作 0，所以在它們就緒之前不會再往上加。
"""
from math import ceil, exp

from ch02.text import pad

PER, BASE, END, OPEN = 12.5, 18.0, 15 * 60, 60       # 單台每秒幾筆；平常每秒幾筆；秒數；第 60 秒開賣


def demand(t):
    return BASE if t < OPEN else max(BASE, 66 * exp(-(t - OPEN) / 2400))


def run(start, boot, target=0.6, cap=99, prewarm=None):
    """回傳 (沒接到幾筆, 幾秒後才夠, 每分鐘的台數)。prewarm=(第幾秒, 台數) 是排好的預先調高。"""
    ready, coming, seen, lost, enough, line = start, [], [0.5] * 30, 0.0, None, []
    for t in range(-600 if prewarm else 0, END):
        ready += sum(n for at, n in coming if at == t)
        coming = [(at, n) for at, n in coming if at > t]
        total = ready + sum(n for _, n in coming)
        if prewarm and t == prewarm[0] and total < prewarm[1]:
            coming.append((t + boot, prewarm[1] - total))
        d, c = demand(t), ready * PER
        seen = seen[1:] + [min(1.0, d / c)]                              # 滿了就是 100%，看不出差多少
        if t >= 0 and t % 15 == 0 and not prewarm:
            use = sum(seen) / len(seen)
            want = ceil(ready * use / target) if abs(use / target - 1) > 0.1 else total
            want = min(want, max(2 * total, total + 4), cap)
            if want > total:
                coming.append((t + boot, want - total))
        if t >= OPEN:
            lost += max(0.0, d - c)
            if c >= d and enough is None:
                enough = t - OPEN
        if t >= 0 and t % 60 == 0:
            line.append(ready)
    return lost, enough, line


if __name__ == "__main__":
    print("[開賣第 1 分鐘整開始] 座位服務從每秒 18 筆跳到 66 筆；一台每秒 12.5 筆，要 6 台才夠")
    print("  沒接到的  幾秒後才夠  0、2、4…14 分鐘時就緒幾台")
    cases = [
        ("自動擴充，開機到就緒要 180 秒", dict(start=3, boot=180)),
        ("自動擴充，30 秒就緒（容器、節點有空位）", dict(start=3, boot=30)),
        ("自動擴充，30 秒，平常就留 4 台", dict(start=4, boot=30)),
        ("自動擴充，30 秒，資料庫連線只容許 5 台", dict(start=3, boot=30, cap=5)),
        ("開賣前 5 分鐘先調到 9 台", dict(start=3, boot=180, prewarm=(OPEN - 300, 9))),
        ("排了開賣前 1 分鐘才調，太晚", dict(start=3, boot=180, prewarm=(OPEN - 60, 9))),
    ]
    for name, kw in cases:
        lost, enough, line = run(**kw)
        when = "一直不夠" if enough is None else f"{enough}"
        print(f"  {lost:8,.0f}  {pad(when, 10, True)}  {' '.join(f'{x:2}' for x in line[::2])}   {name}")
