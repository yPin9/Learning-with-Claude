"""對真的本機服務做七個實驗。每個都有一組對照、一組被弄壞的，各每秒 20 筆。

時間與筆數每次略有不同，所以印出來的取成區間；加 --raw 看原始數字。
結束碼：七個結論都和預期相同才是 0。
"""
import sys
from concurrent.futures import ThreadPoolExecutor

from ch02.text import pad
from ch24.bulkhead import Page
from ch28.chaos import HELD, REFUTED, SKIPPED, UNKNOWN, Experiment, Probe, run
from srelab import metrics
from srelab.svc import get, service

RAW = "--raw" in sys.argv


def fault(svc, **kw):
    q = "&".join(f"{k}={v}" for k, v in kw.items())
    assert get(f"{svc.url}/fault?{q}", method="POST")[0] == 200


def mean_ms(svc):
    m = metrics.parse(get(svc.url + "/metrics")[1])
    n = m.get(("http_request_duration_seconds_count", ()), 0)
    return m.get(("http_request_duration_seconds_sum", ()), 0) / n * 1000 if n else 0.0


def shop(slow_ms, name, hypothesis, wrong=False, blind=False, sick=False):
    """訂單 → 座位。wrong：故障打到對照組去；blind：弄壞之後監控跟著斷；sick：開始前就有問題。"""
    with service("seat", workers=16, work_ms=20) as s0, service("seat", workers=16, work_ms=20) as s1, \
            service("order", workers=16, work_ms=10, down=[s0.url], down_timeout=0.3) as o0, \
            service("order", workers=16, work_ms=10, down=[s1.url], down_timeout=0.3) as o1:
        control, target = Probe(o0.url), Probe(o1.url)
        if sick:
            fault(s1, error=0.4)
        victim = s0 if wrong else s1

        def inject():
            before["ms"] = mean_ms(s1)
            fault(victim, extra_ms=slow_ms)
            if blind:
                target.stop()
        before = {}
        e = Experiment(name, hypothesis, inject, lambda: fault(victim, extra_ms=0),
                       lambda: mean_ms(s1) > before["ms"] + slow_ms * 0.2)
        try:
            return e, run(e, control, target)
        finally:
            control.stop(), target.stop()


class Browse(Page):
    """Ch 24 的活動頁，隔艙 4 個名額，但等 AI 的逾時可以改。"""

    def __init__(self, ai_url, wait):
        super().__init__(ai_url, 4)
        self.wait = wait

    def _ask_ai(self):
        with self.gate:
            if not self.slots.acquire():
                return False
        try:
            return get(self.ai, timeout=self.wait)[0] == 200
        finally:
            with self.gate:
                self.slots.release()


def ai_off(wait):
    with service("ai", workers=64, work_ms=30, queue=500) as a0, service("ai", workers=64, work_ms=30, queue=500) as a1, \
            Browse(a0.url, wait) as p0, Browse(a1.url, wait) as p1:
        control, target, seen = Probe(p0.url), Probe(p1.url), {}

        def inject():
            fault(a1, extra_ms=5000)
            seen["n"] = p1.with_ai
        e = Experiment(f"AI 客服卡住，活動頁最多等它 {wait:g} 秒", "活動頁照常打開，只少掉泡泡", inject, lambda: fault(a1, extra_ms=0),
                       lambda: p1.with_ai - seen["n"] < 20)       # 4 秒約 80 頁，有泡泡的不到 20 頁才算真的卡住
        try:
            return e, run(e, control, target)
        finally:
            control.stop(), target.stop()


CASES = [
    (HELD, lambda: shop(60, "座位服務慢 60 毫秒", "下單照常，沒有人發現")),
    (REFUTED, lambda: shop(500, "座位服務慢 500 毫秒", "下單變慢，但九成以上成功")),
    (REFUTED, lambda: ai_off(2.0)),
    (HELD, lambda: ai_off(0.3)),
    (UNKNOWN, lambda: shop(60, "同第一個，但監控中途斷掉", "下單照常", blind=True)),
    (UNKNOWN, lambda: shop(60, "同第一個，但故障打錯地方", "下單照常", wrong=True)),
    (SKIPPED, lambda: shop(60, "同第一個，但開始前就在出錯", "下單照常", sick=True)),
]

if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        out = list(ex.map(lambda c: c[1](), CASES))
    print("[七個實驗] 真的本機服務；停止條件：實驗組一秒內的成功比例低於 90%")
    wrong = 0
    for (want, _), (e, r) in zip(CASES, out):
        wrong += r.verdict != want
        print(f"  {pad(r.verdict, 10)}{e.name}")
        print(f"            假設：{e.hypothesis}")
        tail = "" if r.verdict == SKIPPED else f"；故障 {r.lasted:.1f} 秒、失敗 {r.hurt} 筆、復原 {r.recovered}" if RAW else (
            f"；故障{'撐滿 4 秒' if r.lasted > 3.8 else '不到 2.5 秒就收回' if r.lasted < 2.5 else '中途收回'}、"
            f"失敗{'不到 5 筆' if r.hurt < 5 else '不到 50 筆' if r.hurt < 50 else ' 50 筆以上'}")
        print(f"            {r.why}{tail}")
    print(f"結論和預期不同的：{wrong} 個")
    sys.exit(1 if wrong else 0)
