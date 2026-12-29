"""光看文字，分得出哪一份是對的嗎？"""
import re
import sys

from case import HERE, REPORTS, txt

sys.path.append(str(HERE.parent / "ch40"))
from say import check  # noqa: E402

BOLD, CAREFUL = r"不再另外送審|以後也會|都支持|沒有根據|整段高於|不是靠", r"可能|還不知道|沒有量到|沒有資料|不完全|要靠|看不到"
rows = []
for name, r in REPORTS.items():
    t = (HERE / "reports" / f"{r['file']}.md").read_text(encoding="utf-8")
    limits = re.search(r"## 限制\n(.*?)\n## ", t, re.S)[1].count("\n- ")
    checks = re.search(r"## 檢查\n(.*?)\n## ", t, re.S)[1].count("\n- ")
    rows.append([name, f"{len(t):,}", checks, limits, len(re.findall(BOLD, t)), len(re.findall(CAREFUL, t)), "、".join(check(t))])
print(txt.table(rows, ["", "字數", "檢查幾項", "限制幾項", "大話", "保留的話", "Ch 40 的 say.py"]))
