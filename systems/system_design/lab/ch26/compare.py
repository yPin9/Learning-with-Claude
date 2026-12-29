"""怎麼證明兩份一樣：五種比法，各看得到什麼、看完知道去哪裡找。二十萬筆，故意弄壞 12 筆。"""
import hashlib
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

N, SEGS, SAMPLE = 200_000, 1_000, 1_000


def h(rows): return hashlib.sha256(repr(rows).encode()).hexdigest()


def broken(old, kind, rng):
    new = dict(old); ks = rng.sample(sorted(new), 12)
    if kind == "少 12 筆": [new.pop(k) for k in ks]
    elif kind == "12 筆值不同": new.update({k: new[k] + 1 for k in ks})
    elif kind == "6 筆多 1、6 筆少 1": new.update({k: new[k] + (1 if i < 6 else -1) for i, k in enumerate(ks)})
    return new


def segments(d):
    out = [[] for _ in range(SEGS)]
    for k in sorted(d): out[k * SEGS // N].append((k, d[k]))
    return [h(s) for s in out]


def sampled(old, new, rng, trials=400):
    """抽 1,000 個編號比值，重複很多次，看有幾成抓到。"""
    bad = {k for k in old if new.get(k) != old[k]}; keys = range(N)
    return sum(any(k in bad for k in rng.sample(keys, SAMPLE)) for _ in range(trials)) / trials


def main():
    rng = random.Random(case.SEED); old = {k: rng.randrange(8) for k in range(N)}; a = segments(old); rows = []
    for kind in ("少 12 筆", "12 筆值不同", "6 筆多 1、6 筆少 1"):
        new = broken(old, kind, rng); b = segments(new); hit = sum(x != y for x, y in zip(a, b)); mark = lambda x: "看到" if x else "沒看到"
        rows.append((kind, mark(len(old) != len(new)), mark(sum(old.values()) != sum(new.values())), f"{sampled(old, new, rng):.0%}", mark(h(sorted(old.items())) != h(sorted(new.items()))), f"看到，在 {hit} 段"))
        assert 0 < hit <= 12
    print(f"[{N:,} 筆裡弄壞 12 筆]"); table(rows, ["弄壞什麼", "筆數", "加總", f"抽 {SAMPLE:,} 筆抓到的機率", "全部一個指紋", f"分 {SEGS:,} 段各一個指紋"])
    print(f"[要重看幾筆] 全部一個指紋：{N:,}；分段：最多 12 段 × {N // SEGS} ＝ {12 * N // SEGS:,}")
    print(f"[抽樣能說的話] 抽 3,000 筆零差異，只能說差異率大約低於 {3 / 3_000:.1%}；9.4 億筆的 {3 / 3_000:.1%} 是 {9.4e8 * 3 / 3_000 / 1e4:.0f} 萬筆")
    new = broken(old, "12 筆值不同", rng); late = rng.sample(sorted(old), 40); live = dict(new); live.update({k: 99 for k in late})
    first = [i for i, (x, y) in enumerate(zip(a, segments(live))) if x != y]; second = [i for i, (x, y) in enumerate(zip(a, segments(new))) if x != y and i in first]
    print(f"[邊寫邊比] 第一次 {len(first)} 段不同（含還在路上的 40 筆）→ 只重比這些段 → 剩 {len(second)} 段")
    assert len(second) <= 12 < len(first)


if __name__ == "__main__": main()
