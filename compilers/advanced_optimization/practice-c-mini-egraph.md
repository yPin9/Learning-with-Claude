# 練習 C — mini e-graph 化簡器

> **目標**：把 Ch 23–26 拼起來，從零寫出一個 32 位元整數運算式化簡器：e-graph、改寫規則、有上限的飽和、常數折疊分析、extraction，外加能抓出錯誤規則的測試。

> **環境**：Python 3.10；測試用到 `z3-solver`（在 `~/advopt/venv`）。先執行 `source ~/advopt/env.sh`。

## 背景與動機

編譯器、反混淆工具和查詢最佳化器都有同一個需求：拿到一個囉嗦的運算式，找出等價但更便宜的寫法。[Ch 24](./24-egraph.md) 與 [Ch 25](./25-equality-saturation.md) 給了零件，但那些版本為了講解，刻意把功能拆開，規則也只是玩具。

這次你要做出一個可以信任的版本。「可以信任」有兩個具體意思：

- 化簡結果對**所有** 32 位元輸入都等價，包括溢位時的環繞。
- 不管輸入什麼，它都會停。

請自己從空檔案開始寫，不要複製前兩章的程式。卡住時回頭看概念，再關掉繼續。

## 任務規格

**輸入**：Python 語法的運算式字串。

| 項目 | 規定 |
|---|---|
| 運算子 | `+ - * & \| ^ <<`，以及一元負號（視為 `0 - x`） |
| 葉子 | 變數名稱、整數常數 |
| 語意 | 32 位元環繞整數，每一步都取低 32 位 |
| 位移 | 位移量在 0–31 才有定義；超過就保持原樣，**不可折疊** |
| 不支援的語法 | 丟出 `ValueError`，不可默默忽略 |

剖析可以直接用標準函式庫的 `ast` 模組，這不是本練習的重點。

**輸出**：化簡後的運算式，以及統計：停止原因、輪數、e-class 數、e-node 數、前後成本。

**成本模型**：乘法 4，其他運算 1，變數與常數 0，用樹成本。這是教學用的相對值，不是任何 CPU 的實測延遲。

**必要功能**

1. union-find、hashcons、parent 清單、延後的 `rebuild`。
2. 常數折疊以 e-class analysis 實作。已知常數要能往上傳播；同一類出現兩個不同常數時，丟出例外。
3. 三種上限：輪數、節點數、時間。節點與時間上限在**一輪之內**也要生效。
4. 至少 20 條規則，每條都用 z3 證明過。
5. 支援右手邊由函式計算的規則，例如 `a * 2^k → a << k`。

**驗收標準**

- 化簡後的成本不高於原式。
- 300 個隨機運算式，化簡前後在邊界值與隨機輸入上結果一致。
- 輸出可重現：同一個輸入跑兩次，結果完全相同。

**禁止**：使用現成的 e-graph 套件；用浮點數；用 `eval` 執行使用者輸入。

## 期望輸出範例

```bash
python3 miniegg.py "(x*2 + y) - y" "x*3 + x*5" "(a ^ b) + ((a & b) << 1)" "3 + 4*5" \
    "x << 40" "a+b+c+d+e+f+g+h" "x / 2" "((a+b)*4 - (b+a)*3) ^ 0"
```

```
(x*2 + y) - y
    => (x << 1)   成本 6 -> 1   [節點上限，7 輪，694 類，4773 節點]
x*3 + x*5
    => (x << 3)   成本 9 -> 1   [飽和，3 輪，7 類，15 節點]
(a ^ b) + ((a & b) << 1)
    => (a + b)   成本 4 -> 1   [飽和，3 輪，8 類，15 節點]
3 + 4*5
    => 23   成本 5 -> 0   [飽和，3 輪，6 類，11 節點]
x << 40
    => (x << 40)   成本 1 -> 1   [飽和，1 輪，3 類，3 節點]
a+b+c+d+e+f+g+h
    => (((((((a + b) + c) + d) + e) + f) + g) + h)   成本 7 -> 7   [節點上限，5 輪，1286 類，4462 節點]
x / 2
    錯誤：不支援的語法：BinOp(left=Name(id='x', ctx=Load()), op=Div(), right=Constan
((a+b)*4 - (b+a)*3) ^ 0
    => (((a + b) << 2) - ((a + b) * 3))   成本 12 -> 8   [飽和，3 輪，10 類，17 節點]
```

你的節點數和輪數可能不同，那取決於規則集與上限的檢查時機。成本應該相同或更低。

三個值得先想一想的地方：

- 第一例的答案正確，卻是撞到節點上限才停。
- `x << 40` 原樣返回，沒有被折成 0。
- 最後一例停在成本 8，但人眼看得出答案是 `a + b`。為什麼？（先猜，延伸挑戰會處理）

## 如果你卡住了

1. **`rebuild` 之後還是漏等式**：檢查 parent 清單。合併時有沒有把被丟掉那邊的 parent 搬過來？`repair` 結尾是追加還是覆寫？
2. **常數沒有往上傳**：子類別變成常數時，它的 parent 需要重新計算。最省事的做法是把該類別也放進 worklist，讓 `repair` 順便重算 parent。
3. **樣式裡的常數要比對什麼**：不要比對「類別裡有沒有 `("num", 1)` 這個節點」，直接查分析值。兩者在 `modify` 正確時等價，但查分析值比較快，意圖也更清楚。
4. **合併到一半 `KeyError`**：多半是拿著舊 id 去查 `classes`。每次 `merge` 之後，手上的 id 都可能過期。
5. **永遠不飽和**：先用 `max_iters=1, 2, 3` 印出每輪新增了什麼，通常一眼就看得出是哪兩條規則在互相餵食。

## 實作步驟建議

### Step 1：運算式的剖析、印出與求值

先寫 `parse`、`show`、`evaluate`。`evaluate` 是之後所有測試的標準答案，所以要最簡單、最不聰明。確認 `evaluate(parse("-1 + 2"), {})` 是 1。

### Step 2：e-graph 與 `check()`

寫 `add`、`merge`、`rebuild`，並**同時**寫 `check()`，在每次 rebuild 後驗證：

- 節點都已正規化。
- 同一個正規化節點只屬於一個類別。
- hashcons 查得到每個節點，而且指向正確的類別。
- 每個節點都登記在它子類別的 parent 清單裡。

最後一條容易忘。沒有它，漏掉 parent 的錯誤可能要很久以後才以「少找到一個化簡」的形式出現。

### Step 3：常數分析

`fold` 對應 `make`，`learn` 同時負責 join 與 modify。測試 `(x - x) - 5`：`x - x` 是靠規則才變成 0 的，`0 - 5` 沒有任何規則能處理，所以只有「分析值往上傳播」做對了，才會得到 `-5`。

### Step 4：規則、飽和與上限

先放五條規則跑通，再慢慢加。每加一條就用 z3 證明一次。找配對與套用要分開。

### Step 5：extraction、整合與測試

樹成本加不動點迭代。然後寫隨機測試，產生含有 0、1、2^32−1 的式子，因為錯誤最愛躲在邊界值。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開 miniegg.py</summary>

```python
"""mini e-graph 化簡器：32 位元環繞整數運算式。用法：python3 miniegg.py "(x*2 + y) - y" """
import ast, sys, time
from collections import namedtuple

W, MASK = 32, 2**32 - 1

# ---------- 運算式：tuple 樹。("var", "x")、("num", 5)、("+", 左, 右) ----------
BINOPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.BitAnd: "&",
          ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<"}
EVAL = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
        "&": lambda a, b: a & b, "|": lambda a, b: a | b, "^": lambda a, b: a ^ b,
        "<<": lambda a, b: a << b if b < W else None}   # 位移量超過寬度：不定義，不折疊
COST = {"*": 4}                                         # 其他運算 1，變數與常數 0

def parse(text):
    def go(n):
        if isinstance(n, ast.BinOp) and type(n.op) in BINOPS:
            return (BINOPS[type(n.op)], go(n.left), go(n.right))
        if isinstance(n, ast.Name):
            return ("var", n.id)
        if isinstance(n, ast.Constant) and type(n.value) is int:
            return ("num", n.value & MASK)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return ("-", ("num", 0), go(n.operand))
        raise ValueError(f"不支援的語法：{ast.dump(n)[:60]}")
    return go(ast.parse(text.strip(), mode="eval").body)

def show(t):
    if t[0] == "var": return t[1]
    if t[0] == "num": return str(t[1] if t[1] < 2**31 else t[1] - 2**32)
    return f"({show(t[1])} {t[0]} {show(t[2])})"

def evaluate(t, env):
    if t[0] == "var": return env[t[1]]
    if t[0] == "num": return t[1]
    v = EVAL[t[0]](evaluate(t[1], env), evaluate(t[2], env))
    if v is None: raise ZeroDivisionError("位移量超過寬度")
    return v & MASK

def tree_cost(t):
    return 0 if t[0] in ("var", "num") else COST.get(t[0], 1) + tree_cost(t[1]) + tree_cost(t[2])

# ---------- e-graph ----------
# e-node 也是 tuple。葉子：("var", "x")、("num", 5)；運算：("+", 左類別 id, 右類別 id)
LEAF = ("var", "num")
Klass = namedtuple("Klass", "nodes parents")            # nodes: dict 當有序集合，讓輸出可重現

class Contradiction(Exception):
    pass

class EGraph:
    def __init__(self):
        self.up, self.classes, self.memo = [], {}, {}
        self.const, self.dirty, self.version = {}, [], 0

    def find(self, i):
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def canon(self, n):
        return n if n[0] in LEAF else (n[0], self.find(n[1]), self.find(n[2]))

    def fold(self, n):                                  # analysis 的 make
        if n[0] == "num": return n[1]
        if n[0] == "var": return None
        a, b = self.const.get(self.find(n[1])), self.const.get(self.find(n[2]))
        if a is None or b is None: return None
        v = EVAL[n[0]](a, b)
        return None if v is None else v & MASK

    def add(self, n):
        n = self.canon(n)
        if n in self.memo:
            return self.find(self.memo[n])
        i = len(self.up)
        self.up.append(i)
        self.version += 1
        self.classes[i] = Klass({n: None}, [])
        self.memo[n] = i
        if n[0] not in LEAF:
            for c in {n[1], n[2]}:
                self.classes[c].parents.append((n, i))
        self.learn(i, self.fold(n))
        return self.find(i)

    def add_tree(self, t):
        return self.add(t if t[0] in LEAF else (t[0], self.add_tree(t[1]), self.add_tree(t[2])))

    def merge(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b: return a
        if len(self.classes[a].parents) < len(self.classes[b].parents):
            a, b = b, a
        self.version += 1
        self.up[b] = a
        dead, dead_const = self.classes.pop(b), self.const.pop(b, None)
        self.classes[a].nodes.update(dead.nodes)
        self.classes[a].parents.extend(dead.parents)
        self.dirty.append(a)
        self.learn(a, dead_const)                       # analysis 的 join
        return self.find(a)

    def learn(self, i, v):
        if v is None: return
        i = self.find(i)
        old = self.const.get(i)
        if old is not None:
            if old != v: raise Contradiction(f"同一個 e-class 同時等於 {old} 和 {v}")
            return
        self.const[i] = v
        self.dirty.append(i)                            # parent 可能因此能折疊
        self.merge(i, self.add(("num", v)))             # analysis 的 modify

    def rebuild(self):
        while self.dirty:
            todo, self.dirty = {self.find(i) for i in self.dirty}, []
            for i in todo:
                self.repair(self.find(i))
        for c in self.classes.values():
            fresh = dict.fromkeys(self.canon(n) for n in c.nodes)
            c.nodes.clear(); c.nodes.update(fresh)

    def repair(self, i):
        parents = list(self.classes[i].parents)
        self.classes[i].parents.clear()                 # 先清空：下面的 merge 可能往這裡加東西
        for n, _ in parents:
            self.memo.pop(n, None)
        fresh = {}
        for n, owner in parents:
            n = self.canon(n)
            if n in self.memo:                          # 同餘：兩個 parent 正規化後相同
                self.merge(owner, self.memo[n])
            self.memo[n] = fresh[n] = self.find(owner)
            self.learn(owner, self.fold(n))             # 子類別變成常數，重算 parent
        self.classes[self.find(i)].parents.extend(fresh.items())

    def size(self):
        return sum(len(c.nodes) for c in self.classes.values())

    def check(self):
        owner = {}
        users = {i: {self.canon(n) for n, _ in c.parents} for i, c in self.classes.items()}
        assert all(0 <= v <= MASK for v in self.const.values()), "分析值沒有截斷"
        for i, c in self.classes.items():
            assert self.find(i) == i
            for n in c.nodes:
                assert n == self.canon(n), "沒有正規化"
                assert owner.setdefault(n, i) == i, "同餘不變量壞了"
                assert self.find(self.memo[n]) == i, "hashcons 不變量壞了"
                assert n[0] in LEAF or (n in users[n[1]] and n in users[n[2]]), "parent 清單漏了"

# ---------- 規則 ----------
# 樣式裡的變數 ("var", "a") 是萬用字元；常數 ("num", k) 要求該類別的已知值等於 k
class Rule:
    def __init__(self, name, lhs, rhs):
        self.name, self.lhs = name, parse(lhs)
        self.rhs = parse(rhs) if isinstance(rhs, str) else rhs   # 也可以是函式 (g, env) -> tree 或 None

def mul_pow2(g, env):                                   # a * 2^k -> a << k，k 由 analysis 得知
    v = g.const.get(g.find(env["b"]))
    if v and v & (v - 1) == 0:
        return ("<<", ("var", "a"), ("num", v.bit_length() - 1))

def shl_to_mul(g, env):                                 # 反方向：讓分配律也看得到位移
    v = g.const.get(g.find(env["b"]))
    if v is not None and v < W:
        return ("*", ("var", "a"), ("num", 1 << v))

RULES = [
    Rule("comm-add", "a + b", "b + a"), Rule("comm-mul", "a * b", "b * a"),
    Rule("comm-and", "a & b", "b & a"), Rule("comm-or", "a | b", "b | a"),
    Rule("comm-xor", "a ^ b", "b ^ a"),
    Rule("assoc-add", "(a + b) + c", "a + (b + c)"), Rule("assoc-mul", "(a * b) * c", "a * (b * c)"),
    Rule("assoc-xor", "(a ^ b) ^ c", "a ^ (b ^ c)"),
    Rule("add-zero", "a + 0", "a"), Rule("sub-zero", "a - 0", "a"), Rule("sub-self", "a - a", "0"),
    Rule("add-sub", "(a + b) - b", "a"), Rule("sub-assoc", "(a + b) - c", "a + (b - c)"),
    Rule("mul-one", "a * 1", "a"), Rule("mul-zero", "a * 0", "0"),
    Rule("factor", "a * b + a * c", "a * (b + c)"), Rule("double", "a + a", "a * 2"),
    Rule("factor-one", "a * b + a", "a * (b + 1)"),
    Rule("and-self", "a & a", "a"), Rule("and-zero", "a & 0", "0"), Rule("or-self", "a | a", "a"),
    Rule("or-zero", "a | 0", "a"), Rule("xor-self", "a ^ a", "0"), Rule("xor-zero", "a ^ 0", "a"),
    Rule("absorb-and", "a & (a | b)", "a"), Rule("absorb-or", "a | (a & b)", "a"),
    Rule("xor-and-add", "(a ^ b) + ((a & b) << 1)", "a + b"),
    Rule("mul-pow2", "a * b", mul_pow2), Rule("shl-to-mul", "a << b", shl_to_mul),
]

def ematch(g, pat, i, env):
    i = g.find(i)
    if pat[0] == "var":
        if pat[1] not in env: yield {**env, pat[1]: i}
        elif g.find(env[pat[1]]) == i: yield env
    elif pat[0] == "num":
        if g.const.get(i) == pat[1]: yield env
    else:
        for n in g.classes[i].nodes:
            if n[0] == pat[0]:
                for e in ematch(g, pat[1], n[1], env):
                    yield from ematch(g, pat[2], n[2], e)

def instantiate(g, t, env):
    if t[0] == "var": return env[t[1]]
    if t[0] == "num": return g.add(t)
    return g.add((t[0], instantiate(g, t[1], env), instantiate(g, t[2], env)))

def saturate(g, rules, max_iters=30, max_nodes=5000, max_seconds=5.0):
    start = time.monotonic()
    for it in range(1, max_iters + 1):
        before = g.version
        found = []
        for r in rules:                                 # 讀寫分離：先找完所有配對
            for i in list(g.classes):
                found += [(r, i, env) for env in ematch(g, r.lhs, i, {})]
        for k, (r, i, env) in enumerate(found):
            rhs = r.rhs(g, env) if callable(r.rhs) else r.rhs
            if rhs is not None:
                g.merge(i, instantiate(g, rhs, env))
            if k % 256 == 0:                            # 一輪之內也要檢查，否則會衝過頭
                stop = ("節點上限" if len(g.memo) > max_nodes else
                        "時間上限" if time.monotonic() - start > max_seconds else None)
                if stop:
                    g.rebuild()
                    return stop, it
        g.rebuild()
        if g.version == before:
            return "飽和", it
    return "輪數上限", max_iters

def extract(g, root):
    best, changed = {}, True
    while changed:
        changed = False
        for i, c in g.classes.items():
            for n in c.nodes:
                if n[0] in LEAF:
                    total = 0
                elif g.find(n[1]) in best and g.find(n[2]) in best:
                    total = COST.get(n[0], 1) + best[g.find(n[1])][0] + best[g.find(n[2])][0]
                else:
                    continue
                if i not in best or total < best[i][0]:
                    best[i] = (total, n)
                    changed = True
    def build(i):
        n = best[g.find(i)][1]
        return n if n[0] in LEAF else (n[0], build(n[1]), build(n[2]))
    return build(root)

def simplify(text, rules=RULES, **limits):
    tree = parse(text) if isinstance(text, str) else text
    g = EGraph()
    root = g.add_tree(tree)
    g.rebuild()
    why, iters = saturate(g, rules, **limits)
    out = extract(g, root)
    return out, {"stop": why, "iters": iters, "classes": len(g.classes), "nodes": g.size(),
                 "before": tree_cost(tree), "after": tree_cost(out)}

if __name__ == "__main__":
    for text in sys.argv[1:]:
        try:
            out, st = simplify(text)
        except (ValueError, SyntaxError) as e:
            print(f"{text}\n    錯誤：{e}")
            continue
        print(f"{text}\n    => {show(out)}   成本 {st['before']} -> {st['after']}"
              f"   [{st['stop']}，{st['iters']} 輪，{st['classes']} 類，{st['nodes']} 節點]")
```

**解答說明**

- **葉子不放進運算子流程**：`("var", "x")` 與 `("num", 5)` 的第二欄是資料，不是子類別 id，所以 `canon` 要先排除 `LEAF`。混在一起會把常數 5 當成 5 號類別。
- **`repair` 先清空 parent 清單再處理**：迴圈裡的 `merge` 和 `learn` 都可能往這個類別加入新的 parent，最後必須追加，不能覆寫。
- **`learn` 會遞迴一層**：它呼叫 `add` 加入常數節點，再 `merge`。`add` 建立新常數類別時也會呼叫 `learn`，但第二次查 hashcons 就會命中，不會無限遞迴。
- **上限每 256 個配對檢查一次**：這是任選的折衷，每次都檢查會浪費時間，只在輪末檢查則可能一輪就衝過頭好幾倍。所以節點上限是軟上限，實際值會略微超過。
- **`mul-pow2` 與 `shl-to-mul` 互為反向**：破壞式改寫系統若同時放這兩條，會無限來回。e-graph 沒有這個問題，第二次套用時等式早就存在。
- **位移只在確定合法時改寫**：`shl-to-mul` 只有在位移量已知且小於 32 時才動作，和規格的「超過就保持原樣」一致。
- **輸出可重現**：類別裡的節點用 dict 保存順序，成本相同時固定選先出現的。

</details>

## 測試用例

| 輸入 | 預期輸出 | 說明 |
|---|---|---|
| `(x * 2 + y) - y` | `(x << 1)` | 重組與抵消要一起作用 |
| `x * 3 + x * 5` | `(x << 3)` | 提公因數、折疊常數、換成位移 |
| `(a ^ b) + ((a & b) << 1)` | `(a + b)` | 混合布林與算術 |
| `4294967295 + 2` | `1` | 折疊時的環繞 |
| `(x - x) - 5` | `-5` | 分析值往上傳播 |
| `x << 40` | `(x << 40)` | 邊界：未定義的位移不可折疊 |
| `x` | `x` | 邊界：只有一個葉子 |
| `x / 2` | `ValueError` | 不支援的語法 |

完整的 `test_miniegg.py` 還包含規則證明、隨機差分測試、上限與矛盾偵測：

<details>
<summary>點開 test_miniegg.py</summary>

```python
import random, z3
from miniegg import *

CASES = [("(x * 2 + y) - y", "(x << 1)"), ("x * 3 + x * 5", "(x << 3)"), ("(a ^ b) ^ a", "b"),
         ("(a ^ b) + ((a & b) << 1)", "(a + b)"), ("x * 0 + y * 1", "y"), ("3 + 4 * 5", "23"),
         ("x - x", "0"), ("a | (a & b)", "a"), ("x << 40", "(x << 40)"), ("-1 + 1", "0"),
         ("x", "x"), ("(x + 5) - 5", "x"), ("4294967295 + 2", "1"), ("(x - x) - 5", "-5")]

def test_cases():
    for text, want in CASES:
        got = show(simplify(text)[0])
        assert got == want, f"{text}: 得到 {got}，預期 {want}"

def test_congruence():
    g = EGraph()
    a, b = g.add(("var", "a")), g.add(("var", "b"))
    one = g.add(("num", 1))
    fa, fb = g.add(("+", g.add(("+", a, one)), one)), g.add(("+", g.add(("+", b, one)), one))
    g.merge(a, b)
    assert g.find(fa) != g.find(fb)
    g.rebuild(); g.check()
    assert g.find(fa) == g.find(fb)

def test_rules_with_z3(width=W):                        # 對所有 32 位元輸入證明每條靜態規則
    def enc(t, env):
        if t[0] == "var": return env[t[1]]
        if t[0] == "num": return z3.BitVecVal(t[1], width)
        return EVAL_Z3[t[0]](enc(t[1], env), enc(t[2], env))
    EVAL_Z3 = {**EVAL, "<<": lambda a, b: a << b}
    env = {v: z3.BitVec(v, width) for v in "abc"}
    def holds(r):
        s = z3.Solver(); s.add(enc(r.lhs, env) != enc(r.rhs, env))
        return s.check() == z3.unsat
    static = [r for r in RULES if not callable(r.rhs)]
    for r in static: assert holds(r), r.name
    assert not holds(Rule("bad", "(a | b) + (a & b)", "a ^ b"))   # 確認檢查器真的會抓錯
    return len(static)

def random_tree(rng, depth):
    if depth == 0 or rng.random() < 0.2:
        return ("var", rng.choice("xyz")) if rng.random() < 0.6 else ("num", rng.choice([0, 1, 2, 3, 8, MASK]))
    op = rng.choice("+-*&|^")
    return (op, random_tree(rng, depth - 1), random_tree(rng, depth - 1))

def test_random(n=300):
    stops, saved = {}, 0
    for seed in range(n):
        rng = random.Random(seed)
        t = random_tree(rng, 3)
        g = EGraph(); root = g.add_tree(t); g.rebuild()
        why, _ = saturate(g, RULES, max_nodes=600, max_iters=6)
        g.check()
        out = extract(g, root)
        assert tree_cost(out) <= tree_cost(t), show(t)
        for _ in range(20):
            env = {v: rng.choice([0, 1, MASK, 1 << 31, rng.getrandbits(W)]) for v in "xyz"}
            assert evaluate(t, env) == evaluate(out, env), (show(t), show(out), env)
        stops[why] = stops.get(why, 0) + 1
        saved += tree_cost(t) - tree_cost(out)
    return stops, saved

def test_limits():
    text = " + ".join(f"x{i}" for i in range(12))
    _, st = simplify(text, max_nodes=2000)
    assert st["stop"] == "節點上限", st
    return st["nodes"]

def test_contradiction():
    bad = RULES + [Rule("bad", "a + 1", "a")]
    try: simplify("x + (2 + 1)", bad)
    except Contradiction as e: return str(e)
    assert False, "不健全的規則沒有被抓到"

for f in (test_cases, test_congruence, test_rules_with_z3, test_random, test_limits, test_contradiction):
    print(f"{f.__name__:20} 通過  {f() or ''}")
```

</details>

```
test_cases           通過  
test_congruence      通過  
test_rules_with_z3   通過  27
test_random          通過  ({'飽和': 241, '輪數上限': 38, '節點上限': 21}, 648)
test_limits          通過  2310
test_contradiction   通過  同一個 e-class 同時等於 3 和 2
```

在我的機器上約 20 秒，大部分花在隨機測試。最後一行是故意加入的錯誤規則 `a + 1 → a` 被常數分析抓到。

**z3 與隨機測試分工不同**：z3 證明 27 條靜態規則對所有 32 位元輸入成立，但管不到 e-graph 的實作，也沒涵蓋兩條由函式產生的規則；隨機測試則檢查整個系統，但只是抽樣。

### 你的測試夠強嗎？

寫完測試後，故意把程式改壞，看測試有沒有反應。這叫**突變測試（mutation testing）**。我對參考解答做了五種破壞：

| 破壞 | 被誰抓到 |
|---|---|
| `repair` 不合併同餘的 parent | `check()`：hashcons 不變量 |
| `repair` 結尾覆寫 parent 清單 | `check()`：parent 清單漏了 |
| 樣式變數重複時不檢查 | 常數分析丟出矛盾 |
| `fold` 忘了取低 32 位 | `check()`：分析值沒有截斷 |
| 不重算 parent 的常數 | 固定案例 `(x - x) - 5` |

第一版的測試只抓到其中兩種。「覆寫 parent」「忘了截斷」「不重算常數」三種全部溜過，後來才補上對應的檢查與案例。忘了截斷那個特別狡猾：`show` 印出時剛好把錯誤的值修正成對的樣子。請對你自己的版本做同樣的事。

## 延伸挑戰（加分）

- **補上缺的規則**：最後一例 `(a+b)*4 - (b+a)*3` 停在成本 8 而且已經**飽和**，代表規則集不夠，加大上限沒有用。加入一條減法版的提公因數，先用 z3 證明，再確認成本降到 1。
- **DAG 成本**：讓共用的子式只計費一次。先用窮舉在小 e-graph 上求最佳，再寫一個啟發式，比較兩者差多少。
- **Backoff 排程**：仿照 Ch 25 加入排程器，讓八個變數的加法鏈不再吃光節點額度。注意禁賽期間不可宣告飽和。
- **解釋**：記錄每次 `merge` 的規則名稱，讓使用者能問「為什麼這兩個式子相等」。
- **自動找規則**：用 Ch 26 的方法列舉三個運算以內的式子，依測試輸入分群，再用 z3 證明，看能不能重新發現 `xor-and-add`。

## 自我檢核

- [ ] 不看解答，畫出 `(x - x) - 5` 從輸入到得出 `-5` 的過程，標明哪一步是規則、哪一步是分析。
- [ ] 能說明「飽和但答案不夠好」與「沒飽和但答案已經最好」各代表什麼，該怎麼處理。
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨。
- [ ] 如果要把它放進真正的編譯器，你會先擔心哪三件事？

搜尋式最佳化假設程式在編譯時就完全已知。下一個 Part 換個前提：程式正在跑，編譯器可以一邊觀察一邊下注。

→ [Ch 28 JIT 與分層編譯](./28-jit-tiered-compilation.md)
