"""一個小小的實驗框架：先確認穩定，再弄壞，隨時準備停手，最後一定復原。

結論有四種：成立、推翻、沒有結論、沒有開始。後兩種不是通過。
只用在自己啟動的本機服務。正式環境還需要授權、時間窗與看著的人（見 card.py）。
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

from srelab.svc import get

HELD, REFUTED, UNKNOWN, SKIPPED = "成立", "推翻", "沒有結論", "沒有開始"


class Probe:
    """從使用者那一側持續觀察：每秒 rate 筆，每筆記下夠不夠好。還沒回來但已經超過時限的，也算不好。"""

    def __init__(self, url, rate=20, good_within=0.5):
        self.url, self.rate, self.limit = url, rate, good_within
        self.rows, self.lock, self.off = {}, threading.Lock(), threading.Event()      # 該送的時刻 → True／False／None（還沒回來）
        self.pool = ThreadPoolExecutor(24)
        threading.Thread(target=self._loop, daemon=True).start()

    def _one(self, due):
        code, _ = get(self.url, timeout=1.0)
        with self.lock:
            self.rows[due] = code == 200 and time.monotonic() - due <= self.limit

    def _loop(self):
        due = time.monotonic()
        while not self.off.is_set():
            with self.lock:
                self.rows[due] = None
            self.pool.submit(self._one, due)
            due += 1 / self.rate
            time.sleep(max(0, due - time.monotonic()))

    def judged(self, start, end=float("inf")):
        """這段時間該送的請求裡，已經看得出好壞的那些。"""
        now = time.monotonic()
        with self.lock:
            return [bool(ok) for due, ok in self.rows.items()
                    if start <= due <= end and (ok is not None or now - due > self.limit)]

    def window(self, seconds, since=0.0):
        """最近 seconds 秒、而且 since 之後的結果：(筆數, 成功比例)。沒有資料時比例是 None。"""
        xs = self.judged(max(time.monotonic() - seconds, since))
        return len(xs), sum(xs) / len(xs) if xs else None

    def stop(self):
        self.off.set()


@dataclass
class Experiment:
    name: str
    hypothesis: str
    inject: Callable                  # 弄壞
    revert: Callable                  # 復原；不管發生什麼都會執行，而且重複執行也沒關係
    confirm: Callable                 # 故障真的發生了嗎？回傳 True／False
    floor: float = 0.90               # 停止條件：實驗組的成功比例低於它
    hold: float = 4.0                 # 弄壞多久


@dataclass
class Report:
    verdict: str
    why: str
    lasted: float = 0.0               # 故障持續幾秒
    hurt: int = 0                     # 實驗組有幾筆失敗
    recovered: float | None = None    # 復原後幾秒回到穩定


def steady(p, floor, seconds=1.5, since=0.0):
    n, good = p.window(seconds, since)
    return n >= seconds * p.rate * 0.4 and good >= floor


def wait_steady(p, floor, since, limit=6.0):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        if steady(p, floor, 1.0, since):
            return time.monotonic() - t0
        time.sleep(0.1)
    return None


def run(e: Experiment, control: Probe, target: Probe) -> Report:
    time.sleep(2.0)
    if not (steady(control, 0.95) and steady(target, 0.95)):
        return Report(SKIPPED, "弄壞之前就不穩定")
    began = time.monotonic()
    out = Report(HELD, "時間到，實驗組一直維持穩定")
    try:
        e.inject()
        while time.monotonic() - began < e.hold:
            time.sleep(0.1)
            n, good = target.window(1.0, began)
            _, base = control.window(1.0, began)
            if time.monotonic() - began < 1.0:
                continue                                    # 資料還不夠多，先不判斷
            if n < target.rate * 0.3:
                out = Report(UNKNOWN, "看不到實驗組的資料，立刻停手")
                break
            if good < e.floor:
                bad_control = base is None or base < e.floor
                out = Report(UNKNOWN, "對照組也壞了，不能算在故障頭上") if bad_control else Report(REFUTED, "碰到停止條件，自動停手")
                break
        if out.verdict == HELD and not e.confirm():
            out = Report(UNKNOWN, "故障沒有真的發生，什麼都沒有驗證到")
    finally:
        e.revert()
        ended = time.monotonic()
    out.lasted = ended - began
    out.recovered = wait_steady(target, 0.95, ended)
    out.hurt = target.judged(began, ended).count(False)
    return out
