"""陪跑計畫成效評估的程式（車隊營運）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import data, est, np, txt  # noqa: E402

LINE = 480 / 30                                             # 每人津貼 ÷ 每單省下的外包費


def estimate(df, controls):
    X = np.column_stack([df.ride, np.ones(len(df)), est.dummies(df.station), df[controls]])
    return est.ols(df.orders, X).at(0)


if __name__ == "__main__":
    df = data("甲")
    a, b = df[df.ride == 0], df[df.ride == 1]
    main = estimate(df, ["exp", "scooter", "start_hours"])
    print(f"[人數] 沒陪跑 {len(a):,}、陪跑 {len(b):,}，和一半一半的設定相比 p={est.srm([len(a), len(b)]):.2f}；{int((df.orders == 0).sum()):,} 人一單都沒跑（幾乎都是離職），記 0")
    print("[抽籤前的欄位]")
    print(txt.table([[t, f"{a[c].mean():.2f}", f"{b[c].mean():.2f}", f"{est.diff(a[c], b[c]).p:.2f}"] for t, c in (("外送經驗（月）", "exp"), ("騎機車的比例", "scooter"))],
                    ["", "沒陪跑", "陪跑", "p"]))
    print("[結果] 第 3～10 週每人完成單數，陪跑 − 沒陪跑")
    print(txt.table([["陪跑的效果", f"{main.est:+.1f}", f"{main.lo:.1f}～{main.hi:+.1f}", f"{main.se:.1f}", f"{LINE:.0f}"]], ["", "估計", "95% 區間", "標準誤", "打平點"]))
    other = estimate(df, ["exp", "scooter"])
    print(f"[附：不放起步活躍度的版本，不採用] {other.est:+.1f}（{other.lo:.1f}～{other.hi:.1f}），標準誤 {other.se:.1f}")
