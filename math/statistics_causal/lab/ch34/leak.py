"""信本身也會讓人多點單（旁路）。估計偏多少？資料看得出來嗎？"""
from common import est, gap, load, np, txt

rows = []
for leak in (0.0, 0.03, 0.06, 0.10, 0.15):
    z, d, y, df, truth = load(leak=leak)
    e, F = est.iv(y, d, z)
    push = gap(d, z)
    rows.append([f"{leak:.2f}", f"{e.est:.2f}（{e.lo:.2f}～{e.hi:.2f}）", f"{0.63 + leak / push:.2f}", f"{F:,.0f}", f"{truth.open()['LATE']:.2f}"])
print("[信本身讓每個人多點幾單] 0.63 是沒有旁路時的估計")
print(txt.table(rows, ["旁路", "估計", "0.63 ＋ 旁路 ÷ 0.197", "第一階段 F", "真值"]))
print(f"  要讓 0.63 掉到打平點 0.35 以下，旁路只要 {(0.63 - 0.35) * push:.3f} 單，等於每 {1 / ((0.63 - 0.35) * push):.0f} 個收信的人裡有一位多點一單")

g = np.random.default_rng(34)
print("[找一群推不動的人] 假設一成的人 App 太舊，收得到信、辦不了卡")
rows = []
for leak in (0.0, 0.15):
    z, d, y, df, truth = load(leak=leak)
    h = truth.hidden
    stuck = g.random(len(y)) < 0.10
    y0 = y - d * (h.y1 - h.y0).to_numpy()  # 辦不了卡的話，這個人會點幾單
    e = est.diff(y0[stuck & (z == 0)], y0[stuck & (z == 1)])
    rows.append([f"{leak:.2f}", f"{stuck.sum():,}", f"{e.est:+.3f}（{e.lo:+.3f}～{e.hi:+.3f}）", f"{e.p:.3f}"])
print(txt.table(rows, ["旁路", "幾個人", "寄信組 − 沒寄組", "p"]))
