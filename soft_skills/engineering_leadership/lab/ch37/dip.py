"""重組的過渡期：先慢下來，再慢慢回來。所有參數都是假設，用來比大小，不是預測。"""
import numpy as np


def output(t, dip, weeks, gain):
    """第 t 週的產出，原本＝1。慢下來的部分直線恢復，好處也用同樣的時間慢慢出現。"""
    f = np.minimum(np.asarray(t, float) / weeks, 1)
    return 1 - dip * (1 - f) + gain * f


def breakeven(dip, weeks, gain, limit=520):
    c = np.cumsum(output(np.arange(limit) + .5, dip, weeks, gain) - 1)
    if c[-1] <= 0:
        return None
    return int(np.max(np.where(c <= 0)[0], initial=-1)) + 2


def net(dip, weeks, gain, every):
    return float(np.sum(output(np.arange(every) + .5, dip, weeks, gain) - 1))


if __name__ == "__main__":
    print("[第幾週才把慢下來的補回來] 欄＝調整之後，長期快了多少")
    print("  先慢多少、多久恢復        快 5%   快 10%   快 20%")
    for dip, weeks in ((.10, 4), (.20, 8), (.30, 12), (.40, 20)):
        r = [breakeven(dip, weeks, g) for g in (.05, .10, .20)]
        print(f"  慢 {dip:.0%}，{weeks:>2} 週恢復    " + "".join(f"{x:>6} 週" for x in r))
    print("[每隔幾週就再改一次] 每次都先慢 30%、12 週恢復、長期快 10%；到下一次之前淨賺幾週的產出")
    print("  " + "　".join(f"{e} 週：{net(.30, 12, .10, e):+.1f}" for e in (13, 26, 39, 52, 104)))
    r = np.random.default_rng(37)
    before, base = 13, 8.2
    print("[第 90 天看得出來嗎] 兩個隊合起來每週完成約 8.2 件；調整前後各數 13 週")
    for true in (-.10, 0, .10, .20):
        # 每週件數的標準差 3.0，接近 Poisson 的 2.9，所以用 Poisson
        a, b = r.poisson(base, (20000, before)).sum(1), r.poisson(base * (1 + true), (20000, before)).sum(1)
        print(f"  真的{'沒變' if true == 0 else ('變慢' if true < 0 else '變快') + f' {abs(true):.0%}':<8} 看到變多的機會 {np.mean(b > a):.0%}　看到多了兩成以上 {np.mean(b >= a * 1.2):.0%}")
