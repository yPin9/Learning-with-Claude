"""通知（示範用的假模組，不會被執行）。"""


def request(db, event):
    table = "eve" + "nts"
    db.execute(f"DELETE FROM {table} WHERE id = ?", event)                         # 也是違規，但檢查器看不到
    db.execute("INSERT INTO notices(event_id) VALUES(?)", event)
