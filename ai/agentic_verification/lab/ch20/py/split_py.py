"""Ch 0 的 Python split（原版，含 B1 的簡化版）。在本章扮演「舊系統」：TypeScript 版是照它翻譯的。"""


def split(total: int, n: int) -> list[int]:
    shares = [total // n] * n
    shares[0] += total % n
    return shares
