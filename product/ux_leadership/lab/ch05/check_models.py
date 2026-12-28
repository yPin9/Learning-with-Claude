"""檢查 persona、JTBD、旅程圖的每一個宣稱：有沒有出處、出處存不存在、引文對不對得上。
用法：uv run python ch05/check_models.py 檔案.md ...   有問題時 exit 1"""
import re
import sys
from collections import Counter
from pathlib import Path

ANS = {}
for f in sorted(Path("data/interviews").glob("I0*.md")):
    for n, text in re.findall(r"^- A(\d+)：(.+)$", f.read_text(encoding="utf-8"), re.M):
        ANS[f"{f.stem}-A{n}"] = text
# 作者的判斷：回答的是引導式或假設式問題，只能當線索
WEAK = {"I03-A2", "I03-A3", "I05-A1", "I05-A2", "I05-A3", "I05-A5"}
GAP = "（沒有證據）"


def claims(path):
    """條列的一項、表格的一格（標題列與第一欄除外）各算一個宣稱。"""
    head = True
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("- "):
            yield no, line[2:]
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set(cells[0]) == {"-"}:
                head = False
            elif not head:
                for c in cells[1:]:
                    yield no, c
        else:
            head = True


bad = 0
for path in map(Path, sys.argv[1:]):
    n, problems, people = Counter(), [], Counter()
    for no, text in claims(path):
        if GAP in text:
            n["缺口"] += 1
            continue
        tag = re.search(r"〔(推論 )?([^〕]+)〕", text)
        n["推論" if tag and tag[1] else "觀察"] += 1
        if not tag:
            problems.append((no, "沒有出處", text))
            continue
        ids = tag[2].split("、")
        people[len({i[:3] for i in ids})] += 1
        for i in ids:
            if i not in ANS:
                problems.append((no, f"{i} 不存在", text))
            elif i in WEAK:
                problems.append((no, f"{i} 答的是引導式或假設式問題", text))
        for q in re.findall(r"「([^」]+)」", text) if not tag[1] else []:
            if not any(q in ANS.get(i, "") for i in ids):
                real = [i for i, a in ANS.items() if q in a]
                problems.append((no, f"引文不在 {tag[2]}" + (f"，在 {real[0]}" if real else ""), text))
    print(f"{path.name}：觀察 {n['觀察']}、推論 {n['推論']}、標明沒有證據 {n['缺口']}；"
          f"只靠一位受訪者的宣稱 {people[1]} 條，兩位以上 {sum(v for k, v in people.items() if k > 1)} 條")
    for no, why, text in problems:
        print(f"  第 {no} 行 {why}：{text}")
    bad += len(problems)
print(f"問題 {bad} 個")
sys.exit(1 if bad else 0)
