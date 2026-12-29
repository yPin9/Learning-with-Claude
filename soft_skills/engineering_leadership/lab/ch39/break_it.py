"""把好的更新弄壞，確認會變紅；再示範一種看不到的壞。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from update_check import NEED, check

good = (HERE / "updates_v1.md").read_text(encoding="utf-8")
assert not check(good)
cases = {"檔案是空的": "", "第一則拖到 06:50": good.replace("## 06:30", "## 06:50"), "跳過 08:00 那一則": re.sub(r"(?s)## 08:00.*?(?=## 08:30)", "", good),
         "答應 07:30 卻 07:40 才來": good.replace("## 07:30", "## 07:40"), "預計八點恢復": good.replace("要多久\n- 正在做：承恩查昨晚", "要多久\n- 正在做：預計八點恢復；承恩查昨晚")}
cases |= {f"第一則少了「{k}」": re.sub(rf"(?m)^- {k}：.*\n", "", good, count=1) for k in NEED}
miss = [k for k, t in cases.items() if not check(t)]
print(f"弄壞 {len(cases)} 種，抓到 {len(cases) - len(miss)} 種" + (f"；漏掉 {miss}" if miss else ""))
wrong = good.replace("38 家客戶排不出今天的路線", "3 家客戶排不出今天的路線")
print("把 38 家寫成 3 家 → " + ("抓到" if check(wrong) else "沒抓到。數字對不對，要另一個人看"))
sys.exit(bool(miss))
