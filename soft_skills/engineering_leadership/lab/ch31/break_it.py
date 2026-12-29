"""弄壞好的那張表，每一種都要變紅。"""
import copy
import sys
from pathlib import Path

from rights_check import check, load

good = load(Path(__file__).resolve().parent / "rights.csv")
if check(good):
    print("好的那張自己沒過：", check(good)); sys.exit(1)


def edit(i, **kw):
    rows = copy.deepcopy(good); rows[i].update(kw); return rows


CASES = {
    "空表": [],
    "決定的人改成兩個": edit(1, decide="文傑和家豪"),
    "再多一個能喊停的人": edit(3, stop="志偉（G2）；你（預算）"),
    "喊停不用理由": edit(2, stop="宗翰"),
    "拿掉期限": edit(4, days=""),
    "值班的人沒有被問": edit(0, must_ask="其他主管"),
    "你多拿一種決定": edit(3, decide="你", stop="志偉（G2）"),
}
miss = 0
for name, rows in CASES.items():
    bad = check(rows); miss += not bad
    print(f"  {'擋下' if bad else '漏掉'}  {name}：{bad[0] if bad else ''}")
print(f"[弄壞決策權表] {len(CASES)} 種，擋下 {len(CASES) - miss} 種")
sys.exit(1 if miss else 0)
