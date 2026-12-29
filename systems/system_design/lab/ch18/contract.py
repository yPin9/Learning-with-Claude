"""小型契約檢查：欄位、型別、列舉、時間格式、可空。規則就是下面這張 SHAPE。
用法：python -m ch18.contract [檔案.json …]；沒給檔案就檢查 v1 的真實樣子，預期是紅的。"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import db, doc

STATUS = db.FLOW + ["returned", "unknown"]
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")
# 欄位: (型別, 可不可以是 null, 額外條件, 條件說明)
SHAPE = {
    "tracking_no": (str, False, lambda v: re.fullmatch(r"TW\d{9}", v), "TW 加九位數字"),
    "status": (str, False, lambda v: v in STATUS, f"{len(STATUS)} 個代碼之一"),
    "status_raw": (str, True, None, ""),
    "status_confirmed": (bool, False, None, ""),
    "occurred_at": (str, False, TIME.fullmatch, "RFC 3339，要帶時區"),
    "received_at": (str, False, TIME.fullmatch, "RFC 3339，要帶時區"),
    "delivered_at": (str, True, TIME.fullmatch, "RFC 3339，要帶時區"),
    "carrier": (str, False, None, ""),
}


def check(name, bodies):
    r = doc.Report(name)
    for body in bodies:
        for f, (kind, nullable, rule, why) in SHAPE.items():
            if not r.need(f in body, f"{f}：沒有這個欄位"): continue
            v = body[f]
            if v is None: r.need(nullable, f"{f}：不可以是 null"); continue
            if r.need(type(v) is kind, f"{f}：要 {kind.__name__}，拿到 {type(v).__name__}") and rule: r.need(rule(v), f"{f}：{v!r} 不符合「{why}」")
        for f in set(body) - set(SHAPE): r.need(False, f"{f}：契約沒寫的欄位（讀的人該忽略，寫的人該補文件）")
    return r


def v1(con, parcel):
    """v1 的回應：物流商原文、沒有時區的時間、還沒發生就給空字串。"""
    t, s, at, c = con.execute("""SELECT p.tracking_no, e.status, e.occurred_at, p.carrier FROM parcels p JOIN events e ON e.parcel_id = p.id
                                 WHERE p.id = ? ORDER BY e.occurred_at DESC LIMIT 1""", (parcel,)).fetchone()
    return {"tracking_no": t, "status": db.V1_TEXT[s][parcel % len(db.V1_TEXT[s])], "time": at, "delivered_at": at if s == "delivered" else "", "carrier": db.CARRIERS[c]}


if __name__ == "__main__":
    if len(sys.argv) > 1: sys.exit(check("範例檔", [json.loads(Path(p).read_text("utf-8")) for p in sys.argv[1:]]).finish())
    body = v1(db.build(parcels=2_000), 42); print("  v1 回應", json.dumps(body, ensure_ascii=False)); sys.exit(check("v1", [body]).finish())
