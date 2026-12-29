import logging

from ..db import query

log = logging.getLogger("notify")


def send(tenant, parcel_id):
    phone = query("SELECT phone FROM parcels WHERE tenant_id = ? AND id = ?", (tenant, parcel_id))
    log.info("送出簡訊 %s", phone)
