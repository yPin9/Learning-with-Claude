"""64 個項目要分幾層？同一個問題，換一個決策時間模型，答案就相反。參數見下方說明。"""
from math import log2
K = 1.0   # 每多一層的固定成本（秒）：移動、點擊、等畫面。假設值
C = 0.2   # Hick：每 bit 約 0.2 秒（1952 年實驗約每秒 5 bits）
M = 0.25  # 陌生清單逐項掃描，每項 0.25 秒。假設值
print("結構      層數  Hick（熟練）  逐項掃描（陌生）")
for name, widths in [("64", [64]), ("8×8", [8, 8]), ("4×4×4", [4] * 3), ("2 的 6 層", [2] * 6)]:
    d = len(widths)
    hick = sum(K + C * log2(b) for b in widths)
    scan = sum(K + M * (b + 1) / 2 for b in widths)
    print(f"{name:9} {d:>3}   {hick:8.1f} 秒   {scan:8.1f} 秒")
