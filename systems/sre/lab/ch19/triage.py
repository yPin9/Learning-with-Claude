"""檢查一份「未完成行動項怎麼處理」的清單。0 通過、1 有問題、2 讀不到。

uv run python -m ch19.triage [清單.csv]
規則：每一項都要有決定；一個人同時最多做 2 項；關閉要有人簽名並寫理由；合併的對象要真的在做。
"""
import csv
import sys
from collections import Counter

from ch02.text import pad
from srelab.data import rows

LIMIT, TODAY, SIGNER = 2, "2027-03-16", "思妤"


def check(plan, acts):
    left = {a["id"]: a for a in acts if not a["closed"]}
    if not plan:
        raise ValueError("清單是空的")
    out, seen = [], Counter(p["id"] for p in plan)
    out += [f"{i}「{left[i]['action']}」沒有決定" for i in left if i not in seen]
    out += [f"{i} 不在未完成清單裡" for i in seen if i not in left]
    out += [f"{i} 出現 {n} 次" for i, n in seen.items() if n > 1]
    doing = {p["id"] for p in plan if p["decision"] == "做"}
    for p in plan:
        what = p["decision"]
        if what == "做":
            if not p["owner"] or p["owner"] in ("全體", "大家"):
                out.append(f"{p['id']} 要有一個負責人")
            if p["due"] <= TODAY:
                out.append(f"{p['id']} 要有一個還沒過的日期")
        elif what.startswith("併入 "):
            if what[3:] not in doing:
                out.append(f"{p['id']} 併入 {what[3:]}，但那一項沒有在做")
        elif what == "關閉":
            if p["owner"] != SIGNER or len(p["note"]) < 8:
                out.append(f"{p['id']} 關閉要{SIGNER}簽名，並寫下接受什麼風險")
        elif what == "排隊":
            if not p["owner"]:
                out.append(f"{p['id']} 排隊也要有負責人")
        else:
            out.append(f"{p['id']} 的決定看不懂：「{what}」")
    n = Counter(p["owner"] for p in plan if p["decision"] == "做")
    out += [f"{who} 同時做 {k} 項，上限 {LIMIT}" for who, k in n.items() if k > LIMIT]
    return out


def main(argv):
    path = argv[0] if argv else "ch19/triage.csv"
    try:
        with open(path, encoding="utf-8", newline="") as f:
            plan = list(csv.DictReader(f))
        bad = check(plan, rows("actions"))
    except (OSError, ValueError, KeyError) as e:
        print(f"沒有檢查：{e}")
        return 2
    print("[決定]　" + "　".join(f"{k} {v}" for k, v in Counter(p["decision"].split()[0] for p in plan).items()))
    for p in plan:
        if p["decision"] == "做":
            print(f"  {p['due'] or '沒有日期':10}　{pad(p['owner'], 6)}{p['id']}　{p['note']}")
    print("\n".join("  有問題　" + b for b in bad) or "通過：每一項都有決定，沒有人同時做超過 2 項")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
