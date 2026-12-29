"""離職影響與未處理事項表：只放「走了什麼會停」和「本人說過、還沒處理的事」，拒收對人的猜測。"""
import csv
import re
import sys

GUESS = ("機率", "分數", "履歷", "社群", "請假", "懷孕", "結婚", "年紀", "家裡", "看起來", "聽說")
DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?$")


def check(rs):
    bad = [] if rs else ["空表"]
    for r in rs:
        n, text = r["name"], r["said"] + r["next"]
        bad += [f"{n}：「{g}」是猜測或私生活，不是本人說過的事" for g in GUESS if g in text]
        if r["said"] != "還沒問過" and not DATE.match(r["said_on"]):
            bad.append(f"{n}：沒寫本人是哪一天說的")
        if not r["owner"] or not re.match(r"\d{4}-\d{2}-\d{2}$", r["due"]):
            bad.append(f"{n}：下一步沒有負責的人或日期")
        if r["only_they"] not in ("沒有", "還沒問") and r["second_step"] not in list("012345"):
            bad.append(f"{n}：有單點依賴，沒寫第二個人會到第幾步")
    return bad


if __name__ == "__main__":
    rs = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
    bad = check(rs)
    if bad:
        print(f"✗ {len(bad)} 個問題", *("   - " + b for b in bad), sep="\n")
        sys.exit(1)
    for title, test in (("走了會停擺", lambda r: r["only_they"] not in ("沒有", "還沒問") and int(r["second_step"]) < 4),
                        ("不知道會不會停，先去問", lambda r: r["only_they"] == "還沒問"),
                        ("有人能接手", lambda r: r["only_they"] == "沒有" or r["second_step"] in ("4", "5"))):
        print(f"[{title}]")
        for r in filter(test, rs):
            extra = f"｜只有本人會：{r['only_they']}（第二個人到第 {r['second_step']} 步）" if r["second_step"] else ""
            print(f"  {r['name']}{extra}｜說過：{r['said']}｜{r['owner']}，{r['due']} 前")
