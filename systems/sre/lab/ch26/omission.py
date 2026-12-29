"""真的服務：測到一半整個程序停住 1 秒。同一件事，兩種壓測器報出兩個世界。

停住的方式是對「自己啟動的那個程序」送 SIGSTOP，一秒後 SIGCONT。毫秒數取大略值，加 --raw 看原始數字。
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

from ch02.text import pad
from srelab import load
from srelab.sim import pct

RAW, SECONDS = "--raw" in sys.argv, 5


def with_pause(**kw):
    p = subprocess.Popen([sys.executable, "-m", "srelab.svc", "--name", "seat", "--workers", "16", "--work-ms", "20", "--queue", "500"],
                         stderr=subprocess.PIPE, text=True)
    try:
        url = json.loads(p.stderr.readline())["url"]
        stop, go = (threading.Timer(t, os.kill, (p.pid, s)) for t, s in ((2.0, signal.SIGSTOP), (3.0, signal.SIGCONT)))
        stop.start(), go.start()
        r = load.run(url, seconds=SECONDS, **kw)
        stop.join(), go.join()
        return r
    finally:
        p.send_signal(signal.SIGCONT)
        p.terminate()
        p.wait(10)


def about(sec):
    """取到看得懂的量級，讓每次執行印出一樣的字。"""
    if RAW:
        return f"{sec * 1000:.0f} 毫秒"
    return "不到 0.3 秒" if sec < 0.3 else "0.3～0.7 秒" if sec < 0.7 else "約 1 秒" if sec < 1.6 else "超過 1.6 秒"


if __name__ == "__main__":
    print("[真的服務] 每筆 20 毫秒，跑 5 秒，中間整個停住 1 秒")
    print("  p99          最久         等超過 0.5 秒的")
    closed = with_pause(mode="closed", conns=2)
    opened = with_pause(mode="open", rate=100, conns=4)
    for name, r, col in (("封閉式：2 個人，等到回覆才送下一筆", closed, 1), ("每秒 100 筆，從真的送出的時刻算", opened, 2),
                         ("每秒 100 筆，從該送的時刻算（同一次測試）", opened, 1)):
        xs = [x[col] for x in r.rows if x[0] == 200]
        assert len(xs) == len(r.rows) > 150, f"有請求失敗或送得太少：{len(xs)}/{len(r.rows)}"
        slow = sum(x > 0.5 for x in xs)
        n = f"{slow}/{len(xs)}" if RAW else f"{slow} 筆" if slow < 10 else "50 筆以上" if slow >= 50 else f"{slow} 筆（偏少）"
        print("  " + "".join(pad(about(pct(xs, q)), 13) for q in (99, 100)) + pad(n, 12) + name)
