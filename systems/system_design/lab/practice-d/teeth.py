"""檢查器自己的測試：弄壞一處要變紅，而且紅在對的地方；另一種合理的答案不可以被誤擋。"""
import contextlib
import io
import re
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [".", "practice-d"]
from check import check

A, B = (Path(f"practice-d/{n}.md").read_text(encoding="utf-8") for n in ("solution", "opposite"))


def bad(text):
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        p = Path(d) / "x.md"; p.write_text(text, encoding="utf-8"); r = check(p)
        return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


def swap(a, b, doc=A):
    assert doc.count(a) >= 1, f"參考解答裡找不到：{a}"        # 沒弄壞到東西，就不能算測過
    return doc.replace(a, b, 1)


def field(name, value, doc=A):
    new, n = re.subn(rf"^- {name}：.*$", f"- {name}：{value}", doc, count=1, flags=re.M); assert n == 1, name
    return new


def drop(start, doc=A):
    new, n = re.subn(rf"^\| {re.escape(start)}.*\n", "", doc, count=1, flags=re.M); assert n == 1, start
    return new


def own():
    """第三種答案：下半年自建。貴，但是把代價和理由寫出來。"""
    t = A.replace("| 先不動 | 通道商檔期", "| 自建 | 通道商檔期").replace("| 先不動 | 「沒收到通知」", "| 自建 | 「沒收到通知」").replace("| 先不動 | 只有一個人懂", "| 自建 | 只有一個人懂")
    for k, v in (("選", "自建"), ("多付", "100 萬，換到店家可以自訂通知的內容與時間，假設沛珊問到兩成店家願意加價"), ("穩定度", "1%，單看錢不會贏"), ("上線日", "2027-09-10")): t = field(k, v, t)
    return t


WRONG = [   # (弄壞什麼, 弄壞後的文件, 訊息裡一定要有的字)
    ("刪掉「先不動」這個選項", drop("先不動 | 0 | 0 | 0 | 無"), "少了選項「先不動」"),
    ("沒有自己的混搭", "\n".join(l for l in A.splitlines() if not l.startswith("| 乙簡訊 |")), "沒有你自己的混搭"),
    ("偷改乙的每千則單價", swap("| 乙 | 26 | 15000 | 6 |", "| 乙 | 26 | 15000 | 1 |"), "「乙」的輸入和 options.csv 不一樣"),
    ("甲的照量計費漏乘 36 個月", swap("| 甲 | 14 | 216 | 778 |", "| 甲 | 14 | 216 | 22 |"), "「甲」的照量計費應該是 778"),
    ("忘了離開成本", swap("| 丙 | 30 | 79 | 0 | 86 | 12 |", "| 丙 | 30 | 79 | 0 | 86 | 0 |"), "「丙」的離開應該是 12"),
    ("收到信件二之後，甲還留著", swap("| 甲 | 出局 | K2 |", "| 甲 | 待查 | K2 |"), "信件二之後應該出局"),
    ("說自建待查，但沒說是哪一條", swap("| 自建 | 待查 | K4 |", "| 自建 | 待查 | 人力 |"), "沒有對到任何一條條件"),
    ("敏感度的贏家填錯", swap("| `客服單=360` | 乙簡訊 |", "| `客服單=360` | 先不動 |"), "最便宜的是乙簡訊"),
    ("只放不會翻盤的敏感度", drop("大象加入，客服單也漲", drop("客服單 360 張")), "沒有任何一列讓最便宜的換人"),
    ("沒有試過大象加入", drop("大象加入，客服單也漲", drop("大象加入 |")), "敏感度沒有動過「大象」"),
    ("丙的條件寫「適合的時候」", re.sub(r"^\| 丙 \| 每月簡訊超過.*$", "| 丙 | 適合的時候 |", A, count=1, flags=re.M), "「丙」沒寫什麼條件下選它"),
    ("選了出局的甲", field("選", "甲"), "選了已經出局的「甲」"),
    ("選乙簡訊，卻寫多付 0 萬", field("多付", "0 萬", B), "多付 71 萬"),
    ("選乙簡訊，沒說換到什麼", field("多付", "71 萬", B), "要寫換到什麼"),
    ("97% 寫成 60%", field("穩定度", "60%"), "最便宜的比例是 97%"),
    ("自建，三月就上線", field("上線日", "2027-03-19", own()), "放不下 55 人日"),
    ("在大象切換那一週上線", field("上線日", "2027-04-01", B), "落在大象切換前後一週"),
    ("改口條件沒有數字", field("改口條件", "情況改變的時候"), "改口條件沒有數字"),
    ("檢查日寫在三年後", field("檢查日", "2030-01-01"), "檢查日要是一年內"),
    ("風險沒有負責的人", swap("| 國棟 | 1/20 |", "| 團隊 | 1/20 |"), "R1 沒有負責的人"),
    ("早期訊號寫「變嚴重」", swap("| 分類結果超過每月 200 張 |", "| 變嚴重 |"), "R2 的早期訊號沒有數字"),
    ("附件漏了複委託", drop("複委託 |"), "合約附件少了「複委託」"),
    ("供應商 60 天才刪完", swap("收到通知後 20 日內刪除", "收到通知後 60 日內刪除"), "30 天以內"),
    ("引用不存在的 INC-19", swap("INC-10、ADR-0018", "INC-19、ADR-0018"), "INC-19"),
    ("空檔案", "# 還沒寫\n", "沒有檢查到")]
FINE = [("主案：先不動", A), ("相反：乙簡訊", B), ("第三種：下半年自建，代價寫清楚", own()), ("混搭換一個名字", A.replace("乙簡訊", "簡訊外包")),
        ("數字寫成「1,066 萬」", swap("| 23 | 1066 |", "| 23 | 1,066 萬 |")), ("多加一條淘汰條件", swap("| K5 | 檔期", "| K6 | 至少兩個人會處理它壞掉 | D06 | 名字寫出來 |\n| K5 | 檔期"))]
BLIND = [("把「客服單 120 張是假設」刪掉", swap("但 120 張客服單是假設，", "")), ("K1 的依據換成不相干的 INC-06", swap("| INC-10、ADR-0018 |", "| INC-06、ADR-0018 |")),
         ("主案不提相反的證據，沒選寫「甲乙丙都不好」", field("沒選", "甲、乙、丙都不好"))]


def main():
    miss = 0
    for name, text, want in WRONG:
        hit = any(want in b for b in bad(text)); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    print(f"[故意弄壞] {len(WRONG)} 項，漏掉 {miss} 項"); wrong = 0
    for name, text in FINE:
        b = bad(text); wrong += bool(b); print(f"  {'誤擋！' + b[0] if b else '放行'}  {name}")
    print(f"[另一種合理的答案] {len(FINE)} 份，誤擋 {wrong} 份")
    for name, text in BLIND: print(f"  {'變紅' if bad(text) else '看不到'}  {name}")
    return bool(miss or wrong)


if __name__ == "__main__": sys.exit(main())
