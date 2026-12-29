"""四種引擎的迷你版，只算一件事：回答一個問題要讀多少位元組、分幾次讀。
簡化：沒有記憶體快取、沒有交易、沒有上層節點；列存一頁 8 KB，欄存一塊 4,096 個值並用 zlib 壓縮。"""
import json
import zlib
from collections import defaultdict

PAGE, BLOCK = 8_192, 4_096
size = lambda x: len(json.dumps(x, ensure_ascii=False).encode())


class Row:
    """列存：整列放一起，照寫入順序裝頁。索引是另一份照鍵排好的列號，索引頁也要讀。"""
    def __init__(self, rows, indexes, entry=24):
        self.rows, self.page_of, page, used = rows, [], 0, 0
        for r in rows:
            n = size(r)
            if used + n > PAGE: page, used = page + 1, 0
            self.page_of.append(page); used += n
        self.pages, self.per_leaf, self.ix = page + 1, PAGE // entry, {}
        for name, key in indexes.items():
            d = defaultdict(list)
            for i, r in enumerate(rows): d[key(r)].append(i)
            self.ix[name] = d

    def by(self, index, key, limit=None):
        hits = self.ix[index].get(key, []); hits = hits[-limit:] if limit else hits
        pages = len({self.page_of[i] for i in hits}) + max(1, -(-len(hits) // self.per_leaf))
        return [self.rows[i] for i in hits], pages * PAGE, pages

    def scan(self): return self.rows, self.pages * PAGE, 1


class Column:
    """欄存：每一欄自己放，每塊記最小與最大值，碰不到的塊跳過。"""
    def __init__(self, rows, cols):
        self.n, self.data, self.blocks = len(rows), {c: [r[c] for r in rows] for c in cols}, {}
        for c, v in self.data.items():
            parts = [v[i:i + BLOCK] for i in range(0, len(v), BLOCK)]
            self.blocks[c] = [(min(p), max(p), len(zlib.compress(json.dumps(p, ensure_ascii=False).encode()))) for p in parts]

    def read(self, cols, where=None):
        """where=(欄, 低, 高)：只讀可能有答案的塊。"""
        keep = range(len(self.blocks[cols[0]]))
        if where: c, lo, hi = where; keep = [i for i in keep if self.blocks[c][i][1] >= lo and self.blocks[c][i][0] <= hi]
        return sum(self.blocks[c][i][2] for c in cols for i in keep), len(cols) * len(keep)


class KV:
    """鍵值：一個鍵對一包東西。不知道鍵，就只能全部翻一遍。"""
    def __init__(self, items): self.d = {k: size(v) for k, v in items.items()}
    def get(self, k): return self.d[k], 1
    def scan(self): return sum(self.d.values()), 1


class Inverted:
    """倒排索引：兩個字一組 → 出現在哪些文件。命中後再去拿文件。"""
    def __init__(self, docs):
        self.docs, self.post = docs, defaultdict(set)
        for i, t in docs.items():
            for k in range(len(t) - 1): self.post[t[k:k + 2]].add(i)

    def find(self, word):
        lists = [self.post.get(word[k:k + 2], set()) for k in range(len(word) - 1)]
        hit = {i for i in set.intersection(*lists) if word in self.docs[i]}
        return hit, sum(4 * len(x) for x in lists) + sum(size(self.docs[i]) for i in hit), len(lists) + len(hit)
