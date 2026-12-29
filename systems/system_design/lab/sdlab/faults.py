"""注入當機：在指定的點用固定種子決定要不要死。給 outbox、雙寫、回填這類實驗用。"""
import random
from collections import Counter


class Crash(Exception):
    """程序在這裡死掉。呼叫端只能從外面重來，不能在同一個函式裡接住假裝沒事。"""


class Faults:
    def __init__(self, seed=1, **prob):
        self.rng, self.prob, self.hits = random.Random(seed), prob, Counter()

    def at(self, point):
        """程式走到 point；依機率當掉。沒登記的點名直接報錯，避免打錯字變成永遠不會壞。"""
        if point not in self.prob: raise KeyError(f"沒有登記的故障點：{point}")
        if self.rng.random() < self.prob[point]:
            self.hits[point] += 1; raise Crash(point)


def until_done(step, max_tries=50):
    """像排程或佇列那樣一直重試到成功；回傳總共跑了幾次。"""
    for n in range(1, max_tries + 1):
        try: step(); return n
        except Crash: pass
    raise RuntimeError(f"重試 {max_tries} 次仍失敗")
