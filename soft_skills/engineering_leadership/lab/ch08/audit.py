"""行事曆稽核：三週，看時間去哪、碎成幾段、晚上在做什麼、有沒有空白。"""
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import hours, rows

LABEL = {"2026-01-12": "1 月 剛接派車隊", "2026-05-11": "5 月 第四個月", "2026-10-12": "10 月 工程總監"}
NIGHT, LUNCH = 18, (12, 13)


def load(week):
    rs = sorted((dict(r) for r in rows("calendar") if r["week"] == week), key=lambda r: r["start"])
    if not rs:
        raise ValueError(f"{week} 沒有任何行程")
    return rs


def size(r):
    return hours(r["start"], r["end"])


def segments(rs):
    """同一天、同一類、前後相連的行程併成一段。"""
    out = []
    for r in sorted(rs, key=lambda r: r["start"]):
        if out and out[-1]["end"] == r["start"] and out[-1]["category"] == r["category"]:
            out[-1]["end"] = r["end"]
        else:
            out.append(dict(r))
    return out


def blanks(rs, least=0.5):
    """每天 9～18 點、扣掉午休之後，沒有排東西的空檔（小時）。"""
    out = []
    for day in sorted({r["start"].date() for r in rs}):
        at = lambda h: datetime.combine(day, datetime.min.time()) + timedelta(hours=h)
        for a, b in ((at(9), at(LUNCH[0])), (at(LUNCH[1]), at(NIGHT))):
            t = a
            for r in [r for r in rs if r["start"] < b and r["end"] > a] + [dict(start=b, end=b)]:
                if hours(t, r["start"]) >= least:
                    out.append(hours(t, r["start"]))
                t = max(t, r["end"])
    return out


def facts(rs):
    seg, plan = segments(rs), [r for r in rs if r["category"] == "規劃與寫作"]
    think = segments(plan)
    return dict(total=sum(map(size, rs)), night=sum(size(r) for r in rs if r["start"].hour >= NIGHT), switches=len(seg) - len({r["start"].date() for r in rs}),
                unplanned=sum(size(r) for r in rs if not r["planned"]), blank=blanks(rs), think=sum(map(size, plan)), think_n=len(think),
                think_max=max(map(size, think)), think_held=sum(size(r) for r in plan if r["planned"]))


if __name__ == "__main__":
    for week, name in LABEL.items():
        rs = load(week)
        f = facts(rs)
        print(f"[{name}] 一週 {f['total']:.0f} 小時，其中 18 點以後 {f['night']:.0f} 小時；臨時冒出來的 {f['unplanned']:.0f} 小時")
        print(f"  換類別 {f['switches']} 次；上班時段裡 30 分鐘以上的空白 {len(f['blank'])} 段")
        print(f"  規劃與寫作 {f['think']:.1f} 小時，切成 {f['think_n']} 段，最長 {f['think_max'] * 60:.0f} 分；事先排好的 {f['think_held']:.1f} 小時")
    rs = load("2026-10-12")
    by = defaultdict(float)
    for r in rs:
        if r["start"].hour >= NIGHT:
            by[r["category"]] += size(r)
    print("[10 月 18 點以後] " + "、".join(f"{k} {v:.1f}" for k, v in sorted(by.items(), key=lambda x: -x[1])) + " 小時")
    held = [r for r in rs if r["start"].hour >= NIGHT and r["planned"]]
    print(f"  其中事先就排在晚上的 {sum(map(size, held)):.1f} 小時")
    extra = facts(rs)["total"] - 40
    print(f"[換算] 如果每週都這樣：比 40 小時多 {extra:.0f} 小時，30 天約多 {extra * 30 / 7:.0f} 小時（只算行事曆上看得到的）")
    late = lambda p: p["first_review"].hour >= 19 or p["first_review"].hour < 8
    seen = [p for p in rows("prs") if p["team"] == "派車隊" and p["first_review"]]
    a, b = ([late(p) for p in seen if (p["reviewer"] == "P04") == k] for k in (True, False))
    print(f"[試了但不能用] 首次審查落在 19 點到隔天 8 點：承恩 {sum(a) / len(a):.1%}、其他人 {sum(b) / len(b):.1%}（合成資料沒有模擬作息）")
