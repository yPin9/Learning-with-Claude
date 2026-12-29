"""新版會讓一部分零單使用者的紀錄消失。拆掉擋板、只比人數、再比流失率，平台各說什麼。"""
from multiprocessing import Pool

import numpy as np
import xp
from history import people, trial
from xp import txt

LOOKS, SRM, LOSS = (3, 6, 13), xp.srm_ok, xp.loss_ok


def run(job):
    n, R, lost, cuts = job
    base, g, say, one = people(n), np.random.default_rng(381), [], []
    xp.srm_ok = lambda arm: one.append(not SRM(arm)) or True  # 記下擋板會怎麼說，但照樣放行
    xp.loss_ok = lambda *a: one.append(not LOSS(*a)) or True
    for i in range(R):
        one.clear()
        rows, served = trial(base, f"loss-{i}", g, lost=lost)
        hit = xp.analyze(rows, xp.Plan(f"loss-{i}", "每人單數", LOOKS, 0, 0), served, cuts).state == "有差"
        say.append((hit, *one, hit and not any(one)))
    return [f"{n:,}", f"{100 * lost:.0f}%", *[f"{100 * v:.0f}%" for v in np.mean(say, axis=0)]]


if __name__ == "__main__":
    cuts = {n: xp.bounds([(people(n)["day"] <= d).mean() for d in LOOKS]) for n in (5_000, 40_000)}
    with Pool(4) as pool:
        out = pool.map(run, [(n, R, q, cuts[n]) for n, R in ((40_000, 60), (5_000, 200)) for q in (0.30, 0.15, 0.05, 0.0)], chunksize=1)
    print("[新版完全沒有效果，但會弄丟零單使用者的紀錄] 5,000 人各 200 次、40,000 人各 60 次")
    print(txt.table(out[::-1], ["人數", "弄丟零單者的", "沒有擋板：宣布有差", "比人數：響", "比流失率：響", "兩道都有：仍宣布有差"]))
