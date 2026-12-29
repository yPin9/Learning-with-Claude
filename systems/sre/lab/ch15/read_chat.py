"""把 INC-25 的聊天室標成六類，看指揮出現前後差在哪裡。

GOLD 是人工標的（本章作者，一個人標一次）；guess 是關鍵字規則。兩者並列，讓誤判看得見。
"""
import re
from collections import Counter

from ch02.text import pad
from srelab.data import rows

KINDS = ("觀察", "假設", "動作", "決定", "疑問", "對外")
GOLD = ("疑問 觀察 觀察 疑問 假設 觀察 觀察 動作 觀察 觀察 動作 動作 疑問 對外 觀察 假設 動作 觀察 疑問 觀察 "
        "決定 決定 動作 觀察 觀察 疑問 決定 動作 觀察 決定 決定 決定 決定 決定").split()
RULES = (                                   # 由上往下，第一個符合的算數
    ("疑問", r"？"),
    ("對外", r"主辦單位|客人|對外"),
    ("決定", r"指揮|先不要|結束事故"),
    ("動作", r"我先|收到|加到|重啟|退版"),
    ("假設", r"是不是|可能|應該是|吧"),
)
# 動到正式環境的四件事：(宣布, 做完, 誰, 做了什麼, 之後哪一則回報結果)
CHANGES = (("12:15", "12:17", "冠宇", "訂單服務加到兩倍", "12:22"), ("12:26", "12:28", "立安", "重啟訂單服務", "12:28"),
           ("12:33", "12:39", "佩珊", "退掉早上那版", "12:39"), ("12:44", "12:46", "冠宇", "候位室降到 10%、重啟座位服務", "12:48"))
# 問題 -> 第一則真的回答它的訊息
ASKED = (("12:03", "雅筑", "一直轉圈圈，正常嗎", "12:04"), ("12:19", "雅筑", "客服要怎麼回", "12:32"),
         ("12:24", "品妍", "是不是早上那版", "12:32"), ("12:43", "佩珊", "一直在做沒有人要的事？", "12:44"))


def guess(text):
    return next((k for k, pat in RULES if re.search(pat, text)), "觀察")


def mins(t):
    return int(t[:2]) * 60 + int(t[3:])


def main():
    chat = rows("inc25/chat")
    assert len(chat) == len(GOLD), f"聊天有 {len(chat)} 則，人工標記 {len(GOLD)} 則；資料改過就要重標"
    print("[有指揮之前與之後] 人工標記")
    print("  " + pad("", 24) + "".join(pad(k, 6, True) for k in KINDS))
    for name, a, b in (("12:09～12:30，沒有指揮", "12:09", "12:31"), ("12:31～12:48，有指揮", "12:31", "12:49")):
        c = Counter(g for r, g in zip(chat, GOLD) if a <= r["time"] < b)
        print("  " + pad(name, 24) + "".join(pad(str(c[k]), 6, True) for k in KINDS))
    print("[動到正式環境的四件事]")
    for said, done, who, what, seen in CHANGES:
        end = "" if seen == done else f"，{seen} 才回報結果"
        print(f"  {said} {who}：{pad(what, 30)}宣布到做完 {mins(done) - mins(said)} 分{end}")
    print("[問題等了多久]")
    for t, who, what, ans in ASKED:
        print(f"  {t} {who}：{pad(what, 26)}{mins(ans) - mins(t):3} 分鐘")
    wrong = [(r, g, k) for r, g in zip(chat, GOLD) if (k := guess(r["text"])) != g]
    print(f"[關鍵字規則] {len(chat)} 則裡有 {len(chat) - len(wrong)} 則和人工一致，不一致的 {len(wrong)} 則：")
    for r, g, k in wrong:
        print(f"  {r['time']} 人工 {g}／規則 {k}　{r['text'][:24]}")


if __name__ == "__main__":
    main()
