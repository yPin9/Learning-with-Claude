"""匯入（示範用的假模組，不會被執行）。"""
from notify import public as notify
from notify.templates import RENDER          # 違規：伸手進別人的內部


def on_event(db, event):
    db.execute("INSERT INTO events VALUES(?, ?)", event)
    db.execute("UPDATE notices SET cancelled = 1 WHERE event_id = ?", event[:1])   # 違規：改別人的表
    notify.request(event)
    return RENDER
