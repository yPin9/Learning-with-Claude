"""四個實驗走完同一條線：定義 → 指派 → 檢查 → 分析 → 登記。"""
import numpy as np
from history import people, trial
from xp import Plan, analyze, record

base = people(40_000, seed=39)
for key, q, lost, worth, guess, metric in (("one-page-checkout", 0.05, 0, 0.9, 3.0, "結帳成功率"), ("button-color", 0, 0, 0.3, 2.0, "結帳成功率"),
                                           ("new-map", 0, 0.05, 0.3, 1.5, "結帳成功率")):
    plan = Plan(key, metric, (3, 6, 13), worth, guess)
    rows, served = trial(base, key, np.random.default_rng(383), q=q, lost=lost)
    print(record(plan, analyze(rows, plan, served), rows))
