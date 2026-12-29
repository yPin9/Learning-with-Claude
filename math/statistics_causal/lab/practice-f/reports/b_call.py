"""大單電話確認的程式（客服）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import BANDS, SLOTS, data, est, np, txt  # noqa: E402

LINE = 100 * 10 / 800                                       # 一通電話 ÷ 一張棄單的損失，百分點


def cells(df, col="refused"):
    """九格（金額 × 時段）各自相減：(張數, 打電話的比例, Est)。"""
    out = []
    for _, d in df.groupby(["band", "slot"]):
        out.append((len(d), d.phoned.mean(), est.diff(d[col][d.phoned == 0], d[col][d.phoned == 1]), d[col][d.phoned == 0].mean()))
    return out


def pool(c):
    """照每格的張數加權平均，單位是百分點。"""
    w = np.array([x[0] for x in c]) / sum(x[0] for x in c)
    return est.wrap(100 * w @ [x[2].est for x in c], 100 * np.sqrt(w ** 2 @ np.array([x[2].se for x in c]) ** 2)), 100 * w @ [x[3] for x in c]


if __name__ == "__main__":
    raw = data("乙")
    df = raw.dropna()
    gone = 100 * raw.refused.isna().groupby(raw.phoned).mean()
    print(f"[張數] {len(raw):,} 張，打了電話 {int(raw.phoned.sum()):,} 張；沒有結案狀態、排除 {len(raw) - len(df)} 張（沒打 {gone[0]:.1f}%、有打 {gone[1]:.1f}%）")
    c = cells(df)
    main, base = pool(c)
    print("[九格] 打電話的比例；棄單率差幾個百分點")
    names = [f"{b}，{s}" for b in BANDS for s in SLOTS]
    print(txt.table([[n, f"{x[0]:,}", f"{100 * x[1]:.0f}%", f"{100 * x[3]:.1f}%", f"{100 * x[2].est:+.1f}"] for n, x in zip(names, c)], ["金額（元）、時段", "張數", "有打", "沒打的棄單率", "差"]))
    print("[結果] 棄單率，有打 − 沒打，百分點")
    print(txt.table([["電話確認的效果", f"{base:.1f}% → {base + main.est:.1f}%", f"{main.est:+.1f}", f"{main.lo:.1f}～{main.hi:.1f}", f"-{LINE:.2f}"]], ["", "棄單率", "估計", "95% 區間", "打平點"]))
    m = 100 * df.groupby("phoned").refused.mean()
    print(f"[附：不分格直接相減] 沒打 {m[0]:.1f}%、有打 {m[1]:.1f}%")
