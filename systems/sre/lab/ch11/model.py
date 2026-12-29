"""INC-25 每分鐘的資料，加上兩個當天沒有人看得到、但算得出來的數字：座位服務的隊伍、每筆訂單被打幾次。"""
from ch02.timeline import load as minutes
from srelab import slo
from srelab.data import rows
from srelab.traffic import TARGET, load as traffic, minute

DAY = "2027-02-19"
CAPACITY = 6000                          # 座位服務每分鐘做得完幾筆（每秒 100，本課的假設）
ONSALE_TARGET = 0.99                     # 開賣第一小時的目標
CHAT_EVENTS = {"12:00": "大型開賣開始；座位服務的每日統計排程啟動", "12:09": "告警：訂單錯誤率", "12:11": "告警：座位服務 CPU",
               "12:17": "訂單服務加到兩倍", "12:26": "重啟訂單服務", "12:33": "開始退版",
               "12:46": "候位室降到 10%，重啟座位服務"}


def ratio(good, total):
    """沒有事件回 None，不回 100%。"""
    return slo.sli(total, total - good) if total else None


def series(last=None):
    """{時間: 數字}。last 之後的資料當作沒收到。隊伍用「收到 − 做得完」累加，12:46 重啟時清空。"""
    out, queue = {}, 0
    b_total, b_bad = traffic("browse")
    g_total, g_bad = traffic("gate")
    for t, m in minutes().items():
        if last and t > last:
            break
        queue = 0 if t == "12:46" else max(0, queue + m["seat_requests"] - CAPACITY)
        i = minute(f"{DAY} {t}")
        out[t] = {"offered": m["offered"], "ok": ratio(m["good"], m["good"] + m["bad"]), "held": m["held"] / m["offered"],
                  "seat": m["seat_requests"], "queue": queue,
                  "amp": m["seat_requests"] / max(1, m["offered"] - m["held"]),        # 只除以放進來的訂單
                  "browse": ratio(b_total[i] - b_bad[i], b_total[i]), "gate": ratio(g_total[i] - g_bad[i], g_total[i])}
    return out


def events(until):
    """今天到 until 為止的變更與事件：變更紀錄＋聊天室。"""
    kind = {"code": "上版", "config": "設定", "flag": "開關", "db": "資料庫"}
    got = [(r["time"][11:], f"{r['service']} {kind[r['kind']]}變更") for r in rows("changes") if r["time"].startswith(DAY)]
    return sorted(e for e in got + list(CHAT_EVENTS.items()) if e[0] <= until)


def age(now, last):
    f = lambda t: int(t[:2]) * 60 + int(t[3:])
    return f(now) - f(last)
