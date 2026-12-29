"""三個已經答應客戶的功能，拿政策問一次：3/1 早上能不能上線？功能與日期是本章自訂的。"""
from ch02.text import pad
from ch06.policy import HERE, daily, grade, onsale_misses, read

FEATURES = [("活動頁倒數提醒", ["browse", "notify"], "3/12"),
            ("團體訂票", ["order", "seat", "payment"], "3/19"),
            ("主辦報表：票種分析", ["report"], "3/26")]
SAY = {"正常": "照常發布", "提醒": "可以上，要有人審查", "放慢": "可以上，要審查並先小量放行", "停下": "先不上，等完成條件達成"}


def verdict(p, services):
    """碰到好幾條規則時，取最嚴的那一條。"""
    order = ["正常", *[v["name"] for v in p["levels"]]]
    seen = [(grade(p, ob, daily(ob))[-1][1], ob["name"]) for ob in p["objectives"] if set(services) & set(ob["services"])]
    if onsale_misses(p) and set(services) & set(p["onsale"]["services"]):
        seen.append((p["onsale"]["level"], p["onsale"]["name"]))
    return max(seen, key=lambda x: order.index(x[0])) if seen else ("正常", "沒有對應的目標")


if __name__ == "__main__":
    p = read(HERE / "policy.json")
    print("[三個功能，用 2/28 為止的資料判定]")
    for name, services, due in FEATURES:
        level, why = verdict(p, services)
        print("  " + pad(name, 20) + pad(f"答應 {due}", 12) + pad(SAY[level], 28) + f"← {why}：{level}")
