"""最小重現：CrossHair 0.0.117 + Python 3.13 把符號字串餵給 Decimal() 時，回報一個不存在的例外。"""

from decimal import Decimal


def to_dec(text: str) -> Decimal:
    """
    pre: text == "5"
    post: True
    """
    return Decimal(text)
