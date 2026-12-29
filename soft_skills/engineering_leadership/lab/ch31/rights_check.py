"""檢查決策權的表。用法：python ch31/rights_check.py 檔案.csv [...]；0＝通過、1＝有缺、2＝沒給檔案。

看得到：一件事有幾個決定的人、誰能喊停、有沒有期限。看不到：大家開會時有沒有照著做。
"""
import csv
import re
import sys
from pathlib import Path

GROUP = re.compile(r"五位|全體|小組|大家|團隊|委員會|；|、|和")
split = lambda s: [x.strip() for x in s.split("；") if x.strip()]


def check(rows):
    if not rows:
        return ["一列都沒有"]
    bad = []
    for r in rows:
        k, decide = r["kind"], r["decide"].strip()
        if not decide:
            bad.append(f"{k}：沒有決定的人")
        elif GROUP.search(decide):
            bad.append(f"{k}：決定的人是「{decide}」，要是一個人")
        stops = split(r["stop"])
        if len(stops) > 1 or any(GROUP.search(re.sub(r"（.*?）", "", s)) for s in stops):
            bad.append(f"{k}：能喊停的不只一個人（{r['stop']}）")
        elif stops and not re.search(r"（.+）", stops[0]):
            bad.append(f"{k}：{stops[0]} 能喊停，但沒寫憑什麼理由")
        if stops and re.sub(r"（.*?）", "", stops[0]) == decide:
            bad.append(f"{k}：決定的人和喊停的人是同一個，不用寫兩次")
        if not r["days"].strip().isdigit():
            bad.append(f"{k}：沒有寫幾個工作天內要決定")
        elif r["door"] == "可以" and k != "技術策略" and int(r["days"]) > 3:
            bad.append(f"{k}：退得回來的決定給了 {r['days']} 天")
        asked = split(r["must_ask"]) + [decide]
        if r["bears"].strip() not in asked:
            bad.append(f"{k}：承受後果的「{r['bears']}」不在必問的人裡")
    mine = sum(r["decide"].strip() in ("你", "CTO") for r in rows)
    if mine / len(rows) > 1 / 3:
        bad.append(f"{len(rows)} 種決定有 {mine} 種留在你手上，超過三分之一")
    return bad


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：rights_check.py 檔案.csv [...]"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad = check(load(a)); fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {Path(a).name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(1 if fail else 0)
