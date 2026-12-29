import logging

from ..db import event_tx, query

log = logging.getLogger("importer")
STATUS = {"配達": "delivered", "簽收": "delivered", "到站": "at_dest_hub"}


def run(rows):
    for row in rows:
        with event_tx(row["tenant"]):
            query("INSERT INTO events(tenant_id, parcel_id, status) VALUES (?, ?, ?)", (row["tenant"], row["parcel_id"], STATUS[row["text"]]))
            query("INSERT INTO notices(tenant_id, parcel_id) VALUES (?, ?)", (row["tenant"], row["parcel_id"]))
        log.info("匯入一筆 parcel=%s", row["parcel_id"])
