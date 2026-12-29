"""把一條標準寫進改善計畫之前，先拿同一把尺量隊上其他人。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, rows

NAME = {p["person_id"]: p["name"] for p in rows("people")}
FAILED = {d["deploy_id"] for d in rows("deploys") if d["failed"]}
PRS = [p for p in rows("prs") if p["team"] == "派車隊"]
back = lambda p: p["deploy_id"] in FAILED     # 變更搭上一次失敗的部署；分不出是同一車的哪一個變更害的


def table(start, end):
    out = {}
    for p in between(PRS, "opened", start, end):
        n, k = out.get(p["author"], (0, 0))
        out[p["author"]] = (n + 1, k + back(p))
    return out


def clean_windows(weeks=10, start=D(2025, 7, 7), end=D(2026, 6, 29)):
    """俊傑以外的六個人，每一段連續十週裡，『一件都沒有被退回』的比例。"""
    ok = total = 0
    others = {p["author"] for p in PRS} - {"P07"}
    for who in others:
        a = start
        while a + timedelta(weeks=weeks) <= end:
            w = [p for p in between(PRS, "opened", a, a + timedelta(weeks=weeks)) if p["author"] == who]
            if w:
                total += 1; ok += not any(map(back, w))
            a += timedelta(weeks=1)
    return ok, total


if __name__ == "__main__":
    t = table(D(2026, 5, 1), D(2026, 7, 1))
    print("[5～6 月] 送出的變更｜搭上失敗部署的｜占比")
    for who, (n, k) in sorted(t.items(), key=lambda x: -x[1][1] / x[1][0]):
        print(f"  {NAME[who]}  {n:2d}｜{k}｜{k / n:.0%}")
    n, k = map(sum, zip(*(v for w, v in t.items() if w != "P07")))
    print(f"  俊傑以外六人合計 {k}/{n}＝{k / n:.0%}")
    mine = [p for p in between(PRS, "opened", D(2026, 5, 1), D(2026, 7, 1)) if p["author"] == "P07" and back(p)]
    for d in sorted({p["deploy_id"] for p in mine}):
        car = [p for p in PRS if p["deploy_id"] == d]
        print(f"  {d} 這一車有 {len(car)} 個變更，俊傑的 {sum(p['author'] == 'P07' for p in car)} 個（{'、'.join(p['pr_id'] for p in mine if p['deploy_id'] == d)}）")
    ok, total = clean_windows()
    print(f"[十週零退回做得到嗎] 其他六人過去一年的每一段十週：{total} 段裡有 {ok} 段是零（{ok / total:.0%}）")
    print("[計畫開始前後] 俊傑每週送出的變更：" + "、".join(f"{a:%m-%d} 起 {sum(p['author'] == 'P07' for p in between(PRS, 'opened', a, a + timedelta(weeks=1)))}" for a in (D(2026, 6, 29) + timedelta(weeks=i) for i in range(6))))
    cal = [c for c in rows("calibration") if c["period"] == "2025H2" and c["team"] == "帳務隊"]
    print("[調隊那半年] 家豪在 2025H2 給的提案：" + "、".join(f"{NAME[c['person_id']]} {c['proposed']}" for c in sorted(cal, key=lambda c: -c["proposed"])))
