"""一個分數裡，多少是被評的人、多少是評分的人。用「成對比較」拆，不需要套件裡的現成模型。

把任兩個分數配成一對，各減掉總平均後相乘，再看同一類的配對平均是多少：
  同一個被評者、不同評分者 → 兩位評分者看法一致的部分（被評的人）
  不同被評者、同一位評分者 → 這位評分者對誰都偏高或偏低（鬆緊；也混進真的隊際差異）
  同一人被同一位評分者評不同面向 → 上面兩項，加上「這位對這位」的整體印象
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows


def shares(score, ratee, rater):
    s, p, r = np.asarray(score, float), np.asarray(ratee), np.asarray(rater)
    d = s - s.mean()
    i, j = np.triu_indices(len(s), 1)
    prod, sp, sr = d[i] * d[j], p[i] == p[j], r[i] == r[j]
    if not (sp & ~sr).any() or not (~sp & sr).any():
        raise ValueError("每人至少要兩位評分者，每位評分者至少要評兩個人，否則拆不開")
    who, strict = prod[sp & ~sr].mean(), prod[~sp & sr].mean()
    pair = prod[sp & sr].mean() - who - strict
    total = (d ** 2).mean()
    return np.array([who, strict, pair, total - who - strict - pair]) / total


NAMES = ["被評的人（評分者之間有共識的部分）", "評分者的鬆緊", "評分者對這個人的整體印象", "同一人不同面向的差別，加上雜訊"]


def reliability(v, raters, dims):
    """raters 位評分者、每人評 dims 個面向，取平均後有多少變異來自被評的人。"""
    who, strict, pair, rest = v
    return who / (who + (strict + pair) / raters + rest / (raters * dims))


if __name__ == "__main__":
    data = [r for r in rows("reviews") if r["period"] == "2026H1" and r["rater_role"] != "self"]
    cols = [np.array([r[k] for r in data]) for k in ("score", "person_id", "rater_id")]
    v, ids = shares(*cols), sorted(set(cols[1]))
    loo = np.array([shares(*[c[cols[1] != i] for c in cols]) for i in ids])
    se = np.sqrt((len(ids) - 1) / len(ids) * ((loo - loo.mean(0)) ** 2).sum(0))
    print(f"[2026H1] {len(data)} 個分數，{len(ids)} 位被評者，每人由主管與三位同事評四個面向（不含自評）")
    for n, x, e in zip(NAMES, v, se):
        print(f"  {x:4.0%} ± {e:.0%}  {n}")
    r = np.random.default_rng(11)
    fake = np.mean([shares(r.permutation(cols[0]), cols[1], cols[2]) for _ in range(20)], axis=0)
    print(f"  對照：把分數隨機打散 20 次再拆，被評的人平均占 {abs(fake[0]):.0%}（應該接近 0）")
    print("[平均起來有多可信] 平均分數的變異裡，來自被評的人的比例")
    for raters, dims in ((1, 4), (1, 12), (2, 4), (4, 4)):
        print(f"  {raters} 位評分者 × {dims:>2} 個面向 → {reliability(v, raters, dims):.0%}")
    same = lambda role: np.array([np.mean([x["score"] for x in rows_ if x["person_id"] == i and x["rater_role"] == role]) for i in ids])
    rows_ = [x for x in rows("reviews") if x["period"] == "2026H1"]
    me, boss, peer = same("self"), same("manager"), same("peer")
    print(f"[自評] 平均 {me.mean():.2f}，主管 {boss.mean():.2f}，同事 {peer.mean():.2f}；相關：自評與主管 {np.corrcoef(me, boss)[0, 1]:.2f}，同事與主管 {np.corrcoef(peer, boss)[0, 1]:.2f}")
