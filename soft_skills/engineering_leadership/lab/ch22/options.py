"""借人、自助、併隊：帳務隊下半年與再下半年各少等幾天，誰付代價。除了等待天數，每個參數都是假設。"""
import numpy as np

from health import areas, engineers
from oncall import fit
from reasons import waits

W = waits()


def run(after, start, stop=52, n=4000, seed=22):
    """after(原因, 原本天數, 亂數, 第幾週)＝改變之後那一件要等幾天；第 start 週起生效，第 stop 週失效。回傳兩個半年的等待總和。"""
    r = np.random.default_rng(seed)
    out = np.zeros((n, 2))
    for i in range(n):
        for half in (0, 1):
            for w in (W[j] for j in r.integers(0, len(W), len(W))):
                week = half * 26 + r.uniform(0, 26)
                on = start <= week < stop
                out[i, half] += min(w["days"], after(w["reason"], w["days"], r, week)) if on else w["days"]
    return out


SELF = {"開通權限", "部署陪同"}
self_service = lambda adopt: lambda why, d, r, week: .2 if why in SELF and r.random() < adopt else d
PLANS = {
    "維持現狀": (lambda why, d, r, week: d, 0, 52, 0),
    "借一人八週": (lambda why, d, r, week: 1.0, 0, 8, 8 * 2),            # 每週兩天坐在帳務隊，結束就回去
    "借人並教會": (lambda why, d, r, week: 1.0 if week < 8 or (why != "資料庫變更" and r.random() < .7) else d, 0, 52, 8 * 2 + 5),  # 走了之後，資料庫以外的七成仍然順
    "自助服務": (self_service(.8), 8, 52, 25),                    # 八週做好，八成的人真的去用
    "兩隊合併": (lambda why, d, r, week: 1.0, 4, 52, None),
}

if __name__ == "__main__":
    print("方案            帳務隊等待（天）：前半年   後半年    平台隊付出（人日）")
    for name, (after, start, stop, cost) in PLANS.items():
        m = run(after, start, stop)
        lo, hi = np.percentile(m, 10, axis=0), np.percentile(m, 90, axis=0)
        print(f"  {name:　<7}        {m[:, 0].mean():4.0f}（{lo[0]:.0f}～{hi[0]:.0f}）  {m[:, 1].mean():4.0f}（{lo[1]:.0f}～{hi[1]:.0f}）   {'見下表' if cost is None else cost}")
    print("[自助服務：假設錯了會怎樣] 一年少等幾天 ÷ 平台隊付出幾人日")
    base = run(*PLANS["維持現狀"][:3], n=1500).sum(1).mean()
    for adopt in (.2, .5, .8):
        line = []
        for build, ready in ((15, 5), (25, 8), (50, 16)):
            saved = base - run(self_service(adopt), ready, n=1500).sum(1).mean()
            line.append(f"{saved:3.0f}÷{build}＝{saved / build:3.1f}")
        print(f"  {adopt:.0%} 的人改用自助   " + "   ".join(line))
    print("[併隊的帳]        領域  工程師  值班的人剛好會")
    b, p = "帳務隊", "平台隊"
    for name, who, a in ((b, engineers(b), areas(b)), (p, engineers(p), areas(p)), ("合併後", engineers(b) + engineers(p), areas(b) + areas(p))):
        print(f"  {name}　　　      {len(a):2d}     {len(who):2d}      {fit(who, a):.0%}")
