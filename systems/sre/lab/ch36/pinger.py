"""放進叢集裡跑：每隔一段時間，對每個目標各建一條新連線送一筆。每行：時刻 狀態碼 狀態碼 …（0＝連不上，或 2.5 秒內沒有完成）"""
import http.client
import sys
import threading
import time

from srelab.svc import get


def once(targets):
    t, out = time.time(), [None] * len(targets)
    def go(i, u):
        try:
            out[i] = get(u, 2)[0]
        except http.client.HTTPException:              # 回應傳到一半，對方就關了
            out[i] = 0
    ts = [threading.Thread(target=go, args=(i, u), daemon=True) for i, u in enumerate(targets)]
    for x in ts:
        x.start()
    for x in ts:
        x.join(max(0, t + 2.5 - time.time()))          # 查名稱可能卡得比 2 秒久；超過 2.5 秒就當作失敗
    with lock:                                         # 很多執行緒一起印，不鎖會黏成一行
        print(f"{t:.2f}", *(0 if c is None else c for c in out), flush=True)


lock = threading.Lock()
gap, urls = float(sys.argv[1]), sys.argv[2:]
while True:
    threading.Thread(target=once, args=(urls,), daemon=True).start()
    time.sleep(gap)
