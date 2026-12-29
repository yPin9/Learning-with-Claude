"""同時發幾張通知？只要一位，卻可能來兩位。"""
from math import comb


def dist(k, p):
    """同時發 k 張、每張接受機率 p：0 位、1 位、2 位以上。"""
    f = [comb(k, i) * p**i * (1 - p) ** (k - i) for i in range(k + 1)]
    return f[0], f[1] if k else 0, sum(f[2:])


def sequential(p, days, maxn=3):
    """一次一張，每張給 days 天考慮；回傳錄到的機率與平均用掉的天數。"""
    q = 1 - p
    return 1 - q**maxn, sum(days * q**i for i in range(maxn))


if __name__ == "__main__":
    print("[同時發] 每張接受的機率各自獨立（假設）；沒有人來｜剛好一位｜兩位以上")
    for p in (.3, .5, .7):
        print(f"  接受率 {p:.0%}：" + "　".join(f"{k} 張 {a:.0%}｜{b:.0%}｜{c:.0%}" for k in (1, 2, 3) for a, b, c in [dist(k, p)]))
    print("[一次一張，最多三張] 錄到人的機率、平均要等幾天")
    for d in (3, 5, 10):
        a, b = sequential(.5, d)
        print(f"  每張給 {d:2d} 天考慮：{a:.0%}，平均 {b:.1f} 天，最慢 {3 * d} 天")
