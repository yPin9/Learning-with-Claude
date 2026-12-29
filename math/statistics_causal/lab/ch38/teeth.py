"""平台健檢：500 次 A/A ＋ 500 次注入測試。再故意弄壞平台，看哪一項檢查會變紅。
teeth.py --one 名稱：只跑一種，用結束碼表示有沒有過（可以放進 CI）。"""
import sys
from multiprocessing import Pool

import numpy as np
import xp
from history import injected, people, trial
from scipy import stats
from xp import txt

R, Q, LOOKS = 500, 0.08, (3, 6, 13)
KEEP = {k: getattr(xp, k) for k in ("salt", "dedupe", "covariate", "stderr", "compare", "bounds")}


def by_checkout(rows, m):
    """把每次結帳當成一個獨立的人來算標準誤。"""
    if m.den is None:
        return KEEP["compare"](rows, m)
    k, n = (np.bincount(rows["arm"], rows[c]) for c in (m.num, m.den))
    p = k.sum() / n.sum()
    return 100 * (k[1] / n[1] - k[0] / n[0]), 100 * np.sqrt(p * (1 - p) * (1 / n[0] + 1 / n[1]))


def late_window(rows, m):
    """「前期」的時間窗算錯，蓋到了實驗的一部分。"""
    mixed = {c + "_pre": rows[c + "_pre"] + rows[c] // 2 for c in ("orders", "sessions")}
    return KEEP["covariate"](rows | mixed, m)


def flipped(rows, m):
    gap, se = KEEP["compare"](rows, m)
    return -gap, se


BREAK = {
    "正常": {},
    "重複的紀錄沒有去掉": dict(dedupe=lambda rows: rows),
    "把每次結帳當成一個人": dict(compare=by_checkout),
    "中途每次都用 1.96": dict(bounds=lambda info: [1.96] * len(info)),
    "每個實驗用同一把鹽": dict(salt=lambda key: "xp"),
    "標準誤忘了跟著 CUPED 變小": dict(stderr=lambda left, y, arm: KEEP["stderr"](y, y, arm)),
    "前期的時間窗蓋到實驗期": dict(covariate=late_window),
    "新舊兩版的標籤貼反": dict(compare=flipped),
}


def some(job):
    """跑一段編號的假實驗；每個假實驗讓 names 裡的每一種平台各分析一次。"""
    names, todo, good = job
    base = people()
    truth, info = injected(base, Q), [(base["day"] <= d).mean() for d in LOOKS]
    got = {n: [] for n in names}
    for i in todo:
        cache = {}
        for name in names:
            for k, f in (KEEP | BREAK[name]).items():
                setattr(xp, k, f)
            key = xp.salt("a"), xp.salt("b")  # 鹽沒壞的平台共用同一批假實驗
            if key not in cache:
                cache[key] = [trial(base, f"{kind}-{i}", np.random.default_rng([380, i, j]), q=q) for j, (kind, q) in enumerate((("aa", 0), ("in", Q)))]
            line = []
            for m in xp.METRICS:
                a, b = (xp.analyze(rows, xp.Plan(f"{i}", m, looks, 0, 0), served, xp.bounds(info[-len(looks):]) if "bounds" in BREAK[name] else good[looks])
                        for (rows, served), looks in zip(cache[key], (LOOKS, LOOKS[-1:])))
                line += [a.state == "有差", a.p, b.gap / truth[m], np.nan if b.state == "擋下" else abs(b.gap - truth[m]) <= 1.96 * b.se]
            got[name].append(line)
    return got


def verdict(v):
    """v：一列一次假實驗，每個指標四欄。回傳每個指標的摘要與沒過的項目。"""
    out, bad, n = [], [], len(v)
    for w in (v[:, :4], v[:, 4:]):
        rate, flat = w[:, 0].mean(), stats.kstest(w[~np.isnan(w[:, 1]), 1], "uniform").pvalue
        inside = w[~np.isnan(w[:, 3]), 3]  # 被擋下的沒有數字，不算進來
        back, cover = np.nanmean(w[:, 2]), inside.mean()
        out.append((rate, flat, back, cover))
        bad += [t for t, red in (("宣布率", stats.binomtest(int(w[:, 0].sum()), n, 0.05).pvalue < .001), ("p 值不平", flat < .001),
                                 ("回收", abs(back - 1) > .1), ("命中率", stats.binomtest(int(inside.sum()), len(inside), 0.95).pvalue < .001)) if red]
    return out, list(dict.fromkeys(bad))


def health(names, reps=R):
    day = people()["day"]
    good = {LOOKS: KEEP["bounds"]([(day <= d).mean() for d in LOOKS]), LOOKS[-1:]: KEEP["bounds"]([1.0])}
    with Pool(4) as pool:
        parts = pool.map(some, [(names, range(k, reps, 4), good) for k in range(4)])
    return {n: verdict(np.array([x for p in parts for x in p[n]], float)) for n in names}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--one"]:
        bad = health([sys.argv[2]], 120)[sys.argv[2]][1]
        print("沒過：" + "、".join(bad) if bad else "通過")
        sys.exit(bool(bad))
    res = health(list(BREAK))
    print(f"[健檢] 每種 {R} 次 A/A、{R} 次注入，每次 5,000 人；每格兩個數字是「每人單數、結帳成功率」")
    print(txt.table([[n, f"{100 * a[0]:.1f}% {100 * b[0]:.1f}%", f"{min(a[1], b[1]):.1g}", f"{a[2]:.2f} {b[2]:.2f}", f"{100 * a[3]:.0f}% {100 * b[3]:.0f}%"]
                     for n, ((a, b), _) in res.items()], ["平台的狀況", "A/A 宣布有差", "p 值平不平", "注入後量回幾倍", "命中率"]))
    print("[判定]")
    print("\n".join(f"  {txt.pad(n, 28)}{'、'.join(bad) or '全過'}" for n, (_, bad) in res.items()))
