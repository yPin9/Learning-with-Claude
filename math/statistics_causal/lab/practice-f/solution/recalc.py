"""參考解答：每一份先倒一次水，再重算。只用作者交來的資料，不讀 factory.py 與 key.py。"""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
from case import data, est, np, txt  # noqa: E402


def show(rows, head):
    print(txt.table([[t, f"{e.est:+.1f}", f"{e.lo:+.1f}～{e.hi:+.1f}"] for t, e in rows], [head, "估計", "95% 區間"]))


# ── 甲：起步活躍度是抽籤之後才發生的 ─────────────────────────────
a = data("甲")
no, yes = a[a.ride == 0], a[a.ride == 1]
X = np.column_stack([a.ride, np.ones(len(a)), est.dummies(a.station), a.exp, a.scooter])
print("[甲]")
show([("倒水：頭 14 天的在線時數", est.diff(no.start_hours, yes.start_hours)),
      ("重算：兩組單數直接相減", est.diff(no.orders, yes.orders)),
      ("重算：只控制抽籤前的欄位", est.ols(a.orders, X).at(0)),
      ("報告：再控制起步活躍度", est.ols(a.orders, np.column_stack([X, a.start_hours])).at(0))], "陪跑 − 沒陪跑")
full, gap = est.ols(a.orders, np.column_stack([X, a.start_hours])), est.ols(a.start_hours, X).b[0]
print(f"  兩個答案差 {est.ols(a.orders, X).b[0] - full.b[0]:.1f} 單 ＝ 時數差 {gap:.2f} 小時 × 每小時 {full.b[-1]:.2f} 單")

# ── 乙：同一格裡，被打的單和沒被打的單本來就一樣嗎 ────────────────────
raw = data("乙")
b = raw.dropna()


def by_cell(d, col, group="phoned", cells=("band", "slot"), weight=None):
    """九格各自相減再加權，百分點。weight：照哪些單的張數加權。"""
    e = v = tot = 0
    for _, c in d.groupby(list(cells)):
        x, k = est.diff(c[col][c[group] == 0], c[col][c[group] == 1]), len(c) if weight is None else int(weight[c.index].sum())
        e, v, tot = e + k * x.est, v + (k * x.se) ** 2, tot + k
    return est.wrap(100 * e / tot, 100 * np.sqrt(v) / tot)


cell = est.dummies(b.band * 3 + b.slot)
inter = b.phoned.to_numpy()[:, None] * (cell - cell.mean(0))
worst = raw.assign(refused=raw.refused.fillna(raw.phoned))               # 沒有結案的單全部往對電話不利的方向算
seq = b.sort_values("order")
prev = seq.groupby("customer")[["phoned", "band", "slot"]].shift().add_prefix("last_")
again = seq.join(prev).dropna()
print("[乙]")
show([("倒水：客人以前棄過單的比例", by_cell(b, "refused_before")),
      ("重算：九格加權", by_cell(b, "refused")),
      ("同上，同一位客人的單算一群", est.ols(100 * b.refused, np.column_stack([b.phoned, inter, np.ones(len(b)), cell]), groups=b.customer).at(0)),
      ("只看現在沒打到的那些單", by_cell(b, "refused", weight=b.phoned == 0)),
      ("只看最低一級的金額", by_cell(b[b.band == 0], "refused")),
      ("沒結案的單全部往壞處算", by_cell(worst, "refused")),
      ("上一張單打過電話，這張棄單少嗎", by_cell(again, "refused", "last_phoned", ("last_band", "last_slot")))], "有打 − 沒打（百分點）")
size = b.groupby(["band", "slot"]).size()
base = 100 * (b[b.phoned == 0].groupby(["band", "slot"]).refused.mean() * size).sum() / size.sum()
cut = -by_cell(b, "refused").est / base
print(f"  1,000 元以下：棄單率 1.9%，就算一樣少掉 {cut:.0%}，也只降 {1.9 * cut:.1f} 個百分點，打平點是 1.25")

# ── 丙：把裝設日期假裝提前 12 週 ─────────────────────────────────
c = data("丙").sort_values(["region", "week"])
Y, on = c.y.to_numpy().reshape(40, 44), c.locker.to_numpy().reshape(40, 44)[:, 0] == 1


def did(before, after):
    g = Y[:, slice(*after)].mean(1) - Y[:, slice(*before)].mean(1)
    return est.diff(g[~on], g[on])


t, later = np.arange(28), np.arange(28, 40)
line = np.polyfit(t, Y[:, :28].T, 1)                                     # 每一區自己的事前走勢
ahead = Y[:, 28:40].mean(1) - (line[0][:, None] * later + line[1][:, None]).mean(1)
print("[丙]")
show([("報告：第 28～39 週 減 第 16～27 週", did((16, 28), (28, 40))),
      ("倒水：第 16～27 週 減 第 4～15 週", did((4, 16), (16, 28))),
      ("裝設前每週多漲幾單", est.diff(line[0][~on], line[0][on])),
      ("重算：扣掉各區自己的事前走勢", est.diff(ahead[~on], ahead[on]))], "有裝 − 沒裝（單）")
gap = Y[on].mean(0) - Y[~on].mean(0)
weak = did((27, 28), (24, 25))
print(f"  每週多漲 {est.diff(line[0][~on], line[0][on]).est:.2f} 單時，前 4 週對前 1 週應該差 -{3 * est.diff(line[0][~on], line[0][on]).est:.1f} 單；報告那一格的標準誤是 {weak.se:.1f}")
print(txt.line({"*": gap - gap[:4].mean()}, rows=9, cols=44, vline=28, fmt="{:>5.0f}"))
