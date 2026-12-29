"""依重要性卸載：總數差不多，買到票的人差很多。每秒做得完 100 筆。

一筆訂單要走三步（選座位 → 填資料 → 付款），走到一半被丟掉，前面做的都白費。
"""
from concurrent.futures import ProcessPoolExecutor

from ch02.text import pad
from srelab.sim import Request, Server, Sim, exp

END, STEPS = 120, 3
# 隊伍裡已經有幾筆時，這一級就不再收。數字越大，撐越久
SAME = {"pay": 20, "order": 20, "browse": 20, "report": 20}
RANKED = {"pay": 20, "order": 12, "browse": 6, "report": 2}
UPSIDE = {"pay": 6, "order": 20, "browse": 12, "report": 2}        # 新訂單排在付款前面
NAMES = {"pay": "付款中", "order": "新訂單", "browse": "查活動", "report": "主辦報表"}
RATE = {"order": 45, "browse": 45, "report": 20}                  # 每秒幾筆；付款中的量由新訂單走到後面產生


def one(limits):
    sim = Sim(7)
    seat = Server(sim, "seat", 10, exp(0.1), admit=lambda s, r: len(s.q) < limits[r.klass])
    n = {k: [0, 0] for k in NAMES}                                # 送了幾次、成功幾次
    buyers = [0, 0, 0]                                             # 開始買、買到、走到一半被丟掉

    def send(klass, then=lambda ok: None):
        n[klass][0] += 1

        def back(ok, why):
            n[klass][1] += ok
            then(ok)
        seat.submit(Request(sim.now, klass=klass), back)

    def step(i):
        def then(ok):
            if not ok:
                buyers[2] += i > 0
            elif i + 1 == STEPS:
                buyers[1] += 1
            else:
                sim.after(sim.rng.expovariate(1 / 5), step, i + 1)      # 想一下，平均 5 秒，再走下一步
        send("order" if i == 0 else "pay", then)

    def arrive(klass):
        if sim.now < END:
            if klass == "order":
                buyers[0] += 1
                step(0)
            else:
                send(klass)
            sim.after(sim.rng.expovariate(RATE[klass]), arrive, klass)
    for k in RATE:
        arrive(k)
    sim.run(END + 120)
    return n, buyers


if __name__ == "__main__":
    cases = {"不分級，隊伍滿了就丟": SAME, "分級，付款中的最後才丟": RANKED, "分級，但新訂單排第一": UPSIDE}
    with ProcessPoolExecutor(3) as ex:
        out = dict(zip(cases, ex.map(one, cases.values())))
    print(f"[兩分鐘的過載] 每秒 {sum(RATE.values())} 筆新來的，加上走到後面步驟的")
    print("  " + pad("", 26) + "".join(pad(x, 10, True) for x in NAMES.values()) + "    全部請求")
    for name, (n, _) in out.items():
        assert all(a for a, _ in n.values()), "有一級沒有來客"
        tot = sum(g for _, g in n.values()) / sum(a for a, _ in n.values())
        print("  " + pad(name, 26) + "".join(f"{g / a:10.0%}" for a, g in n.values()) + f"{tot:12.0%}")
    print("[同一批人，買票的結局]")
    print("  " + pad("", 26) + "  開始買      買到  走到一半被丟")
    for name, (_, b) in out.items():
        print("  " + pad(name, 26) + f"{b[0]:8,}{b[1]:10,}{b[2]:14,}")
