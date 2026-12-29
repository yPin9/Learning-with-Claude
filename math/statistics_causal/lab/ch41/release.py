"""不完美的分析什麼時候可以放行：現在就簽的期望後悔，對上再做一輪的代價。"""
import numpy as np
from common import sim, txt

g = sim.rng(414)
# 報告、估計、標準誤、沒對準的尺、打平點、每 1 個百分點一年值多少萬、多久才回得了頭（年）、再做一輪的代價（萬）與內容
CASES = [("一頁結帳（隨機實驗）", 1.57, 0.37, 0.0, 0.9, 1_810, 1.0, 52, "再跑兩週：晚兩週上線 47＋人力 5"),
         ("菜單圖片（前後各一週）", 1.3, 0.2, 0.9, -0.4, 600, 1 / 52, 10, "做成實驗：人力 5＋少省兩週半數流量費 5"),
         ("店家攝影（自願報名）", 20.4, 1.0, 9.5, 1.9, 455, 1.0, 20, "請排隊中的店抽號碼：人力 20"),
         ("同上，先扣掉量到的 9.5", 10.9, 1.0, 9.5, 1.9, 455, 1.0, 20, "同上")]
rows = []
for name, est, se, bias, even, worth, back, wait, what in CASES:
    true = est + g.normal(0, np.hypot(se, bias), 1_000_000)
    short = np.maximum(even - true, 0)
    p, regret = (short > 0).mean(), short.mean() * worth * back
    rows.append([name, f"{np.hypot(se, bias):.2f}", f"{100 * p:.0f}%", f"{regret:.1f}", f"{wait}", "放行" if regret < wait else "再做一輪"])
print(txt.table(rows, ["報告", "合起來的寬度", "做了會後悔的機會", "期望後悔（萬元）", "再做一輪（萬元）", "建議"]))
