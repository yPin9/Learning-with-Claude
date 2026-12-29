"""比對方法自己準不準：用三批句子量兩版規則，再量「自己指定」的檢查擋得下多少亂指定。
甲批拿來寫第一版規則；乙批拿來改第二版；丙批在第二版定案之後才寫，只拿來量，不再調整。句子和規則是同一位作者寫的。"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import score

data = list(csv.DictReader(open(HERE / "phrasings.csv", encoding="utf-8")))
text = lambda r: r["element"] + "，" + r["observation"]
load = lambda f: {k: v for k, v in json.loads((HERE / f).read_text(encoding="utf-8")).items() if k != "_"}
print("規則｜句子｜清單內：對到、沒對到、認錯｜清單外：放過、誤認")
for ver, f in (("第一版", "key_v1.json"), ("第二版", "key.json")):
    score.KEY = load(f)
    for name, label in (("a", "甲"), ("b", "乙"), ("c", "丙")):
        n, wrong = Counter(), []
        for r in (x for x in data if x["set"] == name):
            got = score.match(r["page"], text(r))[0]
            if r["truth"] == "OUT":
                kind = "誤認" if got else "放過"
            else:
                kind = "對到" if got == r["truth"] else "認錯" if got else "沒對到"
            n[kind] += 1
            if kind not in ("對到", "放過"):
                wrong.append(f"    {r['truth']} → {got or '沒對到'}  {text(r)}")
        inside = n["對到"] + n["沒對到"] + n["認錯"]
        print(f"{ver}｜{label} {inside}＋{n['放過'] + n['誤認']} 句｜{n['對到']}、{n['沒對到']}、{n['認錯']}｜{n['放過']}、{n['誤認']}")
        if "--reveal" in sys.argv and ver == "第二版" and wrong:
            print("\n".join(wrong))

mine = [r for r in data if r["set"] == "c" and r["truth"] != "OUT"]
right = Counter(score.related(r["truth"], r["page"], text(r)) for r in mine)
other = Counter(score.related(u, r["page"], text(r)) for r in mine for u in score.KEY if u != r["truth"])
print(f"[自己指定，用丙批的 {len(mine)} 句試]")
for label, c in (("指對的", right), ("故意指錯的", other)):
    print(f"  {label} {sum(c.values())} 次：直接接受 {c['自己指定']}、請人確認 {c['指定待確認']}、退回 {c['指定不合理']}")
