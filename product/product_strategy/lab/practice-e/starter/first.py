"""起手式：先算第一個數字。複製到 mine/ 之後，從這裡往下加。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pslib import pnl

p = pnl.product_pnl("不分攤")["出勤"]; M = 6 * 10_000                 # 2026-07 到 2026-12，除以 6 個月，換成萬
print(f"出勤 2026 下半年每月平均：收入 {p['revenue'] / M:.1f} 萬－直接成本 {p['direct'] / M:.1f} 萬－研發 {p['rd'] / M:.1f} 萬＝貢獻 {p['contribution'] / M:+.1f} 萬")
# 接下來：product_pnl("收入")、product_pnl("人力") 裡的 profit
