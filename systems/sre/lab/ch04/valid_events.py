"""同一小時的請求，換一種「什麼算有效、什麼算好」的規則，SLI 差多少。事件數是本章自訂的合成資料。"""
from ch02.text import pad
from srelab import slo

# (說明, 狀態, 次數)
EVENTS = [
    ("成功拿到訂單編號", "ok", 41_200),
    ("座位剛被別人選走", "sold", 9_600),
    ("使用者填錯卡號，付安拒絕", "declined", 1_900),
    ("格式錯誤的請求（舊版 App 的 bug）", "bad_request", 1_300),
    ("被擋下來的搶票機器人", "bot", 30_500),
    ("還在候位室排隊，沒有放進來", "waiting", 18_100),
    ("使用者等不到回應，自己關掉", "abandoned", 700),
    ("伺服器錯誤或逾時", "error", 420),
]
# 規則: (不算進分母的, 算好的)
RULES = [
    ("狀態碼 200 才算好，全部當分母", (), ("ok",)),
    ("只有伺服器錯誤算壞", (), ("ok", "sold", "declined", "bad_request", "bot", "waiting", "abandoned")),
    ("只有伺服器錯誤算壞，扣掉機器人", ("bot",), ("ok", "sold", "declined", "bad_request", "waiting", "abandoned")),
    ("本章的規格", ("bot", "declined", "waiting"), ("ok", "sold")),
]


def score(drop, good):
    valid = [(k, n) for _, k, n in EVENTS if k not in drop]
    total = sum(n for _, n in valid)
    return total, slo.sli(total, sum(n for k, n in valid if k not in good))


if __name__ == "__main__":
    print(f"[開賣一小時] 共 {sum(n for *_, n in EVENTS):,} 次請求")
    for name, _, n in EVENTS:
        print("  " + pad(name, 36) + pad(f"{n:,}", 8, True))
    print("[換一種規則]")
    for name, drop, good in RULES:
        total, s = score(drop, good)
        print("  " + pad(name, 36) + f"分母 {total:7,}　SLI {s:.2%}")
    n = dict((k, v) for _, k, v in EVENTS)
    print(f"[候位室另外量] 想買的人裡，這一小時有被放進來的比例 "
          f"{1 - n['waiting'] / sum(v for k, v in n.items() if k != 'bot'):.1%}")
