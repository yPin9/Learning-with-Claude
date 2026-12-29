"""傾向分數的定理：背景有四種人，持卡率只有兩種。只照持卡率分層，背景就平衡了。"""
from common import np, txt

# 背景：(前期單數, 距離)，人數、持卡率、沒有卡時的平均單數
KIND = [("常點、住得近", 3000, 0.30, 5.0), ("少點、住得遠", 1000, 0.30, 2.0), ("常點、住得遠", 1000, 0.10, 4.0), ("少點、住得近", 5000, 0.10, 1.0)]
rows = [[n, f"{m:,}", f"{100 * e:.0f}%", f"{m * e:,.0f}", f"{m * (1 - e):,.0f}", f"{y0:.1f}"] for n, m, e, y0 in KIND]
print(txt.table(rows, ["背景", "人數", "持卡率 e", "有卡", "沒有卡", "沒有卡時的單數"]))
avg = lambda k, d: np.average([q[3] for q in k], weights=[q[1] * (q[2] if d else 1 - q[2]) for q in k])
print("[如果卡完全沒有效果，兩組會差多少]")
print(txt.table([[label, f"{avg(k, 1):.3f}", f"{avg(k, 0):.3f}", f"{avg(k, 1) - avg(k, 0):+.3f}"] for label, k in
                 [("全部混在一起", KIND), ("只看 e＝30% 的兩種人", KIND[:2]), ("只看 e＝10% 的兩種人", KIND[2:])]], ["", "有卡", "沒有卡", "差"]))
share = lambda k, d: 100 * k[0][1] * (k[0][2] if d else 1 - k[0][2]) / sum(q[1] * (q[2] if d else 1 - q[2]) for q in k)
print(f"  e＝30% 那一層，「常點、住得近」占有卡的 {share(KIND[:2], 1):.0f}%、沒有卡的 {share(KIND[:2], 0):.0f}%")
