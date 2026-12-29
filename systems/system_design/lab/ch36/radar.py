"""檢查公司的技術雷達：每一項有沒有環、範圍、理由、負責人和日期。看不到理由好不好。
用法：python -m ch36.radar --today 2027-01-04 ch36/radar.csv [--board]
結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import argparse
import csv
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import costs, doc

RINGS = {"採用": "範圍內預設用它，不必問人", "試用": "進正式環境，但有期限和過關條件",
         "評估": "只准讀和在本機試", "退場": "不准新增，有最後一天"}
PEOPLE = {"文彬", "阿倫", "若薇", "柏翰", "思妤"}        # 負責人要是一個人，不是一個組
FASHION = ("大家都", "主流", "熱門", "趨勢", "潮流")       # 說的是別人，不是我們
MAX_CHECK = {"採用": 400}; OTHERS = 190                  # 下次檢查最多隔幾天
NOT_IN_USE = "沒有正式使用"


def day(text):
    try: return date.fromisoformat(text.strip())
    except ValueError: return None


def rows(path):
    with open(path, encoding="utf-8", newline="") as f: return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]


def flags(t):
    """tech.csv 看得出來的警訊。"""
    n, out = int(t["maintainers_inside"]), []
    if n <= 1: out.append("沒有人會" if n == 0 else "只有一人會")
    if t["status_upstream"] == "停止維護": out.append("上游停止維護")
    if int(t["incidents_12m"]): out.append(f"事故 {t['incidents_12m']}")
    return out


def check(radar, today, tech=None, exceptions=()):
    tech = {t["name"]: t for t in (tech or costs.read("tech.csv"))}; rep = doc.Report("技術雷達"); need = rep.need
    if not radar: return rep
    names = [r["name"] for r in radar]
    for n in tech: need(n in names, f"{n}：公司在用，雷達上沒有")
    for n in sorted(set(names)): need(names.count(n) == 1, f"{n}：出現 {names.count(n)} 次，不知道聽哪一個")
    reasons = [r["why"] for r in radar]
    for r in radar:
        n, ring, t = r["name"], r["ring"], tech.get(r["name"])
        if not need(ring in RINGS, f"{n}：沒有「{ring}」這個環"): continue
        need(r["scope"], f"{n}：沒寫範圍，用在哪裡算數？")
        need(len(r["why"]) >= 10, f"{n}：理由太短")
        need(not any(w in r["why"] for w in FASHION), f"{n}：理由說的是別人（{r['why']}）")
        need(reasons.count(r["why"]) == 1, f"{n}：理由和別項一模一樣")
        need(r["owner"] in PEOPLE, f"{n}：負責人要是一個人，現在是「{r['owner']}」")
        nxt, limit = day(r["next_check"]), MAX_CHECK.get(ring, OTHERS)
        need(nxt and 0 < (nxt - today).days <= limit, f"{n}：下次檢查日要在 {limit} 天內，而且還沒過")
        if ring != "採用":
            until = day(r["until"])
            need(until and until >= today, f"{n}：{ring}要有還沒過的最後一天")
        if ring in ("試用", "退場"): need(len(r["done"]) >= 10, f"{n}：沒寫怎樣算{'過關' if ring == '試用' else '退完'}")
        if t is None:
            need(ring in ("評估", "試用"), f"{n}：公司還沒用過，不能直接放{ring}"); continue
        need(ring != "評估" or t["used_by"].startswith(NOT_IN_USE), f"{n}：用過正式環境，不能放評估")
        if t["status_upstream"] == "停止維護": need(ring == "退場", f"{n}：上游停止維護，要退場")
        if ring == "採用" and int(t["maintainers_inside"]) <= 1:
            who, _, when = r["second"].partition(" "); d = day(when)
            need(who in PEOPLE and who != r["owner"] and d and d >= today, f"{n}：採用卻最多一個人會，要寫第二個人和日期")
    for e in exceptions:
        d = day(e["until"])
        need(e["owner"] in PEOPLE and len(e["why"]) >= 10 and e["scope"], f"例外 {e['name']}：要有範圍、理由、負責人")
        need(d and 0 <= (d - today).days <= OTHERS, f"例外 {e['name']}：到期日過了或超過 {OTHERS} 天")
    return rep


def board(radar):
    tech = {t["name"]: t for t in costs.read("tech.csv")}
    for ring, means in RINGS.items():
        print(f"{ring}：{means}")
        for r in (r for r in radar if r["ring"] == ring):
            last = f"，到 {r['until']}" if r["until"] else ""
            f = flags(tech[r["name"]]) if r["name"] in tech else ["還沒用過"]
            print(f"  {r['name']}｜{r['scope']}｜{r['owner']}{last}" + (f"｜{'、'.join(f)}" if f else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--today", required=True); ap.add_argument("--board", action="store_true")
    a = ap.parse_args(); path = Path(a.path)
    if not path.exists(): print(f"ERROR 找不到 {path}"); sys.exit(2)
    data, ex = rows(path), path.with_name("exceptions.csv")
    if a.board: board(data)
    rep = check(data, date.fromisoformat(a.today), exceptions=rows(ex) if ex.exists() else ()); rep.name = str(path)
    sys.exit(rep.finish())
