"""打開答案：工廠裡真正的效果、照報告做的下場、換兩百組種子。交件之後才執行。"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import key as K
from case import REPORTS, START, data, est, txt
from factory import call, locker, ride

SEEDS = range(1001, 1201)


def one(job):
    """一份新資料：報告的做法、重算、倒水。"""
    name, s = job
    df, truth = REPORTS[name]["make"](s)
    again = K.recalc(name, df)
    if name == "甲":
        X = np.column_stack([df.ride, np.ones(len(df)), est.dummies(df.station), df.exp, df.scooter, df.start_hours])
        said, fix = est.ols(df.orders, X).at(0), again["只控制抽籤前的欄位"]
        water = K.drill(name, dict(kind="balance", column="start_hours"), df)[0]
    elif name == "乙":
        said = fix = again["九格加權（報告的做法）"]
        water = K.drill(name, dict(kind="balance", column="refused_before"), df)[0]
    else:
        Y, on = K.panel(df)
        said, fix = K.window(Y, on, (16, 28), (28, 40)), again["扣掉各區自己第 0～27 週的走勢"]
        water = K.drill(name, dict(kind="window", before=[4, 16], after=[16, 28]), df)[0]
        early = [K.window(Y, on, (START - 1, START), (k, k + 1)).p for k in range(START - 4, START - 1)]
        return said.est, fix.est, truth["effect"], fix.lo <= truth["effect"] <= fix.hi, water.p < 0.05, min(early) < 0.05
    return said.est, fix.est, truth["effect"], fix.lo <= truth["effect"] <= fix.hi, water.p < 0.05, False


def main():
    A, B, C = ride(REPORTS["甲"]["seed"])[1], call(REPORTS["乙"]["seed"])[1], locker(REPORTS["丙"]["seed"])[1]
    money = lambda v: f"{v / 1e4:+,.0f} 萬"  # noqa: E731
    un = 25_721 * 6.5                                                       # 一年有幾張大單目前沒打
    rows = [["甲", "+1.2", f"{A['effect']:+.1f}", "+16", "停辦", money(-(A["effect"] * 30 - 480) * 5_200)],
            ["乙", "-2.9", f"{B['effect']:+.1f}", "-1.25", "大單全打", money((-B["uncalled"] / 100 * 800 - 10) * un)],
            ["丙", "+15.6", f"{C['effect']:+.1f}", "+10", "再裝 24 區", money((C["effect"] - 10) * 46_800 * 24)]]
    print("[打開答案] 照提案做，一年真正多賺多少")
    print(txt.table(rows, ["", "報告", "真值", "打平點", "提案", "一年"]))
    print(f"[甲] 真值 {A['effect']:.1f} 單裡，不經過起步時數的只有 {A['direct']:.1f} 單；陪跑讓頭 14 天多跑 {A['hours']:.1f} 小時")
    print(f"[乙] 現在沒打到的那些單，真值 {B['uncalled']:+.1f}；最低一級金額 {B['low']:+.1f}")
    print(f"[丙] 有裝的區本來每週就多漲 {C['drift']:.2f} 單")
    with ProcessPoolExecutor(3) as ex:
        got = list(ex.map(one, [(n, s) for n in "甲乙丙" for s in SEEDS], chunksize=20))
    print(f"[換 {len(SEEDS)} 組種子]")
    out = []
    for i, n in enumerate("甲乙丙"):
        g = np.array(got[i * len(SEEDS):(i + 1) * len(SEEDS)], float)
        line = REPORTS[n]["line"]
        wrong = np.mean((g[:, 0] < line) != (g[:, 2] < line))
        out.append([n, f"{g[:, 0].mean():+.1f}", f"{g[:, 1].mean():+.1f}", f"{g[:, 2].mean():+.1f}", f"{g[:, 3].mean():.0%}", f"{g[:, 4].mean():.0%}", f"{wrong:.0%}"])
        if n == "丙": early = g[:, 5].mean()
    print(txt.table(out, ["", "報告的做法平均", "重算平均", "真值平均", "重算區間套中", "倒水變紅", "報告站錯邊"]))
    print(f"  丙的報告只查裝設前四週，三個比較裡至少一個顯著的機會 {early:.0%}")


if __name__ == "__main__":
    sys.exit(main())
