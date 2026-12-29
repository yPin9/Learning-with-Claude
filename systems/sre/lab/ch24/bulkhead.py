"""真的服務：活動頁呼叫慢的 AI 客服（INC-20 的縮小版）。隔艙讓壞掉的只壞一塊。

比例用文字分級，因為每次執行略有不同。加 --raw 看原始數字。
"""
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from srelab import load
from srelab.resilience import Bulkhead
from srelab.svc import Service, get, service

RAW, WORKERS, RATE, SECONDS = "--raw" in sys.argv, 8, 60, 4


class Page(Service):
    """活動頁：自己 20 毫秒，再去要 AI 區塊。要不到就不放那一塊，頁面照樣回 200。"""

    def __init__(self, ai_url, slots):
        super().__init__("browse", workers=WORKERS, work_ms=20, queue=16)
        self.ai, self.slots, self.gate = ai_url, Bulkhead(slots) if slots else None, threading.Lock()
        self.with_ai = 0

    def _ask_ai(self):
        if self.slots:
            with self.gate:                              # Bulkhead 本身沒有鎖，多執行緒要自己加
                if not self.slots.acquire():
                    return False
        try:
            return get(self.ai, timeout=2.0)[0] == 200
        finally:
            if self.slots:
                with self.gate:
                    self.slots.release()

    def _work(self, trace):
        with self.lock:
            if self.waiting >= self.queue:
                return 503, "隊伍滿了\n"
            self.waiting += 1
        self.sem.acquire()
        with self.lock:
            self.waiting -= 1
        try:
            time.sleep(self.work)
            ok = self._ask_ai()
            with self.lock:
                self.with_ai += ok
            return 200, "活動頁" + ("＋AI 客服\n" if ok else "\n")
        finally:
            self.sem.release()


def one(job):
    slots, extra = job
    with service("ai", workers=64, work_ms=30, queue=500) as ai, Page(ai.url, slots) as page:
        if extra:
            get(f"{ai.url}/fault?extra_ms={extra}", method="POST")
        rows = load.run(page.url, "open", rate=RATE, seconds=SECONDS, conns=48, timeout=1.0).rows
        shown = page.with_ai
    ok = sum(r[0] == 200 for r in rows)
    assert rows, "沒有送出任何請求"
    return ok / len(rows), shown / len(rows)


if __name__ == "__main__":
    cases = [(slots, extra) for extra in (0, 3000) for slots in (None, 4, 1)]
    with ThreadPoolExecutor(3) as ex:
        out = list(ex.map(one, cases))
    f = lambda x: f"{x:.0%}" if RAW else "八成以上" if x > 0.8 else "幾乎沒有" if x < 0.05 else "不到一半" if x < 0.5 else "超過一半"
    print(f"[真的服務] 活動頁 {WORKERS} 個 worker，每秒 {RATE} 次瀏覽")
    print("  AI 客服      隔艙大小   看得到活動頁  看得到 AI 區塊")
    for (slots, extra), (page, ai) in zip(cases, out):
        print(f"  {'卡住 3 秒  ' if extra else '正常 30 毫秒'}  {f'{slots} 個名額' if slots else '沒有隔艙'}   {f(page)}      {f(ai)}")
