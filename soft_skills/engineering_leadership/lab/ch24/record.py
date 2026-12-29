"""24 個對外承諾：準不準、晚多少、工程估的五成與九成日期各中幾次。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.stats import median, pct, wilson

C = rows("commitments")
ratio = lambda r: r["actual_days"] / r["eng_p50_days"]


def rate(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n}＝{k / n:.0%}（{lo:.0%}～{hi:.0%}）"


if __name__ == "__main__":
    print("誰答應的  準時                     答應的天數÷工程五成估計  晚幾天（中位數）")
    for d in ("業務", "產品", "工程"):
        q = [r for r in C if r["dept"] == d]
        print(f"  {d}   {rate(sum(r['actual_days'] <= r['promised_days'] for r in q), len(q)):　<20}   {median(r['promised_days'] / r['eng_p50_days'] for r in q):.2f}                 {median(r['actual_days'] - r['promised_days'] for r in q):+.1f}")
    print("[工程自己的估計]")
    print("  說「五成會在這之前做完」，做到的", rate(sum(r["actual_days"] <= r["eng_p50_days"] for r in C), len(C)))
    print("  說「九成會在這之前做完」，做到的", rate(sum(r["actual_days"] <= r["eng_p90_days"] for r in C), len(C)))
    print(f"[實際 ÷ 五成估計] 中位 {pct(map(ratio, C), 50):.2f}｜八成的件在 {pct(map(ratio, C), 80):.2f} 倍以內｜九成在 {pct(map(ratio, C), 90):.2f} 倍以內｜最大 {max(map(ratio, C)):.2f}")
    print(f"  工程自己給的九成日期，中位是五成估計的 {median(r['eng_p90_days'] / r['eng_p50_days'] for r in C):.2f} 倍")
