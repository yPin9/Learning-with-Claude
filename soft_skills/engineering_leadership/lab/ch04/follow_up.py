"""追問率：對方說出線索之後，你的下一句有沒有接。先用人工標記，再看一條字面規則學不學得會。"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import LAB
from ellab.docs import turns

FILES = {p.name[:3]: turns(p) for p in sorted((LAB / "data/transcripts").glob("T0[123]-*.md"))}
IGNORE = re.compile(r"[你我的了嗎呢啊啦吧是有在不就都也可以一這那個，。？、\s]")


def pairs(s):
    """相鄰兩個字，跳過含常見虛字的組合。"""
    return {s[i:i + 2] for i in range(len(s) - 1) if not IGNORE.search(s[i:i + 2])}


def rule(said, reply):
    """字面規則：下一句是問句，而且重複了對方用過的詞。"""
    return "？" in reply and bool(pairs(said) & pairs(reply))


clues = list(csv.DictReader(open(Path(__file__).with_name("clues.csv"), encoding="utf-8")))
if not clues:
    raise SystemExit("沒有任何一條線索")
tab, wrong = {}, []
for c in clues:
    ts, i = FILES[c["file"]], int(c["turn"]) - 1
    assert c["clue"] in ts[i][1] and ts[i][0] != "你", f"{c['file']} 第 {c['turn']} 句對不上：{c['clue']}"
    reply, human = ts[i + 1][1], c["followed"] == "1"
    guess = rule(ts[i][1], reply)
    t = tab.setdefault(c["file"], [0, 0, 0]); t[0] += 1; t[1] += human; t[2] += guess
    if guess != human:
        wrong.append((c["file"], "規則說有接，其實沒有" if guess else "規則說沒接，其實有", c["clue"], reply))
print("       線索   人工判定有接   字面規則說有接")
for k, (n, h, g) in tab.items():
    print(f"  {k}   {n}        {h}/{n}            {g}/{n}")
print(f"規則和人工不一致：{len(wrong)}/{len(clues)}")
for f, kind, clue, reply in wrong:
    print(f"  {f} {kind}｜「{clue}」→「{reply[:26]}{'…' if len(reply) > 26 else ''}」")
