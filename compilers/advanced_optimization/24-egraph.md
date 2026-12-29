# Ch 24 — E-graph 資料結構

> **目標**：從零寫出一個正確的 e-graph，並能說明 union-find、hashcons、congruence closure 與 rebuild 各自負責什麼、少了哪一個會怎麼壞。

> **環境**：Python 3.10，只用標準函式庫。所有檔案放在同一個目錄。

## 為什麼需要這個？

[Ch 23](./23-phase-ordering.md) 的結論是：改寫有先後，而且改了就回不去。這叫**破壞式改寫（destructive rewriting）**：新寫法覆蓋舊寫法。

最小的例子是 `(a * 2) / 2`。我們有兩條各自正確的規則（本章把 `a` 當數學整數，不考慮溢位）：

- `x * 2 → x << 1`：位移通常比乘法便宜。
- `(x * c) / c → x`：乘了又除，互相抵消。

```python
# 運算式用巢狀 tuple 表示：("/", ("*", "a", 2), 2) 就是 (a * 2) / 2
def mul_to_shift(e):                         # x * 2  ->  x << 1
    if isinstance(e, tuple) and e[0] == "*" and e[2] == 2:
        return ("<<", e[1], 1)
    return e

def cancel_mul_div(e):                       # (x * c) / c  ->  x
    if (isinstance(e, tuple) and e[0] == "/" and isinstance(e[1], tuple)
            and e[1][0] == "*" and e[1][2] == e[2] and e[2] != 0):
        return e[1][1]
    return e

def bottom_up(rule, e):                      # 先改子節點，再改自己
    if isinstance(e, tuple):
        e = (e[0],) + tuple(bottom_up(rule, x) for x in e[1:])
    return rule(e)

prog = ("/", ("*", "a", 2), 2)
for name, order in [("shift 先", [mul_to_shift, cancel_mul_div]),
                    ("cancel 先", [cancel_mul_div, mul_to_shift])]:
    e = prog
    for rule in order:
        e = bottom_up(rule, e)
    print(name, "->", e)
```

```
shift 先 -> ('/', ('<<', 'a', 1), 2)
cancel 先 -> a
```

先套用位移規則，`a * 2` 就不見了，抵消規則再也配對不到。單獨看，位移規則做的是一次「進步」；整體看，它把更大的機會毀了。

這裡的損失不是計算能力，而是**資訊**：程式原本知道「這個值可以寫成 `a * 2`」，改寫後忘了。

那把兩種寫法都留著呢？若式子裡有 50 個位置，每個位置都有兩種寫法，組合起來就是 2^50 份式子。直接列舉行不通，需要一種能**共用**的表示法。

## 先建立直覺

想像一本食譜。「醬汁」這一格有兩種做法，「主菜」這一格有兩種做法，而主菜的做法裡只寫「加入醬汁」，**不指定是哪一種醬汁**。

2 種醬汁、2 種主菜，組合出 4 道菜，食譜卻只寫了 4 條做法，沒有把 4 道菜各抄一遍。再加一格也是兩種做法，就變成 8 道菜、6 條做法。

**e-graph（equality graph）** 就是這本食譜：

- **e-class（等價類別）**：一格。裡面的寫法保證算出相同的值。
- **e-node**：一條做法。它是一個運算子，加上「子 e-class」的編號。

```
                 ┌─────────────────┐
   e-class c4    │  ( / c3 c1 )    │
                 └─────┬────┬──────┘
                       v    │
        ┌──────────────────────────┐
   c3   │  ( * c0 c1 )  ( << c0 c2 )│   兩種寫法，同一個值
        └─────┬───┬────────┬───┬───┘
              v   v        v   v
        c0: a    c1: 2   c0   c2: 1
```

重點在箭頭：e-node 的子節點指向**類別**，不指向特定寫法。`c4` 說的是「c3 除以 c1，c3 怎麼算都可以」。所以在 `c3` 加入 `a << 1` 時，`c4` 完全不用改，就自動多了一種寫法。

食譜的比喻到這裡為止。它解釋不了一件事：如果後來發現「醬汁」和「湯底」其實是同一樣東西，兩格要合併，引用它們的做法也可能跟著變成重複。處理這件事，是本章後半的主題。

## 歷史：它本來不是給編譯器用的

e-graph 來自自動定理證明。Greg Nelson 1980 年的博士論文，以及同年 Nelson 與 Oppen 在 JACM 的論文，用它判斷「已知一些等式，另一個等式是否必然成立」。後來 Denali（PLDI 2002）用它做 superoptimization，Tate 等人（POPL 2009）提出 equality saturation，egg（POPL 2021）則讓它變快、變好用。這條線的後半段在 [Ch 25](./25-equality-saturation.md)。

## 第一塊：union-find 管「誰和誰相等」

我們需要兩個操作：宣告兩個類別相等（union），以及查詢一個類別現在的代表是誰（find）。**Union-find** 讓每個元素指向一個 parent，順著走到底就是代表元素（root）。

`uf.py`：

```python
class UnionFind:
    def __init__(self):
        self.parent = []            # parent[i] == i 代表 i 是代表元素（root）

    def make(self):
        self.parent.append(len(self.parent))
        return len(self.parent) - 1

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]   # path halving：順手縮短路徑
            x = self.parent[x]
        return x

    def union(self, keep, drop):    # 兩個參數都必須已經是 root
        self.parent[drop] = keep
        return keep
```

若合併 a、b，再合併 c、d，最後合併 a、c，那麼 `find(b) == find(d)`，雖然 b 和 d 沒有直接合併過。等價關係的遞移性，union-find 免費提供。

它沒有「拆開」的操作，這是刻意的：等式只會增加，不會撤回。因此 e-graph 是**單調成長**的，後面談飽和時會用到這一點。

## 第二塊：hashcons 管「這個式子見過沒」

**Hashcons** 是一張表，鍵是節點的內容，值是它的 id。建立節點前先查表，內容相同就重用。你在 [Ch 6](./06-scalar-optimizations.md) 看過的 value numbering 用的是同一招。

把前兩塊接起來，看起來就完成了。先故意停在這裡，看它怎麼壞（`naive.py`）：

```python
from uf import UnionFind

class NaiveEGraph:                           # 有 hashcons，但 merge 之後什麼都不修
    def __init__(self):
        self.uf = UnionFind()
        self.hashcons = {}                   # e-node -> e-class id

    def add(self, op, *args):
        node = (op, tuple(self.uf.find(a) for a in args))
        if node not in self.hashcons:
            self.hashcons[node] = self.uf.make()
        return self.uf.find(self.hashcons[node])

    def merge(self, a, b):
        a, b = self.uf.find(a), self.uf.find(b)
        if a != b:
            self.uf.union(a, b)

    def same(self, a, b):
        return self.uf.find(a) == self.uf.find(b)

g = NaiveEGraph()
a, b = g.add("a"), g.add("b")
print("同一個式子加兩次:", g.add("f", a) == g.add("f", a))
fa, fb = g.add("f", a), g.add("f", b)
g.merge(a, b)
print("a = b   :", g.same(a, b))
print("f(a)=f(b):", g.same(fa, fb))
print("合併後再加一次 f(b):", g.add("f", b), "  原本的 f(b):", fb)
print("hashcons:", g.hashcons)
```

```
同一個式子加兩次: True
a = b   : True
f(a)=f(b): False
合併後再加一次 f(b): 2   原本的 f(b): 3
hashcons: {('a', ()): 0, ('b', ()): 1, ('f', (0,)): 2, ('f', (1,)): 3}
```

第二行說 `a = b`，第三行卻說 `f(a) ≠ f(b)`。任何函式吃相同的輸入，都該給相同的結果，所以這個 e-graph **不完整**。

第四行更糟。再加一次 `f(b)`，拿到的 id 是 2，不是原本的 3。原因看 hashcons 就知道：合併後 `f(b)` 的正規形式變成 `f(0)`，舊鍵 `('f', (1,))` 再也查不到。同一個式子有了兩個不相等的 id，**hashcons 壞了**。

## 第三塊：congruence closure

我們缺的規則叫**同餘（congruence）**：

```
若 a = b，則 f(a) = f(b)
```

反覆套用到沒有新等式為止，得到的就是**同餘閉包（congruence closure）**。它會連鎖：`f(a) = f(b)` 一成立，`g(f(a))` 和 `g(f(b))` 也要跟著合併，一路往上。

由此得到 e-graph 的兩個不變量：

| 不變量 | 內容 | 壞掉的症狀 |
|---|---|---|
| 同餘不變量 | 正規化後相同的 e-node，必在同一個 e-class | 漏掉等式，少找到最佳化 |
| hashcons 不變量 | 每個 e-node 的正規形式都查得到，且查到正確的 e-class | 同一個式子產生重複類別 |

**正規化（canonicalize）** 是指把 e-node 的每個子 id 換成 `find` 之後的代表。

要維護它們，合併兩個類別時得知道「誰用到了我」，所以每個 e-class 多存一份 **parent 清單**。注意方向：e-node 指向子類別，parent 清單反過來指回使用者。

## 第四塊：rebuild，把修復延後

最直接的做法是每次 `merge` 都立刻修好不變量。egg 論文的關鍵改進是**延後**：`merge` 只把類別記進 worklist，等一批合併都做完，再呼叫一次 `rebuild`。

```
merge(a, b)                          rebuild()
  union-find 合併                      while worklist 不空：
  搬動 e-node 與 parent                  取出全部、find、去重
  worklist += [root]                     對每個類別 repair：
  （此時不變量是壞的）                     1. 刪掉 parent 的舊 hashcons 鍵
                                           2. 把 parent 正規化後重新插入
                                           3. 撞在一起的 parent -> merge
                                              （又進 worklist，往上傳播）
```

完整的 `egraph.py`：

```python
from uf import UnionFind

class EClass:
    def __init__(self):
        self.nodes = {}                      # 這一類的 e-node：(op, (子類別 id, ...))；dict 當有序集合用
        self.parents = []                    # 誰用到我：[(e-node, 它所在的 e-class id)]

class EGraph:
    def __init__(self):
        self.uf = UnionFind()
        self.classes = {}                    # root id -> EClass
        self.hashcons = {}                   # 正規化的 e-node -> e-class id
        self.worklist = []                   # 合併過、還沒修復的 e-class
        self.visited_parents = 0             # 統計用：repair 一共看了幾個 parent
        self.version = 0                     # 每次真的改動就加一；Ch 25 用它判斷飽和

    def find(self, i):
        return self.uf.find(i)

    def canonicalize(self, node):
        op, args = node
        return (op, tuple(self.find(a) for a in args))

    def add(self, op, *args):
        node = self.canonicalize((op, args))
        if node in self.hashcons:
            return self.find(self.hashcons[node])
        self.version += 1
        i = self.uf.make()
        self.classes[i] = EClass()
        self.classes[i].nodes[node] = None
        for child in set(node[1]):           # 同一個子類別出現兩次也只登記一次
            self.classes[child].parents.append((node, i))
        self.hashcons[node] = i
        return i

    def merge(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return a
        if len(self.classes[a].parents) < len(self.classes[b].parents):
            a, b = b, a                      # 留下 parent 多的那邊，搬動量比較少
        self.version += 1
        self.uf.union(a, b)
        gone = self.classes.pop(b)
        self.classes[a].nodes |= gone.nodes
        self.classes[a].parents += gone.parents
        self.worklist.append(a)              # 先欠著，等 rebuild 一起還
        return a

    def rebuild(self):
        while self.worklist:
            todo = {self.find(i) for i in self.worklist}     # 去重是省時間的關鍵
            self.worklist = []
            for i in todo:
                self.repair(self.find(i))
        for c in self.classes.values():      # 類別裡存的 e-node 也換成正規形式
            c.nodes = dict.fromkeys(self.canonicalize(n) for n in c.nodes)

    def repair(self, i):
        parents, self.classes[i].parents = self.classes[i].parents, []
        for node, _ in parents:              # 1. 拿掉過期的 key
            self.hashcons.pop(node, None)
        fresh = {}
        for node, owner in parents:          # 2. 正規化後撞在一起的，就是同餘的 parent
            self.visited_parents += 1
            node = self.canonicalize(node)
            if node in fresh:
                self.merge(owner, fresh[node])               # 往上傳播
            elif node in self.hashcons:
                self.merge(owner, self.hashcons[node])
            fresh[node] = self.find(owner)
            self.hashcons[node] = fresh[node]
        self.classes[self.find(i)].parents += list(fresh.items())

    def same(self, a, b):
        return self.find(a) == self.find(b)

    def size(self):
        return len(self.classes), sum(len(c.nodes) for c in self.classes.values())

    def dump(self):
        for i in sorted(self.classes):
            ns = sorted(op + (str(list(a)) if a else "") for op, a in self.classes[i].nodes)
            print(f"  c{i}: " + "  ".join(ns))

    def check(self):                         # rebuild 之後必須成立的不變量
        seen = {}
        users = {i: {self.canonicalize(n) for n, _ in c.parents} for i, c in self.classes.items()}
        for i, c in self.classes.items():
            assert self.find(i) == i
            for n in c.nodes:
                assert n == self.canonicalize(n), "e-node 沒有正規化"
                assert seen.setdefault(n, i) == i, "同餘不變量壞了"
                assert self.find(self.hashcons[n]) == i, "hashcons 不變量壞了"
                assert all(n in users[a] for a in n[1]), "parent 清單漏了"
```

幾個關鍵決定：

- **為什麼 `merge` 保留 parent 多的那邊？** 搬動的成本跟被丟掉那邊的 parent 數成正比。每次都搬小的，同一個 parent 被搬動的次數就不會超過對數次。
- **為什麼 `repair` 一開始就把 parent 清單拿走？** 迴圈裡的 `merge` 可能剛好合併到**正在修的這個類別**，並往它的清單加東西。如果最後用 `=` 覆寫，新加入的 parent 會遺失。我把最後一行的 `+=` 改成 `=` 測過，隨機測試立刻以 `KeyError` 失敗。
- **為什麼 `nodes` 用 dict 不用 set？** Python 的字串雜湊每次執行都不同，set 的走訪順序也跟著變。dict 保留插入順序，輸出才能重現。編譯器也有同樣的要求：同一份輸入必須產生同一份輸出。
- **rebuild 會停嗎？** 會。每次真正的 merge 都讓類別數減一；沒有新的 merge，worklist 就只會變短。

`demo1.py` 驗證連鎖的同餘：

```python
from egraph import EGraph

g = EGraph()
a, b = g.add("a"), g.add("b")
ffa = g.add("f", g.add("f", a))
ffb = g.add("f", g.add("f", b))
print("合併前"); g.dump()
g.merge(a, b)
print("merge(a, b) 之後、rebuild 之前:", g.same(ffa, ffb))
g.rebuild(); g.check()
print("rebuild 之後:", g.same(ffa, ffb)); g.dump()
```

```
合併前
  c0: a
  c1: b
  c2: f[0]
  c3: f[2]
  c4: f[1]
  c5: f[4]
merge(a, b) 之後、rebuild 之前: False
rebuild 之後: True
  c0: a  b
  c3: f[4]
  c4: f[0]
```

我們只宣告了 `a = b`，六個類別就收縮成三個。

## 回到 `(a * 2) / 2`

這次不改寫，只**加入等式**（`demo2.py`）：

```python
from egraph import EGraph

g = EGraph()                                 # (a * 2) / 2，數學整數
a, two, one = g.add("a"), g.add("2"), g.add("1")
mul = g.add("*", a, two)
root = g.add("/", mul, two)
print("初始"); g.dump()

g.merge(mul, g.add("<<", a, one))            # x * 2 = x << 1
g.rebuild(); print("加入 a*2 = a<<1（舊形式還在）"); g.dump()

g.merge(root, g.add("*", a, g.add("/", two, two)))   # (x * y) / z = x * (y / z)，這裡 y = z = 2
g.merge(g.add("/", two, two), one)           # 2 / 2 = 1
g.merge(g.add("*", a, one), a)               # x * 1 = x
g.rebuild(); g.check()
print("加入其餘等式"); g.dump()
print("(a*2)/2 = a ?", g.same(root, a))
```

```
初始
  c0: a
  c1: 2
  c2: 1
  c3: *[0, 1]
  c4: /[3, 1]
加入 a*2 = a<<1（舊形式還在）
  c0: a
  c1: 2
  c2: 1
  c3: *[0, 1]  <<[0, 2]
  c4: /[3, 1]
加入其餘等式
  c0: *[0, 6]  /[3, 1]  a
  c1: 2
  c3: *[0, 1]  <<[0, 6]
  c6: /[1, 1]  1
(a*2)/2 = a ? True
```

中間那一段是關鍵：`c3` 同時有 `*` 和 `<<`，所以位移規則先跑也無妨，抵消依然成立。

最後的 `c0` 很特別，裡面有 `*[0, 6]`，也就是 `a = a * 1`，**指向自己**。e-graph 可以有環。這個類別因此代表無限多個式子：`a`、`a*1`、`(a*1)*1`……這是用有限的空間表示無限集合，不是 bug；但它提醒我們，走訪 e-graph 的程式不能假設它是樹。

## 省了多少空間？

每層的值都有 `f`、`g` 兩種寫法，疊 n 層（`demo3.py`）：

```python
from functools import lru_cache
from egraph import EGraph

def layered(n):
    g = EGraph()
    x = g.add("x")
    for _ in range(n):
        x = g.merge(g.add("f", x), g.add("g", x))    # 每層都有 f、g 兩種寫法
        g.rebuild()
    return g, g.find(x)

def count_terms(g, root):                    # 只適用於沒有環的 e-graph
    @lru_cache(None)
    def go(i):
        total = 0
        for _, args in g.classes[g.find(i)].nodes:
            ways = 1
            for c in args:
                ways *= go(g.find(c))
            total += ways
        return total
    return go(root)

for n in (1, 2, 10, 50):
    g, root = layered(n)
    print(f"n={n:<3} e-class/e-node={g.size()}  代表的式子數={count_terms(g, root)}")
```

```
n=1   e-class/e-node=(2, 3)  代表的式子數=2
n=2   e-class/e-node=(3, 5)  代表的式子數=4
n=10  e-class/e-node=(11, 21)  代表的式子數=1024
n=50  e-class/e-node=(51, 101)  代表的式子數=1125899906842624
```

101 個 e-node 代表 2^50 個式子。節點數隨 n 線性成長，代表的式子數則是指數成長。

這個例子對 e-graph 特別有利，因為每層的選擇互相獨立。規則若含結合律與交換律，e-graph 本身也會指數膨脹，下一章會量給你看。

## 延後修復省了多少？

n 片葉子各有一個不同的使用者，全部合併成一類。做法是 `add("a0")`…`add("a{n-1}")`，再各加一個 `f{i}(a{i})`，然後把每片葉子依序 `merge` 到 `a0`。比較「每次 merge 都 rebuild」與「最後 rebuild 一次」的 `visited_parents`：

```
n=10    每次 merge 就修:      54   最後修一次:    10
n=100   每次 merge 就修:    5049   最後修一次:   100
n=1000  每次 merge 就修:  500499   最後修一次:  1000
```

立即修復時，第 k 次合併要重新檢查約 k 個 parent，總和約 n²/2。延後之後，worklist 去重，那個大類別只修一次。

這個 workload 是刻意挑的，差距會隨合併的樣式改變；egg 論文在它的測試集上也報告了漸近等級的加速。代價是 `merge` 與 `rebuild` 之間不變量是壞的，**這段時間不能查詢**。equality saturation 剛好能接受：先找完所有配對，再一口氣合併，最後修復一次。定理證明器常常合併一下就要查一次，延後就沒什麼好處。

## 怎麼知道它是對的？

這種資料結構的錯誤多半很安靜，漏一個等式不會當掉。所以拿一個慢但不容易寫錯的版本當對照（`test_random.py`）：

```python
import random
from egraph import EGraph

def brute_force(terms, eqs):                 # 對照組：反覆掃描到不動點
    cls = {t: i for i, t in enumerate(terms)}
    def join(s, t):
        old, new = cls[s], cls[t]
        if old == new: return False
        for u in cls:
            if cls[u] == old: cls[u] = new
        return True
    for s, t in eqs: join(s, t)
    changed = True
    while changed:
        changed, seen = False, {}
        for t in terms:
            key = (t[0],) + tuple(cls[x] for x in t[1:])
            if key in seen: changed |= join(t, seen[key])
            seen[key] = t
    return cls

for seed in range(2000):
    rng = random.Random(seed)
    terms = [(c,) for c in "abcd"]
    while len(terms) < 20:
        op, k = rng.choice([("f", 1), ("g", 1), ("h", 2)])
        t = (op,) + tuple(rng.choice(terms) for _ in range(k))
        if t not in terms: terms.append(t)
    eqs = [(rng.choice(terms), rng.choice(terms)) for _ in range(rng.randint(1, 5))]

    g, ids = EGraph(), {}
    for t in terms:
        ids[t] = g.add(t[0], *(ids[x] for x in t[1:]))
    for s, t in eqs:
        g.merge(ids[s], ids[t])
        if rng.random() < 0.3: g.rebuild()
    g.rebuild(); g.check()
    want = brute_force(terms, eqs)
    for s in terms:
        for t in terms:
            assert g.same(ids[s], ids[t]) == (want[s] == want[t]), (seed, s, t)
print("2000 組隨機測試通過")
```

```
2000 組隨機測試通過
```

`brute_force` 每輪掃過所有式子，直接套用同餘的定義。兩者對任意兩個式子的判斷都必須一致。每輪還呼叫 `check()` 檢查不變量。這種**差分測試**的想法，會在 [Ch 35](./35-compiler-fuzzing.md) 用到真正的編譯器上。

## 對比與取捨

| 表示法 | 同一個值能有幾種寫法 | 共用子式 | 適合 |
|---|---|---|---|
| 語法樹 | 1 | 否 | 剖析、印出 |
| SSA + value numbering | 1（選一個代表） | 是 | 一般編譯器中端 |
| 窮舉所有版本 | 全部 | 否 | 極小的式子 |
| e-graph | 全部已知的 | 是 | 改寫規則多、互相糾纏的純運算式 |

**為什麼不直接用 value numbering？** 它也用 hashcons，也合併相同的運算。差別在於它替每個值保留一個代表寫法，等式用完就丟；e-graph 把整個等價類別留到最後。

## 踩雷集錦

1. **「e-class 是語法相同的式子」**：錯。e-class 裡的寫法是**語意相等**，而且是「我們已經知道相等」。兩個式子在不同類別，只代表還沒證明相等，不代表不相等。
2. **拿舊 id 直接比較**：`merge` 之後，手上的 id 可能不是 root。比較前一律 `find`。`same()` 就是為了避免這個錯。
3. **`merge` 完就查詢**：`rebuild` 之前的答案可能漏掉同餘等式。demo1 印出的第一個 `False` 就是。
4. **加入錯的等式**：`merge` 沒有復原。一條錯誤的等式會經由同餘擴散，最壞的情況是所有類別塌成一個。e-graph 不檢查你說的話，**健全性（soundness）全靠規則正確**。
5. **忘了語意前提**：`(a * 2) / 2 = a` 對數學整數成立；對 32 位元環繞整數不成立，`a = 2^30` 時有號乘法就溢位了。C 的有號溢位是 UB，編譯器因此可以用這條規則，見 [Ch 8](./08-ub-poison-freeze.md)。

## 進階：再往深一層

- **複雜度**：Downey、Sethi 與 Tarjan（JACM 1980）給出 O(m log m) 的同餘閉包演算法，其中 m 是圖的邊數。關鍵同樣是「每次處理比較小的那一邊」。
- **證明**：實務的 e-graph 會記錄每次合併的理由，讓使用者問「為什麼這兩個相等」，egg 稱為 explanation。這對除錯錯誤規則非常有用。
- **和 SMT 的關係**：求解器用同餘閉包處理未解釋函式（EUF）。求解器需要回溯，所以它們的 union-find 支援復原，和我們的單調版本不同。背景見 [sat_smt 課程](../../programming/sat_smt/README.md)。

## 動手練習

1. 把 `repair` 裡第一個 `self.merge(owner, fresh[node])` 換成 `pass`，跑 `test_random.py`。先猜是哪一個不變量先報錯。
2. 在 demo1 裡加入 `h(a, b)` 與 `h(b, a)`，合併 `a`、`b` 後它們相等嗎？在紙上做一遍 `repair`。
3. 替 `EGraph` 加一個 `lookup(term)`：只查詢、不新增，找不到就回傳 `None`。為什麼測試「兩式是否相等」時，用 `add` 可能會誤導你對大小的統計？
4. 依上面的描述自己寫出延後修復的量測程式，對照 n = 10、100、1000 的數字。

## 本章重點整理

- e-graph 用「類別指向類別」共用子式，把指數多種寫法壓進少量節點。
- union-find 管等價，hashcons 管去重，parent 清單與 rebuild 維護同餘。
- rebuild 可以延後，前提是中間不查詢；規則的正確性由使用者負責。

## 自我檢核

- [ ] 不看筆記，畫出 `(a * 2) / 2` 加入 `a << 1` 之後的 e-graph，並指出哪個箭頭讓 `/` 不必修改。
- [ ] 拿掉 parent 清單會壞在哪裡？能不能不用它、改用整張掃描達到同樣結果？代價是什麼？
- [ ] 如果有人說「e-graph 就是加強版的 GVN」，你會同意哪一半、反對哪一半？
- [ ] 為什麼 e-graph 裡出現環是正常的？哪些演算法會因此寫錯？

## 延伸閱讀

### 論文

- **[egg: Fast and Extensible Equality Saturation](https://arxiv.org/abs/2004.03082)** — Willsey 等，POPL（2021）
  - **核心貢獻**：提出延後修復的 rebuilding，以及可擴充的 e-class analysis。
  - **讀哪裡**：Section 2 是 e-graph 的定義；Section 3 是 rebuild 的演算法、正確性論證與量測，和本章的 `repair` 逐行對照。
  - **前提知識**：讀完本章即可。
- **[Fast Decision Procedures Based on Congruence Closure](https://web.eecs.umich.edu/~weimerw/2011-6610/reading/nelson-oppen-congruence.pdf)** — Nelson、Oppen，JACM（1980）
  - **核心貢獻**：證明同餘閉包能判定「無量詞、含等號」的公式，並給出演算法。
  - **讀哪裡**：前半的演算法與例子；後半處理 LISP 串列結構，可以略過。
  - **前提知識**：一階邏輯的基本符號。

### 官方文件

- **[egg tutorial: Background](https://docs.rs/egg/latest/egg/tutorials/_01_background/index.html)** — egg 官方教學
  - **讀哪裡**：整頁。它也用 `(a * 2) / 2` 當例子，附圖，適合用來對照你畫的圖。
  - **能學到什麼**：從 term rewriting 一路講到 equality saturation，是下一章的暖身。
  - **前提知識**：不需要會 Rust。

現在有了能同時容納所有寫法的容器。下一章要讓規則自動把它填滿，再從裡面挑出最好的一個。

→ [Ch 25 Equality saturation 與 egg](./25-equality-saturation.md)
