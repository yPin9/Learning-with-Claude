"""檢查器有沒有牙齒：從通過的那份出發，每次弄壞一處，指定的那一條要變紅。"""
import sys

from say import HERE, RULES, check

good = (HERE / "5-good.md").read_text(encoding="utf-8")
BREAK = {
    "缺區間": lambda t: t.replace("；和資料不衝突的範圍是多 8～23 次", ""),
    "缺分母": lambda t: t.replace("每 1,000 次結帳，成功的從 586 次變成 602 次", "成功的變多了"),
    "只有相對": lambda t: t.replace("每 1,000 次結帳，成功的從 586 次變成 602 次，多 16 次", "成功率提升 2.7%"),
    "把顯著當重要": lambda t: t.replace("整合費要多 9 次才打平。", "效果顯著。").replace("打平點", "門檻"),
    "缺打平點": lambda t: t.replace("整合費要多 9 次才打平。", "").replace("打平點", "門檻"),
    "信心詞沒有數字": lambda t: t.replace("有九成（91%）把握會", "很有機會").replace("我們估一年多賺約 870 萬元，", ""),
    "誤讀 95%": lambda t: t + "有 95% 的機率落在這裡。",
    "沒有建議": lambda t: t.replace("建議上線，先簽一年約。", ""),
    "沒有前提": lambda t: t.replace("沒有算進去的：", ""),
    "小數太多": lambda t: t.replace("91%", "91.372%"),
}
bad = [k for k in RULES if k not in BREAK]
if check(good): bad.append(f"原稿就沒過：{check(good)}")
for name, do in BREAK.items():
    new = do(good)
    if new == good or name not in check(new): bad.append(name)
print(f"弄壞 {len(BREAK)} 種，抓到 {len(BREAK) - len([b for b in bad if b in BREAK])} 種；原稿{'通過' if not check(good) else '沒過'}")
if bad: print("沒抓到：" + "、".join(bad)); sys.exit(1)
