"""二十六起事故：清單、只看 SEV1 會漏掉什麼、分母換一下結論會不會變、欄位能不能信。"""
from collections import Counter
from datetime import date

from ch02.text import pad
from srelab.data import rows

JOURNEY = {"browse": "查活動", "checkout": "送出訂單", "gate": "入場驗票", "notify": "通知", "report": "報表備份",
           "internal": "內部工具"}
TRIGGER = {"code": "程式", "config": "設定開關", "db": "資料庫", "capacity": "容量", "dependency": "依賴", "expiry": "到期",
           "unknown": "其他"}
WHO = {"alert": "告警", "customer": "客戶", "employee": "員工"}
OURS = ("code", "config", "db")
FIRST, LAST = date(2026, 3, 1), date(2027, 2, 28)               # 紀錄涵蓋的範圍


def listing(inc):
    print("[二十六起] 分鐘：開始到發現／開始到止血")
    for r in inc:
        print("  " + pad(r["id"], 8) + pad(r["start"][2:10], 10) + pad(r["severity"], 6) + pad(JOURNEY[r["journey"]], 10)
              + pad(TRIGGER[r["trigger"]], 10) + pad(WHO[r["detected_by"]], 6)
              + pad(f"{int(r['detect_min']):,}／{int(r['mitigate_min']):,}", 16) + r["title"])


def by_severity(inc):
    print("[只看 SEV1，會得到什麼結論]")
    print("  " + pad("起因", 10) + "".join(pad(h, 8, True) for h in ("SEV1", "SEV2", "SEV3", "合計")))
    c = Counter((r["trigger"], r["severity"]) for r in inc)
    for t in sorted(TRIGGER, key=lambda t: -c[t, "SEV1"]):
        n = [c[t, s] for s in ("SEV1", "SEV2", "SEV3")]
        print("  " + pad(TRIGGER[t], 10) + "".join(pad(v, 8, True) for v in (*n, sum(n))))
    for name, part in (("只看 SEV1", [r for r in inc if r["severity"] == "SEV1"]), ("全部", inc)):
        k = sum(r["trigger"] in OURS for r in part)
        print(f"  自己改了東西才發生的，{name}：{k}/{len(part)}")


def by_journey(inc):
    print("[每條旅程，誰先發現]")
    for j, name in JOURNEY.items():
        part = [r for r in inc if r["journey"] == j]
        c = Counter(r["detected_by"] for r in part)
        print("  " + pad(name, 10) + f"{len(part):2} 起　" + "、".join(f"{WHO[k]} {c[k]}" for k in WHO if c[k]))


def by_quarter(inc):
    """頭尾兩季都不完整，要除以實際涵蓋的天數。"""
    print("[依季度] 件數，與換算成每 90 天的件數")
    for y, q in ((2026, 1), (2026, 2), (2026, 3), (2026, 4), (2027, 1)):
        a = date(y, 3 * q - 2, 1)
        b = date(y + (q == 4), 3 * q % 12 + 1, 1)
        days = (min(b, date.fromordinal(LAST.toordinal() + 1)) - max(a, FIRST)).days
        n = sum(a.isoformat() <= r["start"][:10] < b.isoformat() for r in inc)
        print(f"  {y} Q{q}　{n} 起，紀錄涵蓋 {days:2} 天 → 每 90 天 {n / days * 90:.1f} 起")


def by_change():
    """每一百次變更出幾次事故。變更紀錄只有十二週，件數很少。"""
    ch = rows("changes")
    print(f"[除以變更次數] {ch[0]['time'][:10]} 起十二週，{len(ch)} 筆變更")
    for k, name in (("code", "程式"), ("config", "設定"), ("flag", "開關"), ("db", "資料庫")):
        part = [c for c in ch if c["kind"] == k]
        bad = [c["incident"] for c in part if c["incident"]]
        print("  " + pad(name, 8) + f"{len(part):3} 筆，標了事故編號的 {len(bad)} 筆" + (f"（{'、'.join(bad)}）" if bad else ""))


def trust(inc):
    chat = rows("inc25/chat")
    t = next(r["time"] for r in chat if r["who"] == "雅筑")
    r25, r16 = (next(r for r in inc if r["id"] == i) for i in ("INC-25", "INC-16"))
    print("[欄位能不能信]")
    print(f"  INC-25 登記為「{WHO[r25['detected_by']]}先發現」，{int(r25['detect_min'])} 分鐘；聊天紀錄裡，{t} 客服就轉述了使用者的反映")
    print(f"  INC-16 登記的開始時間是 {r16['start']}，標題寫「發現」；發現卻記成開始後 {int(r16['detect_min']):,} 分鐘")
    ch = rows("changes")
    am = [c for c in ch if "2027-02-19 00:00" <= c["time"] < "2027-02-19 12:00"]
    last = [c for c in ch if c["service"] in ("order", "seat") and c["kind"] == "code" and c["time"] < "2027-02-19 12:00"][-1]
    print(f"  聊天室說 2/19「今天早上有上版」；變更紀錄中午前只有 {len(am)} 筆：{am[0]['time'][11:]} {am[0]['service']} 的 {am[0]['kind']}")
    print(f"  訂單與座位服務最近一次程式上版是 {last['time']}（{last['service']}）")


if __name__ == "__main__":
    inc = rows("incidents")
    listing(inc)
    by_severity(inc)
    by_journey(inc)
    by_quarter(inc)
    by_change()
    trust(inc)
