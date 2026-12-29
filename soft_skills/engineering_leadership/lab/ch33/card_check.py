"""檢查一張平台能力卡。看得到缺欄位、沒有人名、用強制代替好用；看不到寫的是不是真的。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY, fields, vague

NEED = ["給誰", "第一個使用者", "現在怎麼做", "第一版只做", "第一版不做", "不用的話", "看哪個數字", "什麼時候停", "負責人"]
PERSON = r"P\d{2}|宗翰|文傑|詩涵|家豪|志偉"


def check(text):
    f = fields(text); out = [f"「{k}」是空的" for k in NEED if not f.get(k)]
    g = lambda k: f.get(k, "")
    for k in ("給誰", "第一個使用者", "負責人"):
        if g(k) and not re.search(PERSON, g(k)):
            out.append(f"「{k}」沒有寫到人：{g(k)}")
    if g("給誰") and any(w in g("給誰") for w in NOBODY + ["所有"]):
        out.append("「給誰」是所有人，等於沒有人")
    if g("現在怎麼做") and not re.search(r"\d", g("現在怎麼做")):
        out.append("「現在怎麼做」沒有數字，做完之後無從比較")
    if len(re.split("、", g("第一版只做"))) > 2:
        out.append("「第一版只做」超過兩件")
    if re.search("一律|必須|強制|全面改用", g("不用的話")):
        out.append("「不用的話」是強制，採用率就不再是訊號")
    if "採用率" in g("看哪個數字") and "；" not in g("看哪個數字"):
        out.append("只看採用率")
    if g("什麼時候停") and not (re.search(r"20\d\d-\d\d-\d\d", g("什麼時候停")) and re.search(r"\d+ ?(人日|次|分鐘)|[兩三]次", g("什麼時候停"))):
        out.append("「什麼時候停」要有日期和一個數字")
    return out + [f"空話：{w}" for w in vague(text)]


if __name__ == "__main__":
    bad = 0
    for p in map(Path, sys.argv[1:]):
        e = check(p.read_text(encoding="utf-8")); bad += bool(e)
        print(("✗ " if e else "✓ ") + p.name + (f"：{len(e)} 個問題" if e else ""))
        for x in e:
            print("   - " + x)
    sys.exit(bool(bad))
