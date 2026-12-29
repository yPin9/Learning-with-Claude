"""安慰劑：在什麼都沒發生的時候跑同一套分析，應該量到 0。再問一句：不平行要多嚴重，結論才會翻？"""
from common import did, change, est, np, panel, txt, weeks

rows, tail = [], []
for name, kw in (("甲", {}), ("乙", dict(parallel=False))):
    p = panel(**kw)
    G = {k: p.Y[p.who == k] for k in ("early", "mid", "late", "never")}
    show = lambda e: f"{e.est:+.1f}（{e.lo:+.1f}～{e.hi:+.1f}）"
    rows += [[f"{name}　假日期：第一批假裝第 8 週上線（第 1–7 對 8–15 週）", show(did(G["early"], G["never"], weeks(1, 7), weeks(8, 15)))],
             [f"{name}　假處理組：第二批（第 28 週才上線），第 4–15 對 16–27 週", show(did(G["mid"], G["never"], weeks(4, 15), weeks(16, 27)))],
             [f"{name}　假處理組：第三批（第 40 週才上線），第 4–15 對 16–39 週", show(did(G["late"], G["never"], weeks(4, 15), weeks(16, 39)))],
             [f"{name}　真的：第一批，第 4–15 對 16–27 週", show(did(G["early"], G["never"], weeks(4, 15), weeks(16, 27)))]]
    t = np.arange(1, 16) - 8
    slope = {k: G[k][:, :15] @ t / (t @ t) for k in ("early", "never")}
    s = est.diff(slope["never"], slope["early"])
    raw = did(G["early"], G["never"], weeks(4, 15), weeks(16, 27))
    move = {k: change(G[k], weeks(4, 15), weeks(16, 27)) - 12 * slope[k] for k in slope}      # 兩段的中心隔 12 週
    fixed = est.diff(move["never"], move["early"])
    Y = np.vstack([G["early"], G["never"]])[:, weeks(4, 27)]
    line = np.arange(24) - 11.5                                     # 另一種常見做法：迴歸裡替每一區放一條直線，上線後的資料也拿來畫線
    flat = lambda M: M - M.mean(1, keepdims=True) - (M @ line)[:, None] / (line @ line) * line
    D = np.outer(np.arange(20) < 12, np.arange(24) >= 12) * 1.0
    y, d = flat(Y), flat(D)
    y, d = y - y.mean(0), d - d.mean(0)
    every = (d * y).sum() / (d * d).sum()
    tail += [[name, show(raw), f"{raw.est / 12:.1f}", f"{s.est:+.2f}（{s.lo:+.2f}～{s.hi:+.2f}）", f"{raw.est - 12 * s.hi:+.1f}", show(fixed), f"{every:+.1f}"]]
print("[安慰劑] 每份資料的前三列，那段期間都還沒上線，應該接近 0")
print(txt.table(rows, ["都和沒上線的 8 區比", "DiD（95% 區間）"]))
print("[要多不平行才翻得掉] 每週多漲 δ 單，會讓這個 DiD 高估 12δ")
print(txt.table(tail, ["資料", "DiD", "歸零要 δ＝", "事前量到的 δ", "扣掉最壞的 δ", "扣掉直線外插", "全期每區一條線"]))
