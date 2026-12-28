"""用字面規則檢查訪談題目：引導式、假設式、封閉式。
用法：uv run python ch04/lint_questions.py [--score] 檔案...　（--score：和作者的人工判斷比對）"""
import csv
import re
import sys
from pathlib import Path

RULES = {
    "引導": r"對吧|對不對|不覺得|難道|(很多|大部分)(人|客戶|使用者)都|大家都|應該.*吧|^所以.*就.*[？?]",
    "假設": r"如果|假如|會不會|願意.*嗎|你會(想|用|買)",
    "封閉": r"(嗎|吧|了)[？?]$|有沒有|是不是|對不對|要不要|可不可以",
}
args = [a for a in sys.argv[1:] if a != "--score"]
hits, total = {}, 0
print(f"[被標記的題目] {'、'.join(Path(a).stem for a in args)}")
for f in map(Path, args):
    for k, q in re.findall(r"^- (Q\d+)：(.+)$", f.read_text(encoding="utf-8"), re.M):
        total += 1
        if tags := [n for n, rx in RULES.items() if re.search(rx, q)]:
            hits[f"{f.stem}-{k}"] = tags
            print(f"  {f.stem}-{k}  {'＋'.join(tags)}  {q}")
print(f"  共 {total} 題，標記 {len(hits)} 題")

if "--score" in sys.argv:
    human = {r["ref"]: r for r in csv.DictReader(open("ch04/human_labels.csv", encoding="utf-8"))}
    bad = {r for r, v in human.items() if v["verdict"] == "有問題"}
    print("[和人工判斷比對]")
    for name, s in [("抓對", hits.keys() & bad), ("誤報", hits.keys() - bad), ("漏抓", bad - hits.keys())]:
        print(f"  {name} {len(s)} 題：{'、'.join(sorted(s))}")
    for r in sorted(hits.keys() ^ bad):
        print(f"    {r}：{human[r]['why']}")
    strict = {r for r, t in hits.items() if t != ["封閉"]}
    print(f"  只看「引導」與「假設」：標記 {len(strict)} 題，其中 {len(strict & bad)} 題真的有問題；仍漏抓 {'、'.join(sorted(bad - strict)) or '無'}")
