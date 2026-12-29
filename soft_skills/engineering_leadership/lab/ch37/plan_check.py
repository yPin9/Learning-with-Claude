"""檢查溝通順序。看得到漏了誰、誰太晚知道；看不到話說得好不好。用法：plan_check.py 檔案.csv"""
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import people

TEAM, START = "平台隊", datetime(2027, 3, 22)
BOSSES = ["宗翰", "文傑", "詩涵", "家豪"]


def load(path):
    out = list(csv.DictReader(open(path, encoding="utf-8")))
    if not out:
        raise ValueError(f"{path} 沒有任何一列")
    return [dict(r, when=datetime.fromisoformat(r["when"])) for r in out]


def workdays(a, b):
    """a 的隔天到 b，有幾個週一到週五（沒有扣國定假日）。"""
    return sum((a.date() + timedelta(i)).weekday() < 5 for i in range(1, (b.date() - a.date()).days + 1))


def check(rows):
    bad, at = [], {r["who"]: r["when"] for r in rows}
    if "全工程" not in at:
        return ["沒有對全工程公布的那一列"]
    out = at["全工程"]
    names = [p["person_id"] for p in people(on=out, team=TEAM, ic=True)]
    if miss := [n for n in names if at.get(n, out) >= out]:
        bad.append(f"{TEAM}有 {len(miss)} 個人要從公告才知道：{'、'.join(miss)}")
    if miss := [n for n in BOSSES if at.get(n, out) >= out]:
        bad.append(f"主管比團隊晚知道，會被問倒：{'、'.join(miss)}")
    if not any(r["impact"] == "核准" and r["who"] == "慧敏" for r in rows):
        bad.append("人資不在名單上，勞動條件沒有人確認")
    for r in rows:
        if r["impact"] in "32" and r["how"] == "書面":
            bad.append(f"{r['who']}：工作會變的人，不能只收到一封信")
        if r["impact"] == "3" and workdays(r["when"], out) < 3:
            bad.append(f"{r['who']}：影響最大的人，公布前只有 {workdays(r['when'], out)} 個工作天可以想")
    for hi, lo in (("3", "2"), ("2", "1")):
        a, b = [r["when"] for r in rows if r["impact"] == hi], [r["when"] for r in rows if r["impact"] == lo]
        if a and b and max(a) >= min(b):
            bad.append(f"影響 {hi} 的人裡，有人比影響 {lo} 的人還晚知道")
    if first := [r["when"] for r in rows if r["impact"] in "21"]:
        if out - min(first) > timedelta(hours=9):
            bad.append("從第一批同事知道到公布，隔了超過一個上班日")
    if out.weekday() == 4 or out.hour >= 16:
        bad.append(f"公布時間 {out:%m/%d %H:%M}：大家帶著問題下班，沒有人可以問")
    if workdays(out, START) < 3:
        bad.append(f"公布到生效只有 {workdays(out, START)} 個工作天")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：plan_check.py 檔案.csv"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad = check(load(a)); fail += bool(bad)
        print(("✗ " if bad else "✓ ") + Path(a).name + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(bool(fail))
