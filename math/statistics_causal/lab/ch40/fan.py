"""扇形圖的文字版：往後 12 週的單量。再檢查扇子準不準，以及世界變了的時候會怎樣。"""
import importlib.util

import numpy as np
from scipy import stats

from common import Path, txt, world

spec = importlib.util.spec_from_file_location("ch24_common", Path(__file__).resolve().parents[1] / "ch24/common.py")
c24 = importlib.util.module_from_spec(spec)  # 兩章都有 common.py，用路徑載入才不會拿錯
spec.loader.exec_module(c24)
H, LEVELS = 12, (0.5, 0.8, 0.95)
y = c24.weekly()
mid, V, _ = c24.forecast(y, H)
sd = np.sqrt(np.diag(V))
real = world.fee_change()[0].y.to_numpy()[80:80 + H]
lo, hi, cols = 305, 355, 51
at = lambda v: int(round((min(max(v, lo), hi) - lo) / (hi - lo) * (cols - 1)))
ruler = [" "] * (cols + 4)
for v in range(lo, hi + 1, 10): ruler[at(v):at(v) + 3] = str(v)
print(f"[往後 {H} 週，全台每週幾千單] ▓ 五成、▒ 八成、░ 九成五；│ 中間；× 實際")
print("        " + "".join(ruler).rstrip())
for k in range(H):
    row = [" "] * cols
    for p, ch in reversed(list(zip(LEVELS, "▓▒░"))):
        w = stats.norm.ppf(.5 + p / 2) * sd[k]
        for c in range(at(mid[k] - w), at(mid[k] + w) + 1): row[c] = ch
    row[at(mid[k])] = "│"; row[at(real[k])] = "×"
    print(f"  +{k + 1:>2} 週 {''.join(row).rstrip()}")
R, hit = 1_500, np.zeros((3, 3))
for s in range(R):
    z = c24.weekly(80 + H, 5_000 + s)
    m, C, _ = c24.forecast(z[:80], H)
    off = np.abs(z[80:] - m) / np.sqrt(np.diag(C))
    hit += [[off[k] < stats.norm.ppf(.5 + p / 2) for k in (0, 3, 11)] for p in LEVELS]
print(f"[這把扇子準不準] 另外 {R:,} 條 80 週的資料，實際值落在帶子裡的比例")
print(txt.table([[f"{100 * p:.0f}% 的帶子", *(f"{100 * v / R:.0f}%" for v in row)] for p, row in zip(LEVELS, hit)], ["", "下一週", "第 4 週", "第 12 週"]))
inside = [int((np.abs(real - mid) < stats.norm.ppf(.5 + p / 2) * sd).sum()) for p in LEVELS]
print(f"[實際 12 週，第 1 週起外送費降價] 落在五成／八成／九成五帶子裡的週數：{inside[0]}／{inside[1]}／{inside[2]}")
