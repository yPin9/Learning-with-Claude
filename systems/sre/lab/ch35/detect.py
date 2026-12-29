"""切換系統該等幾秒才動手？太急會為了網路抖動而切換，太慢則真的壞掉時多等。發生次數全是假設，請換成你量到的。"""
from math import exp

from ch02.text import pad

# (一年幾次, 平均多長秒數)。短的抖動很多，長的很少；長度用指數分布
BLIPS = ((60, 2), (6, 20), (1, 90))
REAL = 0.2                                          # 區域真的壞掉：五年一次（沿用 Ch 3），每次六小時
MESS = 6.0                                          # 假設：一次不必要的切換，收拾要六小時（GitHub 2018 是一天）
SWITCH = 10 / 60                                    # 假設：切過去本身要十分鐘


def false_alarms(t):
    return sum(n * exp(-t / mean) for n, mean in BLIPS)


if __name__ == "__main__":
    print("[等多久才切換] 一年裡，錯切幾次、合計多少小時不正常")
    print("  " + pad("等多久", 16) + pad("為了抖動而切換", 18) + pad("收拾花掉", 12) + pad("真的壞掉時多等", 18) + "合計")
    best = None
    for name, t in (("5 秒", 5), ("30 秒", 30), ("2 分", 120), ("5 分", 300), ("10 分", 600), ("30 分", 1800), ("從不切換", None)):
        f = 0 if t is None else false_alarms(t)
        wait = REAL * (6 if t is None else t / 3600 + SWITCH)
        total = f * MESS + wait
        best = min(best or (total, name), (total, name))
        print("  " + pad(name, 16) + pad(f"{f:.1f} 次" if f >= 0.05 else "幾乎沒有", 18) + pad(f"{f * MESS:.2f} 小時", 12) + pad(f"{wait:.2f} 小時", 18) + f"{total:.2f} 小時")
    print(f"  這組假設下最好的是「{best[1]}」")
