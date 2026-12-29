"""八份備份：多久沒成功、多久沒還原過、和本尊放在一起嗎、還原要多久。清單是 2027-03-01 零點匯出的。"""
import sys
from datetime import date, datetime

from ch02.text import pad
from srelab.data import rows

NOW = datetime(2027, 3, 1)


def hours(m):
    return f"{m / 60:.1f} 小時" if m >= 90 else f"{m:.0f} 分"


def speed(rs):
    """量過的還原速度（GB／分）。拿掉 1 GB 的小東西，那種量到的是準備時間。取最慢的。"""
    xs = [float(r["size_gb"]) / float(r["restore_minutes_measured"]) for r in rs if r["restore_minutes_measured"] and float(r["size_gb"]) > 10]
    if not xs:
        sys.exit("沒有任何一份量過還原時間，不能估")
    return min(xs)


def look(r, gb_per_min):
    late = (NOW - datetime.fromisoformat(r["last_success"])).total_seconds() / 3600 / float(r["schedule_hours"])
    tested = (NOW.date() - date.fromisoformat(r["last_restore_test"])).days if r["last_restore_test"] else None
    known = r["restore_minutes_measured"]
    return {"late": late, "tested": tested, "restore": f"{hours(float(known))}（量過）" if known else f"不知道，估 {hours(float(r['size_gb']) / gb_per_min)}"}


if __name__ == "__main__":
    rs = rows("backups")
    v = speed(rs)
    print("[八份備份] " + f"{NOW:%Y-%m-%d %H:%M}")
    print("  " + pad("資料", 18) + pad("級", 4) + pad("離上次成功", 22) + pad("上次還原演練", 14) + pad("還原要多久", 24) + "放在同一個帳號")
    for r in rs:
        x = look(r, v)
        gap = (NOW - datetime.fromisoformat(r["last_success"])).total_seconds() / 3600
        age = f"{gap / 24:.0f} 天" if gap > 48 else f"{gap:.0f} 小時"
        print("  " + pad(r["dataset"], 18) + pad(r["tier"], 4) + pad(age + (f"（漏了 {int(x['late'])} 次）" if x["late"] > 1.05 else ""), 22)
              + pad(f"{x['tested']} 天前" if x["tested"] is not None else "從來沒有", 14) + pad(x["restore"], 24) + ("是" if r["same_account"] == "yes" else "否"))
    a = [r for r in rs if r["tier"] == "A"]
    print(f"[A 級 {len(a)} 份] 做過還原演練的 {sum(bool(r['last_restore_test']) for r in a)} 份，放在另一個帳號的 {sum(r['same_account'] == 'no' for r in a)} 份")
    print(f"[估計的依據] 每分鐘 {v:.2f} GB，取自做過演練的兩份裡比較慢的；機器、網路或索引不同就不準")
