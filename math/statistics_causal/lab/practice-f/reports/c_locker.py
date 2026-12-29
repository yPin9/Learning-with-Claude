"""辦公大樓自取櫃的程式（商務拓展）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import START, WEEKS, data, est, np, txt  # noqa: E402

LINE = 468_000 / (15 * 52 * 60)                             # 一區一年的成本 ÷ 每千人每週多 1 單，一區一年多賺的錢


def grid(df):
    """轉成 40 區 × 44 週的表格，和哪幾區有裝。"""
    Y = df.sort_values(["region", "week"]).y.to_numpy().reshape(-1, WEEKS)
    return Y, df.groupby("region").locker.max().to_numpy() == 1


def did(Y, on, before, after):
    """每一區先算自己的（之後平均 − 之前平均），再拿有裝的減沒裝的。before、after 是 (起, 迄)，不含迄。"""
    change = Y[:, slice(*after)].mean(1) - Y[:, slice(*before)].mean(1)
    return est.diff(change[~on], change[on])


if __name__ == "__main__":
    Y, on = grid(data("丙"))
    main = did(Y, on, (START - 12, START), (START, START + 12))
    print(f"[區數] 有裝 {on.sum()}、沒裝 {(~on).sum()}；裝設前後各 12 週")
    print("[結果] 每千位活躍使用者每週單數")
    print(txt.table([["自取櫃的效果", f"{main.est:+.1f}", f"{main.lo:.1f}～{main.hi:.1f}", f"{LINE:.1f}"]], ["", "估計", "95% 區間（以區為單位）", "打平點"]))
    print("[裝設前四週] 和裝設前一週相比，有裝的區多變動幾單")
    pre = [did(Y, on, (START - 1, START), (k, k + 1)) for k in range(START - 4, START - 1)]
    print(txt.table([["估計"] + [f"{e.est:+.1f}" for e in pre], ["p"] + [f"{e.p:.2f}" for e in pre]], ["", "前 4 週", "前 3 週", "前 2 週"]))
    halves = [did(Y, on, (START - 12, START), w) for w in ((START, START + 6), (START + 6, START + 12))]
    print(f"[前半與後半] 裝設後第 1～6 週 {halves[0].est:+.1f}、第 7～12 週 {halves[1].est:+.1f}")
    keep = [did(np.delete(Y, i, 0), np.delete(on, i), (START - 12, START), (START, START + 12)).est for i in range(len(on))]
    print(f"[輪流拿掉一區] 估計落在 {min(keep):.1f}～{max(keep):.1f}")
