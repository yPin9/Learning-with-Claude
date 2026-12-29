"""接班表檢查：每個關鍵位子有沒有人真的接得住。用法：coverage.py [表.csv] [哪一天] [位子.csv]

步數沿用 Ch 7 的五步：1 看過、2 自己做且本人在旁、3 本人事後才看、4 本人不在時先處理、5 教會下一個人。
0 是只有名字。第 4 步以上才算接得住，這條線是作者訂的。
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import people, rows

HOLD, READY = "先不填", 4


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check(pos, table, today):
    short = lambda p: p["name"].replace("同事 ", "")
    ever, now = {short(p) for p in rows("people")}, {short(p) for p in people(on=today)}
    own = {p["position"]: p["owner"] for p in pos}
    bad = [] if pos and table else ["空表"]
    bad += [f"{k}：一個名字都沒有，也沒寫為什麼先不填" for k in own if k not in {r["position"] for r in table}]
    for r in table:
        k, n = r["position"], r["name"]
        if k not in own: bad.append(f"{k}：不在關鍵位子清單上"); continue
        if n == HOLD:
            if not (r["next"] and r["due"]): bad.append(f"{k}：先不填，要寫理由和哪天再填")
            continue
        if n not in ever: bad.append(f"{k}：人事表上沒有「{n}」"); continue
        if n not in now: bad.append(f"{k}：{n} 已經離職"); continue
        if n == own[k]: bad.append(f"{k}：{n} 就是現任，不算備援"); continue
        if r["step"] not in list("012345"): bad.append(f"{k}：{n} 沒寫到第幾步"); continue
        if r["step"] != "0" and not (r["proof"] and r["proof_on"]): bad.append(f"{k}：{n} 說到第 {r['step']} 步，沒有事件或日期")
        elif r["proof_on"] and datetime.fromisoformat(r["proof_on"]) > today: bad.append(f"{k}：{n} 的證據寫在未來")
        if not (r["next"] and r["due"]): bad.append(f"{k}：{n} 沒有下一步或期限")
    return bad


def best(k, table):
    c = [r for r in table if r["position"] == k and r["name"] != HOLD]
    return max(c, key=lambda r: int(r["step"])) if c else None


def chain(who, pos, table, gone=()):
    """這個人離開，空出哪些位子；接手的人原本的位子又會空出來。"""
    out = []
    for p in pos:
        if p["owner"] != who: continue
        r = best(p["position"], [x for x in table if x["name"] not in (*gone, who)])
        out.append((p["position"], r["name"] if r else None, int(r["step"]) if r else None))
        if r: out += chain(r["name"], pos, table, (*gone, who))
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "table_2027.csv"
    today = datetime.fromisoformat(sys.argv[2] if len(sys.argv) > 2 else "2027-02-25")
    pos, table = read(sys.argv[3] if len(sys.argv) > 3 else HERE / "positions.csv"), read(path)
    bad, names = check(pos, table, today), [r for r in table if r["name"] != HOLD]
    print(f"[{path.name}] {len(pos)} 個位子，{len(names)} 個名字；用 {today:%Y-%m-%d} 的人事表檢查")
    if bad:
        for title, key in (("已經離職", "已經離職"), ("就是現任", "就是現任"), ("沒寫到第幾步", "沒寫到第幾步")):
            print(f"  {title}：{sum(key in b for b in bad)} 個名字")
        print(f"✗ {len(bad)} 個問題", *(f"   - {b}" for b in bad[:4]), sep="\n")
        sys.exit(1)
    for p in pos:
        c = "；".join(f"{r['name']} 第 {r['step']} 步" for r in table if r["position"] == p["position"] and r["name"] != HOLD)
        print(f"  {p['position']}（{p['owner']}）｜{c or HOLD}")
    top = [int(b["step"]) if (b := best(p["position"], table)) else -1 for p in pos]
    print(f"✓ 格式通過。接得住（第 {READY} 步以上）{sum(t >= READY for t in top)} 個｜第 2～3 步 {sum(2 <= t < READY for t in top)} 個｜第 0～1 步 {sum(0 <= t < 2 for t in top)} 個｜先不填 {top.count(-1)} 個")
    print("[一個人離開，會空出什麼]")
    for who in dict.fromkeys(p["owner"] for p in pos) if len(sys.argv) > 3 else ("你", "宗翰", "P31"):
        print(f"  {who}｜" + "、".join(f"{k} ← {n or '沒有人'}" + (f"（第 {s} 步）" if n else "") for k, n, s in chain(who, pos, table)))
