from ..db import query


def send(event): query("SELECT phone FROM parcels WHERE id = ?", (event["parcel_id"],))
