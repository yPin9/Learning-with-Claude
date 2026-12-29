"""動筆之前先看的數字。用法：uv run python final/brief.py items｜days｜crowd｜weeks <資料夾>"""
import json
import sys
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import crowd                                                          # noqa: E402
import evaluate as E                                                  # noqa: E402
from ch02.text import pad                                             # noqa: E402

RANK = {"pay": 20, "order": 12, "map": 6, "report": 2}
PAY = {"pay_timeout": 8, "pay_slots": 30}
SETS = {
    "二月的設定": {},
    "只加機器到 18 台": {"seat_machines": 18, "zones": 3},
    "重試預算＋分級": {"retry_budget": 0.1, "shed": RANK},
    "同上＋付安隔艙": {"retry_budget": 0.1, "shed": RANK, **PAY},
    "再加到 12 台、三區": {"retry_budget": 0.1, "shed": RANK, **PAY, "seat_machines": 12, "zones": 3},
    "預算＋隊伍上限＋15 台、三區": {"retry_budget": 0.1, "seat_queue": 20, **PAY, "seat_machines": 15, "zones": 3},
}


def items():
    print("[45 項想做的事] 人日與每月現金是假設")
    print("  編號  " + pad("什麼", 42) + pad("組", 11) + "人日  每月萬  要先做  行動項")
    for k, r in E.ITEMS.items():
        print(f"  {k}   " + pad(r["name"], 42) + pad(r["group"], 11) + f"{r['days']:4.0f}  {r['month'] or '':>6}  {pad(' '.join(r['needs']), 6)}  {' '.join(r['closes'])}".rstrip())
    small = [r for r in E.ITEMS.values() if r["days"] < 100]
    print(f"  全部 {sum(r['days'] for r in E.ITEMS.values()):.0f} 人日；拿掉超過 100 人日的三項，還有 {sum(r['days'] for r in small):.0f}")
    pool = E.GOAL["people"] * E.GOAL["share"] * 65
    print(f"  能用的：26 人 × 20% × 65 個工作天 ＝ {pool:.0f}，留 {E.GOAL['reserve']} 給新的行動項，剩 {pool - E.GOAL['reserve']:.0f}")


def days():
    print("[九十天內與旺季之前會到期的] 照最晚動手日排")
    lim = lambda k, r: E.SEASON - timedelta(days=30) if k == "E-06" else E.last_start(r)
    for k, r in sorted(E.OWNED.items(), key=lambda x: lim(*x)):
        print(f"  {lim(k, r):%m-%d} 前動手  {r['expires'][5:]} 到期  {k}  {pad(r['name'], 24)}{pad(r['used_by'], 18)}{r['owner'] or '沒有負責人'}")
    print("[五月做完的證據，到十一月十二日還算不算數] 天數上限來自 Ch 43")
    for k, what in E.STEPS.items():
        limit = E.PRR[k][2]
        print(f"  {pad(what, 34)}{limit:4} 天內有效 → 最早 {E.SEASON - timedelta(days=limit):%m-%d} 做的才算")


def table():
    jobs = [(json.dumps({**crowd.NOW, **c}), s, x) for c in SETS.values() for s in crowd.SCENES for x in crowd.SEEDS]
    got = iter(list(E.pool().map(crowd.one, jobs)))
    print("[兩倍人潮，來的人買到多少] 三個種子取最差；＊＝故障過後沒有恢復")
    print("  " + pad("", 30) + "".join(pad(s, 10, True) for s in crowd.SCENES) + "  （選到座位）  沒故障時每一步")
    for name in SETS:
        line, step, seen = "", 0, 0
        for s in crowd.SCENES:
            r = [next(got) for _ in crowd.SEEDS]
            step = min(x["step"] for x in r) if s == "沒有故障" else step
            seen = min(x["picked"] for x in r)
            line += pad(f"{min(x['bought'] for x in r):.0%}" + ("＊" if not all(x["back"] for x in r) else "　"), 10, True)
        print("  " + pad(name, 30) + line + f"  {seen:12.0%}  {step:14.1%}")


def weeks(folder):
    p = json.loads((Path(folder) / "plan.json").read_text(encoding="utf-8"))
    now = E.doing(p)
    print(f"[{folder}：每週要多少人日]")
    print("  週一    全部                          平台  後端  行動  前端與 QA")
    cols = [E.weekly(now, g) for g in (None, *E.GOAL["groups"])]
    for i, w in enumerate(E.WEEKS):
        mark = "　開賣" if any(w <= o < w + timedelta(days=7) for o in E.ONSALES) else ""
        print(f"  {w:%m-%d}  {cols[0][i]:4.1f} {pad('▇' * round(cols[0][i] / 1.3), 22)}  {cols[1][i]:4.1f}  {cols[2][i]:4.1f}  {cols[3][i]:4.1f}  {cols[4][i]:4.1f}{mark}")
    print("  上限    26.0                          10.0  15.0   4.0   5.0")


if __name__ == "__main__":
    what = sys.argv[1:2]
    if what == ["weeks"] and len(sys.argv) == 3:
        weeks(sys.argv[2])
    elif len(sys.argv) == 2 and what[0] in ("items", "days", "crowd"):
        {"items": items, "days": days, "crowd": table}[what[0]]()
    else:
        sys.exit(__doc__)
