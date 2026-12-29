from ..db import query


def changes(tenant, after, wait):
    return query("SELECT id, parcel_id, status FROM events WHERE tenant_id = ? AND id > ? AND received_at < now() - ? ORDER BY id LIMIT 1000", (tenant, after, wait))
