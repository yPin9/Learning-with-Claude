"""主管寫程式：時間從哪裡來，一件工作要拖多久。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import hours, rows

LABEL = {"2026-01-12": "1 月（接手第二週）", "2026-05-11": "5 月（第四個月）"}


def runs(items):
    """把同一天、前後相連的寫程式時段併成一段，回傳每段小時數。"""
    out, last = [], None
    for r in sorted(items, key=lambda r: r["start"]):
        h = hours(r["start"], r["end"])
        if last == r["start"]:
            out[-1] += h
        else:
            out.append(h)
        last = r["end"]
    return out


if __name__ == "__main__":
    for week, label in LABEL.items():
        rs = [r for r in rows("calendar") if r["week"] == week]
        code = [r for r in rs if r["category"] == "寫程式"]
        total, seg = sum(hours(r["start"], r["end"]) for r in code), runs(code)
        held = sum(hours(r["start"], r["end"]) for r in code if r["planned"])
        fire = [r for r in rs if r["category"] == "審查與救火"]
        print(f"{label}  寫程式 {total:.0f} 小時（事先排好的 {held:.1f}），切成 {len(seg)} 段，兩小時以上的 {sum(h >= 2 for h in seg)} 段；"
              f"審查與救火 {len(fire)} 次，其中臨時的 {sum(not r['planned'] for r in fire)} 次")
        print(f"    一件要 30 個專注小時的工作：{30 / total:.1f} 週做完")
