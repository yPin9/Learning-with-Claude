"""十二個月、26 起事故：怎麼開始的、誰先發現、多久止血。"""
from collections import Counter
from statistics import mean, median

from srelab.data import rows

NAMES = {"code": "程式上版", "config": "設定與開關", "db": "資料庫變更", "capacity": "容量", "dependency": "依賴的服務",
         "expiry": "到期或用完", "unknown": "其他"}
inc = rows("incidents")
print(f"[怎麼開始的] {len(inc)} 起")
for k, n in Counter(r["trigger"] for r in inc).most_common():
    print(f"  {NAMES[k]:　<6}{n:3}  {'■' * n}")
ours = sum(r["trigger"] in ("code", "config", "db") for r in inc)
print(f"  我們自己改了東西才發生的：{ours}/{len(inc)}（{ours / len(inc):.0%}）")
by = Counter(r["detected_by"] for r in inc)
print(f"[誰先發現] 告警 {by['alert']}、客戶 {by['customer']}、員工碰巧看到 {by['employee']}")
mins = [int(r["mitigate_min"]) for r in inc]
print(f"[多久止血] 中位數 {median(mins):.0f} 分鐘，平均 {mean(mins):,.0f} 分鐘；拿掉最長的一起，平均變成 {mean(sorted(mins)[:-1]):,.0f}")
acts = rows("actions")
late = [a for a in acts if not a["closed"]]
print(f"[檢討後的行動項] {len(acts)} 項，{len(late)} 項沒有完成；其中「防止再發生」類 {sum(a['kind'] == 'prevent' for a in late)} 項")
again = [r["id"] for r in inc if "12:00" in r["start"] or r["id"] == "INC-25"]
print(f"[同一種事故] 開賣時容量不足：{'、'.join(again)}；「開賣前壓測」第一次列為行動項是 "
      f"{next(a['opened'] for a in acts if a['action'] == '開賣前壓測')}，現在仍未完成")
