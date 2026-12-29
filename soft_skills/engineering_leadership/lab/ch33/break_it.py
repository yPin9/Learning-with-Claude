"""把好的卡片逐一弄壞，確認檢查器會變紅。"""
import re
import sys
from pathlib import Path

from card_check import NEED, check

T = (Path(__file__).parent / "card_v1.md").read_text(encoding="utf-8")
put = lambda k, v: re.sub(rf"^- {k}：.*$", f"- {k}：{v}", T, flags=re.M)
CASES = {"空檔": "", **{f"拿掉「{k}」": re.sub(rf"^- {k}：.*\n", "", T, flags=re.M) for k in NEED},
         "給所有人": put("給誰", "所有工程師，例如 P15"), "改成強制": put("不用的話", "4 月起一律改用"),
         "只看採用率": put("看哪個數字", "採用率 80%"), "停損沒有日期": put("什麼時候停", "超過 15 人日")}

if __name__ == "__main__":
    assert not check(T)
    caught = [k for k, t in CASES.items() if check(t)]
    print(f"[弄壞卡片] {len(CASES)} 種，擋下 {len(caught)} 種")
    sys.exit(len(caught) != len(CASES))
