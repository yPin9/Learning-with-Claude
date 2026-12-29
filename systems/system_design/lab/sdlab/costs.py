"""成本：帳單、每件成本。單價在 data/prices.csv，全部虛構。"""
import csv
from pathlib import Path

from . import case

DATA = Path(__file__).resolve().parents[1] / "data"


def read(name):
    with open(DATA / name, encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    if not rows: raise ValueError(f"{name} 是空的")
    return rows


def bill(month):
    """某個月每個服務的金額 {service: NT$}。"""
    out = {}
    for r in read("bill.csv"):
        if r["month"] == month: out[r["service"]] = out.get(r["service"], 0) + int(r["ntd"])
    if not out: raise KeyError(f"帳單沒有 {month}")
    return out


def price(item):
    for r in read("prices.csv"):
        if r["item"] == item: return float(r["ntd"])
    raise KeyError(item)


def explain_bill():
    """2026-12 的帳單怎麼從用量算出來。{服務: (算式, NT$)}。"""
    p = case.PARCELS_PER_MONTH
    requests = p * (case.EVENTS_PER_PARCEL + case.VIEWS_PER_PARCEL + case.API_CALLS_PER_PARCEL)
    log_gb = requests * case.LOG_KB / 1e6
    photos_gb = case.parcels_kept() * case.PHOTO_KB / 1e6
    egress_gb = p * case.VIEWS_PER_PARCEL * case.PAGE_KB / 1e6
    return {
        "資料庫主機": ("2 台", 2 * price("db.16vcpu")),
        "資料庫儲存與備份": (f"{case.db_gb():,.0f} GB", case.db_gb() * price("db.storage")),
        "應用主機": (f"{case.APP_SERVERS} 台", case.APP_SERVERS * price("app.server")),
        "物件儲存": (f"{photos_gb:,.0f} GB 照片", photos_gb * price("object.standard")),
        "對外流量": (f"{egress_gb:,.0f} GB", egress_gb * price("egress")),
        "日誌與監控": (f"{log_gb:,.0f} GB 寫入，留 {case.LOG_MONTHS} 個月", log_gb * (price("log.ingest") + case.LOG_MONTHS * price("log.keep"))),
        "跨區與 NAT 流量": ("約 12,000 GB", 12_000 * price("cross_zone")),
        "測試環境": ("資料庫 1 台＋應用 1 台，全天開著", price("db.16vcpu") + price("app.server")),
    }


def cost_per_parcel(parcels=case.PARCELS_PER_MONTH, sms_share=case.NOTICE_MIX["sms"], fixed_share=0.64):
    """每件的雲端＋通知成本。fixed_share：現在的雲端帳單裡，量變大也不會跟著長的比例（假設）。"""
    fixed = case.CLOUD_PER_MONTH * fixed_share
    variable = case.CLOUD_PER_MONTH * (1 - fixed_share) / case.PARCELS_PER_MONTH
    notices = case.NOTICES_PER_PARCEL * case.notice_cost(sms_share)
    return dict(cloud_fixed=fixed / parcels, cloud_variable=variable, notices=notices,
                total=fixed / parcels + variable + notices, marginal=variable + notices)
