"""檢查一份交件：uv run python practice-a/check.py 目錄 [--seed 數字] [--only revenue]
量四件事：你說估的是什麼、實際上估了什麼、夠不夠準、說明書和程式有沒有對上。"""
import argparse
import importlib.util
import re
import sys
from pathlib import Path

import numpy as np

from factory import TARGETS, cities, releases, txt

USERS = 40_000
NAMES = dict(revenue="營收", typical="典型", change="改版")
LINES = ["估的是", "為什麼", "看不到", "什麼時候要換"]


def load(folder):
    p = Path(folder) / "estimators.py"
    if not p.exists():
        sys.exit(f"找不到 {p}")
    spec = importlib.util.spec_from_file_location("handed_in", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def three(v):
    """函式要回傳三個有限的數字，而且下緣 ≤ 估計 ≤ 上緣。"""
    v = np.asarray(v, float)
    if v.shape != (3,) or not np.isfinite(v).all() or not v[1] <= v[0] <= v[2]:
        raise ValueError(f"要回傳（估計, 下緣, 上緣）三個有限的數字，得到 {v}")
    return v


def many(fn, pops, n, reps, seed):
    """從每個母體各抽 n 人，做 reps 次，回傳 (reps, 3)。"""
    g = np.random.default_rng(seed)
    return np.array([three(fn(*[p[g.integers(0, len(p), n)] for p in pops])) for _ in range(reps)])


def nearest(value, truths):
    return min(truths, key=lambda k: abs(truths[k] - value))


class Report:
    def __init__(self):
        self.bad, self.rows = [], []

    def need(self, ok, msg):
        if not ok:
            self.bad.append(msg)


def units(fn, args, cap, r, who):
    """元換成角，答案要剛好變 10 倍。寫死的金額、log(x＋1) 都過不了。"""
    one, ten = three(fn(*args, cap)), three(fn(*[a * 10 if isinstance(a, np.ndarray) else a for a in args], None if cap is None else cap * 10))
    r.need(np.allclose(ten, one * 10, rtol=1e-6), f"{who}：把元換成角記帳，答案不是剛好 10 倍（{one[0]:,.0f} → {ten[0]:,.0f}）；裡面有寫死的金額，或 log(x＋常數)")


def aimed(v, truth, said, r, who, where, bias=0.0, tol=1.5):
    """平均起來有沒有打在你宣稱的目標上。bias 是你申報的偏誤（%）。"""
    off = 100 * (v[:, 0].mean() / truth[said] - 1)
    if abs(off - bias) > tol:
        real = nearest(v[:, 0].mean(), truth)
        hint = f"；它對上的是「{real}」" if real != said and abs(v[:, 0].mean() / truth[real] - 1) < 0.02 else ""
        r.need(False, f"{who}：你說估的是「{said}」、偏 {bias:+g}%，在{where}量到偏 {off:+.1f}%{hint}。換了目標就要說")
    return off


def revenue(m, spec, seed, reps, r):
    fn, cap, said = m.revenue, spec.get("cap"), spec["target"]
    r.need(said == "平均", f"營收：總額 ＝ 平均 × 人數，你宣稱的目標是「{said}」")
    for i, (city, y) in enumerate(list(cities(seed).items())[:2]):
        v = many(lambda x: fn(x, USERS, cap), [y], 400, reps, seed + i) / USERS
        truth = {k: f(y, cap or 1157) for k, f in TARGETS.items()}
        off = aimed(v, truth, said, r, "營收", city, spec.get("known_bias", 0))
        rmse, best = np.sqrt(np.mean((v[:, 0] - y.mean()) ** 2)), y.std() / 20
        cover = np.mean((v[:, 1] <= y.mean()) & (y.mean() <= v[:, 2]))
        wide = np.mean(v[:, 2] - v[:, 1]) / (3.92 * best)
        r.need(rmse <= 1.10 * best, f"營收：在{city}典型誤差是直接取平均的 {rmse / best:.2f} 倍（上限 1.10）")
        r.need(cover >= 0.89, f"營收：在{city}，95% 區間只有 {100 * cover:.0f}% 套中真正的平均")
        r.need(wide <= 1.25, f"營收：區間是該有寬度的 {wide:.1f} 倍，寬到沒有用")
        r.rows.append([f"營收 {city}", said, f"{truth.get(said, np.nan):.0f}", f"{off:+.1f}%", f"典型誤差 {rmse:.0f}（平均法 {best:.0f}）、套中 {100 * cover:.0f}%"])
    units(fn, (y[:400], USERS), cap, r, "營收")


def typical(m, spec, seed, reps, r):
    fn, cap, said = m.typical, spec.get("cap"), spec["target"]
    got = {}
    for i, (city, y) in enumerate(cities(seed).items()):
        if city == "乙城":
            continue
        v = many(lambda x: fn(x, cap), [y], 1_000, reps, seed + 10 + i)
        truth = {k: f(y, cap or 1157) for k, f in TARGETS.items()}
        off = aimed(v, truth, said, r, "典型", city)
        below = np.mean(y < v[:, 0].mean())
        cover = np.mean((v[:, 1] <= truth[said]) & (truth[said] <= v[:, 2]))
        r.need(0.45 <= below <= 0.55, f"典型：在{city}，{100 * below:.0f}% 的人花得比你的數字少，它不在中間")
        r.need(cover >= 0.89, f"典型：在{city}，95% 區間只有 {100 * cover:.0f}% 套中你宣稱的「{said}」")
        got[city] = v[:, 0]
        r.rows.append([f"典型 {city}", said, f"{truth[said]:.0f}", f"{off:+.1f}%", f"低於它的人 {100 * below:.0f}%、套中 {100 * cover:.0f}%"])
    right = np.mean(got["丙城"] > got["甲城"])
    r.need(right >= 0.90, f"典型：一般人花得比較多的是丙城，你只有 {100 * right:.0f}% 的時候排對")
    units(fn, (y[:1000],), cap, r, "典型")


def change(m, spec, seed, reps, r):
    fn, cap, said, n = m.change, spec.get("cap"), spec["target"], spec.get("n", 0)
    r.need(200 <= n <= 10_000, f"改版：每組人數 {n:,}，規格是 200 到 10,000")
    if not 200 <= n <= 10_000:
        return
    for i, (name, (a, b)) in enumerate(releases(seed).items()):
        v = many(lambda x, z: fn(x, z, cap), [a, b], n, reps, seed + 20 + i)
        gaps = {k: f(b, cap or 1157) - f(a, cap or 1157) for k, f in TARGETS.items()}
        up, down = np.mean(v[:, 1] > 0), np.mean(v[:, 2] < 0)
        off = v[:, 0].mean() - gaps[said]
        slack = 4 * v[:, 0].std() / np.sqrt(reps) + 0.5
        if abs(off) > slack:
            real = nearest(v[:, 0].mean(), gaps)
            r.need(False, f"改版：你說比的是「{said}」，在「{name}」真正差 {gaps[said]:+.1f}，你平均報 {v[:, 0].mean():+.1f}" + (f"；它對上的是「{real}」" if real != said and abs(v[:, 0].mean() - gaps[real]) <= slack else ""))
        if name == "沒有效果":
            r.need(up + down <= 0.07, f"改版：沒有效果時，{100 * (up + down):.0f}% 的實驗喊有差（上限 7%）")
        elif name == "首單提示":
            r.need(up >= 0.70, f"改版：首單提示有效，每組 {n:,} 人只有 {100 * up:.0f}% 看得出來（至少 70%）")
        else:
            sign = "不動" if abs(v[:, 0].mean()) < 0.5 else "正" if v[:, 0].mean() > 0 else "負"
            r.need(spec.get("swap") == sign, f"改版：遇到「團購滿額送」，你說平均會報{spec.get('swap')}，實際上是{sign}")
        r.rows.append([f"改版 {name}", said, f"{gaps[said]:+.1f}", f"{off:+.1f} 元", f"每組 {n:,}；判較好 {100 * up:.0f}%、較差 {100 * down:.0f}%"])
    units(fn, (a[:n], b[:n]), cap, r, "改版")


def memo(folder, plan, only, r):
    p = Path(folder) / "memo.md"
    if not p.exists():
        return r.need(False, "說明：沒有 memo.md")
    parts = dict(re.findall(r"^## (\S+)\n(.*?)(?=^## |\Z)", p.read_text(encoding="utf-8"), re.S | re.M))
    for key in only:
        name, spec = NAMES[key], plan[key]
        body = {k: (re.search(rf"^- {k}：(.*)$", parts.get(name, ""), re.M) or [None, ""])[1].strip() for k in LINES}
        for k, v in body.items():
            r.need(len(v) >= 10, f"說明：{name}的「{k}」沒有寫")
        aim = body["估的是"].replace(",", "")
        r.need(spec["target"] in aim, f"說明：{name}的「估的是」沒有出現程式裡宣稱的「{spec['target']}」")
        if spec.get("cap"):
            r.need(str(spec["cap"]) in aim, f"說明：{name}有封頂線 {spec['cap']}，「估的是」沒有寫出來")
        if spec.get("known_bias"):
            r.need(re.search(rf"{abs(spec['known_bias'])}\s*%", aim), f"說明：{name}申報偏 {spec['known_bias']}%，「估的是」沒有告訴讀的人")


def check(folder, seed=2027, only=tuple(NAMES), reps=1_500):
    r, m = Report(), load(folder)
    plan = getattr(m, "DECISIONS", {})
    for k in only:
        spec = plan.get(k)
        if not spec or spec.get("target") not in TARGETS:
            r.need(False, f"{NAMES[k]}：DECISIONS 沒有宣稱目標，或名稱不在 {'、'.join(TARGETS)} 裡")
            continue
        if spec["target"] == "封頂平均" and not spec.get("cap"):
            r.need(False, f"{NAMES[k]}：封頂平均要寫出封頂線 cap")
            continue
        try:
            globals()[k](m, spec, seed, reps, r)
        except Exception as e:  # noqa: BLE001  讀者的程式可能丟任何錯
            r.need(False, f"{NAMES[k]}：執行失敗，{type(e).__name__}: {e}")
    if all(plan.get(k, {}).get("target") for k in only):
        memo(folder, plan, only, r)
    return r


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder")
    a.add_argument("--seed", type=int, default=2027)
    a.add_argument("--only", choices=NAMES)
    o = a.parse_args()
    rep = check(o.folder, o.seed, (o.only,) if o.only else tuple(NAMES))
    if rep.rows:
        print(txt.table(rep.rows, ["決定與城市", "你說估的是", "真值", "平均偏掉", "其他"]))
    for b in rep.bad:
        print(f"  ✗ {b}")
    print(f"{Path(o.folder).name}：" + (f"FAIL，{len(rep.bad)} 個問題" if rep.bad else "PASS"))
    sys.exit(bool(rep.bad))
