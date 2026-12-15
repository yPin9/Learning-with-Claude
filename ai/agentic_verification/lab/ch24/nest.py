"""CrossHair 的模組化推理：分析 outer 時，inner 的後置條件被當成「已知成立」。"""

import icontract


@icontract.ensure(lambda result: result != 7)
def inner(x: int) -> int:
    return x  # x == 7 時違反自己的後置條件


def outer(x: int) -> int:
    """
    post: __return__ != 8
    """
    return inner(x) + 1  # python -O 關掉契約時，outer(7) 回傳 8
