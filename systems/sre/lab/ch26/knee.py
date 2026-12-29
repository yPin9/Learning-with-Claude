"""真的服務：一階一階加壓，找拐點，再推過頭。每筆 50 毫秒、4 個 worker，所以理論上限是每秒 80 筆。"""
import sys
from concurrent.futures import ThreadPoolExecutor

from ch02.text import pad
from srelab import load
from srelab.svc import service

RAW, PATIENCE, SECONDS = "--raw" in sys.argv, 0.4, 5
CEILING = 80
RATES = (20, 40, 60, 100, 160)


def one(job):
    queue, rate = job
    with service("seat", workers=4, work_ms=50, queue=queue) as s:
        r = load.run(s.url, "open", rate=rate, seconds=SECONDS, conns=64, timeout=3)
    assert r.rows, "沒有送出任何請求"
    in_time = sum(c == 200 and t <= PATIENCE for c, t, _ in r.rows) / SECONDS
    return in_time, sum(c == 200 for c, _, _ in r.rows) / SECONDS


def closed(users):
    with service("seat", workers=4, work_ms=50, queue=500) as s:
        r = load.run(s.url, "closed", seconds=4, conns=users)
    return len(r.rows) / r.seconds


if __name__ == "__main__":
    jobs = [(q, r) for q in (500, 8) for r in RATES]
    with ThreadPoolExecutor(4) as ex:
        out = dict(zip(jobs, ex.map(one, jobs)))
        shut = list(ex.map(closed, (2, 4, 16)))
    f = lambda x, r: f"{x:.0f}" if RAW else "全部" if x >= 0.9 * r else "五成以上" if x >= 0.5 * CEILING else "不到三成" if x < 0.3 * CEILING else "三到五成"
    print(f"[真的服務] 在 {PATIENCE} 秒內成功的有多少。理論上限每秒 {CEILING} 筆；全部＝送來的都成功，其餘是占理論上限的幾成")
    print("  " + pad("每秒送來", 14) + "".join(pad(r, 10, True) for r in RATES))
    for q in (500, 8):
        print("  " + pad(f"隊伍上限 {q}", 14) + "".join(pad(f(out[q, r][0], r), 10, True) for r in RATES))
    g = lambda x: f" {x:.0f} 筆" if RAW else "不到 40 筆" if x < 40 else " 50 筆以上，怎麼加人都超不過 80" if x > 50 else " 40 到 50 筆"
    print("[封閉式壓測] 固定幾個人輪流送，問它「最多每秒幾筆」")
    for u, x in zip((2, 4, 16), shut):
        assert x <= CEILING, "超過理論上限，量法有錯"
        print(f"  {u:2} 人：每秒{g(x)}")
