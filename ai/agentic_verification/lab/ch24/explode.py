"""路徑爆炸示範：違反後置條件的輸入只在 2**n 條路徑中的一條上。"""


def tally(xs: list[int]) -> int:
    hits = 0
    for i, x in enumerate(xs):
        if (x > 0) == (i % 2 == 0):  # 每個元素一個分支：偶數位置正、奇數位置非正才算數
            hits += 1
    return hits


def tally4(xs: list[int]) -> int:
    """
    pre: len(xs) == 4
    post: __return__ != 4
    """
    return tally(xs)


def tally8(xs: list[int]) -> int:
    """
    pre: len(xs) == 8
    post: __return__ != 8
    """
    return tally(xs)


def tally12(xs: list[int]) -> int:
    """
    pre: len(xs) == 12
    post: __return__ != 12
    """
    return tally(xs)


def tally16(xs: list[int]) -> int:
    """
    pre: len(xs) == 16
    post: __return__ != 16
    """
    return tally(xs)
