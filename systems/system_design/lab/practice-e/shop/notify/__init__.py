import json
import logging
from pathlib import Path

from ..db import query, tx
from . import provider

log = logging.getLogger("notify")
KINDS = json.loads((Path(__file__).parent / "kinds.json").read_text("utf-8"))


def work():
    """取一則（短交易）→ 在交易外面送 → 記結果（短交易）。刪快取、過期與死信省略。"""
    with tx():
        job = query("UPDATE jobs SET visible_at = now() + ? WHERE id = (SELECT id FROM jobs WHERE state = 'waiting' AND visible_at <= now() ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING *", ("lease_seconds",))
    phone = query("SELECT phone FROM parcels WHERE tenant_id = ? AND id = ?", (job["tenant_id"], job["parcel_id"]))
    answer = provider.send(job["kind"], phone, at=job["occurred_at"], key=f"{job['id']}")
    with tx():
        query("UPDATE jobs SET state = ? WHERE id = ?", (answer or KINDS[job["kind"]]["if_unclear"], job["id"]))
    log.info("處理一則 job=%s", job["id"])
