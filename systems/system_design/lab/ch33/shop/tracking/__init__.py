from ..db import query


def page(tracking_no): return query("SELECT * FROM parcels WHERE tracking_no = ?", (tracking_no,))
