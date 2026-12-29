"""安慰劑：假裝試辦的是別區、假裝提早上線、拿掉一區。"""
from common import START as S, gap, np, pilot, rms, txt

Y, _ = pilot()
runs = [gap(Y, i)[0] for i in range(25)]                    # 第 0 個是試辦區；其餘的候選名單都不含試辦區
pre, post, avg = (np.array([f(g) for g in runs]) for f in (lambda g: rms(g[:S]), lambda g: rms(g[S:]), lambda g: g[S:].mean()))
ratio = post / pre

print("[缺口，百單] ●＝試辦區；△▽＝24 個安慰劑當週中間八成的上下緣")
band = np.quantile(np.array(runs[1:]), [0.1, 0.9], axis=0)
print(txt.line({"▽": band[0], "△": band[1], "●": runs[0]}, rows=11, cols=80, vline=S))
order = np.argsort(-ratio)
print("[排名] 上線後的缺口是上線前的幾倍")
print(txt.table([[f"{k + 1}", f"r{i}" + ("（試辦區）" if i == 0 else ""), f"{pre[i]:.2f}", f"{post[i]:.2f}", f"{ratio[i]:.1f}"]
                 for k, i in enumerate(order) if k < 4 or i in (4, 12)], ["名次", "區", "上線前", "上線後", "倍數"]))
print(f"  25 區裡，倍數不小於試辦區的有 {np.sum(ratio >= ratio[0])} 個 → p ＝ {np.mean(ratio >= ratio[0]):.2f}")
unit = np.abs(avg[1:] / pre[1:])
print(f"[範圍] 安慰劑的平均缺口，最大是自己上線前誤差的 {unit.max():.2f} 倍；試辦區 {avg[0]:.2f} ± {unit.max():.2f}×{pre[0]:.2f}"
      f" → 每週 {(avg[0] - unit.max() * pre[0]) * 100:.0f}～{(avg[0] + unit.max() * pre[0]) * 100:.0f} 單")
print("[假裝提早上線] 權重只看假日期之前")
rows = []
for s in (36, 40, 44):
    g, _ = gap(Y, start=s)
    rows.append([f"第 {s} 週", f"{g[s:S].mean() * 100:+.0f}", f"{g[S:].mean() * 100:+.0f}"])
print(txt.table(rows, ["假的上線日", "假日期到真上線", "真上線之後"]))
w = gap(Y)[1]
drop = {j + 1: gap(Y, pool=[k for k in range(1, 25) if k != j + 1])[0][S:].mean() * 100 for j in np.flatnonzero(w > 1e-3)}
lo, hi = min(drop, key=drop.get), max(drop, key=drop.get)
print(f"[拿掉一區重做] {len(drop)} 種，最低 {drop[lo]:.0f}（拿掉 r{lo}）、最高 {drop[hi]:.0f}（拿掉 r{hi}）")
