"""合約只寫「月可用率 99.5%」。同一個二月，用五種說得通的算法各算一次。"""
from ch02.text import pad
from srelab import slo, traffic as T

PROMISE = 0.995


def by_minute(total, bad, share, at_least):
    """失敗比例超過 share 就算停機一分鐘；事件少於 at_least 的分鐘不判定，當成正常。"""
    return 1 - sum(n >= at_least and b / n > share for n, b in zip(total, bad)) / len(total)


def by_worst_hour(total, bad):
    hours = [(sum(total[i:i + 60]), sum(bad[i:i + 60])) for i in range(0, len(total), 60)]
    return min(slo.sli(n, b) for n, b in hours if n >= 100)


if __name__ == "__main__":
    total, bad = T.load("checkout")
    ways = [("一分鐘內全部失敗，才算停機", by_minute(total, bad, 0.999, 5)),
            ("一分鐘內超過一半失敗", by_minute(total, bad, 0.5, 5)),
            ("一分鐘內超過 1% 失敗", by_minute(total, bad, 0.01, 1)),
            ("一分鐘內超過 1% 失敗，至少 100 次才判定", by_minute(total, bad, 0.01, 100)),
            ("成功的送出 ÷ 全部送出", slo.sli(sum(total), sum(bad)))]
    print(f"[合約寫 {PROMISE:.1%}] 二月的訂單旅程，五種算法")
    for name, v in ways:
        print("  " + pad(name, 44) + f"{v:8.3%}　{'守住' if v >= PROMISE else '違約'}")
    print(f"  最糟的一小時（至少 100 次送出）：成功率 {by_worst_hour(total, bad):.1%}")
