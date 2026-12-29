"""檢查器有沒有牙齒：拿通過的 ADR，一次弄壞一處，每一處都要變紅。"""
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from ch32.adr_lint import check

TODAY = date(2027, 1, 4); SRC = Path("ch32/adr/0017-covering-index.md"); GOOD = SRC.read_text(encoding="utf-8")
sub = lambda pattern, new: re.sub(pattern, new, GOOD, count=1, flags=re.S | re.M)
BREAK = {
    "拿掉「後果」": sub(r"## 後果.*?(?=## 檢查日)", ""),
    "狀態寫「進行中」": sub("已接受", "進行中"),
    "觸發條件改成「視情況調整」": sub(r"(## 觸發條件\n).*?(?=\n## )", r"\1視情況調整。\n"),
    "沒查證的事寫「無」": sub(r"(## 我們沒查證的事\n).*", r"\1- 無\n"),
    "檢查日寫「半年後」": sub("下次：2027-06-25", "下次：半年後"),
    "檢查日拖到 2029 年": sub("2027-06-25", "2029-06-25"),
    "檢查日是昨天": sub("2027-06-25", "2027-01-03"),
    "取代一份不存在的": sub("（2027-01-04）", "（2027-01-04）\n取代：ADR-0099"),
    "編號和檔名不同": sub("ADR-0017", "ADR-0018"),
    "塞進三頁的規格": GOOD + "很長的規格。" * 400,
}


def verdict(text):
    with tempfile.TemporaryDirectory() as d:
        if text is not None: (Path(d) / SRC.name).write_text(text, encoding="utf-8")
        r = check([d], TODAY); return r.checked, r.bad


n, bad = verdict(GOOD); assert n and not bad, bad
miss = 0
for name, text in BREAK.items():
    assert text != GOOD, f"{name}：沒有真的弄壞"
    _, bad = verdict(text); miss += not bad
    print(f"  {'變紅' if bad else '漏掉！'}  {name}")
n, bad = verdict(None); miss += n != 0
print(f"  {'變紅' if n == 0 else '漏掉！'}  空的資料夾（0 項檢查，結束碼 2）")
print(f"弄壞 {len(BREAK) + 1} 處，漏掉 {miss} 處"); sys.exit(bool(miss))
