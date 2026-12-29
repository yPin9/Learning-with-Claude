"""因果圖。寫法：parse("U -> X, U -> Y, X -> Y")，左右箭頭都可以。"""
import itertools
import re

import numpy as np


def parse(text):
    """回傳 {節點: 父節點集合}。有環就報錯。"""
    pa = {}
    for part in filter(None, (s.strip() for s in re.split(r"[,\n;]", text))):
        m = re.fullmatch(r"(\w+)\s*(->|<-)\s*(\w+)", part)
        if not m:
            raise ValueError(f"看不懂「{part}」，請寫成 A -> B")
        a, b = (m[1], m[3]) if m[2] == "->" else (m[3], m[1])
        pa.setdefault(a, set())
        pa.setdefault(b, set()).add(a)
    order(pa)
    return pa


def order(pa):
    """拓撲排序：原因在前。"""
    done, left = [], dict(pa)
    while left:
        free = sorted(v for v, p in left.items() if p <= set(done))
        if not free:
            raise ValueError("圖裡有環：" + "、".join(sorted(left)))
        done += free
        for v in free:
            del left[v]
    return done


def ancestors(pa, nodes):
    seen, todo = set(), list(nodes)
    while todo:
        v = todo.pop()
        if v not in seen:
            seen.add(v)
            todo += pa[v]
    return seen


def descendants(pa, v):
    return {w for w in pa if w != v and v in ancestors(pa, [w])}


def paths(pa, x, y):
    """x 到 y 的所有路徑（不管箭頭方向），印成 X <- U -> Y。"""
    out = []

    def walk(v, seen, text):
        if v == y:
            out.append(text)
            return
        for w in sorted(pa):
            if w not in seen and (v in pa[w] or w in pa[v]):
                walk(w, seen | {w}, f"{text} {'->' if v in pa[w] else '<-'} {w}")

    walk(x, {x}, x)
    return out


def blocked(pa, path, given=()):
    """這條路徑在控制 given 之後是不是斷的。"""
    p, given = path.split(), set(given)
    for i in range(2, len(p) - 1, 2):
        if p[i - 1] == "->" and p[i + 1] == "<-":  # 碰撞點：自己和後代都沒控制才是斷的
            if not ({p[i]} | descendants(pa, p[i])) & given:
                return True
        elif p[i] in given:
            return True
    return False


def separated(pa, x, y, given=()):
    """d 分離：所有路徑都斷。"""
    return all(blocked(pa, p, given) for p in paths(pa, x, y))


def backdoor(pa, x, y, given=()):
    """given 符不符合後門準則。回傳 (是否符合, 理由)。"""
    bad = set(given) & descendants(pa, x)
    if bad:
        return False, "控制了處理的後代：" + "、".join(sorted(bad))
    open_ = [p for p in paths(pa, x, y) if p.split()[1] == "<-" and not blocked(pa, p, given)]
    return (False, "後門沒關：" + "；".join(open_)) if open_ else (True, "所有後門都關上了")


def adjustment_sets(pa, x, y, unseen=()):
    """所有最小的調整集合；空清單代表用看得到的變數關不上後門。"""
    pool, found = sorted(set(pa) - {x, y} - set(unseen) - descendants(pa, x)), []
    for k in range(len(pool) + 1):
        for s in itertools.combinations(pool, k):
            if not any(set(f) <= set(s) for f in found) and backdoor(pa, x, y, s)[0]:
                found.append(s)
    return found


def simulate(pa, coef=None, n=100_000, seed=0):
    """照圖產生線性常態資料。coef 是 {("X", "Y"): 係數}，沒寫的箭頭用 1。回傳 {節點: 陣列}。"""
    g, data = np.random.default_rng(seed), {}
    for v in order(pa):
        data[v] = g.normal(size=n) + sum((coef or {}).get((p, v), 1.0) * data[p] for p in sorted(pa[v]))
    return data
