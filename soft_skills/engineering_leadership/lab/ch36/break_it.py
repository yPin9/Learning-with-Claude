"""把好的承諾單逐欄清空、刪掉、換成壞值，每一種都要被擋下。"""
import re
import sys
from pathlib import Path

from promise_check import NEED, check

good = (Path(__file__).parent / "ticket_v1.md").read_text(encoding="utf-8")
cases = {"空檔案": ""}
for k in NEED:
    cases[f"清空「{k}」"] = re.sub(rf"(?m)^- {k}：.*$", f"- {k}：", good)
    cases[f"刪掉「{k}」"] = re.sub(rf"(?m)^- {k}：.*\n", "", good)
for a, b in (("給客戶的日期：2027-04-23", "給客戶的日期：2027-04-05"), ("最晚 2027-04-16", "最晚 2027-04-23"), ("調度員自訂欄位往後四週", "沒有東西往後"),
             ("決定的人：品妤", "決定的人：品妤、柏翰"), ("決定的人：品妤", "決定的人：工程部"), ("宗翰（派車隊主管）；柏翰", "柏翰"), ("提過。", "應該算有。"), ("；備案從", "；之後"), ("2027-04-05；2027-04-23", "2027-04-23；2027-04-05")):
    assert a in good, a
    cases[f"{a} → {b}"] = good.replace(a, b, 1)
if check(good):
    sys.exit("好的承諾單自己就沒過")
miss = [k for k, t in cases.items() if not check(t)]
print(f"[弄壞承諾單] {len(cases)} 種，擋下 {len(cases) - len(miss)} 種" + (f"；漏掉：{miss}" if miss else ""))
sys.exit(1 if miss else 0)
