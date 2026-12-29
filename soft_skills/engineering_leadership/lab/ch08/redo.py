"""把一份「砍六小時」的計畫套到 10 月那一週，檢查它是不是真的、代價落在誰身上。

用法：uv run python ch08/redo.py ch08/plan_good.csv
0＝通過、1＝有問題、2＝沒給檔案。查不到的：對方有沒有空、砍掉的事到底重不重要。
"""
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import LUNCH, NIGHT, facts, load, size

GOAL, PER_PERSON = 6.0, 1.5  # 至少砍幾小時、一個人最多接幾小時


def apply(plan, week="2026-10-12"):
    """回傳（新的一週, 砍掉的小時數, 每個人接了幾小時, 問題清單）。"""
    cal, bad, cut, took, moves = {r["start"]: r for r in load(week)}, [], 0.0, defaultdict(float), []
    if not plan:
        raise ValueError("計畫是空的")
    for n, p in enumerate(plan, 2):
        s = datetime.fromisoformat(p["start"])
        r = cal.pop(s, None)
        if r is None:
            bad.append(f"第 {n} 行：{p['start']} 沒有這一段行程，砍不到東西"); continue
        if p["action"] == "搬":
            t = datetime.fromisoformat(p["to"])
            moves.append(dict(r, start=t, end=t + (r["end"] - r["start"]))); continue
        if p["action"] not in ("砍掉", "交出", "合併"):
            bad.append(f"第 {n} 行：看不懂「{p['action']}」")
        cut += size(r)
        if not p["cost"]:
            bad.append(f"第 {n} 行：沒有寫代價")
        if p["action"] == "交出":
            if not p["who"]:
                bad.append(f"第 {n} 行：交給誰？")
            took[p["who"]] += size(r)
        if r["category"] in ("一對一", "規劃與寫作"):
            bad.append(f"第 {n} 行：砍的是「{r['category']}」，這兩類是要保住的")
    new = sorted(list(cal.values()) + moves, key=lambda r: r["start"])
    for a, b in zip(new, new[1:]):
        if b["start"] < a["end"]:
            bad.append(f"{b['start']:%m-%d %H:%M} 重疊")
    for r in new:
        if r["start"].hour < LUNCH[1] and r["end"].hour + r["end"].minute / 60 > LUNCH[0] and r["start"].hour >= 9:
            bad.append(f"{r['start']:%m-%d %H:%M} 占到午休")
    if cut < GOAL:
        bad.append(f"砍了 {cut:.1f} 小時，不到 {GOAL:.0f} 小時")
    bad += [f"{w} 一個人接了 {h:.1f} 小時，超過 {PER_PERSON}" for w, h in took.items() if h > PER_PERSON]
    return new, cut, took, bad


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法：redo.py 計畫.csv"); sys.exit(2)
    with open(sys.argv[1], encoding="utf-8", newline="") as f:
        new, cut, took, bad = apply(list(csv.DictReader(f)))
    a, b = facts(load("2026-10-12")), facts(new)
    if abs(a["total"] - b["total"] - cut) > 1e-9:
        bad.append(f"總時數對不起來：{a['total']} - {cut} ≠ {b['total']}")
    print(f"{'✗' if bad else '✓'} {Path(sys.argv[1]).name}：拿掉 {cut:.1f} 小時" + (f"，{len(bad)} 個問題" if bad else ""))
    for x in bad:
        print("   -", x)
    if not bad:
        print(f"  一週           {a['total']:.0f} → {b['total']:.0f} 小時")
        print(f"  18 點以後       {a['night']:.0f} → {b['night']:.0f} 小時（剩下的：" + "、".join(sorted({r['category'] for r in new if r['start'].hour >= NIGHT})) + "）")
        print(f"  規劃最長一段      {a['think_max'] * 60:.0f} → {b['think_max'] * 60:.0f} 分，{a['think_n']} 段 → {b['think_n']} 段")
        print(f"  換類別         {a['switches']} → {b['switches']} 次")
        print(f"  上班時段的空白     {len(a['blank'])} → {len(b['blank'])} 段")
        print("  落到別人身上      " + "、".join(f"{w} {h:.1f}" for w, h in took.items()) + f"，共 {sum(took.values()):.1f} 小時")
    sys.exit(1 if bad else 0)
