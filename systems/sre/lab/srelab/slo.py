"""SLI、錯誤預算、燃燒率與多窗口告警。輸入是每分鐘一筆的 total 與 bad。"""
from itertools import accumulate

DAYS = 28                       # 本課的 SLO 都看滾動 28 天


class Series:
    def __init__(self, total, bad):
        assert len(total) == len(bad) and total, "沒有資料"
        self.n = len(total)
        self._t, self._b = [0, *accumulate(total)], [0, *accumulate(bad)]

    def window(self, end, minutes):
        """[end-minutes, end) 這段的 (total, bad)。資料還不夠長就用現有的。"""
        a = max(0, end - minutes)
        return self._t[end] - self._t[a], self._b[end] - self._b[a]

    def all(self):
        return self._t[-1], self._b[-1]


def sli(total, bad):
    if total <= 0:
        raise ValueError("沒有事件，SLI 沒有定義（不等於 100%）")
    return 1 - bad / total


def budget(total, target):
    """容許的壞事件數。"""
    return total * (1 - target)


def used(total, bad, target):
    """預算用掉幾倍：1.0 是剛好用完。"""
    return bad / budget(total, target)


def burn(total, bad, target):
    """燃燒率：目前的錯誤比例是容許比例的幾倍。沒有流量時回 0，另外用流量告警補這個洞。"""
    return 0.0 if total == 0 else bad / total / (1 - target)


def factor(spend, long_hours, days=DAYS):
    """long_hours 內花掉 spend 比例的預算，對應的燃燒率。30 天窗、2%、1 小時 = 14.4。"""
    return spend * days * 24 / long_hours


# (名稱, 長窗分鐘, 短窗分鐘, 花掉的預算比例, 動作)；短窗是長窗的 1/12
RULES = (("fast", 60, 5, 0.02, "page"), ("medium", 360, 30, 0.05, "page"), ("slow", 4320, 360, 0.10, "ticket"))


def firing(series, target, long_m, short_m, threshold, min_bad=0):
    """回傳告警成立的 [開始分鐘, 結束分鐘) 清單。兩個窗都超過門檻才算。"""
    out, start = [], None
    for m in range(1, series.n + 1):
        t1, b1 = series.window(m, long_m)
        on = b1 >= max(1, min_bad) and burn(t1, b1, target) > threshold
        if on:
            t2, b2 = series.window(m, short_m)
            on = burn(t2, b2, target) > threshold
        if on and start is None:
            start = m
        elif not on and start is not None:
            out.append((start, m))
            start = None
    if start is not None:
        out.append((start, series.n + 1))
    return out


def evaluate(series, target, rules=RULES, days=DAYS, min_bad=0):
    return {name: (action, firing(series, target, lo, sh, factor(sp, lo / 60, days), min_bad))
            for name, lo, sh, sp, action in rules}
