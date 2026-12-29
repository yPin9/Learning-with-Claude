"""強制分布：每隊硬要挑一位最低，會挑錯多少人？假設全部寫在常數裡。"""
import numpy as np

TEAMS, SIZE, RUNS = 5, 6, 20_000
CUT = -1.0            # 「真的沒達到標準」＝實際表現低於平均一個標準差（常態時約 16% 的人）
RELIABLE = {"主管完全看得準": 1.0, "只有一位評分者（可信度 42%，Ch 10）": .42}


def run(size, teams, rel, seed=11):
    """回傳：被點名的人裡其實達標的比例、每回平均冤枉人數、每回漏掉的未達標人數、沒有任何人未達標的隊占多少。"""
    r = np.random.default_rng(seed)
    true = r.standard_normal((RUNS, teams, size))
    seen = np.sqrt(rel) * true + np.sqrt(1 - rel) * r.standard_normal(true.shape)
    quota = max(1, round(size / 6))
    picked = np.argsort(seen, axis=2)[:, :, :quota]
    low = true < CUT
    got = np.take_along_axis(low, picked, axis=2)
    return 1 - got.mean(), (~got).sum(axis=(1, 2)).mean(), low.sum(axis=(1, 2)).mean() - got.sum(axis=(1, 2)).mean(), (~low.any(axis=2)).mean()


if __name__ == "__main__":
    print("[假設] 30 位工程師，平均 16% 的人真的未達標；規定六分之一的人（5 位）必須拿最低等")
    print("點名錯＝被點到的人其實達標；漏掉＝未達標卻沒被點到（每次校準平均人數）")
    for label, size, teams in (("五個 6 人隊，各挑 1 位", 6, 5), ("30 人放在一起，挑 5 位", 30, 1)):
        print(label)
        for name, rel in RELIABLE.items():
            wrong, fp, miss, _ = run(size, teams, rel)
            print(f"  {name}：點名錯 {wrong:.0%}（{fp:.1f} 人）｜漏掉 {miss:.1f} 人")
    print(f"6 人的隊裡，沒有任何人未達標的機會：模擬 {run(6, 5, 1.0)[3]:.0%}，算式 0.841^6 ＝ {0.8413 ** 6:.0%}")
