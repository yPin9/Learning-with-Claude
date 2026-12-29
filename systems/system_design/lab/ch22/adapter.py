"""轉接層：六家的說法進來，只有我們自己的模型出去。看不懂的狀態記成 unknown，不猜、不當掉、也不原樣放行。
契約測試：拿錄下來的樣本跑一次，物流商哪天改了格式，就在這裡變紅。"""
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, ".")
from sdlab import doc

TPE = timezone(timedelta(hours=8))
WORDS = {"石虎快遞": {"取件成功": "picked_up", "轉運中": "line_haul", "外出配送": "out_for_delivery", "配達": "delivered"},
         "山羌物流": {"已收件": "picked_up", "運送中": "line_haul", "配送中": "out_for_delivery", "已送達": "delivered"}}


def shihu(raw): return raw["no"], raw["st"], datetime.fromisoformat(raw["ts"])


def shanqiang(raw):
    """時間有兩種格式：2027/01/03 14:20 和 0116-01-03 142000（民國年）。都沒寫時區，約定是台灣時間。"""
    no, st, ts = raw.split("|")
    if ts[4] == "/": return no, st, datetime.strptime(ts, "%Y/%m/%d %H:%M").replace(tzinfo=TPE)
    return no, st, datetime.strptime(f"{int(ts[:4]) + 1911}{ts[4:]}", "%Y-%m-%d %H%M%S").replace(tzinfo=TPE)


READ = {"石虎快遞": shihu, "山羌物流": shanqiang}


def adapt(carrier, raw, now):
    """回傳我們自己的事件；格式不對就丟 ValueError，由呼叫端放進待處理清單。"""
    try: no, word, at = READ[carrier](raw)
    except (KeyError, IndexError, TypeError, ValueError) as e: raise ValueError(f"{carrier} 的格式不認得：{type(e).__name__}") from e
    if at.tzinfo is None: raise ValueError(f"{carrier} 的時間沒有時區")
    if at > now + timedelta(minutes=5): raise ValueError(f"{carrier} 的事件在未來：{at:%m-%d %H:%M}")
    return dict(tracking_no=no, status=WORDS[carrier].get(word, "unknown"), status_raw=word, occurred_at=at.astimezone(TPE).isoformat(), source=carrier)


NOW = datetime(2027, 1, 4, 9, 0, tzinfo=TPE)
GOOD = [("石虎快遞", {"no": "TW000015838", "st": "配達", "ts": "2027-01-03T06:20:00+00:00"}, "delivered"),
        ("山羌物流", "TW000000001|配送中|2027/01/03 14:20", "out_for_delivery"), ("山羌物流", "TW000000002|已送達|0116-01-03 142000", "delivered")]


def contract(samples, name):
    r = doc.Report(name)
    for carrier, raw, want in samples:
        try: got = adapt(carrier, raw, NOW)["status"]
        except ValueError as e: got = str(e)
        r.need(got == want, f"{carrier}：預期 {want}，拿到 {got}（{raw}）")
    return r


def main():
    for carrier, raw, _ in GOOD: e = adapt(carrier, raw, NOW); print(f"{carrier}  {e['status']:<17}{e['occurred_at'][:16]}  原文「{e['status_raw']}」")
    assert contract(GOOD, "錄下來的樣本").finish() == 0
    today = [("石虎快遞", {"no": "TW000015838", "st": "配達完成", "ts": "2027-01-03T06:20:00+00:00"}, "delivered"),
             ("石虎快遞", {"no": "TW000015838", "status": "配達", "ts": "2027-01-03T06:20:00+00:00"}, "delivered"),
             ("山羌物流", "TW000000001|配送中|2027/01/04 22:20", "out_for_delivery")]
    assert contract(today, "今天真的去問一次").finish() == 1
    assert contract([], "沒有樣本").finish() == 2


if __name__ == "__main__": main()
