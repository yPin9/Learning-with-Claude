import logging

from ..db import event_tx, query

log = logging.getLogger("importer")
# at 是事件發生的時間，fetched_at 是我們拿到那批資料的時間。
# 每筆事件都排一筆待辦：先刪快取，再送通知。對不到的狀態 kind 是空的，表示不必通知。
NOTICE = {"picked_up": "已收件", "out_for_delivery": "配送中", "delivered": "已送達"}


def run(rows):
    """正常匯入：一筆事件一筆交易。"""
    for row in rows:
        with event_tx(row["tenant"]):
            query("INSERT INTO events(tenant_id, parcel_id, status, received_at) VALUES (?, ?, ?, now())", (row["tenant"], row["parcel_id"], row["status"]))
            query("INSERT INTO jobs(tenant_id, parcel_id, kind, occurred_at, fetched_at) VALUES (?, ?, ?, ?, ?)", (row["tenant"], row["parcel_id"], NOTICE.get(row["status"]), row["at"], row["fetched_at"]))
        log.info("匯入一筆 parcel=%s", row["parcel_id"])


def catch_up(rows):
    """事故之後補拉：同樣一筆一筆來，不要包成一個大交易。"""
    for row in rows:
        with event_tx(row["tenant"]):
            query("INSERT INTO events(tenant_id, parcel_id, status, received_at) VALUES (?, ?, ?, now())", (row["tenant"], row["parcel_id"], row["status"]))
            query("INSERT INTO jobs(tenant_id, parcel_id, kind, occurred_at, fetched_at) VALUES (?, ?, ?, ?, ?)", (row["tenant"], row["parcel_id"], NOTICE.get(row["status"]), row["at"], row["fetched_at"]))
