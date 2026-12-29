"""產生 data/*.csv。固定種子；重跑要得到一模一樣的檔案（tests 會檢查）。
用法：uv run python data/gen_data.py [輸出目錄]"""
import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdlab import case, costs  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent


def write(name, head, rows):
    if not rows: raise ValueError(name)
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)
    print(f"{name}: {len(rows)} 列")


def scaled(weights, total):
    """照權重分配，四捨五入後把差額補給第一個，合計剛好等於 total。"""
    s = sum(weights); out = [max(1, round(w / s * total)) for w in weights]; out[0] += total - sum(out); return out


def tenants():
    rng = random.Random(case.SEED + 1); n = case.TENANTS
    size = scaled([1 / (k + 1.5) ** 1.02 for k in range(1, n + 1)], case.PARCELS_PER_MONTH)
    fee = scaled([900 + 1.9 * s ** 0.95 for s in size], case.REVENUE_PER_MONTH)
    order = list(range(1, n + 1)); rng.shuffle(order); rows = []
    raw = [rng.expovariate(20) for _ in range(n)]              # 簡訊占比，調整到加權平均剛好 5%
    k = case.NOTICE_MIX["sms"] * sum(size) / sum(a * b for a, b in zip(raw, size))
    for tid, s, f, sms in zip(order, size, fee, raw):
        since = date(2019, 3, 1) + timedelta(days=int(rng.random() ** 0.7 * 2800))
        api = "none" if s < 1200 and rng.random() < .8 else ("v1" if since < date(2024, 6, 1) or rng.random() < .35 else "v2")
        rows.append((f"T{tid:04d}", s, f, round(min(.6, sms * k), 3), api, since.isoformat()))
    write("tenants.csv", ["tenant_id", "parcels_per_month", "monthly_fee", "sms_share", "api_version", "since"], sorted(rows))
    return rows


def hourly():
    """2026 年 11 月逐時流量。11/11 下單，事件高峰在隔天。"""
    rng = random.Random(case.SEED + 2); base = case.PARCELS_PER_MONTH / case.DAYS
    lift = {11: 2.5, 12: case.PEAK_DAY, 13: 3.0, 14: 2.0, 15: 1.5}; rows = []
    for d in range(1, 31):
        day = date(2026, 11, d); k = lift.get(d) or {5: .85, 6: .70}.get(day.weekday(), 1.0)
        for h, share in enumerate(case.HOURLY):
            n = lambda per: round(base * per * k * share * (1 if d == 12 else rng.gauss(1, .04)))
            api = round(base * 1.2 * k / 24 * rng.gauss(1, .05))
            rows.append((day.isoformat(), h, n(case.EVENTS_PER_PARCEL), n(case.VIEWS_PER_PARCEL), n(case.NOTICES_PER_PARCEL), api))
    write("hourly.csv", ["day", "hour", "events", "page_views", "notices", "api_calls"], rows)


def latency():
    """查詢頁逐筆延遲（毫秒），平日 5,000 筆、檔期尖峰 5,000 筆。db_ms 是服務時間，queue_ms 是等連線。"""
    rng = random.Random(case.SEED + 3); rows = []
    for period, load in (("weekday", .1), ("peak", 1)):
        for _ in range(5000):
            app = rng.lognormvariate(2.5, .35); db = sum(rng.lognormvariate(2.95, .9) for _ in range(3))
            queue = 0 if rng.random() > .15 + .65 * load else rng.expovariate(1 / (15 + 1500 * load))
            slow = rng.random() < .008
            rows.append((period, round(app, 1), round(db + (900 if slow else 0), 1), round(queue, 1), round(app + db + queue + (900 if slow else 0), 1)))
    write("latency.csv", ["period", "app_ms", "db_ms", "queue_ms", "total_ms"], rows)


GROWTH = {"資料庫主機": (.0, "db"), "資料庫儲存與備份": (.055, "db"), "應用主機": (.0, "app"), "物件儲存": (.055, ""), "對外流量": (.025, "app"),
          "日誌與監控": (.045, ""), "跨區與 NAT 流量": (.02, ""), "測試環境": (.0, ""), "其他": (.01, "")}   # (每月成長率, 標籤)


def bill():
    rng = random.Random(case.SEED + 4); rows = []
    now = {k: v for k, (_, v) in costs.explain_bill().items()}; now["其他"] = case.CLOUD_PER_MONTH - sum(now.values())
    for i in range(12):
        ago = 11 - i
        for svc, (g, tag) in GROWTH.items():
            amt = now[svc] / (1 + g) ** ago * (1 if ago == 0 else rng.gauss(1, .012))
            if i == 10 and svc in ("應用主機", "日誌與監控", "對外流量"): amt *= 1.35
            rows.append((f"2026-{i + 1:02d}", svc, tag, round(amt)))
    write("bill.csv", ["month", "service", "team_tag", "ntd"], rows)


MODULES = ["importer", "tracking", "notify", "api", "billing", "admin", "reports", "auth"]
# 哪些模組常常一起改：importer＋notify 綁在一起，billing＋reports 綁在一起
COUPLED = [(("importer", "notify"), 34), (("importer",), 18), (("notify",), 12), (("tracking",), 26), (("tracking", "api"), 14),
           (("api",), 16), (("billing", "reports"), 24), (("billing",), 9), (("reports",), 13), (("admin",), 15), (("auth",), 5),
           (("importer", "notify", "tracking", "api"), 9), (("admin", "auth"), 4), (("billing", "importer"), 5)]


def changes():
    rng = random.Random(case.SEED + 5); rows = []
    for i in range(1, 361):
        mods = rng.choices([m for m, _ in COUPLED], [w for _, w in COUPLED])[0]
        day = date(2026, 1, 5) + timedelta(days=int(i * 0.98))
        for m in mods: rows.append((f"C{i:03d}", day.isoformat(), m, rng.choice(("文彬", "阿倫", "若薇", "柏翰", "思妤")), int(rng.lognormvariate(3.3, .9)) + 1))
    write("changes.csv", ["change_id", "day", "module", "author", "lines"], rows)


def api_usage(ten):
    """過去 30 天每個租戶用了 API 的哪些東西。v1 的 status 是中文自由文字。"""
    rng = random.Random(case.SEED + 6); rows = []
    for tid, size, _, _, api, _ in ten:
        if api == "none": continue
        calls = max(30, int(size * rng.uniform(.4, 2.5)))
        parse = api == "v1" and rng.random() < .42
        last = date(2027, 1, 3) - timedelta(days=0 if rng.random() < .86 else rng.randrange(1, 30))
        rows.append((tid, api, calls, int(parse), int(rng.random() < .55), rng.choice(("php-sdk/1.2", "php-sdk/1.4", "自寫", "自寫", "ERP 外掛")), last.isoformat()))
    write("api_usage.csv", ["tenant_id", "version", "calls_30d", "parses_status_text", "reachable_contact", "client", "last_seen"], sorted(rows))


def fixed_tables():
    write("prices.csv", ["item", "unit", "ntd", "note"], [
        ("db.16vcpu", "台・月", 210000, "主或副本，16 vCPU／64 GB"), ("db.32vcpu", "台・月", 420000, "32 vCPU／128 GB"),
        ("db.storage", "GB・月", 40, "以主庫大小計，已含副本與 35 天備份"), ("app.server", "台・月", 45000, "8 個工作程序"),
        ("cache.8gb", "台・月", 18000, "代管快取，單節點"), ("queue", "百萬則", 16, "代管佇列，收與送合計"),
        ("object.standard", "GB・月", 0.8, "物件儲存標準層"), ("object.archive", "GB・月", 0.12, "封存層，取回另計"),
        ("object.retrieve", "GB", 1.0, "從封存層取回"), ("egress", "GB", 3, "對外流量"), ("cross_zone", "GB", 1.5, "跨可用區與 NAT 處理"),
        ("log.ingest", "GB", 18, "日誌寫入"), ("log.keep", "GB・月", 3, "可搜尋的日誌保存"), ("notice.email", "則", .01, ""), ("notice.line", "則", .10, ""), ("notice.sms", "則", .80, "")])
    write("carriers.csv", ["carrier", "share", "pull", "median_ms", "p99_ms", "error_rate", "batch_hour", "note"], [
        ("灰雁速遞", .31, "API", 180, 900, .002, "", "最穩"), ("石虎快遞", .24, "API", 240, 2500, .010, "", "檔期會限流，每秒 20 次"),
        ("藍鯨貨運", .18, "檔案", 4000, 9000, .015, 20, "每晚 20 點一個大檔"), ("山羌物流", .12, "檔案", 6000, 30000, .040, 20, "偶爾重送昨天的檔"),
        ("水獺店到店", .11, "API", 420, 12000, .030, "", "逾時不回錯誤，會掛住"), ("企鵝冷鏈", .04, "檔案", 3000, 8000, .020, 21, "時區欄位寫錯過一次")])
    write("vendors.csv", ["option", "kind", "setup_days", "monthly_fixed", "ntd_per_1000", "ops_days_per_month", "exit_days", "delivery_receipt", "data_region", "note"], [
        ("沿用並改寫自家通知模組", "自建", 55, 0, 0, 4.0, 0, "無", "台灣", "簡訊與 LINE 通道費照付"),
        ("甲：全代管通知平台", "外購", 18, 60000, 12, 0.5, 25, "有", "新加坡", "模板存在對方，匯出只有 CSV"),
        ("乙：訊息閘道", "外購", 26, 15000, 6, 1.5, 12, "有", "台灣", "只管發送，偏好與模板自己做"),
        ("丙：開源通知引擎", "開源自架", 38, 22000, 0, 3.0, 15, "部分", "台灣", "核心開源，企業功能另授權；主要維護者 2 人")])
    write("incidents.csv", ["id", "day", "minutes", "what", "design_issue", "tickets"], [
        ("INC-01", "2026-02-10", 95, "山羌物流重送檔案，1.2 萬人收到重複通知", "SD-07", 210), ("INC-02", "2026-03-05", 40, "水獺店到店掛住，匯入停 40 分鐘", "SD-09", 35),
        ("INC-03", "2026-04-18", 25, "報表查詢拖慢查詢頁", "SD-03", 22), ("INC-04", "2026-05-20", 180, "貨款報表少算當天 23 點後的簽收", "SD-10", 64),
        ("INC-05", "2026-06-18", 130, "618 匯入延遲", "SD-01", 480), ("INC-06", "2026-07-09", 15, "T0001 看到別家的 3 筆包裹", "SD-06", 6),
        ("INC-07", "2026-08-14", 70, "水獺店到店掛住", "SD-09", 58), ("INC-08", "2026-09-02", 35, "改欄位鎖表", "SD-03", 41),
        ("INC-09", "2026-10-21", 55, "山羌物流重送檔案", "SD-07", 130), ("INC-10", "2026-11-12", 250, "檔期匯入延遲、查詢頁變慢", "SD-01", 1240),
        ("INC-11", "2026-11-13", 60, "最大租戶的每日統計更新互相等待", "SD-05", 75), ("INC-12", "2026-12-08", 20, "物流商狀態文字改字，店家外掛解析失敗", "SD-08", 88)])
    write("decisions.csv", ["id", "day", "decision", "expected", "cost_days", "check_by", "actual", "written_down"], [
        ("D01", "2019-03", "用單體加 PostgreSQL 起步", "三個月上線", 60, "2019-06", "準時上線", 0), ("D02", "2019-05", "狀態直接存物流商原文", "省下對照表", 1, "", "", 0),
        ("D03", "2020-02", "匯入完直接送通知", "不用維護佇列", 3, "", "", 0), ("D04", "2021-06", "加一台唯讀副本跑報表", "報表不影響主庫", 6, "2021-08", "平日成立；月底仍會拖慢", 0),
        ("D05", "2021-11", "每日統計改成即時累加", "後台不用等半夜", 4, "", "", 0), ("D06", "2022-04", "自己寫簡訊重試", "比換供應商便宜", 8, "2022-07", "多花 21 人日維護", 0),
        ("D07", "2022-09", "資料庫升級到 16 vCPU", "撐兩年", 2, "2024-09", "撐了兩年四個月", 1), ("D08", "2023-03", "做微服務，先拆出 auth", "各隊獨立上線", 45, "2023-09", "auth 一年改 9 次，沒有人因此變快", 1),
        ("D09", "2023-08", "導入全文檢索服務", "客服找得到包裹", 20, "2023-12", "九成查詢是單號，三個月後停用", 1), ("D10", "2024-01", "API v2 改用狀態碼", "一年內停掉 v1", 25, "2025-01", "v1 還有大半客戶在用", 1),
        ("D11", "2024-06", "日誌全留 180 天", "查得到舊案", 1, "", "", 0), ("D12", "2024-11", "檔期前加兩台應用主機", "撐過雙十一", 1, "2024-11", "撐過；瓶頸不在應用主機", 0),
        ("D13", "2025-03", "查詢頁加 5 秒瀏覽器快取", "少一點重新整理", 1, "2025-04", "請求少 11%", 1), ("D14", "2025-09", "不做多區", "省下一倍成本", 0, "2026-09", "一年內沒有整區故障", 1),
        ("D15", "2026-02", "匯入檢查重複檔名", "不再重複通知", 2, "2026-06", "10 月又發生：同內容換了檔名", 1), ("D16", "2026-07", "租戶過濾寫進程式碼審查清單", "不再漏", 1, "2027-01", "", 1)])
    write("tech.csv", ["name", "kind", "used_by", "since", "maintainers_inside", "incidents_12m", "status_upstream"], [
        ("Python", "語言", "全部", "2019-03", 9, 0, "活躍"), ("PostgreSQL", "資料庫", "全部", "2019-03", 3, 5, "活躍"), ("Go", "語言", "auth", "2023-03", 1, 0, "活躍"),
        ("Vue", "前端", "店家後台", "2019-08", 2, 0, "活躍"), ("React", "前端", "查詢頁", "2023-05", 2, 0, "活躍"), ("jQuery 外掛", "前端", "舊後台報表", "2019-08", 0, 2, "停止維護"),
        ("Elasticsearch", "搜尋", "已停用，主機還在", "2023-08", 0, 1, "活躍"), ("cron", "排程", "匯入、報表", "2019-03", 2, 6, "活躍"),
        ("GitHub Actions", "建置", "全部", "2022-01", 2, 0, "活躍"), ("自寫部署腳本", "部署", "auth 以外", "2020-05", 1, 2, "自家"),
        ("Terraform", "基礎設施", "auth", "2023-04", 1, 0, "活躍"), ("Redis", "快取", "沒有正式使用，兩個人本機試過", "2026-08", 0, 0, "活躍")])


def scores():
    """系統設計面試：12 位候選人 × 3 位面試官 × 5 個面向，1–4 分。"""
    rng = random.Random(case.SEED + 7); rows = []; bias = {"文彬": -.5, "阿倫": .1, "若薇": .3}
    for c in range(1, 13):
        true = rng.gauss(2.6, .7)
        for who, b in bias.items():
            for dim in ("釐清需求", "量級", "設計與取捨", "失敗處理", "溝通"):
                x = true + b + rng.gauss(0, .55) + (.8 if who == "若薇" and dim == "溝通" else 0)
                rows.append((f"候選人{c:02d}", who, dim, min(4, max(1, round(x)))))
    write("interview_scores.csv", ["candidate", "interviewer", "dimension", "score"], rows)


t = tenants(); hourly(); latency(); fixed_tables(); changes(); api_usage(t); scores()
costs.DATA = OUT; bill()          # 要讀剛寫好的 prices.csv，所以排最後
