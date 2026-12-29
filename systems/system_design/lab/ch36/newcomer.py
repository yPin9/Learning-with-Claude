"""提案：匯入檔改用 Rust 解析，快 20 倍。整條匯入會快多少？"""
import json
import sys
import timeit

sys.path.insert(0, ".")
from sdlab import case

MSG = json.dumps({"no": "123456789012", "status": "已送達", "at": "2027-01-04T14:20:00+08:00", "place": "台中市西屯區", "note": "管理室代收"}, ensure_ascii=False)
ms = min(timeit.repeat(lambda: json.loads(MSG), number=20_000, repeat=5)) / 20_000 * 1000
UP = 0.1                                          # 上限；真的量到的每台不同
assert ms < UP, "這台機器特別慢，請自己把 UP 調高再算"
now = 1000 / case.importer_rate()                 # 寫庫＋平均每筆要等的通知
print(f"處理一筆：寫資料庫與等通知 {now:.1f} 毫秒；解析在這台機器上不到 {UP} 毫秒")
print(f"解析快 20 倍，整條最多快 {(now + UP) / (now + UP / 20) - 1:.1%}")
