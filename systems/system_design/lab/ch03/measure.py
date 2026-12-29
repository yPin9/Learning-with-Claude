"""用現有資料回答：情境 QS1、QS2、QS4 現在做到多少？"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

H = costs.read("hourly.csv"); RATE = case.importer_rate()


def freshness(day, limit_s=300, step=30, tick=case.IMPORT_EVERY_MIN * 60):
    """回傳 (當天事件在 limit 內寫進資料庫的比例, 最忙一小時的比例)。排程每 tick 秒起跑一次，只處理起跑前到的；沒跑完就不重複起跑。"""
    prev = str(max(d for d in {r["day"] for r in H} if d < day)); ok, total = {}, {}
    todo, now = [], 0.0
    for r in H:
        if r["day"] in (prev, day):
            base = (r["day"] == day) * 86_400 + int(r["hour"]) * 3600
            todo += [(base + s + step / 2, int(r["events"]) * step / 3600, r["day"] == day and int(r["hour"])) for s in range(0, 3600, step)]
    i = 0
    while i < len(todo):
        start = -(-max(now, todo[i][0]) // tick) * tick; now = start          # 下一次排程起跑
        while i < len(todo) and todo[i][0] <= start:                          # 只拿起跑前已經到的
            t, n, h = todo[i]; now += n / RATE; i += 1
            if h is not False: total[h] = total.get(h, 0) + n; ok[h] = ok.get(h, 0) + n * (now - t <= limit_s)
    return sum(ok.values()) / sum(total.values()), ok[20] / total[20]


def q1():
    print("[QS1] 事件到達後 5 分鐘內寫進資料庫的比例（含 15 分鐘排程）")
    rows = []
    for day, name in (("2026-11-10", "平日 11/10"), ("2026-11-12", "檔期 11/12")):
        a, b = freshness(day); c, d = freshness(day, limit_s=1500); rows.append((name, f"{a:.0%}", f"{b:.0%}", f"{d:.0%}"))
    table(rows, ["", "全天", "最忙一小時", "最忙一小時，放寬到 25 分鐘"], right=(1, 2, 3))


def q2():
    print("[QS2] 查詢頁伺服器端耗時（拿來代替 API，API 沒有分開記錄）"); rows = []
    for p, name in (("weekday", "平日"), ("peak", "檔期尖峰")):
        t = [float(r["total_ms"]) for r in costs.read("latency.csv") if r["period"] == p]
        rows.append((name, *(f"{sum(x <= ms for x in t) / len(t):.1%}" for ms in (250, 300, 1000))))
    table(rows, ["", "250 ms 內", "300 ms 內", "1 秒內"], right=(1, 2, 3))


def q4():
    views = {(r["day"], int(r["hour"])): int(r["page_views"]) for r in H}; month = sum(views.values()); allowed = 30 * 24 * 60 * .001
    print(f"[QS4] 99.9% 一個月（30 天）容許 {allowed:.1f} 分鐘。同樣停 43 分鐘，停在不同時候："); rows = []
    for name, k in (("11/18 03:00", ("2026-11-18", 3)), ("11/18 20:00", ("2026-11-18", 20)), ("11/12 20:00", ("2026-11-12", 20))):
        lost = views[k] * 43 / 60; rows.append((name, f"{1 - 43 / (30 * 24 * 60):.2%}", f"{lost:,.0f}", f"{1 - lost / month:.2%}"))
    table(rows, ["停在", "照時間算", "失敗的請求", "照請求算"], right=(1, 2, 3))
    inc = costs.read("incidents.csv"); by = {}
    for r in inc: by.setdefault(r["day"][:7], []).append(r)
    query = {"INC-03", "INC-08", "INC-10"}        # 本課作者的判斷：這三件讓查詢頁變慢或打不開，其他是資料晚到、重複或錯
    a = [m for m, rs in by.items() if sum(int(r["minutes"]) for r in rs) > allowed]
    b = [m for m, rs in by.items() if sum(int(r["minutes"]) for r in rs if r["id"] in query) > allowed]
    print(f"     2026 年 12 件事故：任何事故都算停機，{len(a)} 個月超過；只算查詢頁變慢或打不開，{len(b)} 個月超過")


if __name__ == "__main__": q1(); q2(); q4()
