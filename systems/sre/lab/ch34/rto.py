"""整個雲端區域不見時，多久能再賣票、會弄丟多久的資料。每一步寫範圍和依據；不知道的不准假裝知道。"""
from ch02.text import pad
from ch33.audit import hours, speed
from srelab.data import rows

BACKUPS = {r["dataset"]: r for r in rows("backups")}
V = speed(BACKUPS.values())
CLAIM_RTO, CLAIM_RPO = 4 * 60, 15                             # 去年的客戶問卷上寫的（虛構）


def found():
    """不是由告警發現的事故，中位數花了幾分鐘才發現。監控跟著區域一起不見時，用這個比較實際。"""
    xs = sorted(int(r["detect_min"]) for r in rows("incidents") if r["detected_by"] != "alert")
    return xs[0], xs[len(xs) // 2]


def restore(name):
    r = BACKUPS[name]
    if r["restore_minutes_measured"]:
        m = float(r["restore_minutes_measured"])
        return m, m, "量過"
    m = float(r["size_gb"]) / V
    return m / 2, m * 2, "估計，差兩倍都不奇怪"


# 步驟: (要先做完哪些, 最快幾分鐘, 最慢幾分鐘, 依據)。標「假設」的請換成你量到的
STEPS = {
    "發現": ((), *found(), "去年沒有告警的那幾起"),
    "決定要啟動": (("發現",), 5, 22, "INC-25 從第一張告警到有人指揮是 22 分"),
    "新區域的網路、權限、配額": (("決定要啟動",), 30, 480, "沒有人知道"),
    "還原 config-repo": (("決定要啟動",), *restore("config-repo")),
    "把服務裝起來": (("新區域的網路、權限、配額", "還原 config-repo"), 30, 120, "假設"),
    "還原 seats-db": (("新區域的網路、權限、配額",), *restore("seats-db")),
    "還原 orders-db": (("新區域的網路、權限、配額",), *restore("orders-db")),
    "驗證資料": (("還原 seats-db", "還原 orders-db", "把服務裝起來"), 15, 60, "假設，第一次做"),
    "付安放行新的來源位址": (("新區域的網路、權限、配額",), 10, 1440, "沒有人知道"),
    "網域改指過去": (("驗證資料", "付安放行新的來源位址"), 5, 60, "假設，要登得進網域帳號"),
}


# 平常先做掉的兩件事：新區域的帳號與配額先開好、付安先登記新位址
READY = {"新區域的網路、權限、配額": (5, 15), "付安放行新的來源位址": (0, 0)}


def path(col, ready=None):
    """關鍵路徑：每一步等最慢的前置。回傳總時間與走過的步驟。"""
    end, via = {}, {}
    for s, (need, *cost, _) in STEPS.items():
        cost = (ready or {}).get(s, cost)
        last = max(need, key=end.get, default=None)
        end[s], via[s] = (end[last] if last else 0) + cost[col], last
    s = max(end, key=end.get)
    total, line = end[s], []
    while s:
        line.append(s)
        s = via[s]
    return total, line[::-1]


if __name__ == "__main__":
    lost = [n for n, r in BACKUPS.items() if r["same_account"] == "yes"]
    print(f"[今天，區域整個不見] 八份備份裡 {len(lost)} 份在同一個區域、同一個帳號，跟著不見")
    print(f"  拿得到的只有：{'、'.join(n for n in BACKUPS if n not in lost)}。多久能恢復？要等區域回來；回不來就沒有答案")
    print("[假設備份已經放在另一個區域] 再賣票之前要做完的事")
    print("  " + pad("步驟", 28) + pad("最快", 11) + pad("最慢", 11) + "依據")
    for s, (_, lo, hi, why) in STEPS.items():
        print("  " + pad(s, 28) + pad(hours(lo), 11) + pad(hours(hi), 11) + why)
    for name, col in (("都很順", 0), ("都不順", 1)):
        t, line = path(col)
        print(f"  {name}：{hours(t)}　最長的一條路：{' → '.join(line)}")
    best, worst = path(0)[0], path(1)[0]
    print(f"[對照問卷上寫的 {CLAIM_RTO // 60} 小時] " + ("最順也做不到" if best > CLAIM_RTO else "都不順也做得到" if worst <= CLAIM_RTO else f"要每一步都順才做得到，都不順是它的 {worst / CLAIM_RTO:.1f} 倍"))
    a, b = path(0, READY)[0], path(1, READY)
    print(f"[先把新區域的配額和付安的登記辦好] 都很順 {hours(a)}，都不順 {hours(b[0])}　最長的一條路變成：{' → '.join(b[1][-3:])}")
    print(f"[對照問卷上寫的「最多弄丟 {CLAIM_RPO} 分鐘」] 備份一輪多久，最壞就弄丟多久")
    for n in ("orders-db", "seats-db", "tickets-db", "gate-lists", "report-warehouse"):
        h = float(BACKUPS[n]["schedule_hours"])
        print("  " + pad(n, 18) + pad(f"{h:.0f} 小時", 11) + ("做得到" if h * 60 <= CLAIM_RPO else f"是問卷的 {h * 60 / CLAIM_RPO:.0f} 倍"))
