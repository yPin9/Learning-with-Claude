"""案例常數。全部虛構。章節要用數字時從這裡匯入，不要另外抄一份。"""
from datetime import date

NOW = date(2027, 1, 4)            # 案例的「現在」，星期一
SEED = 20270104

# --- 量 ---
TENANTS = 1_200
PARCELS_PER_MONTH = 6_000_000     # 近三個月平均
DAYS = 30
EVENTS_PER_PARCEL = 8
VIEWS_PER_PARCEL = 5
NOTICES_PER_PARCEL = 3
PEAK_DAY = 4.0                    # 檔期最高那一天 ÷ 平日平均
PEAK_HOUR_SHARE = 0.15            # 最忙的一小時占全天的比例

# --- 錢（NT$） ---
REVENUE_PER_MONTH = 10_800_000    # 1,200 家 × 平均 9,000
CLOUD_PER_MONTH = 1_350_000
NOTICE_MIX = {"email": 0.70, "line": 0.25, "sms": 0.05}
NOTICE_PRICE = {"email": 0.01, "line": 0.10, "sms": 0.80}
PERSON_DAY = 8_000
TICKET_COST = 180                 # 一張客服單的處理成本
TEAM_DAYS_PER_QUARTER = 120       # 扣掉維運與例行工作後，一季排得進專案的人日

# --- 現況架構 v1 ---
APP_SERVERS = 4
WORKERS_PER_SERVER = 8
DB_SLOTS = 16                     # 主資料庫能同時真正在跑的查詢數（等於 vCPU 數，簡化）
IMPORT_EVERY_MIN = 15             # 匯入排程每 15 分鐘跑一次
IMPORT_DB_MS = 5                  # 匯入一筆事件寫資料庫
IMPORT_NOTIFY_MS = 12             # 同一個迴圈裡同步送一則通知
RETENTION_MONTHS = 28             # 從來沒有刪過
MONTH_START, MONTH_NOW = 2_400_000, 6_000_000   # 2024-09 到 2026-12 每月件數，直線成長
ROW_BYTES = 1_500                 # 一筆事件；其中約 1,200 是物流商原始訊息，寫進去之後沒有人讀過
INDEX_BYTES = 200
PHOTO_KB = 500                    # 每件一張簽收照片，放物件儲存
PAGE_KB = 1_200                   # 查詢頁一次開啟的傳輸量（含簽收照片）
LOG_KB = 80                       # 每處理一筆事件、頁面或 API 請求寫的除錯日誌（整包請求、回應與 SQL）
LOG_MONTHS = 6
API_CALLS_PER_PARCEL = 1.2

# --- 大象購物（談判中的合約） ---
ELEPHANT = dict(parcels_per_month=3_000_000, price_per_parcel=0.6, peak_day=5.0, sms_share=0.20,
                decide_by=date(2027, 1, 29), go_live=date(2027, 4, 1), first_peak=date(2027, 6, 18))

# 一天 24 小時的事件占比；物流商傍晚收件、晚上整批回傳，20 點最高
HOURLY = [.010, .008, .006, .005, .005, .008, .015, .025, .040, .050, .055, .050,
          .045, .050, .050, .055, .060, .065, .080, .110, .150, .035, .013, .010]
assert abs(sum(HOURLY) - 1) < 1e-9 and max(HOURLY) == PEAK_HOUR_SHARE


def parcels_kept():
    """資料庫裡目前累積的包裹數（28 個月直線成長的總和）。"""
    return round((MONTH_START + MONTH_NOW) / 2 * RETENTION_MONTHS)


def db_gb(): return parcels_kept() * EVENTS_PER_PARCEL * (ROW_BYTES + INDEX_BYTES) / 1e9


def importer_rate():
    """匯入器每秒最多處理幾筆事件：一個程序，寫完資料庫再同步送通知。"""
    ms = IMPORT_DB_MS + IMPORT_NOTIFY_MS * NOTICES_PER_PARCEL / EVENTS_PER_PARCEL
    return 1000 / ms


def per_second(per_parcel, parcels_per_month=PARCELS_PER_MONTH, peak_day=PEAK_DAY):
    """回傳 (平日平均, 檔期最忙一小時) 的每秒次數。"""
    day = parcels_per_month / DAYS * per_parcel
    return day / 86_400, day * peak_day * PEAK_HOUR_SHARE / 3_600


def notice_cost(sms_share=NOTICE_MIX["sms"]):
    """一則通知的平均成本；簡訊以外的部分照現在 email : LINE 的比例分。"""
    rest = NOTICE_MIX["email"] + NOTICE_MIX["line"]
    other = sum(NOTICE_MIX[k] / rest * NOTICE_PRICE[k] for k in ("email", "line"))
    return sms_share * NOTICE_PRICE["sms"] + (1 - sms_share) * other
