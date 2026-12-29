"""檢查器自己的測試：弄壞一處要紅在對的地方；寫法不同但合理的要放行；看不到的事老實列出來。"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
from ch38.onepager_lint import check

GOOD = Path("ch38/for-ceo.md").read_text(encoding="utf-8")


def bad(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.md"; p.write_text(text, encoding="utf-8"); r = check(p); return r.bad or ([] if r.checked else ["沒有檢查到"])


def swap(a, b):
    assert GOOD.count(a) >= 1, a; return GOOD.replace(a, b, 1)


def drop(start):
    out = re.sub(rf"^{re.escape(start)}.*\n", "", GOOD, count=1, flags=re.M); assert out != GOOD, start; return out


WRONG = [("加一句行話", swap("檔期一忙", "因為是同步耦合，檔期一忙"), "行話"), ("加一句嚇人的話", swap("**還不知道**", "後果非常嚴重。\n\n**還不知道**"), "嚇人"),
         ("拿掉「不做」", drop("| 不做"), "沒有「不做」"), ("沒有建議", swap("（建議）", ""), "剛好建議一個"), ("建議的選項沒寫錢", swap("8 人日，6.4 萬元；之後每年約 3.2 萬元", "8 人日"), "沒有金額"),
         ("損失只寫一個數字", swap("9 萬到 40 萬元", "40 萬元"), "沒有範圍"), ("沒說哪天前要決定", swap("1/22（五）前，", ""), "「請你決定」裡沒有日期"),
         ("把握沒有依據", swap("依據是", "因為"), "「把握有多大」裡沒有依據"), ("不知道，也沒說何時知道", swap("國棟 1/29 前查完", "國棟會去查"), "「還不知道」裡沒有日期"),
         ("沒說怎麼知道有用", drop("**怎麼知道有用**"), "少了「怎麼知道有用」"), ("寫成三頁", GOOD + "補充說明一些細節。" * 60, "超過一頁"), ("空檔案", "", "沒有檢查到")]
FINE = [("給佳穎的一頁", GOOD), ("建議不做", swap("先分開（建議）", "先分開").replace("| 不做 |", "| 不做（建議） |")), ("只有兩個選項", drop("| 分開，再重寫"))]
BLIND = [("誤導的那一份", Path("ch38/misleading.md").read_text(encoding="utf-8")), ("刪掉「這兩家是我猜的」", swap("，這兩家是我猜的", ""))]


def main():
    miss = 0
    for n, t, want in WRONG: hit = any(want in b for b in bad(t)); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {n}")
    stop = [(n, bad(t)) for n, t in FINE]; print(f"[故意弄壞] {len(WRONG)} 項，漏掉 {miss} 項；[合理的寫法] {len(FINE)} 份，誤擋 {sum(bool(b) for _, b in stop)} 份")
    for n, t in BLIND: print(f"  {'變紅' if bad(t) else '看不到'}  {n}")
    return bool(miss or any(b for _, b in stop))


if __name__ == "__main__": sys.exit(main())
