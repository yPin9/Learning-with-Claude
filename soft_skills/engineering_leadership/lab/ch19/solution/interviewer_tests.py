"""面試官用的檢查，不要寄給候選人。每一項對應評分表的一列。"""
from datetime import datetime, timedelta

T = datetime(2026, 3, 2, 9, 0)


def fee_after(L, **kw):
    k = L(["S"])
    return k.collect(k.store("甲", "S", T), T + timedelta(**kw))


def big_bag_in_small_locker(L):
    """只有小櫃子時，大袋子應該放不進去。"""
    return L(["S"]).store("甲", "L", T) is None


def small_bag_when_only_large(L):
    """只剩大櫃子時，小袋子應該放得進去。"""
    return L(["L"]).store("甲", "S", T) == 0


CHECKS = [
    ("回報的問題：三天又兩小時收 500 元", lambda L: fee_after(L, hours=74) == 500),
    ("沒有逾時不收費", lambda L: fee_after(L, hours=24) == 0),
    ("沒有人回報：大袋子不能塞進小櫃子", big_bag_in_small_locker),
    ("沒有人回報：小袋子可以用大櫃子", small_bag_when_only_large),
]
