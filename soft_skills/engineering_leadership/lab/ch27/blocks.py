"""同樣兩小時的會，排法不同，工程師剩下幾段能做事的時間。只算時鐘，不算回神要多久。"""
DAY = [(9.0, 12.0), (13.0, 18.0)]               # 上班 8 小時，中間午休
PLANS = {
    "四場 30 分，散在全天": [(10, 10.5), (11.5, 12), (14.5, 15), (16.5, 17)],
    "兩場 60 分，上午下午各一": [(10, 11), (15, 16)],
    "同樣四場，全部靠到下午尾端": [(16, 16.5), (16.5, 17), (17, 17.5), (17.5, 18)],
}


def free(meetings):
    out = []
    for a, b in DAY:
        t = a
        for s, e in sorted(m for m in meetings if a <= m[0] < b) + [(b, b)]:
            if s < t: raise ValueError("會議重疊或超出上班時間")
            if s > t: out.append(s - t)
            t = e
    return out


if __name__ == "__main__":
    print("[同樣 2 小時會議，剩 6 小時]")
    for name, m in PLANS.items():
        f = free(m)
        assert abs(sum(f) - 6) < 1e-9
        print(f"  {name}：切成 {len(f)} 段，最長 {max(f):.1f} 小時，兩小時以上的加起來 {sum(x for x in f if x >= 2):.1f} 小時")
    base = PLANS["四場 30 分，散在全天"]
    print("[散在全天的四場，拿掉其中一場] 都省 30 分鐘")
    for x in base:
        f = free([m for m in base if m != x])
        print(f"  拿掉 {int(x[0]):02d}:{int(x[0] % 1 * 60):02d} 那場：最長 {max(f):.1f} 小時，兩小時以上的 {sum(y for y in f if y >= 2):.1f} 小時")
