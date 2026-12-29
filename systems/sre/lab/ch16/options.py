"""同一場崩潰，在第 3、5、8 分鐘做同一件事，各要多久才恢復、代價是什麼。用 srelab.onsale 模擬。"""
from concurrent.futures import ProcessPoolExecutor

from ch02.text import pad
from srelab.onsale import Setup, run, table

START = (3, 5, 8)
OPTIONS = {                                    # 名稱 -> (第 t 秒動手的設定, 動手後再看幾分鐘)
    "訂單服務加到兩倍": (lambda t: dict(order_scale=(t, 2.0)), 4),
    "重啟訂單服務（退版也會重啟）": (lambda t: dict(order_restarts=(t,)), 4),
    "入口降到一成，6 分鐘後放開": (lambda t: dict(relief=((t, 0.1), (t + 360, 1.0))), 8),
    "清空座位服務的隊伍": (lambda t: dict(restarts=(t,)), 4),
    "降到一成並清空，2 分鐘後放開": (lambda t: dict(restarts=(t,), relief=((t, 0.1), (t + 120, 1.0))), 5),
}


def one(job):
    name, m = job
    kw, look = OPTIONS[name]
    out = run(Setup(minutes=m + look, **kw(m * 60)))
    rows = table(out)
    ok = [r[3] >= 0.95 for r in rows]
    back = next((i for i in range(m, len(ok)) if all(ok[i:])), None)
    after = out["rec"].between(m * 60, (m + 4) * 60)       # 動手後的四分鐘
    return back, after["good"] / after["offered"]


if __name__ == "__main__":
    jobs = [(name, m) for name in OPTIONS for m in START]
    with ProcessPoolExecutor(3) as ex:
        res = dict(zip(jobs, ex.map(one, jobs)))
    print("[動手之後幾分鐘恢復] 一欄是一個動手的時刻")
    print("  " + pad("", 34) + "".join(pad(f"第 {m} 分鐘", 12, True) for m in START))
    for name in OPTIONS:
        cell = lambda m: "沒有恢復" if res[name, m][0] is None else f"{res[name, m][0] - m} 分鐘"
        print("  " + pad(name, 34) + "".join(pad(cell(m), 12, True) for m in START))
    print("[動手後的四分鐘，想買的人有多少買到]")
    for name in OPTIONS:
        print("  " + pad(name, 34) + "".join(pad(f"{res[name, m][1]:.0%}", 12, True) for m in START))
