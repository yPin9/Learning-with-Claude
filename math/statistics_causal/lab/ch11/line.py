"""BH 的圖：排好序的 p 值，對上一條斜線。只畫前七名，後三名遠在圖外。"""
import numpy as np

ex = np.array([0.001, 0.008, 0.017, 0.018, 0.022, 0.20, 0.45, 0.60, 0.74, 0.92])
m, show, top, rows, step = len(ex), 7, 0.035, 14, 7
grid = [[" "] * (show * step + 1) for _ in range(rows + 1)]
at = lambda v: rows - int(round(min(v, top) / top * rows))  # noqa: E731
for c in range(show * step + 1):
    grid[at(0.05 * c / (m * step))][c] = "·"
for i, v in enumerate(ex[:show]):
    grid[at(v)][(i + 1) * step] = "●" if v <= top else "↑"
for r, row in enumerate(grid):
    print(f"  {top * (rows - r) / rows:.4f} │{''.join(row)}".rstrip())
print("         └" + "─" * (show * step + 1))
print("          " + "".join(f"{i + 1:>{step}}" for i in range(show)) + "  名次")
print(f"  ● p 值　↑ 超出圖外　· BH 的線 0.05 × 名次 ÷ {m}")
