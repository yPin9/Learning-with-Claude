"""每個請求只有 1% 慢，看一頁的人有多少會遇到。公式與模擬；加上「一起慢」的情況。"""
import random

from ch02.text import pad

N = 40000


def page(rng, calls, slow, together):
    """一頁裡有沒有至少一個慢的。together：這一頁的請求全部共用同一個運氣。"""
    return rng.random() < slow if together else any(rng.random() < slow for _ in range(calls))


def main():
    rng = random.Random(20)
    print("[每個請求有 1% 慢] 至少遇到一個慢請求的人")
    print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate((
        ("情況", 26), ("公式", 8), ("各自慢", 10), ("一起慢", 10)))))
    for title, calls in (("一頁 1 個請求", 1), ("一頁 20 個請求", 20), ("看 5 頁，共 100 個請求", 100)):
        got = [sum(page(rng, calls, 0.01, t) for _ in range(N)) / N for t in (False, True)]
        cells = (title, f"{1 - 0.99 ** calls:.0%}", *(f"{g:.0%}" for g in got))
        print("  " + "".join(pad(c, w, i > 0) for i, (c, w) in enumerate(zip(cells, (26, 8, 10, 10)))))
    need = 0.99 ** (1 / 20)
    print(f"[倒過來] 要 99% 的頁面都不慢，20 個請求各自要有 {need:.2%} 不慢")


if __name__ == "__main__":
    main()
