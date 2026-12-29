"""人也是依賴：哪些事只有一個人能做？"""
from collections import Counter

from ch02.text import pad
from srelab.data import rows

GATE = ("閘口驗票", "票券、閘口驗票")

if __name__ == "__main__":
    todo = [a for a in rows("actions") if not a["closed"]]
    print(f"[未完成的 {len(todo)} 項行動項在誰手上]")
    print("  " + "、".join(f"{k} {v}" for k, v in Counter(a["owner"] for a in todo).most_common()))
    print("[入場驗票要用、要靠人記得更新的] 只列有負責人的；其他的留給 Ch 32")
    for e in rows("expiry"):
        if e["used_by"] in GATE and e["auto_renew"] == "no" and e["owner"]:
            print("  " + pad(e["name"], 24) + e["owner"])
