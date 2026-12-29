"""試辦區的三種替身，以及權重怎麼算出來。--wrong：搬運時不守「不能搬成負的」，核對應該變紅。"""
from common import START as S, est, gap, did, np, pilot, rms, sys, txt

Y, truth = pilot()
y, donors, name = Y[:, 0], Y[:, 1:], lambda j: f"r{j + 1}"
WRONG = "--wrong" in sys.argv


def two(y, a, b):
    """兩罐漆：a 占多少，才會讓 a×w ＋ b×(1−w) 最接近 y。"""
    return np.clip((y - b) @ (a - b) / ((a - b) @ (a - b)), 0, 1)


def mine(y, A, rounds=5000):
    """從每罐一樣多開始，每回合把漆從「最該少的」搬到「最該多的」。"""
    w = np.full(A.shape[1], 1 / A.shape[1])
    for _ in range(rounds):
        miss = y - A @ w                                    # 還差多少
        pull = A.T @ miss                                   # 每一區多加一點，能補上多少
        up, down = pull.argmax(), np.where(w > 0, pull, np.inf).argmin()
        d = A[:, up] - A[:, down]
        move = miss @ d / (d @ d)                           # 兩罐漆的公式
        move = move if WRONG else min(w[down], move)        # 不能搬成負的
        w[up], w[down] = w[up] + move, w[down] - move
    return w


if __name__ == "__main__":
    before_after = y - y[:S].mean()
    g, w = gap(Y)
    ways = [("上線後減上線前", before_after), ("減 24 區平均（各扣本來的差距）", did(Y)), ("合成控制", g)]
    print(f"[試辦區] 上線前 {S} 週平均每週 {y[:S].mean() * 100:,.0f} 單，上線後 {len(y) - S} 週 {y[S:].mean() * 100:,.0f} 單")
    print(txt.table([[k, f"{v[S:].mean() * 100:+.0f}", f"{(v[S:].mean() * 100 * 60 - 18000):+,.0f}"] for k, v in ways],
                    ["替身", "每週多幾單", "扣掉固定成本，NT$／週"]))
    print("[每週深夜單數，百單] ●＝試辦區，○＝合成出來的替身，┊＝上線")
    print(txt.line({"○": y - g, "●": y}, rows=11, cols=80, vline=S))
    a, b = donors[:S, 5], donors[:S, 8]
    print(f"[兩罐漆] 只准用 r6 和 r9：r6 占 {two(y[:S], a, b):.2f}")
    print(f"[24 罐漆] 上線前每週平均差 {rms(g[:S]):.2f} 百單；有分到權重的 {np.sum(w > 1e-3)} 區：")
    print("  " + "、".join(f"{name(j)} {w[j]:.2f}" for j in np.argsort(-w) if w[j] > 1e-3))
    m = mine(y[:S], donors[:S])
    ok = np.abs(m - w).max() < 1e-3
    print(f"  手寫版 對 est.synth：{'一致' if ok else '不符'}（最大差 {np.abs(m - w).max():.5f}）")
    print("[每一段] 上線後第幾週   " + "   ".join(f"{a + 1}–{a + 8}" for a in (0, 8, 16)))
    for k, v in ways[1:]:
        print(f"  {txt.pad(k, 32)}" + "  ".join(f"{v[S + a:S + a + 8].mean() * 100:+5.0f}" for a in (0, 8, 16)))
    print(f"[打開答案] 平均每週 {truth['mean_effect'] * 100:+.0f} 單，最後一週 {truth['last_effect'] * 100:+.0f} 單")
