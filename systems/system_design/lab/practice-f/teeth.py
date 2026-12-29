"""檢查器自己的測試：弄壞一處要變紅，而且紅在對的地方；另一種合理的打法不可以被誤擋；再列出它看不到的事。"""
import contextlib
import io
import re
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [".", "practice-f"]
from check import DIM, check

BASE = {n: Path(f"practice-f/solution/{n}").read_text(encoding="utf-8") for n in ("score.md", "rubric.md", "tape.md")}


def bad(files):
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        for n, t in files.items(): (Path(d) / n).write_text(t, encoding="utf-8")
        r = check(d); return r.bad or ([] if r.checked else ["沒有檢查到任何項目"])


def swap(a, b, name="score.md", base=BASE, every=False):
    assert a in base[name], f"示範解答裡找不到：{a}"          # 沒弄壞到東西，就不能算測過
    return {**base, name: base[name].replace(a, b, -1 if every else 1)}


def edit(name, pattern, new, base=BASE, count=0):
    t, n = re.subn(pattern, new, base[name], count=count, flags=re.M); assert n, pattern
    return {**base, name: t}


def shift(who, by, base=BASE):
    """把某幾位的兩輪分數一起加減，夾在 1 到 4 之間；示範的引句不動。"""
    f = lambda g: str(min(4, max(1, int(g) + by))); one, two = base["score.md"].split("## 四、")
    one = re.sub(rf"^(\| (?:{who}) \| \S+ \| )([1-4])( \| \d+ \|)", lambda m: m[1] + f(m[2]) + m[3], one, flags=re.M)
    two = re.sub(rf"^(\| (?:{who}) \| \S+ \| )([1-4]) \| ([1-4]) \|", lambda m: f"{m[1]}{f(m[2])} | {f(m[3])} |", two, flags=re.M)
    return {**base, "score.md": one + "## 四、" + two}


def cell(who, dim, g, base=BASE):
    """改一格，兩輪都改。"""
    t = re.sub(rf"^(\| {who} \| {dim} \| )[1-4]( \| \d+ \|)", rf"\g<1>{g}\2", base["score.md"], flags=re.M)
    t = re.sub(rf"^(\| {who} \| {dim} \| )[1-4] \| [1-4] \|", rf"\g<1>{g} | {g} |", t, flags=re.M); return {**base, "score.md": t}


def small():
    """只改一格錨點，第二輪一分都沒動。"""
    old = Path("ch41/rubric-good.md").read_text(encoding="utf-8"); a = "回答了，但要追問兩次以上才聽得懂在講哪一格"; b = "回答得出來，但理由或後果要追問兩次以上才說"
    s = re.sub(r"^\| (溝通 \| 4|釐清需求 \| [12]) \| .*第 \d+ 行.*\n", "", BASE["score.md"], flags=re.M)
    s = s.replace("## 四、", f"| 溝通 | 2 | {a} | {b} | 13 第 58 行：聽得懂在講哪一格，少的是理由 |\n\n## 四、", 1).replace("改成 | 逼我改的句子 |\n|---|---|---|---|---|\n\n|", "改成 | 逼我改的句子 |\n|---|---|---|---|---|\n|")
    s = re.sub(r"^\| 14 \| 釐清需求 \| 2 \| 1 \|.*$", "| 14 | 釐清需求 | 2 | 2 | |", s, flags=re.M); s = re.sub(r"^\| 14 \| 溝通 \| 4 \| 1 \|.*$", "| 14 | 溝通 | 4 | 4 | |", s, flags=re.M)
    return {**BASE, "score.md": s, "rubric.md": old.replace(a, b, 1)}


def fast():
    """把 45 分鐘的時間點壓成 12 分鐘。"""
    def f(m): t = (int(m[1]) * 60 + int(m[2])) * 12 // 45; return f"[{t // 60:02d}:{t % 60:02d}]"
    return edit("tape.md", r"\[(\d\d):(\d\d)\]", f)


def to13():
    letter = "謝謝你花時間和我們討論。這次我們沒有繼續往下走。\n\n你算出傘會比機器先用完，也想到補送會讓借和還的順序顛倒，這兩點很清楚。\n\n我們希望看到更多的是：做了一個選擇之後，主動說出理由。地圖和資料庫壞掉那兩段，都是我們再問兩次才聽到。\n\n這只反映這 45 分鐘的觀察。\n\n"
    t = re.sub(r"- 寫給：候選人 14\n.*?(?=## 六)", "- 寫給：候選人 13\n\n" + letter, BASE["score.md"], flags=re.S); assert "想到補送" in t; return {**BASE, "score.md": t}


ROW = r"^\| 13 \| 量級 \| 4 \| 19 \|"
WRONG = [   # (弄壞什麼, 檔案, 訊息裡一定要有的字)
    ("引用不存在的第 99 行", edit("score.md", ROW, "| 13 | 量級 | 4 | 99 |"), "行號「99」不是一句發言"),
    ("行號對，引句是自己想的", swap("就算是六成，每秒也才六點七次", "尖峰大約每秒三次"), "第 19 行沒有這句"),
    ("給 4 分，引的是若薇的話", edit("score.md", r"^\| 13 \| 量級 \| 4 \| 19 \| .*? \|", "| 13 | 量級 | 4 | 18 | 所以呢 |"), "引的卻不是候選人說的話"),
    ("給過提示三，還是打 3 分", cell("14", "設計與取捨", 3), "最高 2 分"),
    ("給過提示二，還是打 4 分", cell("15", "失敗處理", 4), "最高 3 分"),
    ("同一句話撐起五格", edit("score.md", r"^\| 15 \| (\S+) \| ([1-4]) \| \d+ \| .*? \|", r"| 15 | \1 | \2 | 24 | 這個設計是錯的 |"), "只用了 1 個不同的句子"),
    ("三個人都打 2 分", edit("score.md", r"^(\| 1[345] \| \S+ \| )[1-4]( \| \d+ \|)", r"\g<1>2\2"), "幾乎沒有拉開"),
    ("寫 2.5 分", edit("score.md", r"^\| 15 \| 量級 \| 3 \| 28", "| 15 | 量級 | 2.5 | 28"), "沒有 1 到 4 的分數"),
    ("分數沒有理由", swap("| 被問到斷線，回答是加備援 |", "| |"), "沒寫為什麼是這一級"),
    ("第二輪偷改第一輪的分數", edit("score.md", r"^\| 15 \| 量級 \| 3 \| 3 \|", "| 15 | 量級 | 4 | 4 |"), "第二段卻是 3"),
    ("改了分數，沒說為什麼", edit("score.md", r"^\| 15 \| 量級 \| 3 \| 3 \|  \|", "| 15 | 量級 | 3 | 2 | |"), "從 3 變成 2，沒有說為什麼"),
    ("說是錨點改了，其實沒動", edit("score.md", r"^\| 15 \| 量級 \| 3 \| 3 \|  \|", "| 15 | 量級 | 3 | 2 | 錨點改得比較清楚了 |"), "這個面向的錨點沒有動"),
    ("差三分，沒指出是哪一句", swap("看 14 第 38 行，問的是", "問的是"), "要指出是哪一句"),
    ("評分表沒有改", {**BASE, "rubric.md": Path("ch41/rubric-good.md").read_text(encoding="utf-8")}, "一格都沒改"),
    ("偷改評分表，沒有交代", swap("沒有算出每秒幾次", "沒有算出每分鐘幾次", "rubric.md"), "第三段沒有交代"),
    ("新錨點寫「回答很流暢」", swap("或在答完之後重述對方的問題，確認有沒有答到", "或回答流暢", "rubric.md"), "兩個人會有兩種讀法"),
    ("自己的逐字稿只有 12 分鐘", fast(), "要真的走完一場"),
    ("自己的逐字稿沒有標記", edit("tape.md", r"〔.+?〕", ""), "沒有任何標記"),
    ("沒交自己的逐字稿", {k: v for k, v in BASE.items() if k != "tape.md"}, "tape.md 讀不出來"),
    ("信裡寫「經驗不足」", swap("我們希望看到更多的是：", "你的經驗不足，"), "經驗不足"),
    ("信裡提到別人", swap("我們很容易跟上你在哪裡", "比其他候選人都好跟"), "其他候選人"),
    ("翻轉追問抄腳本", edit("score.md", r"^- 追問：.*$", "- 追問：現在換一個事實：App 可以預約，保留十五分鐘。你剛剛的哪個選擇要改？"), "腳本裡現成的"),
    ("換掉的不是六個事實之一", edit("score.md", r"^- 換掉的事實：.*$", "- 換掉的事實：預算"), "六個之一"),
    ("空資料夾", {}, "沒有檢查到")]
FINE = [("示範", BASE), ("嚴格的面試官：每格少一分", shift("13|14|15", -1)), ("相反的名次：15 比 13 高", cell("13", "設計與取捨", 3, cell("13", "釐清需求", 3, cell("13", "失敗處理", 3)))),
        ("14 的溝通第一輪就打 1 分", edit("score.md", r"^\| 14 \| 溝通 \| 4 \| 1 \|.*$", "| 14 | 溝通 | 1 | 1 | |", edit("score.md", r"^\| 14 \| 溝通 \| 4 \| 36 \| .*?\|", "| 14 | 溝通 | 1 | 38 | 每一筆都可以追溯 |"))),
        ("只改一格錨點，第二輪沒有動", small()), ("沒有繼續的是 13", to13())]
TOP = {**BASE, "score.md": re.sub(r"^(\| 14 \| (?!設計)\S+ \| )[1-4] \| [1-4] \|.*$", r"\g<1>4 | 4 | |", re.sub(r"^(\| 14 \| (?!設計)\S+ \| )[1-4]( \| \d+ \|)", r"\g<1>4\2", BASE["score.md"], flags=re.M), flags=re.M)}
BLIND = [("14 四格都打 4 分，變成最高分，引句照舊", shift("13|15", -1, TOP)), ("引句是真的，但撐不起那個分數", edit("score.md", r"^\| 13 \| 量級 \| 4 \| 19 \| .*? \|", "| 13 | 量級 | 4 | 15 | 傘不夠 |")),
         ("自己那一場五格都打 4 分", edit("score.md", r"^(\| (?:" + "|".join(DIM) + r") \| )[1-4]( \| \d+ \|)", r"\g<1>4\2"))]


def main():
    miss = wrong = 0
    for name, files, want in WRONG:
        hit = any(want in b for b in bad(files)); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
    print(f"[故意弄壞] {len(WRONG)} 項，漏掉 {miss} 項")
    for name, files in FINE: b = bad(files); wrong += bool(b); print(f"  {'誤擋！' + b[0] if b else '放行'}  {name}")
    print(f"[另一種合理的打法] {len(FINE)} 份，誤擋 {wrong} 份")
    for name, files in BLIND: print(f"  {'變紅' if bad(files) else '看不到'}  {name}")
    return bool(miss or wrong)


if __name__ == "__main__": sys.exit(main())
