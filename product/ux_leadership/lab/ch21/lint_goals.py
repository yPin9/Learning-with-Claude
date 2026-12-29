"""檢查體驗目標：欄位齊不齊、現況對不對得上資料、門檻是不是落在看得出來又到得了的範圍。
用法：uv run python ch21/lint_goals.py ch21/goals.json"""
import json
import math
import re
import sys
from metrics import A, METRICS

NEED = {"who": "誰", "situation": "情境", "behavior": "行為", "metric": "量尺", "denominator": "分母",
        "baseline": "現況", "target": "門檻", "deadline": "期限", "guardrail": "護欄"}
OUTPUT = re.compile("上線|完成開發|導入|重構|改版|建置|推出|交付")
CEILING = 100 * sum(a["sent"] for a in A) / len(A)


def lint(g):
    bad = []
    miss = [zh for k, zh in NEED.items() if g.get(k) in (None, "")]
    if miss: bad.append("缺 " + "、".join(miss))
    if OUTPUT.search(g.get("behavior", "")): bad.append("行為欄寫的是我們做的事，不是使用者做的事")
    if "metric" not in g: return bad
    if g["metric"] not in METRICS: return bad + [f"「{g['metric']}」沒有人算得出現況"]
    num, den = METRICS[g["metric"]]()
    now, gap = 100 * num / den, g["target"] - g["baseline"]
    if abs(now - g["baseline"]) > 0.1: bad.append(f"現況寫 {g['baseline']}，用同一個定義重算是 {now:.1f}")
    if den < 100: bad.append(f"只有 {den} 個樣本，當上線門檻可以，當季目標不行")
    elif now < 100 and g["metric"].endswith("率"):
        floor = 196 * math.sqrt(2 * (now / 100) * (1 - now / 100) / den)
        if gap < floor: bad.append(f"只想進步 {gap:.1f} 個百分點，四週的雜訊就有 {floor:.1f}")
        if g["target"] > CEILING: bad.append(f"門檻 {g['target']} 高過天花板 {CEILING:.1f}（送出前就離開的人沒算進計畫）")
    return bad


if __name__ == "__main__":
    total = 0
    for g in json.load(open(sys.argv[1], encoding="utf-8")):
        bad = lint(g)
        total += len(bad)
        print(f"{'✗' if bad else '✓'} {g['id']} {g['text']}")
        for b in bad: print(f"     {b}")
    print(f"{total} 個問題")
    sys.exit(1 if total else 0)
