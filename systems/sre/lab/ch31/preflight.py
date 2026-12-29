"""資料庫變更單檢查：python -m ch31.preflight 變更單.json。0 沒有發現問題／1 有問題／2 讀不懂。
只看得到寫在單子上的字，看不到表有多大、當下誰握著鎖。"""
import json
import re
import sys

NUM = re.compile(r"\d")
RULES = [
    (r"\bcreate\s+(unique\s+)?index\s+(?!concurrently)", "建索引沒有寫 CONCURRENTLY，建好之前整張表不能寫（INC-04）"),
    (r"\brename\s+(column\s+)?\w+\s+to\b", "一步改名：還在跑的舊程式會立刻報錯"),
    (r"\balter\s+column\s+\w+\s+(set\s+data\s+)?type\b", "改型別多半要重寫整張表，期間連讀都擋"),
    (r"\bset\s+not\s+null\b", "會掃整張表並且連讀都擋；先加 NOT VALID 的檢查條件再驗"),
]


def problems(plan):
    out, steps = [], plan.get("steps") or []
    if not steps:
        return ["沒有任何步驟"]
    for i, st in enumerate(steps, 1):
        sql, say = re.sub(r"\s+", " ", st.get("sql", "").lower()).strip(), lambda m: out.append(f"第 {i} 步：{m}")
        if not sql and not st.get("deploy"):
            say("看不出要做什麼")
        for pat, msg in RULES:
            if re.search(pat, sql):
                say(msg)
        if "alter table" in sql and "lock_timeout" not in sql:
            say("沒有設 lock_timeout，等不到鎖的時候會擋住後面所有人")
        if re.search(r"\b(update|delete from)\b", sql) and not (st.get("batch") and st.get("pause_when")):
            say("大量改資料沒有寫一批幾筆、看到什麼就暫停")
        if re.search(r"\bdrop\s+(column|table)\b", sql) and not st.get("evidence"):
            say("刪除之前，沒有「已經沒有人在用」的證據")
        if not st.get("undo"):
            say("沒有寫怎麼退；退不回去也要寫「不能退」和誰同意")
        elif "不能退" in st["undo"] and not st.get("approved_by"):
            say("這一步不能退，卻沒有人簽名")
    stop = plan.get("stop_when", "")
    if not NUM.search(stop):
        out.append(f"停止條件沒有數字：「{stop}」")
    if "看不到" not in stop:
        out.append("停止條件沒有寫：看不到資料時也要停")
    if not plan.get("rehearsed_minutes"):
        out.append("沒有在還原出來的資料上彩排過，不知道要跑多久")
    if plan.get("operator") and plan.get("operator") == plan.get("watcher"):
        out.append("動手的人和看圖的人是同一個")
    if not plan.get("operator") or not plan.get("watcher"):
        out.append("沒有寫誰動手、誰看圖")
    return out


if __name__ == "__main__":
    try:
        plan = json.load(open(sys.argv[1], encoding="utf-8"))
        found = problems(plan)
    except (IndexError, OSError, ValueError, AttributeError, TypeError) as e:
        print(f"讀不懂：{e}")
        sys.exit(2)
    print(("沒有發現問題：" if not found else f"還有 {len(found)} 件事：") + plan.get("title", "（沒有標題）"))
    for x in found:
        print("  - " + x)
    sys.exit(bool(found))
