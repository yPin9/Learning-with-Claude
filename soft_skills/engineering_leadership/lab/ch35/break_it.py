"""把第二版逐欄清空、刪掉、再換成壞值，每一種都要被擋下。"""
import re
import sys
from pathlib import Path

from sow_check import NEED, check

good = (Path(__file__).parent / "sow_good.md").read_text(encoding="utf-8")
cases = {"空檔案": ""}
for k in NEED:
    cases[f"清空「{k}」"] = re.sub(rf"(?m)^- {k}：.*$", f"- {k}：", good)
    cases[f"刪掉「{k}」"] = re.sub(rf"(?m)^- {k}：.*\n", "", good)
for a, b in (("著作財產權歸渡口", "成果由渡口使用"), ("不自動續約", "到期自動續約"), ("2027-04-02 前，", ""), ("乙方自己決定工作時間與方法", "每天進辦公室，由文傑分配工作"),
             ("，預算 6 人日", ""), ("；不含任何新功能", ""), ("總價 28 萬，三個里程碑（3 成、4 成、3 成），每個驗收通過才付", "每月 14 萬"), ("要再轉包須先書面同意", "")):
    assert a in good, a
    cases[f"{a[:12]} → {b[:14] or '（刪掉）'}"] = good.replace(a, b)
if check(good):
    sys.exit("第二版自己就沒過")
miss = [k for k, t in cases.items() if not check(t)]
print(f"[弄壞第二版] {len(cases)} 種，擋下 {len(cases) - len(miss)} 種" + (f"；漏掉：{miss}" if miss else ""))
sys.exit(1 if miss else 0)
