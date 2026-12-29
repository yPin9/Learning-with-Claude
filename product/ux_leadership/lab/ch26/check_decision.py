"""檢查決策紀錄有沒有把該寫的寫下來。用法：uv run python ch26/check_decision.py 檔案.md ...　有缺漏時 exit 1
它檢查結構，不檢查判斷：填滿空話一樣會通過。"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

FIELDS = ("狀態", "日期", "決定人", "決定", "背景", "選項", "證據", "反對意見", "代價", "改變主意的條件", "檢查日期", "通知")
IDS = {f"{f.stem}-A{n}" for f in Path("data/interviews").glob("I0*.md") for n in re.findall(r"^- A(\d+)：", f.read_text(encoding="utf-8"), re.M)}
for r in csv.DictReader(open("data/backlog.csv", encoding="utf-8")):
    IDS |= {r["id"], *r["ux_ids"].split()}
WEAK = {"I03-A2", "I03-A3", "I05-A1", "I05-A2", "I05-A3", "I05-A5"}     # 引導式或假設式問題的回答（同 ch05）


def day(s):
    try: return date.fromisoformat(s)
    except ValueError: return None


def check(text):
    d = dict(re.findall(r"^- ([^：]+)：(.+)$", text, re.M))
    bad = [f"缺少「{k}」" for k in FIELDS if not d.get(k, "").strip()]
    if re.search(r"大家|團隊|我們|全體|委員會|、", d.get("決定人", "")):
        bad.append(f"決定人是「{d['決定人']}」：要有一個人能回答「為什麼」")
    if "選項" in d and (len(d["選項"].split("／")) < 2 or "不做" not in d["選項"]):
        bad.append("選項至少要兩個，而且要包含不做")
    refs = [x for x in re.findall(r"〔([^〕]+)〕", d.get("證據", "")) if x != "假設"]
    bad += [f"證據 {x} 不存在" for x in refs if x not in IDS]
    if "證據" in d and "〔" not in d["證據"]:
        bad.append("證據沒有編號，也沒有標成〔假設〕")
    if d.get("反對意見", "無").strip("。") in ("無", "沒有"):
        bad.append("沒有反對意見：寫下你問過誰，對方最擔心什麼")
    if "改變主意的條件" in d and not re.search(r"\d", d["改變主意的條件"]):
        bad.append(f"改變主意的條件「{d['改變主意的條件']}」沒有數字，事後怎麼講都對")
    a, b = day(d.get("日期", "")), day(d.get("檢查日期", ""))
    if "檢查日期" in d and not (a and b and b > a):
        bad.append("檢查日期要是日期，而且晚於決定日期")
    return bad, [x for x in refs if x in WEAK]


if __name__ == "__main__":
    if not sys.argv[1:]:
        print("沒有給檔案，不能當成通過")
        sys.exit(2)
    fail = 0
    for p in map(Path, sys.argv[1:]):
        bad, weak = check(p.read_text(encoding="utf-8"))
        fail += bool(bad)
        print(f"{p.name}：{'缺 ' + str(len(bad)) + ' 項' if bad else '結構完整'}")
        for x in bad: print(f"  ✗ {x}")
        for x in weak: print(f"  ! {x} 是引導式或假設式問題的回答，只能當線索")
    sys.exit(1 if fail else 0)
