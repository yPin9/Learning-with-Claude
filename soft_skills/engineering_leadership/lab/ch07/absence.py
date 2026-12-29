"""如果承恩休假兩週：三種準備程度的模擬。參數都是假設，只比較做法，不預測渡口。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
WEEKLY, SHARE, ONLY = 16.0, .57, .15   # 每週變更、排給承恩的比例（prs.csv 5/8～6/17）、真的要懂權重的比例（假設）
OFF, DAYS = (20, 30), 100              # 第 20～29 個工作日休假；看 100 個工作日


def run(plan, cap, runs=400, seed=11):
    """plan：沒準備＝排給承恩的都等；改派＝不需要權重的當天改給別人；有第二人＝權重也有人能看。
    cap＝承恩每天審得完幾個。別人審的假設當天看完。回傳休假期間最多積幾個、回來後幾天清到兩個以下、等超過三個工作日的變更數。"""
    out = []
    for i in range(runs):
        r = np.random.default_rng([seed, i])
        queue, peak, clear, late, credit = [], 0, None, 0, 0.0
        for day in range(DAYS):
            away = OFF[0] <= day < OFF[1]
            for _ in range(r.poisson(WEEKLY / 5)):
                special, routed = r.random() < ONLY, r.random() < SHARE
                if special or routed:
                    if away and (plan == "有第二人" or (plan == "改派" and not special)):
                        continue
                    queue.append(day)
            if not away:
                credit = min(credit + cap, cap + 1)
                while queue and credit >= 1:
                    late += day - queue.pop(0) > 3
                    credit -= 1
            if away:
                peak = max(peak, len(queue))
            elif day >= OFF[1] and clear is None and len(queue) <= 2:
                clear = day - OFF[1] + 1
        out.append((peak, clear if clear is not None else DAYS - OFF[1], late + sum(DAYS - d > 3 for d in queue)))
    return np.median(np.array(out), axis=0)


if __name__ == "__main__":
    base = WEEKLY / 5 * (1 - (1 - SHARE) * (1 - ONLY))
    print(f"平均每天有 {base:.1f} 個變更要等承恩看")
    print("承恩每天能審   準備程度    休假期間最多積   回來後幾天清完   等超過三個工作日")
    for cap in (2.2, 2.6, 3.2):
        for plan in ("沒準備", "改派", "有第二人"):
            peak, clear, late = run(plan, cap)
            tail = "70 天以上" if clear >= DAYS - OFF[1] else f"{clear:.0f} 天"
            print(f"  {cap} 個（忙 {base / cap:.0%}） {plan:<6}{peak:>10.0f} 個{tail:>14}{late:>14.0f} 個")
