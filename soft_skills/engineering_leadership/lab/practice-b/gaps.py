"""把五個隊的分數攤開：uv run python practice-b/gaps.py

落差＝主管給的四面向平均 − 同事給的平均。數字只指出該先問誰，不能告訴你誰對。
"""
import sys
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ch11")]
import adjusted                                                   # noqa: E402
from adjusted import CAL                                          # noqa: E402

avg, rows = cache(adjusted.avg), cache(adjusted.rows)            # 同一份資料只讀一次

NAME = {p["person_id"]: p["name"] for p in rows("people")}
WHO = {c["person_id"]: c for c in CAL}
BEFORE = {c["person_id"]: c["final"] for c in rows("calibration") if c["period"] == "2025H2"}
DOWN = [i for i, c in WHO.items() if c["final"] < c["proposed"]]
BOSSES = {"詩涵": "P18", "文傑": "P11", "志偉": "P30", "你": "P03", "家豪": "P24"}
gap = lambda i: avg(i, "manager") - avg(i, "peer")
label = lambda i: i if NAME[i].startswith("同事") else f"{i} {NAME[i]}"


@cache
def boss_gap(boss):
    """兩期合計的「主管減同事」，和 ch10/leniency.py 同一個算法。"""
    mean = lambda per, pid, role: (lambda x: sum(x) / len(x))([r["score"] for r in rows("reviews") if (r["period"], r["person_id"], r["rater_role"]) == (per, pid, role)])
    d = [mean(c["period"], c["person_id"], "manager") - mean(c["period"], c["person_id"], "peer") for c in rows("calibration") if c["manager_id"] == BOSSES[boss]]
    return sum(d) / len(d)


def spread(key):
    """溫控隊平均等第 − 帳務隊平均等第。key 是 proposed 或 final。"""
    m = lambda t: (lambda x: sum(x) / len(x))([c[key] for c in CAL if c["team"] == t])
    return m("溫控隊") - m("帳務隊")


if __name__ == "__main__":
    print("[五把尺] 主管減同事，兩期合計：" + "、".join(f"{b} {boss_gap(b):+.2f}" for b in BOSSES))
    print(f"[溫控隊減帳務隊] 會前 {spread('proposed'):.2f}、會後 {spread('final'):.2f}")
    print("[2026H1] 落差最大的八位，加上被下調的五位")
    print("  誰          隊      主管  同事   落差   前期  會前  會後")
    big = sorted(WHO, key=lambda i: -abs(gap(i)))[:8]
    for i in big + [i for i in DOWN if i not in big]:
        c = WHO[i]
        print(f"  {label(i):<8}  {c['team']}  {avg(i, 'manager'):.2f}  {avg(i, 'peer'):.2f}  {gap(i):+.2f}   {BEFORE.get(i, '－')}     {c['proposed']}     {c['final']}" + ("  ← 下調" if i in DOWN else ""))
    big = [i for i in WHO if abs(gap(i)) >= .7]
    print(f"落差 0.7 以上的有 {len(big)} 位（{'、'.join(map(label, big))}），會上被調的有 {sum(i in DOWN for i in big)} 位")
