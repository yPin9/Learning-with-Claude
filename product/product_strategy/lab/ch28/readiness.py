"""上市準備檢查。用法：python ch28/readiness.py 計畫.csv --launch 2027-02-23
八個面向都要有人、有日期；寫了完成就要有證據。任何一項不過 exit 1。"""
import csv, sys
from collections import Counter
from datetime import date
from pathlib import Path

AREAS = ["客戶確認", "說法", "業務", "客服", "帳務", "文件", "退回", "判讀表"]
PEOPLE = {"若寧", "柏彥", "佩珊", "家瑋", "曉蓉", "子晴", "冠宇", "宜庭", "你"}


def check(rows, launch):
    """回傳問題清單；空的代表通過。"""
    if not rows: return ["計畫是空的"]
    bad = [f"缺一整個面向：{a}" for a in AREAS if not any(r["area"] == a for r in rows)]
    for r in rows:
        w = f"{r['area']}｜{r['item']}"
        if r["owner"] not in PEOPLE: bad.append(f"{w}：負責人「{r['owner'] or '空白'}」不是一個人的名字")
        try: due = date.fromisoformat(r["due"])
        except ValueError: bad.append(f"{w}：日期「{r['due'] or '空白'}」不是日期"); continue
        if r["must"] == "是" and due >= launch: bad.append(f"{w}：上市前要完成，卻排在 {due}")
        if r["done"] == "是" and not r["proof"].strip(): bad.append(f"{w}：說完成了，沒有證據")
    busy = Counter(r["owner"] for r in rows if r["must"] == "是")
    bad += [f"{k} 一個人扛 {v} 件上市前要完成的事" for k, v in busy.items() if k in PEOPLE and v > 3]
    return bad


def read(path):
    with open(path, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) != 3 or a[1] != "--launch": sys.exit("用法：readiness.py 計畫.csv --launch YYYY-MM-DD")
    rows = read(a[0]); bad = check(rows, date.fromisoformat(a[2]))
    print(f"[{Path(a[0]).name}] {len(rows)} 列，上市日 {a[2]}：" + ("通過" if not bad else f"不通過，{len(bad)} 個問題")); [print("  - " + x) for x in bad]
    sys.exit(1 if bad else 0)
