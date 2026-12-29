"""誰負責、誰能喊停：找出「要負責卻沒有權力」和「有權力卻不用負責」的格子。

用法：uv run python -m ch45.rights
"""
import copy

from ch02.text import pad

# 每一項：出事找誰、誰能喊停（不必再問人）、誰付時間、喊停的依據
NOW = {                                                # 二月底，還沒有 Ch 6 的政策與 Ch 14 的授權表
    "新功能上線": dict(owner="立安", stop=[], pays="立安", rule=""),
    "開賣前後的變更": dict(owner="立安", stop=[], pays="立安", rule=""),
    "半夜的告警": dict(owner="輪值的人", stop=[], pays="輪值的人", rule=""),
    "行動項的期限": dict(owner="立安", stop=["佩珊"], pays="立安", rule=""),
}
NEXT = {
    "新功能上線": dict(owner="寫的那一組", stop=["可靠性負責人"], pays="寫的那一組", rule="Ch 43 審查"),
    "開賣前後的變更": dict(owner="佩珊", stop=["可靠性負責人", "輪值的人"], pays="佩珊", rule="Ch 6 政策"),
    "半夜的告警": dict(owner="寫的那一組", stop=["輪值的人", "可靠性負責人"], pays="寫的那一組", rule="連兩週不必處理就關掉"),
    "行動項的期限": dict(owner="可靠性負責人", stop=["可靠性負責人"], pays="寫的那一組", rule="一人最多兩件"),
}


def check(table):
    bad = []
    for item, r in table.items():
        if not r["stop"]:
            bad.append((item, f"{r['owner']}要負責，但沒有人能喊停"))
        elif not r["rule"]:
            bad.append((item, f"{'、'.join(r['stop'])}能喊停，但沒有寫依據，會變成比誰的聲音大"))
        if r["stop"] and r["owner"] not in r["stop"] and r["pays"] == r["owner"] and not r["rule"]:
            bad.append((item, f"決定的是{'、'.join(r['stop'])}，付時間的是{r['owner']}"))
    many = [o for o in {r["owner"] for r in table.values()} if sum(r["owner"] == o for r in table.values()) > len(table) / 2]
    return bad + [("整張表", f"超過一半都找{o}") for o in many]


if __name__ == "__main__":
    for name, t in (("二月底", NOW), ("改過之後", NEXT)):
        found = check(t)
        print(f"[{name}] {len(found)} 個問題")
        for item, why in found:
            print(f"  {pad(item, 16)} {why}")
    renamed = copy.deepcopy(NOW)
    for r in renamed.values():
        if r["owner"] == "立安":
            r["owner"] = r["pays"] = "SRE 小組"
    print(f"[只改名] {len(check(renamed))} 個問題")
