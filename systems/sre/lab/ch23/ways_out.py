"""已經崩潰之後，在第 3 分鐘做一件事；以及事先設好的保護。"""
from concurrent.futures import ProcessPoolExecutor

from srelab import onsale
from srelab.sim import Caller

OFF = [None]                                    # 從第幾秒起關掉所有重試


class Switchable(Caller):
    """可以在事故中途關掉重試的呼叫方。只在這支程式裡替換，不動共用模組。"""

    @property
    def retries(self):
        return 0 if OFF[0] is not None and self.sim.now >= OFF[0] else self._retries

    @retries.setter
    def retries(self, n):
        self._retries = n


onsale.Caller = Switchable
RESCUE = {
    "什麼都不做": {},
    "入口降到一成，2 分鐘後放開": dict(relief=((180, 0.1), (300, 1.0))),
    "入口降到一成，6 分鐘後放開": dict(relief=((180, 0.1), (540, 1.0))),
    "入口全關 4 分鐘再放開": dict(relief=((180, 0.0), (420, 1.0))),
    "關掉重試，隊伍不動": dict(off=180),
    "清空隊伍": dict(restarts=(180,)),
    "清空隊伍，並降到一成 2 分鐘": dict(restarts=(180,), relief=((180, 0.1), (300, 1.0))),
}
PREVENT = {
    "照現況": {},
    "退避 0.5 秒起、有抖動": dict(base=0.5),
    "退避 5 秒起、有抖動": dict(base=5.0),
    "只留一層，試 2 次": dict(edge_retries=0, seat_retries=1),
    "座位服務加倍": dict(seat_workers=20),
    "重試預算 10%": dict(budget=True),
    "隊伍上限 20": dict(seat_queue=20),
    "重試預算＋隊伍上限": dict(budget=True, seat_queue=20),
    "斷路器（Ch 24）": dict(breaker=True),
}


def one(job):
    kw, minutes = dict(job[0]), job[1]
    OFF[0] = kw.pop("off", None)
    out = onsale.run(onsale.Setup(minutes=minutes, **kw))
    rows = onsale.table(out)
    # 恢復：從這一分鐘起，之後每一分鐘的成功率都在 95% 以上
    back = next((m for m in range(1, minutes) if all(r[3] >= 0.95 for r in rows[m:])), None)
    return back, rows[4][2] / rows[4][1] if minutes > 4 else None, len(out["seat"].q)


if __name__ == "__main__":
    jobs = [(kw, 8 if i < 2 else 11) for i, kw in enumerate(RESCUE.values())]      # 前兩種只會更糟，看到第 8 分鐘
    jobs += [(kw, 6) for kw in PREVENT.values()] + [({}, 3)]
    with ProcessPoolExecutor(3) as ex:
        out = list(ex.map(one, jobs))
    when = lambda m: "沒有恢復" if m is None else f"第 {m} 分鐘"
    print(f"[已經崩潰，第 3 分鐘動手] 這時隊伍有 {out[-1][2]:,} 筆，每秒做 100 筆")
    for name, r in zip(RESCUE, out):
        print(f"  {when(r[0])}  {name}")
    print("[事先就設好] 同樣變慢 90 秒，在 2:30 結束")
    print("  第 4 分鐘的放大  完全恢復")
    for name, r in zip(PREVENT, out[len(RESCUE):]):
        print(f"  {r[1]:12.1f} 倍  {when(r[0])}  {name}")
