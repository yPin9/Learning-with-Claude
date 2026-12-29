from ..db import query


def find_parcel(tracking_no): return query("SELECT tenant_id, id FROM parcels WHERE tracking_no = ?", (tracking_no,))


def page(tenant, parcel_id): return query("SELECT status, occurred_at FROM events WHERE tenant_id = ? AND parcel_id = ?", (tenant, parcel_id))
