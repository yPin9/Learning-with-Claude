"""一件包裹的收件人電話，現在躺在幾個地方？
假設（要由文彬確認）：物流商原始訊息與除錯日誌的每一筆都含電話，所以這是上限。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

C = case; logs = C.EVENTS_PER_PARCEL + C.VIEWS_PER_PARCEL + C.API_CALLS_PER_PARCEL
PLACES = [("包裹表", 1, "沒有期限", "查詢頁、後台、客服"),
          ("事件表的物流商原始訊息", C.EVENTS_PER_PARCEL, "沒有期限", "沒有人讀過"),
          ("唯讀副本（上面兩項各一份）", 1 + C.EVENTS_PER_PARCEL, "跟著主庫", "報表"),
          ("除錯日誌（整包請求與回應）", logs, "180 天", "所有工程師"),
          ("通知供應商的發送紀錄", C.NOTICES_PER_PARCEL * (C.NOTICE_MIX["sms"] + C.NOTICE_MIX["line"]), "不知道", "供應商")]
total = sum(n for _, n, _, _ in PLACES)
table([(p, f"{n:.1f}", keep, who) for p, n, keep, who in PLACES], ["放在哪裡", "幾份", "留多久", "誰看得到"], right=(1,))
print(f"合計約 {total:.0f} 份；備份、測試環境、店家自己匯出的檔案沒有算進來")
after = 1 + 1 + 3 * (C.NOTICE_MIX["sms"] + C.NOTICE_MIX["line"])
print(f"原始訊息與除錯日誌不再留電話：剩約 {after:.0f} 份")

rows = C.PARCELS_PER_MONTH * logs; now = rows * C.LOG_KB / 1e6; slim = rows * .2 / 1e6      # 一筆存取紀錄估 200 bytes
cost = lambda gb, months: gb * (costs.price("log.ingest") + months * costs.price("log.keep"))
print(f"除錯日誌每月 {now:,.0f} GB、NT${cost(now, C.LOG_MONTHS):,.0f}")
print(f"改成存取紀錄（誰、何時、哪一件、從哪裡，約 200 bytes）每月 {slim:,.0f} GB；留 12 個月 NT${cost(slim, 12):,.0f}")
