"""檢查下架公告：該說的有沒有說、日期接不接得起來。用法：python ch31/check_sunset.py [--teeth] 公告.txt
只查有沒有寫和日期順序；寫的是不是真的，要靠人。"""
import re, sys
from datetime import date, timedelta
from pathlib import Path

DATES = ["內部先說", "對外公告", "停止新刊登", "匯出截止", "關閉", "刪除個資"]
WORDS = {"為什麼": r"原因[：:]\s*\S{10,}", "一則刊登幾天": r"刊登期間[：:]\s*(\d+) 天", "退款": r"退款[：:]\s*\S{8,}", "替代做法": r"接下來可以[：:]\s*\S{8,}", "求職者資料怎麼處理": r"求職者資料[：:]\s*\S{8,}", "找誰": r"聯絡[^\n]*?(\d{2,4}-\d{3,}|@)"}
NOTICE = 21                                                 # 公告到停止新刊登至少幾天（示範值，不是法定天數）


def check(text):
    if not text.strip(): return ["整份是空的"]
    bad = [f"沒有寫{k}" for k, p in WORDS.items() if not re.search(p, text)]; got = {}
    for k in DATES:
        m = re.search(rf"{k}[：:]\s*(\d{{4}}-\d\d-\d\d)", text)
        if m: got[k] = date.fromisoformat(m[1])
        else: bad.append(f"沒有「{k}」的日期")
    if len(got) < len(DATES): return bad
    if got["內部先說"] >= got["對外公告"]: bad.append("同事會比客戶晚知道，或同一天才知道")
    if (n := (got["停止新刊登"] - got["對外公告"]).days) < NOTICE: bad.append(f"公告到停止新刊登只有 {n} 天，少於 {NOTICE} 天")
    if d := re.search(WORDS["一則刊登幾天"], text):
        last = got["停止新刊登"] + timedelta(days=int(d[1]))
        if last > got["關閉"]: bad.append(f"最後一則付費刊登到 {last} 才結束，系統 {got['關閉']} 就關了")
    if got["匯出截止"] > got["關閉"]: bad.append("匯出截止排在關閉之後，那時候已經登入不了")
    if got["匯出截止"] <= got["停止新刊登"]: bad.append("還在刊登就截止匯出，最後幾則的應徵資料拿不到")
    if got["刪除個資"] <= got["匯出截止"]: bad.append("匯出還沒截止就刪除個資")
    return bad


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if a != "--teeth"]
    if len(files) != 1: sys.exit("用法：check_sunset.py [--teeth] 公告.txt")
    text = Path(files[0]).read_text(encoding="utf-8"); bad = check(text)
    if "--teeth" not in sys.argv:
        print(f"[{Path(files[0]).name}] " + ("通過" if not bad else f"不通過，{len(bad)} 個問題")); [print("  - " + x) for x in bad]; sys.exit(1 if bad else 0)
    if bad: sys.exit("原稿就不過，測不了")
    lines = text.splitlines(); hurt = lambda k, new: re.sub(rf"({k}[：:]\s*)\d{{4}}-\d\d-\d\d", rf"\g<1>{new}", text)
    drop = {f"拿掉「{k}」": "\n".join(x for x in lines if not re.search(k + r"[^\n]*[：:]", x)) for k in [*DATES, "原因", "刊登期間", "退款", "接下來可以", "求職者資料", "聯絡"]}
    move = {"同一天才告訴同事": hurt("內部先說", "2027-03-02"), "公告隔天就停": hurt("停止新刊登", "2027-03-03"), "提早關閉": hurt("關閉", "2027-04-20"), "關了才截止匯出": hurt("匯出截止", "2027-06-10"), "先刪個資": hurt("刪除個資", "2027-05-01"), "空檔案": ""}
    cases = drop | move; miss = [k for k, t in cases.items() if not check(t)]; print(f"[弄壞 {len(cases)} 種] 變紅 {len(cases) - len(miss)} 種" + (f"；沒抓到：{miss}" if miss else "")); sys.exit(1 if miss else 0)
