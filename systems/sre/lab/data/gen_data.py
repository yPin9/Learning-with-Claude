"""產生 data/ 底下的合成資料。固定種子，重跑結果相同：uv run python data/gen_data.py [--check]

全部虛構。--check 只比對、不寫檔，不一致就 exit 1。
"""
import csv
import io
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from srelab import traffic as T                      # noqa: E402
from srelab.onsale import Setup, run                 # noqa: E402

OUT = {}


def table(name, header, rows):
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(header.split(","))
    w.writerows(rows)
    OUT[name] = b.getvalue()


# 編號|開始|旅程|觸發|嚴重度|誰發現|幾分鐘後發現|幾分鐘後止血|估計少成交的訂單|標題
INCIDENTS = """
INC-01|2026-03-07 18:40|gate|expiry|SEV1|customer|6|38|0|閘口 API 的憑證到期，全部場館掃描失敗
INC-02|2026-03-19 10:12|browse|code|SEV2|alert|9|31|140|活動頁快取鍵改版，命中率掉到零
INC-03|2026-04-02 20:05|checkout|dependency|SEV2|alert|7|64|210|付安回應變慢，訂單服務的 worker 被占滿
INC-04|2026-04-16 14:30|checkout|db|SEV2|alert|4|22|60|座位表加索引時鎖住寫入
INC-05|2026-04-30 02:10|report|capacity|SEV3|alert|11|95|0|夜間報表把資料庫磁碟寫滿
INC-06|2026-05-12 09:20|notify|expiry|SEV3|customer|140|175|0|簡訊預付額度用完，驗證碼寄不出去
INC-07|2026-05-22 12:00|checkout|capacity|SEV1|customer|8|41|3900|開賣瞬間資料庫連線用盡
INC-08|2026-06-03 16:45|browse|config|SEV2|employee|26|39|90|設定檔縮排錯誤，搜尋結果空白
INC-09|2026-06-20 17:55|gate|code|SEV2|customer|10|47|0|離線名單沒有同步，現場改人工核對
INC-10|2026-07-08 11:00|checkout|code|SEV2|employee|380|455|0|退款批次重跑，重複退款 412 筆
INC-11|2026-07-23 21:30|browse|dependency|SEV3|alert|5|33|30|圖片快取供應商局部故障
INC-12|2026-08-05 10:50|checkout|config|SEV2|customer|17|24|75|功能開關預設值相反，付款按鈕消失
INC-13|2026-08-14 12:00|checkout|capacity|SEV1|alert|3|29|2600|候位室放行太快，訂單服務過載
INC-14|2026-08-29 18:20|gate|dependency|SEV3|alert|2|4|0|場館網路中斷，離線驗票接手
INC-15|2026-09-09 13:05|notify|config|SEV3|customer|210|260|0|網域紀錄整理時刪掉寄信驗證，票券信進垃圾郵件
INC-16|2026-09-24 09:40|report|unknown|SEV2|employee|27360|27540|0|發現訂單資料庫的備份已經失敗 19 天
INC-17|2026-10-06 03:25|checkout|code|SEV2|alert|13|88|45|升級相依套件後記憶體緩慢上升，深夜反覆重啟
INC-18|2026-10-21 15:15|browse|dependency|SEV2|alert|3|52|180|雲端單一可用區故障，活動頁失去一半機器
INC-19|2026-11-04 19:30|checkout|dependency|SEV1|alert|4|56|1150|付安中斷，沒有第二家金流可切
INC-20|2026-11-26 14:10|browse|dependency|SEV2|alert|12|37|110|AI 客服供應商限流，等待拖垮活動頁
INC-21|2026-12-11 17:20|checkout|config|SEV2|alert|6|19|130|付款逾時從 30 秒改成 3 秒，付款成功卻顯示失敗
INC-22|2026-12-31 20:30|gate|capacity|SEV1|customer|9|34|0|跨年場同時入場，驗票變慢，隊伍排到馬路
INC-23|2027-01-15 11:35|internal|code|SEV3|employee|48|90|0|指標加了訂單編號當標籤，監控系統記憶體用盡
INC-24|2027-02-05 15:10|checkout|code|SEV2|alert|58|102|35|訂單服務新版有 6% 的請求出錯，沒有先小量放行
INC-25|2027-02-19 12:01|checkout|capacity|SEV1|alert|8|47|6200|座位服務短暫變慢，重試讓開賣停擺
INC-26|2027-02-23 20:15|browse|code|SEV3|customer|1730|1860|260|部分活動圖片回傳錯誤，持續 31 小時
"""

# 事故編號: [(類型, 內容, 負責人, 幾天期限, 幾天後完成或 None)]。類型：prevent 不再發生、detect 早點知道、mitigate 少痛一點、process 流程
ACTIONS = {
    1: [("prevent", "閘口憑證改自動更新", "立安", 30, None), ("detect", "憑證剩 30 天時開票", "詠晴", 14, 9), ("process", "提醒大家注意憑證", "全體", 7, 1)],
    2: [("mitigate", "快取失效時限制回源量", "佩珊", 45, 40), ("detect", "快取命中率放進活動頁儀表板", "詠晴", 14, 12)],
    3: [("mitigate", "付安呼叫設逾時與隔艙", "佩珊", 45, None), ("detect", "付安延遲告警", "冠宇", 14, 10)],
    4: [("prevent", "資料庫變更檢查清單", "佩珊", 30, 21), ("process", "變更前多留意", "全體", 7, 2)],
    5: [("detect", "磁碟用量預測告警", "詠晴", 21, 20)],
    6: [("prevent", "額度自動加值", "宗翰", 30, 33), ("detect", "額度低於三天用量時開票", "詠晴", 21, 25)],
    7: [("prevent", "開賣前壓測", "佩珊", 60, None), ("mitigate", "候位室", "立安", 60, 55), ("detect", "連線池使用率告警", "詠晴", 14, 8)],
    8: [("prevent", "設定檔送出前自動檢查", "立安", 30, None), ("process", "設定變更要兩人確認", "全體", 7, 5)],
    9: [("detect", "名單同步落後告警", "冠宇", 21, 18), ("mitigate", "現場人工核對的執行手冊", "宗翰", 21, 30)],
    10: [("prevent", "退款加冪等鍵", "佩珊", 30, 24), ("detect", "退款總額每日對帳", "佩珊", 30, 29)],
    12: [("prevent", "開關預設值要有測試", "冠宇", 30, None)],
    13: [("prevent", "候位室放行速度照容量計算", "立安", 45, 44), ("prevent", "開賣前壓測", "佩珊", 45, None)],
    15: [("prevent", "網域紀錄改用版本控制", "立安", 60, None)],
    16: [("detect", "備份失敗要叫醒人", "詠晴", 7, 3), ("prevent", "每季做一次還原演練", "立安", 90, None)],
    17: [("detect", "重啟次數告警", "詠晴", 14, 11), ("mitigate", "自動回滾", "立安", 60, None)],
    18: [("mitigate", "活動頁多備三分之一的機器", "立安", 60, 58)],
    19: [("mitigate", "接第二家金流", "品妍", 120, None), ("mitigate", "付款中斷時先保留座位", "佩珊", 60, None)],
    20: [("mitigate", "AI 客服呼叫加逾時與隔艙", "冠宇", 30, 26)],
    21: [("prevent", "逾時設定改動要附量測依據", "佩珊", 30, None), ("prevent", "設定檔送出前自動檢查", "立安", 30, None)],
    22: [("prevent", "閘口尖峰容量重算", "立安", 45, None), ("mitigate", "驗票變慢時自動改離線", "冠宇", 60, None)],
    23: [("prevent", "標籤數量上限", "詠晴", 21, 15)],
    24: [("prevent", "先放行 5% 再全量", "立安", 45, None)],
}


def incidents():
    rows = []
    for line in INCIDENTS.strip().splitlines():
        f = line.split("|")
        rows.append(f)
    table("incidents.csv", "id,start,journey,trigger,severity,detected_by,detect_min,mitigate_min,lost_orders,title", rows)
    starts = {int(r[0][4:]): datetime.strptime(r[1], "%Y-%m-%d %H:%M") for r in rows}
    acts, n = [], 0
    for inc, items in ACTIONS.items():
        opened = starts[inc] + timedelta(days=5)
        for kind, text, owner, due, closed in items:
            n += 1
            acts.append([f"A-{n:02}", f"INC-{inc:02}", kind, text, owner, f"{opened:%Y-%m-%d}",
                         f"{opened + timedelta(days=due):%Y-%m-%d}",
                         f"{opened + timedelta(days=closed):%Y-%m-%d}" if closed else ""])
    table("actions.csv", "id,incident,kind,action,owner,opened,due,closed", acts)


# 規則|服務|每週幾次|叫醒人還是開票|多少比例真的有人做了事|半夜的比例
ALERT_RULES = """
CPU 超過 80%|order|11|page|0.03|0.45
CPU 超過 80%|browse|8|page|0.02|0.35
磁碟超過 85%|report-db|5|page|0.10|0.60
訂單 p95 超過 800 毫秒|order|6|page|0.15|0.20
單一機器健康檢查失敗|browse|9|page|0.00|0.40
佇列長度超過 1000|notify|4|page|0.08|0.55
付安回應超過 2 秒|payment|5|page|0.12|0.30
記憶體超過 90%|order|3|page|0.10|0.50
批次工作失敗|report|3|page|0.25|0.95
錯誤日誌超過每分鐘 50 行|browse|6|page|0.04|0.35
外部探測失敗|edge|1.2|page|0.55|0.30
憑證 30 天內到期|gate|0.4|ticket|0.90|0.00
備份失敗|order-db|0.3|page|0.95|0.80
"""
ONCALL = ["立安", "佩珊", "冠宇", "詠晴"]
WEEK0 = datetime(2027, 1, 4)


def alerts():
    rng, rows = random.Random(48), []
    for line in ALERT_RULES.strip().splitlines():
        rule, svc, per, sev, act, night = line.split("|")
        for w in range(8):
            for _ in range(int(float(per)) + (rng.random() < float(per) % 1)):
                h = rng.choice([0, 1, 2, 3, 4, 5, 6, 23]) if rng.random() < float(night) else rng.randint(7, 22)
                t = WEEK0 + timedelta(weeks=w, days=rng.randrange(7), hours=h, minutes=rng.randrange(60))
                acted = rng.random() < float(act)
                ack = max(1, round(rng.lognormvariate(1.5 if 7 <= h < 23 else 2.3, 0.6)))
                rows.append([t, rule, svc, sev, ack, "acted" if acted else rng.choice(["self-resolved", "self-resolved", "ignored"]), ""])
    for t, rule, svc, ack, inc in (("2027-02-05 16:08", "訂單 p95 超過 800 毫秒", "order", 6, "INC-24"),
                                   ("2027-02-19 12:09", "訂單錯誤率 10 分鐘平均超過 20%", "order", 3, "INC-25"),
                                   ("2027-02-19 12:11", "CPU 超過 80%", "seat", 4, "INC-25"),
                                   ("2027-02-19 12:13", "外部探測失敗", "edge", 9, "INC-25"),
                                   ("2027-02-19 12:14", "錯誤日誌超過每分鐘 50 行", "browse", 21, "INC-25")):
        rows.append([datetime.strptime(t, "%Y-%m-%d %H:%M"), rule, svc, "page", ack, "acted", inc])
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    table("alerts.csv", "id,time,rule,service,severity,oncall,ack_min,outcome,incident",
          [[f"P-{i:03}", f"{r[0]:%Y-%m-%d %H:%M}", r[1], r[2], r[3], ONCALL[(r[0] - WEEK0).days // 7 % 4], *r[4:]]
           for i, r in enumerate(rows, 1)])


def changes():
    """十二週的正式環境變更（2026-12-07 起）。"""
    rng, rows, t0 = random.Random(52), [], datetime(2026, 12, 7)
    kinds = [("code", 0.55), ("config", 0.24), ("flag", 0.13), ("db", 0.08)]
    svcs = ["order", "seat", "browse", "gate", "payment", "notify", "report", "ai"]
    for d in range(84):
        day = t0 + timedelta(days=d)
        for _ in range(rng.choice([4, 5, 6, 7]) if day.weekday() < 5 else rng.choice([0, 0, 1])):
            kind = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
            review = {"code": 0.98, "config": 0.42, "flag": 0.15, "db": 0.90}[kind]
            canary = {"code": 0.45, "config": 0.03, "flag": 0.60, "db": 0.0}[kind]
            rows.append([day + timedelta(hours=rng.randint(9, 18), minutes=rng.randrange(60)), rng.choice(svcs), kind,
                         "yes" if rng.random() < review else "no", "yes" if rng.random() < canary else "no",
                         "yes" if rng.random() < {"code": .05, "config": .07, "flag": .04, "db": .04}[kind] else "no", ""])
    for t, svc, kind, rev, inc in (("2026-12-11 17:14", "payment", "config", "no", "INC-21"),
                                   ("2027-01-15 11:02", "order", "code", "yes", "INC-23"),
                                   ("2027-02-05 15:04", "order", "code", "yes", "INC-24"),
                                   ("2027-02-23 20:09", "browse", "code", "yes", "INC-26")):
        rows.append([datetime.strptime(t, "%Y-%m-%d %H:%M"), svc, kind, rev, "no", "yes", inc])
    rows.sort(key=lambda r: r[0])
    table("changes.csv", "id,time,service,kind,reviewed,canary,rolled_back,incident",
          [[f"C-{i:03}", f"{r[0]:%Y-%m-%d %H:%M}", *r[1:]] for i, r in enumerate(rows, 1)])


def months():
    """2026-03～2027-01 的月結（每月 28 天折算），2 月用 traffic.py 的實際加總。給訂 SLO 的章節看歷史。"""
    rng, rows = random.Random(11), []
    inc = [l.split("|") for l in INCIDENTS.strip().splitlines()]
    base = {"browse": (24_300_000, 0.00022), "checkout": (150_000, 0.0012), "gate": (232_000, 0.0003)}
    for i in range(11):
        y, m = (2026, 3 + i) if i < 10 else (2027, 1)
        for j, (n, p) in base.items():
            total = round(n * rng.uniform(0.92, 1.08))
            bad = total * p
            for r in inc:
                if r[1].startswith(f"{y}-{m:02}") and r[2] == j:
                    mins, share = int(r[7]), {"SEV1": 0.8, "SEV2": 0.25, "SEV3": 0.01}[r[4]]
                    peak = {"checkout": 1500 if "12:00" in r[1] else 6, "browse": 600, "gate": 250}[j]
                    bad += min(mins, 120) * share * peak
            rows.append([f"{y}-{m:02}", j, total, round(bad)])
    for j in T.TARGET:
        t, b = T.load(j)
        rows.append(["2027-02", j, sum(t), sum(b)])
    table("months.csv", "month,journey,total,bad", rows)


def small_tables():
    table("expiry.csv", "id,kind,name,used_by,expires,owner,auto_renew,last_renewed", [
        ["E-01", "tls", "www.kaiyan.example", "活動頁", "2027-05-02", "詠晴", "yes", "2027-02-01"],
        ["E-02", "tls", "api.kaiyan.example", "訂單 API", "2027-04-18", "詠晴", "yes", "2027-01-18"],
        ["E-03", "tls", "gate.kaiyan.example", "閘口驗票", "2027-03-27", "立安", "no", "2026-03-27"],
        ["E-04", "tls", "report.kaiyan.example", "主辦報表", "2027-03-09", "", "no", "2026-02-20"],
        ["E-05", "client-cert", "付安商店憑證", "付款", "2027-06-30", "佩珊", "no", "2025-06-30"],
        ["E-06", "signing-key", "票券 QR 簽章金鑰", "票券、閘口驗票", "2027-12-31", "立安", "no", "2025-01-02"],
        ["E-07", "api-key", "簡訊商金鑰", "通知", "2027-03-15", "", "no", "2026-03-15"],
        ["E-08", "api-key", "AI 客服供應商金鑰", "AI 客服", "2027-08-20", "冠宇", "no", "2026-08-20"],
        ["E-09", "domain", "kaiyan.example", "全部", "2027-03-31", "已離職員工", "yes", "2024-03-31"],
        ["E-10", "domain", "kaiyan-tickets.example", "行銷活動頁", "2027-04-11", "行銷", "no", "2026-04-11"],
        ["E-11", "quota", "簡訊預付額度", "通知", "2027-03-20", "宗翰", "yes", "2027-02-18"],
        ["E-12", "license", "座位圖編輯器授權", "場館設定", "2027-09-01", "品妍", "no", "2026-09-01"],
        ["E-13", "app", "閘口平板的企業簽章", "閘口驗票", "2027-04-03", "", "no", "2026-04-03"],
        ["E-14", "payment-card", "付雲端帳單的公司卡", "全部", "2027-05-31", "財務", "no", "2024-05-31"]])
    table("backups.csv", "dataset,size_gb,tier,schedule_hours,last_success,last_restore_test,restore_minutes_measured,copies,same_account", [
        ["orders-db", 420, "A", 24, "2027-02-28 03:10", "", "", 2, "yes"],
        ["seats-db", 85, "A", 24, "2027-02-28 03:25", "", "", 2, "yes"],
        ["tickets-db", 140, "A", 24, "2027-02-28 03:40", "2026-10-20", 95, 2, "yes"],
        ["gate-lists", 3, "A", 1, "2027-02-28 23:00", "", "", 1, "yes"],
        ["events-content", 60, "B", 24, "2027-02-28 04:00", "2026-06-11", 40, 2, "yes"],
        ["report-warehouse", 1900, "C", 168, "2027-02-21 05:00", "", "", 1, "yes"],
        ["object-images", 2600, "B", 24, "2027-02-14 04:30", "", "", 1, "yes"],
        ["config-repo", 1, "A", 24, "2027-02-28 02:00", "2026-09-30", 5, 3, "no"]])
    table("toil.csv", "task,type,times_per_week,minutes_each,who,grows_with,automation_days,error_rate", [
        ["開賣前手動調高機器數", "toil", 3, 50, "平台", "場次", 6, 0.04],
        ["幫主辦單位改座位圖", "toil", 14, 25, "後端", "客戶", 15, 0.02],
        ["重跑失敗的夜間報表", "toil", 5, 20, "平台", "資料量", 3, 0.01],
        ["清理 CPU 告警", "toil", 19, 9, "值班", "機器數", 2, 0.00],
        ["手動退款", "toil", 22, 12, "後端", "訂單", 10, 0.03],
        ["換憑證", "toil", 0.3, 90, "平台", "網域數", 4, 0.10],
        ["補發票券信", "toil", 30, 6, "後端", "訂單", 5, 0.01],
        ["新場館建立帳號與網路", "toil", 1, 180, "平台", "客戶", 12, 0.05],
        ["開賣中盯著儀表板", "toil", 3, 60, "平台", "場次", 8, 0.00],
        ["每週維運會議", "overhead", 1, 60, "全部", "-", 0, 0.00],
        ["事故檢討與行動項", "engineering", 1, 150, "全部", "-", 0, 0.00],
        ["壓測工具開發", "engineering", 1, 240, "平台", "-", 0, 0.00]])
    table("costs.csv", "item,monthly_ntd,category,note", [
        ["訂單與座位服務的機器", 210000, "compute", "平日用量約 18%，照開賣尖峰常駐"],
        ["活動頁機器與快取", 165000, "compute", "可用區各半"],
        ["資料庫（主要＋一份複本）", 240000, "data", "複本在同一個區域"],
        ["日誌", 148000, "observability", "保留 90 天，九成沒有人查過"],
        ["指標", 62000, "observability", "INC-23 之後設了上限"],
        ["追蹤", 38000, "observability", "全量收集"],
        ["簡訊", 95000, "vendor", "隨訂單數"],
        ["備份與物件儲存", 31000, "data", "同一個雲端帳號"],
        ["AI 客服供應商", 54000, "vendor", "隨對話數"],
        ["離線驗票用的平板與網路", 47000, "gate", "23 個場館"]])
    OUT["deps.json"] = json.dumps({
        "note": "availability 是供應商承諾或去年實測的月可用率（虛構）；hard=true 表示它壞了旅程就失敗",
        "journeys": {
            "browse": ["cdn", "browse", "search", "images", "cloud-zone", "ai"],
            "checkout": ["cdn", "waiting-room", "order", "seat", "orders-db", "fuan", "cloud-zone", "notify"],
            "gate": ["gate", "tickets-db", "venue-network", "cloud-zone"]},
        "components": {
            "cdn": {"name": "內容傳遞網路", "availability": 0.9995, "hard": True, "spare": False},
            "browse": {"name": "活動頁服務", "availability": 0.9994, "hard": True, "spare": True},
            "search": {"name": "搜尋", "availability": 0.998, "hard": False, "spare": False},
            "images": {"name": "圖片服務", "availability": 0.9985, "hard": False, "spare": False},
            "ai": {"name": "AI 客服供應商", "availability": 0.995, "hard": True, "spare": False},
            "waiting-room": {"name": "候位室", "availability": 0.9998, "hard": True, "spare": False},
            "order": {"name": "訂單服務", "availability": 0.9992, "hard": True, "spare": True},
            "seat": {"name": "座位服務", "availability": 0.9993, "hard": True, "spare": False},
            "orders-db": {"name": "訂單資料庫", "availability": 0.9996, "hard": True, "spare": True},
            "fuan": {"name": "付安（第三方金流）", "availability": 0.9985, "hard": True, "spare": False},
            "notify": {"name": "通知", "availability": 0.997, "hard": False, "spare": False},
            "gate": {"name": "閘口驗票服務", "availability": 0.9993, "hard": True, "spare": True},
            "tickets-db": {"name": "票券資料庫", "availability": 0.9996, "hard": True, "spare": True},
            "venue-network": {"name": "場館網路", "availability": 0.992, "hard": False, "spare": True},
            "cloud-zone": {"name": "雲端可用區", "availability": 0.9995, "hard": True, "spare": False}}},
        ensure_ascii=False, indent=1) + "\n"


CHAT = """
11:58|宗翰|主辦單位說粉絲頁已經破九萬人在等了，準備好了嗎
11:59|冠宇|候位室放行 100%，機器照上次開賣加到 1.5 倍
12:00|宗翰|開賣！
12:03|雅筑|客服這邊有人說一直轉圈圈，正常嗎？
12:04|宗翰|人多吧，上次也這樣
12:09|告警|訂單錯誤率 10 分鐘平均超過 20%（order）
12:11|告警|CPU 超過 80%（seat）
12:12|冠宇|收到，看一下
12:13|告警|外部探測失敗（edge）
12:14|告警|錯誤日誌超過每分鐘 50 行（browse）
12:15|冠宇|訂單服務 worker 全滿，我先加機器
12:17|冠宇|訂單服務加到兩倍
12:19|雅筑|客服進線 140 通，要怎麼回？
12:21|宗翰|主辦單位在問什麼時候好，我先跟他們說五分鐘
12:22|冠宇|加了沒用，座位服務 CPU 還是滿的
12:24|品妍|是不是早上那版？今天早上有上版
12:26|立安|我剛看到，加入。我先重啟訂單服務
12:28|立安|重啟完還是一樣，一進來就滿
12:29|雅筑|到底要怎麼回客人
12:30|宗翰|五分鐘到了，主辦單位很生氣
12:31|思妤|我進來了。立安當指揮，其他人先不要動正式環境，要動先說
12:32|立安|好。冠宇看座位服務，佩珊退早上那版，雅筑先回「系統忙碌，正在處理，每 15 分鐘更新」
12:33|佩珊|退版要六分鐘
12:39|佩珊|退完了，錯誤率沒變
12:41|冠宇|座位服務的隊伍有三十幾萬筆，每一筆做完對方都已經逾時了
12:43|佩珊|所以它一直在做沒有人要的事？
12:44|立安|對。候位室降到 10%，沒放進來的先看排隊頁。同時重啟座位服務把隊伍清掉
12:46|冠宇|候位室 10%，座位服務重啟中
12:48|冠宇|放進來的訂單都成功了
12:49|立安|先不要放開，看五分鐘
12:55|立安|候位室 30%
13:08|立安|60%
13:20|立安|100%，持續觀察到 14:00
14:02|立安|結束事故。冠宇寫檢討草稿，下週三開會
"""

DRAFT = """# INC-25 檢討草稿（冠宇，2027-02-22，未定稿）

**根本原因**：冠宇沒有注意到座位服務的排程工作設在 12:00，導致開賣失敗。

**影響**：系統慢了一陣子，部分使用者受影響。

**經過**：12:00 開賣後系統變慢，值班人員處理後於 12:48 恢復。

**為什麼發生**

1. 為什麼開賣失敗？因為座位服務變慢。
2. 為什麼變慢？因為 12:00 有排程工作。
3. 為什麼排在 12:00？因為設定的人不小心。
4. 為什麼不小心？因為沒有仔細看開賣行事曆。
5. 為什麼沒有仔細看？因為經驗不足。

**行動項**

- 冠宇以後排程要多注意
- 大家開賣時要更小心
- 研究一下重試的問題
- 考慮升級座位服務的機器
"""


def inc25():
    who = [l.split("|", 2) for l in CHAT.strip().splitlines()]
    table("inc25/chat.csv", "time,who,text", who)
    OUT["inc25/draft.md"] = DRAFT
    # 分鐘 0 = 12:00。座位服務在 12:01 起慢 90 秒；12:17 訂單服務加倍、12:26 重啟；12:46 候位室 10% 並重啟座位服務
    s = Setup(peak=60, decay_min=40, minutes=90, trigger=(60, 150), order_scale=(1020, 2.0), order_restarts=(1560,),
              restarts=(2760,), relief=((2760, 0.1), (3300, 0.3), (4080, 0.6), (4800, 1.0)))
    out = run(s)
    rows, order = [], 0
    for m in range(90):
        r = out["rec"].between(m * 60, m * 60 + 60)
        hit = sum(v for k, v in out["hits"].items() if m * 6 <= k < m * 6 + 6)
        rows.append([f"{12 + m // 60}:{m % 60:02}", r["offered"], r["good"], r["bad"], r["held"], hit,
                     round(hit / r["offered"], 1) if r["offered"] else ""])
    table("inc25/metrics.csv", "time,offered,good,bad,held,seat_requests,seat_per_order", rows)


def main():
    check = "--check" in sys.argv
    for f in (incidents, alerts, changes, months, small_tables, inc25):
        f()
    stale = []
    for name, text in OUT.items():
        p = HERE / name
        if check:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                stale.append(name)
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_text(text, encoding="utf-8")
            print(f"{name}：{len(text.splitlines())} 行")
    if stale:
        sys.exit(f"和產生器對不上：{stale}")
    if check:
        print(f"{len(OUT)} 份資料都和產生器一致")


if __name__ == "__main__":
    main()
