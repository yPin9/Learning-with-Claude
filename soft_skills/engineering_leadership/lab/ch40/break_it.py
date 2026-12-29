"""弄壞備忘和風險表，確認會變紅；最後是看不到的那一種。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from memo_check import check
import risk_check

good, risk = (HERE / "board_memo_v1.md").read_text(encoding="utf-8"), (HERE / "risks.csv").read_text(encoding="utf-8")
assert not check(good) and not risk_check.check(risk)


def swap(t, a, b):
    assert a in t, a
    return t.replace(a, b)


cases = {"空檔": check(""), "拿掉請求": check(re.sub(r"(?m)^- 請求.*\n", "", good)), "請求沒有日期": check(re.sub(r"(?m)^(- 請求.：).*$", r"\1請支持工程", good)),
         "拿掉不知道的事": check(re.sub(r"(?s)## 還不知道的事.*?(?=## 接下來)", "", good)), "不知道，也沒說哪天會知道": check(re.sub(r"(?m)^- 北港鮮配為什麼走.*$", "- 北港鮮配為什麼走", good)),
         "正文 252 改成 225": check(swap(good, "252 分鐘", "225 分鐘")), "正文和附錄一起改": check(swap(good, "252", "225")), "拿掉一個出處": check(swap(good, " [5]", "")),
         "附錄少了比較": check(swap(good, "| 上半年 54 |", "|  |")), "加一句術語": check(swap(good, "## 接下來\n", "## 接下來\n- 完成 Kafka 遷移\n")), "加一句空話": check(swap(good, "## 接下來\n", "## 接下來\n- 持續優化穩定性\n")),
         "風險：負責人寫團隊": risk_check.check(swap(risk, ",宗翰,", ",平台團隊,")), "風險：只寫高": risk_check.check(swap(risk, "18 個準時 5 個", "高")), "風險：日期過了": risk_check.check(swap(risk, "2027-02-26", "2026-12-31")),
         "風險：沒有人接受": risk_check.check(swap(risk, "2027-02-26,雅雯", "2027-02-26,"))}
miss = [k for k, v in cases.items() if not v]
print(f"弄壞 {len(cases)} 種，抓到 {len(cases) - len(miss)} 種" + (f"；漏掉 {miss}" if miss else ""))
hide = re.sub(r"；10 月 19 日 100 家客戶受影響，94 分鐘 \[3\]", "", good)
hide = re.sub(r"(?m)^- 去年答應客戶.*\n", "", hide)
assert hide != good
print("刪掉 10 月那次中斷和準時率 → " + ("抓到" if check(hide) else "沒抓到。漏說的事，要靠知道的人來看"))
sys.exit(bool(miss))
