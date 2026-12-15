"""修正版 allocate（整數版）：零頭逐一 +1 給權重 > 0 的人，從前面開始。"""


def allocate_fixed(total: int, weights: list[int]) -> list[int]:
    wsum = sum(weights)
    shares = [total * w // wsum for w in weights]  # // 向負無窮取整，所以零頭一定 >= 0
    remainder = total - sum(shares)
    for i, w in enumerate(weights):
        if remainder == 0:
            break
        if w > 0:
            shares[i] += 1
            remainder -= 1
    return shares
