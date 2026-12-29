"""把評審後的設計文件一次弄壞一處，看 doc_lint 會不會變紅；再看它放過什麼。"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
from ch34.doc_lint import check

GOOD = Path("ch34/changes-v2.md").read_text(encoding="utf-8")


def bad(text):
    with tempfile.TemporaryDirectory() as d: p = Path(d) / "x.md"; p.write_text(text, encoding="utf-8"); r = check(p); return bool(r.bad) or not r.checked


def swap(a, b): assert a in GOOD, a; return GOOD.replace(a, b, 1)


def cut(title): return re.sub(rf"## {title}\n.*?(?=\n## |\Z)", "", GOOD, flags=re.S)


CASES = {"拿掉「非目標」": cut("非目標"), "拿掉「不做」那個選項": swap("| 不做，沿用單件查詢 | 0 | 大象改成有人看才問 |\n", ""),
         "推送沒寫什麼時候是對的": swap("要幾秒內反應，或有很多小客戶", ""), "風險沒有負責人": swap("| 阿倫 | 2027-02-19 |", "|  | 2027-02-19 |"),
         "期限寫「盡快」": swap("| 一頁幾筆 | 思妤 | 2027-01-29 |", "| 一頁幾筆 | 思妤 | 盡快 |"), "沒寫由誰決定": swap("決定的人：你", ""),
         "沒寫怎麼退回": cut("推出與退回") + "\n## 推出與退回\n4 月 1 日上線。\n", "空檔案": "", "一份會議紀錄": "# 週會\n\n## 出席\n大家\n"}
BLIND = {"六月會有三個寫入者，這句整個刪掉": swap("現在一個程序寫；六月檔期前會變成三個（ADR-0018），編號順序和提交順序從那天起不再一樣。", ""),
         "10 秒改成 0 秒": swap("事件寫進資料庫後 10 秒起可以讀到", "事件寫進資料庫後 0 秒起可以讀到")}
assert not bad(GOOD); miss = 0
for n, t in CASES.items(): hit = bad(t); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {n}")
for n, t in BLIND.items(): print(f"  {'變紅' if bad(t) else '看不到'}  {n}")
print(f"該變紅的 {len(CASES)} 項，漏掉 {miss} 項"); sys.exit(bool(miss))
