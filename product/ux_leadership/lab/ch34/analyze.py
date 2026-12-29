"""讀成熟度自評：平均、角色落差、舉不出實例時的折扣、換一批人填會怎樣。"""
import csv
from collections import defaultdict
from statistics import mean

rows = list(csv.DictReader(open("ch34/survey.csv", encoding="utf-8")))
for r in rows:
    r["s"], r["ok"] = int(r["score_1to5"]), r["has_example"] == "1"
    r["capped"] = r["s"] if r["ok"] else min(r["s"], 2)  # 舉不出三個月內的實例，最多算 2 分
FACTOR = {"S": "策略", "C": "文化", "P": "流程", "O": "成果"}
TEXT = {"S1": "季度規劃討論過使用者證據", "S2": "有人因體驗理由延後過上線", "S3": "體驗改善有固定的人日",
        "C1": "工程與業務說得出設計在做什麼", "C2": "我親眼看過真人使用產品", "C3": "提出體驗問題會被處理",
        "P1": "開發前做過使用者研究", "P2": "上線前有固定的設計檢查", "P3": "元件與文案有共用規範",
        "O1": "我說得出訂房完成率", "O2": "上線後回頭量過有沒有變好", "O3": "客服的抱怨會回到 backlog"}
ROLES = list(dict.fromkeys(r["role"] for r in rows))
avg = lambda key="s", **kw: mean(r[key] for r in rows if all(r[k] == v for k, v in kw.items()))
fac = lambda key, f, roles=ROLES: mean(r[key] for r in rows if r["question"][0] == f and r["role"] in roles)
w = lambda s, n: s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))

print(f"[平均] {len({r['respondent'] for r in rows})} 人、12 題，總平均 {mean(r['s'] for r in rows):.1f}")
print("  " + "　".join(f"{FACTOR[f]} {fac('s', f):.1f}" for f in "SCPO"))

print("[角色 × 因素]")
print("  " + w("", 13) + "".join(w(FACTOR[f], 7) for f in "SCPO") + "全部")
for role in ROLES:
    n = len({r["respondent"] for r in rows if r["role"] == role})
    print("  " + w(f"{role}({n})", 13) + "".join(f"{fac('s', f, [role]):<7.1f}" for f in "SCPO") + f"{avg(role=role):.1f}")

print("[落差最大的五題]")
gap = []
for q in TEXT:
    m = {role: avg(question=q, role=role) for role in ROLES}
    hi, lo = max(m, key=m.get), min(m, key=m.get)
    gap.append((m[hi] - m[lo], q, hi, m[hi], lo, m[lo], avg(question=q)))
for g, q, hi, a, lo, b, m in sorted(gap, reverse=True)[:5]:
    print(f"  {q} 平均 {m:.1f}，落差 {g:.1f}：{hi} {a:.1f} ↔ {lo} {b:.1f}  {TEXT[q]}")

print("[要求實例] 舉不出三個月內的例子，該題最多算 2 分")
for role in ROLES:
    share = mean(r["ok"] for r in rows if r["role"] == role)
    print(f"  {w(role, 9)}{avg(role=role):.1f} → {avg('capped', role=role):.1f}（舉得出例子的題數 {share:.0%}）")
print(f"  {w('全部', 9)}{mean(r['s'] for r in rows):.1f} → {mean(r['capped'] for r in rows):.1f}")

print("[換一批人填]")
for name, roles in [("只問主管", ["執行長", "技術主管"]), ("只問產品與設計", ["產品", "設計"]), ("只問工程與客服", ["工程", "客服"])]:
    print(f"  {w(name, 16)}" + "　".join(f"{FACTOR[f]} {fac('s', f, roles):.1f}" for f in "SCPO"))
