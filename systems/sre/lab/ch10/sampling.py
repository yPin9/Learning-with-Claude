"""頭部取樣和尾部取樣各留下什麼。二月平日的比例是假設：失敗 0.4%、很慢 1%。"""
import random

from ch02.text import pad

N, FAIL, SLOW = 200_000, 0.004, 0.01
W = (30, 10, 10, 10, 14, 16)


def requests(rng):
    """(失敗, 花幾秒)。很慢的那 1% 從 3 秒起跳，有一部分超過 10 秒；失敗和慢各自獨立。"""
    for _ in range(N):
        yield rng.random() < FAIL, 3 + rng.expovariate(1 / 5) if rng.random() < SLOW else rng.uniform(0.1, 1.0)


def head(p):
    """進門時就決定，那時還不知道結果。"""
    return lambda rng, failed, sec: rng.random() < p


def tail(p, wait):
    """等 wait 秒再決定：失敗的、超過 3 秒的全留，其餘留 p。還沒做完的，看起來沒有失敗也不慢。"""
    def rule(rng, failed, sec):
        done = sec <= wait
        return done and (failed or sec > 3) or rng.random() < p
    return rule


def main():
    all_ = list(requests(random.Random(10)))
    groups = {"失敗": [f for f, _ in all_], "3～10 秒": [3 < s <= 10 for _, s in all_], "超過 10 秒": [s > 10 for _, s in all_]}
    print(f"[{N:,} 筆請求] 失敗 {sum(groups['失敗']):,}、3～10 秒 {sum(groups['3～10 秒']):,}、超過 10 秒 {sum(groups['超過 10 秒']):,}")
    head_row = ("做法", "留下", *groups, "留下的失敗率")
    print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate(zip(head_row, W))))
    for title, rule in (("全部都留", head(1)), ("進門時留 1%", head(0.01)), ("進門時留 10%", head(0.1)),
                        ("做完再選，最多等 10 秒", tail(0.01, 10)), ("做完再選，最多等 60 秒", tail(0.01, 60))):
        rng = random.Random(11)
        kept = [rule(rng, f, s) for f, s in all_]
        n = sum(kept)
        got = [sum(k and g for k, g in zip(kept, flags)) / sum(flags) for flags in groups.values()]
        rate = sum(k and f for k, (f, _) in zip(kept, all_)) / n
        cells = (title, f"{n / N:.1%}", *(f"{g:.0%}" for g in got), f"{rate:.1%}")
        print("  " + "".join(pad(c, w, i > 0) for i, (c, w) in enumerate(zip(cells, W))))


if __name__ == "__main__":
    main()
