"""QS3 的驗收：T0835 變成 10 倍，大象的達標率掉不到 1 個百分點。先量平常會晃多少，再看規則過不過；也確認這個測試真的會失敗。"""
import sys

sys.path.insert(0, ".")
from ch16.noisy import BIG, E, LOUD, RULES, Rule, group, run
from sdlab.stats import mean, table

SEEDS, ALLOWED = range(1, 6), 1.0                        # 允許下降幾個百分點（QS3 的猜測值）


def verdict(rule, times=LOUD):
    quiet = [run(rule, seed=s) for s in SEEDS]; loud = [run(rule, BIG, seed=s, times=times) for s in SEEDS]
    a = [group(o, E)["good"] * 100 for o in quiet]; b = [group(o, E)["good"] * 100 for o in loud]
    grew = sum(len(o[BIG]) for o in loud) / sum(len(o[BIG]) for o in quiet)
    if grew < LOUD * .9: return a, b, grew, "無效：沒有真的吵起來"
    return a, b, grew, "通過" if mean(a) - mean(b) < ALLOWED else "不通過"


def main():
    rows = []
    for name, rule, times in (("每家上限：一般 3、大象 8", RULES["每家上限：一般 3、大象 8"], LOUD), ("一般店家的上限放寬到 4", Rule(cap=4, elephant=8, queue=20), LOUD), ("共用一條隊伍", Rule(), LOUD), ("每家上限，但忘了開流量", RULES["每家上限：一般 3、大象 8"], 1)):
        a, b, grew, v = verdict(rule, times)
        rows.append((name, f"{grew:.1f} 倍", f"{min(a):.1f}～{max(a):.1f}", f"{min(b):.1f}～{max(b):.1f}", f"{mean(a) - mean(b):.1f}", v))
    print(f"[QS3 驗收] 大象 250 ms 內的百分比，各跑 {len(SEEDS)} 次；允許下降 {ALLOWED:.0f} 個百分點")
    table(rows, ["規則", f"{BIG} 實際", "平常", "吵的時候", "下降", "結論"], right=range(1, 5))
    if [r[-1][:3] for r in rows] != ["通過", "不通過", "不通過", "無效："]: raise SystemExit("測試沒有牙齒，或規則壞了")


if __name__ == "__main__": main()
