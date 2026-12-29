"""新版比較好的機率、上線的期望損失，以及它們跟著先驗跑多遠。單位是百分點。"""
import numpy as np

from common import EST, LINE, SE, stats, txt

T = np.linspace(-6, 6, 240_001)
N = stats.norm


def report(x, se, prior, line=LINE):
    """prior 是格點上的權重。回傳 後驗平均、P(>0)、P(>打平點)、上線的期望損失、不上線的期望損失。"""
    w = prior * N.pdf(x, T, se)
    w = w / w.sum()
    return T @ w, w[T > 1e-9].sum(), w[T > line].sum(), np.maximum(line - T, 0) @ w, np.maximum(T - line, 0) @ w


def bell(sd):
    w = N.pdf(T, 0, sd)
    return w / w.sum()


zero = (np.abs(T) < 1e-9) * 1.0
PRIORS = [("不表態（平的）", np.ones(len(T))), ("過去的改版 N(0, 1²)", bell(1)), ("保守 N(0, 0.5²)", bell(0.5)), ("九成是 0、一成 N(0, 1²)", 0.9 * zero + 0.1 * bell(1))]
if __name__ == "__main__":
    for title, x, line in (("一頁結帳", EST, LINE), ("換按鈕文字", 0.81, 0.3)):
        print(f"[{title}] 估計 {x:+.2f}、標準誤 {SE}、雙尾 p＝{2 * N.sf(x / SE):.2g}、打平點 {line}")
        rows = []
        for name, pr in PRIORS:
            m, up, over, ship, hold = report(x, SE, pr, line)
            rows.append([name, f"{m:+.2f}", f"{up:.1%}", f"{over:.1%}", f"{ship:.3f}", f"{hold:.3f}", "上線" if ship < hold else "不上線"])
        print(txt.table(rows, ["先驗", "後驗平均", "比舊版好", "過打平點", "上線的損失", "不上線的損失", "損失較小"]))
    keep = 1 / (1 + SE ** 2)
    print(f"[公式對格點] 先驗 N(0, 1²)：保留 1 ÷ (1 ＋ {SE}²) ＝ {keep:.3f}，{EST} × {keep:.3f} ＝ {keep * EST:.3f}，格點 {report(EST, SE, bell(1))[0]:.3f}")
    print(f"[平的先驗只是 p 值換寫法] 1 − 單尾 p ＝ {N.cdf(0.81 / SE):.1%}，格點 {report(0.81, SE, PRIORS[0][1])[1]:.1%}")
