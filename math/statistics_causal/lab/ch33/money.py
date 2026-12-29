"""送卡划不划算：把「替公司賺多少」當成結果，量門檻上的落差。再看離門檻不同距離的人，真正的效果差多少。"""
from common import CUT, edge, est, txt, world

df, truth = world.points_gift()
x = df.points.to_numpy()
cash = world.MARGIN * df.orders - world.SHIP_FEE * df.orders * df.card  # 送的卡沒有月費，免掉的外送費照付
e = est.rdd(cash, x, CUT, 80)
print(f"[每位拿到送卡的人，那四週] {e.est:+.0f} 元（{e.lo:.0f}～{e.hi:.0f}）")
tau = est.rdd(df.orders, x, CUT, 80).est
m = (x >= CUT) & (x < CUT + 80)
y1 = edge(df.orders[m].to_numpy(), x[m] - CUT, 1 - (x[m] - CUT) / 80)  # 右線的端點：剛滿 300 點的人有卡時幾單
print(f"  驗算：60 × {tau:.2f} − 45 × {y1:.2f} ＝ {60 * tau - 45 * y1:+.0f}；要多 {45 * y1 / 60:.1f} 單才打平")
print("[門檻如果改成] 只有中間這些人的結果會變")
rows = []
for lo, hi in ((250, 300), (280, 300), (300, 320), (300, 350)):
    m = (x >= lo) & (x < hi)
    rows.append([f"{'降到' if hi == CUT else '升到'} {lo if hi == CUT else hi} 點", f"{m.sum():,}", f"{1.1 + 0.0015 * (x[m] - CUT).mean():.2f}"])
rows.append(["現在所有拿到送卡的人", f"{(x >= CUT).sum():,}", f"{1.1 + 0.0015 * (x[x >= CUT] - CUT).mean():.2f}"])
print(txt.table(rows, ["", "幾個人", "這群人真正的效果"]))
