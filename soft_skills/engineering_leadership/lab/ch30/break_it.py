"""弄壞第二版，每一種都要變紅。"""
import re
import sys
from pathlib import Path

from strategy_check import HERE, check

good = (HERE / "strategy_v2.md").read_text(encoding="utf-8")
CASES = {
    "空檔案": lambda t: "",
    "刪掉放棄清單": lambda t: re.sub(r"(?ms)^## 放棄清單.*?(?=^## )", "", t),
    "引用不存在的證據": lambda t: t.replace("因為：E4；E5", "因為：E4；E9"),
    "擁有人改成大家": lambda t: t.replace("擁有人：志偉", "擁有人：大家"),
    "拿掉失效日": lambda t: re.sub(r"(?s)## 失效日.*", "", t),
    "多加一項沒有理由的放棄": lambda t: t.replace("## 還沒決定", "- X9 資料中台：不做｜什麼會改變決定：有預算\n\n## 還沒決定"),
    "相反的做法改成稻草人": lambda t: re.sub(r"相反的做法：接受偶爾停機", "相反的做法：不在乎停機", t),
}
if check(good):
    print("第二版自己就沒過"); sys.exit(1)
miss = 0
for name, f in CASES.items():
    bad = check(f(good)); miss += not bad
    print(f"  {'擋下' if bad else '漏掉'}  {name}：{bad[0] if bad else ''}")
print(f"[弄壞第二版] {len(CASES)} 種，擋下 {len(CASES) - miss} 種")
sys.exit(1 if miss else 0)
