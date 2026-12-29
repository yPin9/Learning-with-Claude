"""Final 用得到的數字，全部從資料重算。check.py 也用這一份，所以教材、解答與檢查看到的是同一組。
用法（在 lab/ 底下）：uv run python final/facts.py [churn|ai|goal|slo|tender|load 目錄 ...]"""
import csv
import math
import sys
from collections import Counter
from pathlib import Path

from scipy.stats import poisson

HERE, LAB = Path(__file__).resolve().parent, Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / x) for x in ("ch06", "ch21")]
from interval import adjusted  # noqa: E402  Ch 6 的小樣本區間
from metrics import A, METRICS  # noqa: E402  Ch 21 的指標定義

rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
TICKETS = rows(LAB / "data/support_tickets.csv")
CHURN, TRIAL = rows(HERE / "scenario/churn.csv"), rows(HERE / "scenario/ai_trial.csv")
WORK = {r["id"]: {**r, **{k: int(r[k]) for k in ("ui", "api", "design")}, "needs": [x for x in r["needs"].split("；") if x]}
        for r in rows(HERE / "scenario/work.csv")}
CAP = {int(r["month"]): {k: int(r[k]) for k in ("ui", "api", "design")} for r in rows(HERE / "scenario/capacity.csv")}
SHIP = {int(r["month"]): r["ship"] for r in rows(HERE / "scenario/capacity.csv")}
CEILING = 0.9 * sum(c["ui"] + c["api"] for c in CAP.values())            # M4：最多排九成
TENANTS, USUAL = 400, 6                                                 # 案例設定：租戶數、平常每月離開幾家
sent, ok = [a for a in A if a["sent"]], [a for a in A if a["ok"]]
BAD = len(sent) - len(ok)                                               # 送出過、最後沒訂到
clean = sum(a["ok"] and not a["err"] for a in A)
planted = [r for r in TRIAL if r["planted_error"] == "1"]
seen = sum(r["action"] == "修改" for r in planted)
fine = [r for r in TRIAL if r["planted_error"] == "0"]
by_month, why = Counter(r["left_month"] for r in CHURN), Counter(r["reason"] for r in CHURN)
navs = [p for p in (LAB / "app/public").glob("*.html") if "<nav" in p.read_text(encoding="utf-8")]
pct = lambda ci: f"{100 * ci[0]:.0f}～{100 * ci[1]:.0f}%"


def noclean(f):
    """假設 f 比例的 E-4012 在送出前就被擋下，無錯完成率變多少（算式同 Ch 21 的 target.py）。"""
    first = Counter(a["first"] for a in A if a["err"])
    return 100 * (clean + f * first["E-4012"] * clean / (clean + first["E-4090"])) / len(A)


def budget(slo):
    """SLO（%）→ 四週容許幾次失敗、現在用掉幾成。"""
    room = (100 - slo) / 100 * len(sent)
    return room, 100 * BAD / room


# 證據可以引用的重算值。寫法：名稱=值
EVIDENCE = {**{k: str(v) for k, v in Counter(r["ux_id"] for r in TICKETS).items() if k != "NA"},
            **{k: f"{100 * (v := f())[0] / v[1]:.1f}%" for k, f in METRICS.items() if k.endswith("率")},
            "送出後訂到的比例": f"{100 * len(ok) / len(sent):.1f}%",
            "第一個錯是E-4012": f"{sum(a['first'] == 'E-4012' for a in A)}次",
            "三個月離開": f"{len(CHURN)}家", "11月離開": f"{by_month['2026-11']}家",
            "離開原因沒有填": f"{why['沒有填']}家", "離開原因是不好用": f"{why['不好用']}家", "改用別家": f"{why['改用別家']}家",
            "種的錯被看出來": f"{seen}/{len(planted)}", "導覽份數": f"{len(navs)}份"}


def churn():
    print("[離開的客戶] " + "、".join(f"{m} {n} 家" for m, n in by_month.items()) + f"，合計 {len(CHURN)} 家、每月月費 NT${sum(int(r['monthly_fee']) for r in CHURN):,}")
    n = by_month["2026-11"]
    print(f"  如果平常每月 {USUAL} 家，單靠運氣出現 {n} 家以上的機率 {poisson.sf(n - 1, USUAL):.1%}；三個月裡至少有一個月這樣 {1 - poisson.cdf(n - 1, USUAL) ** 3:.1%}")
    print("  業務選的原因：" + "、".join(f"{k} {v}" for k, v in why.most_common()))
    gone, talk = {r["tenant"] for r in CHURN}, {r["tenant"] for r in TICKETS if r["ux_id"] != "NA"}
    x, y, m, k = len(gone & talk), len(talk - gone), len(gone), TENANTS - len(gone)
    a, b = x / m, y / k
    h = 1.96 * math.sqrt(a * (1 - a) / m + b * (1 - b) / k)
    print(f"  三個月內開過體驗類客服單：離開的 {x}/{m}＝{a:.0%}，留下的 {y}/{k}＝{b:.0%}；差 {100 * (a - b):+.0f} 個百分點，95% 區間 {100 * (a - b - h):+.0f}～{100 * (a - b + h):+.0f}")


def ai():
    print(f"[AI 原型試用] 種了 {len(planted)} 個錯，被看出來 {seen} 個＝{seen / len(planted):.0%}（95% 區間 {pct(adjusted(seen, len(planted)))}）")
    print(f"  沒有錯的提案 {len(fine)} 張，被改掉 {sum(r['action'] == '修改' for r in fine)} 張")
    print("  下一次種 24 個，看出幾個才算過關：" + "、".join(f"{k} 個＝{pct(adjusted(k, 24))}" for k in (14, 16, 18, 20)))


def goal():
    print("[主目標] 假設某個比例的 E-4012 在送出前就被擋下")
    print("  擋下 → 無錯完成率：" + "、".join(f"{f:.0%} → {noclean(f):.1f}%" for f in (0, .1, .25, .5)))


def slo():
    print(f"[SLO 選多少] SLI＝送出過表單的嘗試，最後訂到：{len(ok)}/{len(sent)}＝{100 * len(ok) / len(sent):.1f}%，四週失敗 {BAD} 次")
    for s in (70, 72, 74, 75):
        room, used = budget(s)
        print(f"  SLO {s}%：容許 {room:.0f} 次，用掉 {used:.0f}%{'，第一天就超支' if used > 100 else ''}")


def tender():
    days = lambda ids: sum(WORK[i]["ui"] + WORK[i]["api"] for i in ids)
    p1, p2 = days(("S31", "S32", "S33", "S34", "S35")), days(("S36",))
    print(f"[標案] 第一期 {p1} 人日、第二期 {p2} 人日；第二期落在下兩季，平常一季 30 人日，等於先用掉 {p2 / 60:.0%}")


def load(d):
    """一份計畫的逐月用量。回傳 {月: {ui, api, design}}。"""
    use = {m: Counter() for m in CAP}
    for r in rows(Path(d) / "3-slices.csv") + rows(Path(d) / "4-tech.csv"):
        if r["month"] in ("1", "2", "3") and r["id"] in WORK:
            use[int(r["month"])].update({k: WORK[r["id"]][k] for k in ("ui", "api", "design")})
    return use


def show(d):
    use = load(d)
    print("[逐月累計] 用掉／可用　　前端　後端　小安（畫面設計）")
    for m in CAP:
        cum = lambda k: f"{sum(use[x][k] for x in CAP if x <= m)}／{sum(CAP[x][k] for x in CAP if x <= m)}"
        print(f"  到 {SHIP[m]}　{cum('ui')}　{cum('api')}　{cum('design')}")
    dev = sum(u["ui"] + u["api"] for u in use.values())
    print(f"  研發合計 {dev} 人日，上限 {CEILING:.0f}（40 的九成）")


if __name__ == "__main__":
    args = sys.argv[1:] or ["churn", "ai", "goal", "slo", "tender"]
    if args[0] == "load":
        show(args[1])
    else:
        for a in args:
            {"churn": churn, "ai": ai, "goal": goal, "slo": slo, "tender": tender}[a]()
