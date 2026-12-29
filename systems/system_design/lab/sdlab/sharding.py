"""分割：同一批紀錄用不同的鍵切，看哪一份特別大，以及加一份要搬多少。"""
from collections import Counter

from .stats import stable_hash


def by_hash(key, n): return stable_hash(key) % n


def by_bucket(tenant, sub, n, buckets):
    """大租戶拆成 buckets 份：同一租戶的資料最多散在 buckets 個分割上。"""
    return stable_hash(f"{tenant}#{stable_hash(sub) % buckets}") % n


def rendezvous(key, n):
    """最高隨機權重（HRW）：加一份時，搬動的資料約 1/(n+1)。"""
    return max(range(n), key=lambda i: stable_hash(f"{key}@{i}"))


def loads(assign, weights, n):
    """assign：{紀錄鍵: 分割}；weights：{紀錄鍵: 量}。回傳每一份的總量。"""
    c = Counter()
    for k, w in weights.items(): c[assign[k]] += w
    return [c[i] for i in range(n)]


def skew(load):
    """最大的一份 ÷ 平均。1.0 是完全平均。"""
    if not load or not sum(load): raise ValueError("沒有負載")
    return max(load) / (sum(load) / len(load))


def moved(before, after):
    if not before: raise ValueError("沒有任何鍵")
    return sum(before[k] != after[k] for k in before) / len(before)
