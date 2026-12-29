"""技術債說成變慢：從 2026 年的改動紀錄算，改匯入器有幾次非得一起改通知。"""
import sys

sys.path.insert(0, ".")
from ch20.cochange import CHANGES, WHEN
from sdlab import costs


def main():
    imp = [c for c, s in CHANGES.items() if "importer" in s]; both = [c for c in imp if "notify" in CHANGES[c]]
    print(f"[2026 年] 改匯入器 {len(imp)} 次，其中 {len(both)} 次（{len(both) / len(imp):.0%}）要同時改通知")
    for h, ok in (("上半年", lambda d: d < "2026-07"), ("下半年", lambda d: d >= "2026-07")):
        a = [c for c in imp if ok(WHEN[c])]; b = [c for c in a if c in both]; print(f"  {h} {len(a)} 次裡 {len(b)} 次，{len(b) / len(a):.0%}")
    d = next(r for r in costs.read("decisions.csv") if r["id"] == "D06"); print(f"[D06 簡訊重試] 估 {d['cost_days']} 人日，{d['actual']}")


if __name__ == "__main__": main()
