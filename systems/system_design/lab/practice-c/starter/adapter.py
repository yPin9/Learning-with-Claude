"""企鵝冷鏈的轉接層，第一版：完全照規格書寫。read(檔名, 每一列) → (事件, 沒收的列)"""
from datetime import datetime, timedelta

CODES = {"P1": "picked_up", "H1": "at_dest_hub", "T1": "line_haul", "D1": "out_for_delivery", "D9": "delivered", "R1": "returned"}


def read(name, lines):
    events, dropped = [], []                                  # dropped 放 (第幾列, 原因)，每一列都要有下落
    for i, line in enumerate(lines[1:], start=2):
        if line.startswith("#END"): continue
        try:
            no, code, ts, zone, note, cod = line.split(",")
            at = datetime.strptime(ts, "%Y-%m-%d %H:%M") + timedelta(hours=8 if zone == "+00" else 0)
            events.append(dict(tracking_no=no, status=CODES.get(code, "unknown"), status_raw=code, occurred_at=at.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
                               cod=int(cod), source="企鵝冷鏈"))
        except ValueError as e: dropped.append((i, f"格式不對：{e}"))
    return events, dropped
