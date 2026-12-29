"""把算了兩次以上的同一件事合起來，再看「猜的」那幾格有多大影響。"""
import random
import sys

sys.path.insert(0, ".")
from ch31.matrix import N, load, total
from sdlab import case
from sdlab.stats import table


def merge(rows, options):
    """同一組只留一列：分數取平均，權重取組內最大的那一個，不相加。"""
    out = {}
    for r in rows: out.setdefault(r["group"], []).append(r)
    return [dict(criterion=g, group=g, evidence="、".join(sorted({r["evidence"] for r in rs})), weight=max(r["weight"] for r in rs),
                 **{o: sum(r[o] for r in rs) / len(rs) for o in options}) for g, rs in out.items()]


def rank(rows, options): return "、".join(f"{o} {total(rows, o):.2f}" for o in sorted(options, key=lambda o: -total(rows, o)))


def main():
    rows, options = load(); merged = merge(rows, options); share = {}
    for r in rows: share[r["group"]] = share.get(r["group"], 0) + r["weight"]
    all_w = sum(share.values())
    print("[這張表到底在比什麼] " + "、".join(f"{g} {w / all_w:.0%}" for g, w in share.items()))
    guessed = sum(r["weight"] for r in rows if r["evidence"] == "猜的") / all_w
    print(f"[有沒有根據] 權重裡 {guessed:.0%} 的分數是猜的")
    no_load = [r for r in merged if r["group"] not in ("撐得住的量", "名氣")]
    print("[合併重複的] " + rank(merged, options)); print("[量改成門檻，名氣拿掉] " + rank(no_load, options))
    rng = random.Random(case.SEED); count = dict.fromkeys(options, 0)
    for _ in range(N):
        trial = [{**r, **{o: rng.uniform(1, 5) for o in options}} if r["evidence"] == "猜的" else r for r in rows]
        count[max(options, key=lambda o: total(trial, o))] += 1
    print("[猜的分數換成 1 到 5 亂數，誰得第一]"); table([[f"{count[o] / N:.0%}" for o in options]], options)


if __name__ == "__main__": main()
