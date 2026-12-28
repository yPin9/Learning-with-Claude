"""檢查 90 天計畫：每個行動有沒有證據、指標、負責人、停損條件，以及人日算不算得過去。
用法：uv run python ch38/check_plan.py [--move T3=60] 計畫.csv ...　（多份計畫共用同一批人，一起算；--move 試著把行動換到別的月）
有問題時 exit 1"""
import csv
import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
START, WORKDAYS = date(2027, 1, 4), {30: 22, 60: 17, 90: 21}  # 假設：第二段扣 5 天農曆春節
CAPACITY = {"研發": 30, "小安": 12, "產品": 18, "技術主管": 6, "旁聽": 6, "客服": 3}  # 整季可以拿來做這件事的人日，作者假設
NARROW = ("研發", "小安")                     # 逐月也要算得過去的角色；其他角色的工作散在整季，只看合計
BUFFER = 0.9          # 整季只排到九成，留一成給插隊的事
DAY = 8000
WEAK = {"I03-A2", "I03-A3", "I05-A1", "I05-A2", "I05-A3", "I05-A5"}  # 與 ch05/check_models.py 同一份
BASE = {"完成率=60.4%", "無錯完成率=42.5%"}
ANS = {f"{f.stem}-A{n}" for f in Path("data/interviews").glob("I0*.md") for n in re.findall(r"^- A(\d+)：", f.read_text(encoding="utf-8"), re.M)}
TICKETS = Counter(r["ux_id"] for r in rows("data/support_tickets.csv"))
BACKLOG = {r["id"]: float(r["effort_days"]) for r in rows("data/backlog.csv")}
ISO = r"\d{4}-\d{2}-\d{2}"


def judge(e):
    """一筆證據 → 強、線索、推論，或錯誤訊息。"""
    if e.startswith("推論："):
        return "推論"
    if m := re.fullmatch(r"(UX-\d+)=(\d+)", e):
        return "強" if TICKETS[m[1]] == int(m[2]) else f"{e} 對不上，資料裡是 {TICKETS[m[1]]} 張"
    if e in BASE or e in ANS - WEAK:
        return "強"
    return "線索" if e in WEAK or e in BACKLOG else f"找不到證據「{e}」"


def problems(r):
    ev = [judge(e) for e in r["evidence"].split("；") if e]
    if not ev:
        yield "沒有證據"
    yield from (e for e in ev if e not in ("強", "線索", "推論"))
    if ev and set(ev) <= {"線索"}:
        yield "證據只有線索（許願、假設式回答或轉述）"
    if re.search(r"、|和|大家|團隊", r["owner"]):
        yield f"負責人是「{r['owner']}」，要是一個人或一個角色"
    if "→" not in r["outcome"] or not re.search(r"\d{4}-\d{2}", r["outcome"]):
        yield f"成果「{r['outcome']}」沒有寫從哪裡到哪裡、何時判定"
    s = r["stop"]
    if s.startswith("不設停損："):
        if "答應" in s:
            yield "不設停損的理由是已經答應，這正是需要停損的情況"
    elif not (re.match(ISO, s) and "→" in s):
        yield f"停損「{s or '空白'}」要有日期、狀況，以及「→ 到時候做什麼」"
    lo = START + timedelta(days=int(r["phase"]) - 30)
    if not lo <= date.fromisoformat(r["due"]) < lo + timedelta(days=30):
        yield f"期限 {r['due']} 不在第 {int(r['phase']) - 29}～{r['phase']} 天"
    if "2027-03 的四週" in r["outcome"] and r["due"] >= "2027-03-01":
        yield "要用 3 月的資料判定，卻排在 3 月才上線"


args = sys.argv[1:]
move = dict(args.pop(args.index("--move") + 1).split("=") for _ in range(args.count("--move")))
files = [a for a in args if a != "--move"]
if __name__ == "__main__" and not files:
    print("沒有給計畫檔，不能當成通過")
    sys.exit(2)
bad, load, alone = 0, defaultdict(Counter), []
for f in files:
    plan = rows(f)
    print(f"[{Path(f).stem}] {len(plan)} 個行動")
    for r in plan:
        if r["id"] in move:
            r["phase"] = move[r["id"]]
            r["due"] = str(START + timedelta(days=int(r["phase"]) - 1))
        spent = {k: float(v) for k, v in (x.split(":") for x in r["days"].split(";"))}
        for k, v in spent.items():
            load[k][int(r["phase"])] += v
        if r["evidence"].startswith("推論"):
            alone.append(r["id"])
        for p in problems(r):
            bad += 1
            print(f"  ✗ {r['id']} {p}")
        if (b := r["backlog"]) and spent.get("研發", 0) != BACKLOG[b]:
            print(f"  註 {r['id']} 只做 {b} 的一部分：{spent['研發']:g}／{BACKLOG[b]:g} 人日")

print("[人日] 角色　　第 1–30 天　31–60 天　61–90 天　合計／整季可用")
for who, cap in CAPACITY.items():
    total = sum(load[who].values())
    if who not in NARROW:
        bad += total > cap
        print(f"  {who}　整季 {total:g}／{cap}{'！' if total > cap else ''}")
        continue
    limit = {p: cap * n / sum(WORKDAYS.values()) for p, n in WORKDAYS.items()}
    cell = [f"{load[who][p]:g}／{limit[p]:.1f}{'！' if load[who][p] > limit[p] + 0.05 else ''}" for p in WORKDAYS]
    over = total > cap * (BUFFER if who == "研發" else 1)
    bad += sum("！" in c for c in cell) + over
    print(f"  {who}　{'　'.join(cell)}　{total:g}／{cap}{'！' if over else ''}")
dev = sum(load["研發"].values())
print(f"[比例] 研發 {dev:g} 人日 = NT${dev * DAY:,.0f}，占 18 位工程人員整季 {18 * sum(WORKDAYS.values())} 人日的 {dev / 18 / sum(WORKDAYS.values()):.1%}")
if alone:
    print(f"[誠實欄] 只靠推論的行動：{'、'.join(alone)}")
print("PASS" if not bad else f"FAIL：{bad} 個問題")
sys.exit(1 if bad else 0)
