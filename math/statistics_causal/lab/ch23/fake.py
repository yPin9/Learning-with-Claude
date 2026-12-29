"""假政策：隨機挑 20 區，假裝第 30 週之後有新政策。什麼都沒做，多常「顯著」？"""
from common import flat, halves, np, quiet, sim, stats, txt

g = np.random.default_rng(23)


def alarms(Y, r):
    """對同一份表抽 r 次假政策。回傳每次的估計、傳統與聚類標準誤，以及三種做法有沒有誤報。"""
    G, T = Y.shape
    y, z, post = flat(Y), halves(g, r), (np.arange(T) >= T // 2) * 1.0
    d = (z - 0.5)[:, :, None] * (post - 0.5)                      # 已經扣掉區與週的平均
    S = (d[0] ** 2).sum()
    b = (d * y).sum((1, 2)) / S
    u, n = y - b[:, None, None] * d, G * T
    iid = np.sqrt((u ** 2).sum((1, 2)) / (n - G - T) / S)
    s = (d * u).sum(2)                                            # 先在同一區裡加起來
    cl = np.sqrt((s ** 2).sum(1) * G / (G - 1) * (n - 1) / (n - T - 1)) / S
    change = Y[:, T // 2:].mean(1) - Y[:, :T // 2].mean(1)        # 每區只留「後 − 前」一個數字
    a, c = (z * change).sum(1) / 20, ((1 - z) * change).sum(1) / 20
    se = np.sqrt(((z * (change - a[:, None]) ** 2).sum(1) + ((1 - z) * (change - c[:, None]) ** 2).sum(1)) / 19 / 20)
    return b, iid, cl, np.abs(b / iid) > 1.96, np.abs(b / cl) > stats.t.ppf(0.975, G - 1), np.abs((a - c) / se) > stats.t.ppf(0.975, 38)


b, iid, cl, x, w, v = (np.concatenate(p) for p in zip(*(alarms(quiet(), 2000) for _ in range(5))))
print(f"[一份資料、10,000 個假政策] 40 區 × 60 週 ＝ 2,400 列")
print(f"  真正的晃動 {b.std():.2f}｜傳統標準誤平均 {iid.mean():.2f}、誤報 {x.mean():.1%}｜以區聚類 {cl.mean():.2f}、誤報 {w.mean():.1%}")
print("[換不同長度，各 100 份資料、每份 100 個假政策]")
tables, rows = [quiet(1000 + s) for s in range(100)], []
for T in (6, 10, 20, 40, 60):
    r = [np.concatenate(p) for p in zip(*(alarms(Y[:, :T], 100) for Y in tables))]
    rows.append([f"{T}", f"{40 * T:,}", f"{r[0].std():.2f}", f"{r[1].mean():.2f}", *(f"{h.mean():.1%}" for h in r[3:])])
print(txt.table(rows, ["幾週", "幾列", "真正的晃動", "傳統標準誤", "誤報：傳統", "以區聚類", "每區一個數字"]))
Y = flat(quiet())
lag = [np.mean(Y[:, k:] * Y[:, :-k]) / np.mean(Y ** 2) for k in (1, 2, 4)]
print(f"[為什麼] 扣掉區與週的平均後，同一區隔 1、2、4 週的相關：{lag[0]:.2f}、{lag[1]:.2f}、{lag[2]:.2f}")
