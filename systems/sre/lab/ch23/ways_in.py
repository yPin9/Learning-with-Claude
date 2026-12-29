"""哪些情況會回不來：觸發多長 × 當時多忙。每一格跑三個種子。"""
from concurrent.futures import ProcessPoolExecutor

from srelab.onsale import Setup, run

PEAKS, LENGTHS, SEEDS, WATCH = (10, 20, 30, 45, 60, 80), (1, 2, 3, 5, 10, 30), (1, 2, 3), 45


def stuck(job):
    """座位服務變慢 length 秒，結束後再看 WATCH 秒；最後 20 秒成功率不到一半就算回不來。"""
    peak, length, seed = job
    end = 10 + length + WATCH
    out = run(Setup(peak=peak, trigger=(10, 10 + length), minutes=end / 60, seed=seed))
    r = out["rec"].between(end - 20 - end % 10, end)
    assert r["good"] + r["bad"], "最後一段沒有任何結果，不能判斷"
    return r["good"] / (r["good"] + r["bad"]) < 0.5


if __name__ == "__main__":
    jobs = [(p, n, s) for p in PEAKS for n in LENGTHS for s in SEEDS]
    with ProcessPoolExecutor(3) as ex:
        got = dict(zip(jobs, ex.map(stuck, jobs)))
    print("[變慢結束 45 秒後] ○ 自己恢復  ● 回不來  ◐ 看運氣（三個種子不一致）")
    print("  每秒訂單   變慢 " + "".join(f"{n:>4} 秒" for n in LENGTHS))
    for p in reversed(PEAKS):
        marks = [sum(got[p, n, s] for s in SEEDS) for n in LENGTHS]
        print(f"  {p:6}          " + "".join(f"    {'○◐◐●'[m]} " for m in marks))
