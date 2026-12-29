from ..db import query
from ..notify import send

STATUS = {"配達": "delivered", "簽收": "delivered", "到站": "at_dest_hub"}


def run(rows):
    for row in rows:
        query("INSERT INTO events(parcel_id, status) VALUES (?, ?)", (row["parcel_id"], STATUS[row["text"]]))
        send(row)
