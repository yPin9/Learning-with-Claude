from ..db import query
from ..importer import STATUS


def cod(tenant, day):
    done = [k for k, v in STATUS.items() if v == "delivered"]
    return query("SELECT sum(cod_amount) FROM parcels WHERE tenant_id = ? AND day = ? AND text IN (?, ?)", (tenant, day, *done))


def top(day): return query("SELECT parcel_id, count(*) FROM events WHERE day = ? GROUP BY parcel_id", (day,))
