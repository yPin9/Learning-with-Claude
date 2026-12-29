"""把證據連到不存在的觀察：外鍵檢查關著與開著的差別。"""
import sqlite3
from repo import load
db = load()
for on in ("OFF", "ON"):
    db.commit()
    db.execute(f"PRAGMA foreign_keys = {on}")
    try:
        db.execute("INSERT INTO evidence VALUES ('N4', 'O99', '支持')")
        print(f"foreign_keys={on}：寫進去了，N4 多了一筆不存在的證據")
        db.rollback()
    except sqlite3.IntegrityError as e:
        print(f"foreign_keys={on}：{e}")
