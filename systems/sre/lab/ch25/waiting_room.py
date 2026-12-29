"""候位室每秒該放幾個人？四種做法。以秒為單位的簡化模型，不是真的候位室。

放進來的人平均選 STAY 秒的座位才送出訂單；送出後願意等 3 秒。
訂單後端平常每秒做得完 100 筆，第 4 到第 8 分鐘只剩一半（例如少了一個可用區）。
"""
from collections import deque

MIN, END, STAY, PATIENCE = 60, 12 * 60, 60, 3
SHADES = " ▁▂▃▄▅▆▇█"


def cap(t):
    return 50 if 4 * MIN <= t < 8 * MIN else 100


class Fixed:
    def __init__(self, rate):
        self.rate = rate

    def step(self, t, wait, inside):
        pass


class Feedback:
    """等待低於目標就加一點，超過就乘上 cut。每 every 秒調一次。"""

    def __init__(self, up, cut, every, target=0.5, start=45):
        self.rate, self.up, self.cut, self.every, self.target = start, up, cut, every, target

    def step(self, t, wait, inside):
        if t % self.every == 0:
            self.rate = max(5, self.rate * self.cut) if wait > self.target else min(150, self.rate + self.up)


class Headcount:
    """門內最多 limit 個人，出來一個才放一個。"""

    def __init__(self, limit):
        self.limit, self.rate = limit, 0

    def step(self, t, wait, inside):
        self.rate = min(150, max(0, self.limit - inside))


def run(ctl, delay=10, queue=None):
    """queue 是後端的隊伍上限；超過的人立刻被告知，留在門內稍後再送。"""
    choosing, q, waits, rates = 0.0, deque(), [0.0] * (delay + 1), []
    good = late = refused = 0.0
    for t in range(END):
        backlog = sum(n for _, n in q)
        ctl.step(t, waits[-1 - delay], choosing + backlog)
        rates.append(ctl.rate)
        choosing += ctl.rate
        send = choosing / STAY
        room = send if queue is None else min(send, max(0.0, queue + cap(t) - backlog))
        choosing -= room
        refused += send - room
        q.append([t, room])
        left = cap(t)
        while q and left > 0:
            use = min(q[0][1], left)
            left -= use
            good, late = (good + use, late) if t - q[0][0] <= PATIENCE else (good, late + use)
            q[0][1] -= use
            if q[0][1] <= 1e-9:
                q.popleft()
        waits.append(sum(n for _, n in q) / cap(t))
    return good, late + sum(n for _, n in q), refused, rates


CASES = [
    ("固定每秒 45 人", lambda: Fixed(45), {}),
    ("固定每秒 90 人", lambda: Fixed(90), {}),
    ("固定每秒 90 人，後端隊伍上限 100", lambda: Fixed(90), {"queue": 100}),
    ("看後端等待調整，加得快", lambda: Feedback(30, 0.5, 5), {}),
    ("看後端等待調整，加得慢", lambda: Feedback(5, 0.7, 10), {}),
    ("門內最多 5,400 人", lambda: Headcount(5400), {}),
    ("門內最多 5,400 人，後端隊伍上限 100", lambda: Headcount(5400), {"queue": 100}),
]

if __name__ == "__main__":
    print("[12 分鐘的開賣] 後端每秒做得完 100 筆，4:00 到 8:00 只剩 50 筆；全部做滿是 60,000 筆")
    print("    買到    白做工  請稍後再送  候位室放行的速度，一格 30 秒，全滿是每秒 150 人")
    for name, make, kw in CASES:
        good, bad, refused, rates = run(make(), **kw)
        bar = "".join(SHADES[min(8, round(sum(rates[i:i + 30]) / 30 / 150 * 8))] for i in range(0, END, 30))
        print(f"  {good:6,.0f}  {bad:8,.0f}  {refused:10,.0f}  |{bar}|  {name}")
    print(" " * 33 + "0       4       8       12 分鐘")
