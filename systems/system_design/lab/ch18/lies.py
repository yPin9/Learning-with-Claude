"""契約檢查看不到的事：形狀全對、內容是錯的。以及什麼都沒給的時候。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch18.contract import check

good = json.loads(Path("ch18/examples/one.json").read_text("utf-8"))
lies = {"把 UTC 時間標成 +08:00（差八小時）": {**good, "occurred_at": "2026-12-20T01:14:05+08:00"},
        "狀態是 delivered，delivered_at 卻是 null": {**good, "status": "delivered"},
        "物流商改了字，我們對成錯的代碼": {**good, "status": "picked_up", "status_raw": "退件已取回"}}
for why, body in lies.items(): print(why); check("  形狀檢查", [body]).finish()
sys.exit(0 if check("零筆回應", []).finish() == 2 else 1)
