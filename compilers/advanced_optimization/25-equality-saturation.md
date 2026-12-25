# Ch 25 — Equality saturation 與 egg

> **目標**：在上一章的 e-graph 上做出完整的 equality saturation：配對、套用、停止、取出。知道它何時會爆炸、怎麼控制，並用 egg、egglog 與 Cranelift 對照真實世界的取捨。

> **環境**：Python 3.10；Rust 部分用 cargo 1.99 與 `egg` 0.11.0；egglog 用 Python 套件 11.4.0；Cranelift 用 `cranelift` 0.139.1。Python 檔案和 [Ch 24](./24-egraph.md) 的 `uf.py`、`egraph.py` 放同一個目錄。

## 為什麼需要這個？

上一章我們**手動**告訴 e-graph 每一條等式。真正的最佳化器手上是一組規則，得有人決定：規則套在哪裡、套幾次、什麼時候停、最後選哪個寫法。

傳統做法是把這些決定寫死在 pass 的順序裡。**Equality saturation（等式飽和）** 換一種做法：

1. 每條規則都套用在所有能套的地方，只加入等式，不刪除舊寫法。
2. 重複，直到沒有新東西。這叫**飽和（saturation）**。
3. 這時才用成本函式，從所有等價的寫法裡**取出（extract）**最好的。

「怎麼找到好寫法」和「哪個寫法好」被拆開了。規則作者不必再擔心自己的規則會不會毀掉別人的機會。

## 先建立直覺

破壞式改寫像走迷宮：每到岔路就選一條，走錯了回不了頭。Equality saturation 像往迷宮裡灌水：水同時流進每條路，流不動了，再看哪個出口最好。

```
          ┌──────────────────────────────────────┐
          │                                      │ 有變化
輸入 ──> e-graph ──> 1. 用所有規則找配對（唯讀）      │
                      2. 套用：加節點、merge        │
                      3. rebuild ─────────────────┘
                              │ 沒變化（飽和）或碰到上限
                              v
                      4. extraction（依成本取出）──> 輸出
```

灌水比喻的漏洞也是這個方法的漏洞：有些迷宮無限大，水永遠流不完。所以第 3 步一定要有上限。

## 實作：`eqsat.py`

**E-matching** 是在 e-graph 上做樣式配對。和語法樹配對的差別是：子節點是一個類別，裡面**每個** e-node 都要試，所以一個樣式可能有很多組配對。變數綁定的是 e-class，不是某個特定的式子。

```python
import re
from collections import defaultdict
from egraph import EGraph

def parse(s):                                    # "(* ?x 2)" -> ("*", ("?x",), ("2",))
    toks = re.findall(r"[()]|[^\s()]+", s)
    def go():
        t = toks.pop(0)
        if t != "(":
            return (t,)
        out = [toks.pop(0)]
        while toks[0] != ")":
            out.append(go())
        toks.pop(0)
        return tuple(out)
    return go()

def show(t):
    return t[0] if len(t) == 1 else "(" + " ".join([t[0], *map(show, t[1:])]) + ")"

def add_term(g, t, env={}):                      # 把式子（或帶變數的右手邊）加進 e-graph
    if t[0].startswith("?"):
        return env[t[0]]
    return g.add(t[0], *(add_term(g, c, env) for c in t[1:]))

def ematch(g, pat, cid, env):                    # 在類別 cid 裡找 pat 的所有配對
    cid = g.find(cid)
    if pat[0].startswith("?"):
        old = env.get(pat[0])
        if old is None:
            yield {**env, pat[0]: cid}
        elif g.find(old) == cid:                 # 同名變數必須落在同一個 e-class
            yield env
        return
    for op, args in g.classes[cid].nodes:
        if op == pat[0] and len(args) == len(pat) - 1:
            envs = [env]
            for sub, child in zip(pat[1:], args):
                envs = [e2 for e in envs for e2 in ematch(g, sub, child, e)]
            yield from envs

class Rule:
    def __init__(self, name, lhs, rhs, cond=None):
        self.name, self.lhs, self.rhs, self.cond = name, parse(lhs), parse(rhs), cond

class SimpleScheduler:                           # 來者不拒
    def select(self, it, rule, matches):
        return matches
    def can_stop(self, it):
        return True

class BackoffScheduler:                          # 配對太多的規則先禁賽幾輪
    def __init__(self, match_limit=1000, ban_length=5):
        self.limit, self.length = match_limit, ban_length
        self.times = defaultdict(int)
        self.until = defaultdict(int)
    def select(self, it, rule, matches):
        if it < self.until[rule.name]:
            return []
        k = self.times[rule.name]
        if len(matches) > self.limit << k:       # 門檻與刑期每次加倍
            self.times[rule.name] += 1
            self.until[rule.name] = it + (self.length << k)
            return []
        return matches
    def can_stop(self, it):                      # 還有規則在禁賽，就不能宣稱飽和
        return all(it >= u for u in self.until.values())

def run(g, rules, iters=30, max_nodes=10_000, scheduler=None, log=False):
    scheduler = scheduler or SimpleScheduler()
    for it in range(iters):
        before = g.version
        found = []
        for r in rules:                          # 1. 先全部找完（唯讀）
            ms = [(cid, env) for cid in list(g.classes) for env in ematch(g, r.lhs, cid, {})]
            if r.cond:
                ms = [(c, e) for c, e in ms if r.cond(g, e)]
            found.append((r, scheduler.select(it, r, ms)))
        for r, ms in found:                      # 2. 再一起套用
            for cid, env in ms:
                g.merge(cid, add_term(g, r.rhs, env))
            if sum(len(c.nodes) for c in g.classes.values()) > max_nodes:
                g.rebuild()
                return "節點上限", it + 1
        g.rebuild()                              # 3. 最後修一次
        if log:
            print(f"  第 {it+1} 輪: e-class/e-node = {g.size()}")
        if g.version == before and scheduler.can_stop(it):
            return "飽和", it + 1
    return "輪數上限", iters

def extract(g, root, cost):                      # 樹成本：每次引用都重新計費
    best = {}                                    # e-class id -> (成本, e-node)
    changed = True
    while changed:                               # 有環，所以不能一趟做完，要跑到不動點
        changed = False
        for cid, c in g.classes.items():
            for op, args in c.nodes:
                kids = [best.get(g.find(a)) for a in args]
                if None in kids:
                    continue
                total = cost(op) + sum(k[0] for k in kids)
                if cid not in best or total < best[cid][0]:
                    best[cid] = (total, (op, args))
                    changed = True
    def build(cid):
        op, args = best[g.find(cid)][1]
        return (op, *(build(a) for a in args))
    return best[g.find(root)][0], build(root)
```

四個設計決定：

- **先找完再套用**。若邊找邊改，後面的規則會看到前面規則造成的變化，結果又跟規則順序有關，等於把 phase ordering 帶回來。先找完還有一個好處：套用期間不查詢，剛好符合上一章「延後 rebuild」的前提。
- **`ematch` 裡的 `g.find(old) == cid`**。樣式 `(/ ?x ?x)` 要求兩個位置是**同一個 e-class**，不必長得一樣。這比語法比對強：`(/ (* a 2) (<< a 1))` 也配得到。
- **用 `version` 判斷飽和**，不能只比較節點數。merge 會讓節點變少，新增會讓它變多，兩者可能剛好抵消。
- **`extract` 是不動點迭代**，因為 e-graph 可能有環。成本非負時，繞一圈不會比較便宜，所以迭代會收斂，取出的式子也不會繞回自己。

## 順序真的無關了嗎？

同一組規則，正著排和倒著排各跑一次（`demo1.py`）。這裡把 `/` 當有理數除法，因為 `(x*y)/z = x*(y/z)` 對整數除法**不成立**，例如 `(3*1)/2 = 1`，但 `3*(1/2) = 0`。

```python
from egraph import EGraph
from eqsat import Rule, parse, show, add_term, run, extract

COST = {"/": 20, "*": 3, "<<": 1}               # 教學用的相對成本，不是任何 CPU 的實測值
cost = lambda op: COST.get(op, 0)               # 變數與常數不計費

RULES = [
    Rule("mul-to-shift", "(* ?x 2)", "(<< ?x 1)"),
    Rule("reassoc",      "(/ (* ?x ?y) ?z)", "(* ?x (/ ?y ?z))"),
    Rule("div-self",     "(/ ?x ?x)", "1", cond=lambda g, env: ("2", ()) in g.classes[g.find(env["?x"])].nodes),
    Rule("mul-one",      "(* ?x 1)", "?x"),
]
for order in (RULES, RULES[::-1]):
    g = EGraph()
    root = add_term(g, parse("(/ (* a 2) 2)"))
    why = run(g, order, log=True)
    c, best = extract(g, root, cost)
    print(why, show(best), "成本", c)
```

```
  第 1 輪: e-class/e-node = (6, 8)
  第 2 輪: e-class/e-node = (5, 8)
  第 3 輪: e-class/e-node = (4, 8)
  第 4 輪: e-class/e-node = (4, 8)
('飽和', 4) a 成本 0
  第 1 輪: e-class/e-node = (6, 8)
  第 2 輪: e-class/e-node = (5, 8)
  第 3 輪: e-class/e-node = (4, 8)
  第 4 輪: e-class/e-node = (4, 8)
('飽和', 4) a 成本 0
```

兩種順序都得到 `a`。注意 e-class 從 6 個降到 4 個：等式越多，類別合併得越多。

真正的保證是：**若跑到飽和，結果和規則順序無關**。撞到上限提早停止時，順序仍可能影響你停在哪裡。

## 爆炸：結合律與交換律

加法的結合律與交換律（合稱 AC）看起來人畜無害。對 `x0 + x1 + ... ` 這條鏈跑到飽和（`demo2.py`）：

```python
import sys, time
from egraph import EGraph
from eqsat import Rule, parse, add_term, run

AC = [Rule("comm", "(+ ?a ?b)", "(+ ?b ?a)"),
      Rule("assoc", "(+ (+ ?a ?b) ?c)", "(+ ?a (+ ?b ?c))")]

def chain(n):
    s = "x0"
    for i in range(1, n):
        s = f"(+ {s} x{i})"
    return parse(s)

print(" n  停止原因      e-class  e-node   公式(class,node)")
for n in range(2, 9):
    g = EGraph()
    add_term(g, chain(n))
    why, it = run(g, AC, iters=50, max_nodes=100_000)
    c, m = g.size()
    print(f"{n:2}  {why} {it:2} 輪  {c:7} {m:7}   ({2**n-1}, {3**n - 2**(n+1) + 1 + n})")
```

```
 n  停止原因      e-class  e-node   公式(class,node)
 2  飽和  2 輪        3       4   (3, 4)
 3  飽和  4 輪        7      15   (7, 15)
 4  飽和  6 輪       15      54   (15, 54)
 5  飽和  7 輪       31     185   (31, 185)
 6  飽和  8 輪       63     608   (63, 608)
 7  飽和  8 輪      127    1939   (127, 1939)
 8  飽和  9 輪      255    6058   (255, 6058)
```

括號裡的公式和實測完全一致，它是這樣來的：

- 每個非空的變數子集合，都是一個部分和，也就是一個 e-class：2^n − 1 個。
- 每個加法 e-node 是「把某個子集合分成左右兩個非空部分」。每個變數可以在左、在右或不在，共 3^n 種；扣掉左邊空或右邊空的，剩 3^n − 2^(n+1) + 1，再加 n 片葉子。

n = 8 時 e-graph 有 6058 個節點，它代表的式子則有 17297280 種（8! 種排列乘上 429 種括號方式）。壓縮效果很驚人，但 3^n 依然是指數，n = 20 時約 35 億個節點。

### 排程：別讓一條規則吃光預算

爆炸的規則會搶走其他規則的節點額度。egg 預設使用 **backoff scheduler**：某條規則一輪配對太多，就禁賽幾輪；再犯，門檻與刑期都加倍。`demo3.py` 把 12 項的加法鏈包在 `(… * 2) / 2` 裡：

```python
from egraph import EGraph
from eqsat import *

AC = [Rule("comm", "(+ ?a ?b)", "(+ ?b ?a)"),
      Rule("assoc", "(+ (+ ?a ?b) ?c)", "(+ ?a (+ ?b ?c))")]
USEFUL = [Rule("mul-to-shift", "(* ?x 2)", "(<< ?x 1)"),
          Rule("reassoc", "(/ (* ?x ?y) ?z)", "(* ?x (/ ?y ?z))"),
          Rule("two-over-two", "(/ 2 2)", "1"), Rule("mul-one", "(* ?x 1)", "?x")]
COST = {"/": 20, "*": 3, "<<": 1, "+": 1}

big = "x0"
for i in range(1, 12): big = f"(+ {big} x{i})"
expr = parse(f"(/ (* {big} 2) 2)")                # 一條 12 項的加法鏈，外面包著可化簡的 (…*2)/2

for name, sched in [("simple", SimpleScheduler()), ("backoff", BackoffScheduler(200, 5))]:
    g = EGraph()
    root = add_term(g, expr)
    why = run(g, AC + USEFUL, iters=12, max_nodes=20_000, scheduler=sched)
    c, _ = extract(g, root, lambda op: COST.get(op, 0))
    print(f"{name:8} {why}  e-class/e-node={g.size()}  最佳成本={c}")
```

```
simple   ('節點上限', 5)  e-class/e-node=(12582, 42562)  最佳成本=11
backoff  ('輪數上限', 12)  e-class/e-node=(81, 261)  最佳成本=11
```

11 就是答案：12 項加法需要 11 個 `+`，外層的乘除完全消失。兩者答案相同，backoff 版本的 e-graph 小了約 160 倍。

代價是**不飽和也不保證最佳**。禁賽期間，某個重要的改寫可能沒機會發生。`can_stop` 也不能省略：有規則在禁賽時，「這輪沒變化」不等於飽和。我第一版這裡差了一輪，剛解禁、還沒重跑就宣告飽和；發現的線索是門檻 20 竟然「飽和」在 61 個節點，遠小於真正的 AC 飽和大小。

## Extraction：樹很容易，DAG 是 NP-hard

`extract` 算的是**樹成本**：子式每被引用一次，就計費一次。真實程式會把共用的值算一次存起來，應該用 **DAG 成本**：每個被選中的 e-node 只計一次。

一字之差，難度完全不同。看這個由集合覆蓋問題轉成的 e-graph：要蓋住元素 1 到 5，可用的集合是 S1={1,2,3}、S2={2,4}、S3={3,4}、S4={4,5}。

```
root( e1, e2, e3, e4, e5 )             每個 e_i 是一個 e-class
  e1: cover(S1)
  e2: cover(S1) | cover(S2)            e-class 裡的每個選項：
  e3: cover(S1) | cover(S3)            「由哪個集合來蓋我」
  e4: cover(S2) | cover(S3) | cover(S4)
  e5: cover(S4)                        S_i 各花 1，其他 0
```

樹成本固定是 5，因為五個元素各付一次，**每種選法看起來都一樣好**。我另外寫程式窮舉全部 2×2×3 = 12 種選法，DAG 成本從 2 到 4 都有，最佳是 {S1, S4}，花 2。樹成本對這個差異完全無感。

任何集合覆蓋問題都能這樣翻譯，所以最佳 DAG extraction 至少和集合覆蓋一樣難：**NP-hard**。Stepp 的博士論文（2011）最早以 MIN-SAT 歸約證明，Yihong Zhang 在 2023 年的短文裡給了上面這個集合覆蓋版本。後續研究還指出，它連近似到任意常數倍都很難。

| 方法 | 結果 | 成本 |
|---|---|---|
| 樹成本 + 不動點 | 對樹成本最佳；對 DAG 只是啟發式 | 多項式時間 |
| 整數線性規劃（ILP） | DAG 最佳 | 最壞情況指數時間 |
| 利用小 treewidth 的動態規劃 | DAG 最佳 | 只在圖夠「像樹」時快 |

egg 內建前兩種：`Extractor` 與（需開啟 feature 的）`LpExtractor`。

## e-class analysis：讓語意資訊跟著類別走

`(/ x x) → 1` 在 x = 0 時是錯的。語法樣式說不出「x 不是零」，我們需要替每個 e-class 附上一個分析值，並在合併時一起合併。這就是 **e-class analysis**，由三個函式組成：

| 函式 | 何時呼叫 | 常數分析的版本 |
|---|---|---|
| `make` | 新增 e-node | 子類別都是常數就算出值，否則 `None` |
| `merge`（join） | 兩個類別合併 | 有一邊已知就採用；兩邊都已知就必須相等 |
| `modify` | 分析值改變後 | 把常數節點本身加進類別 |

它和 [Ch 5](./05-dataflow-analysis.md) 的資料流分析是同一種東西：分析值組成半格，資訊只會單向增加，直到不動點。差別在於沿著 e-graph 傳播，而不是沿著控制流。

`merge` 裡「兩個常數不相等」的檢查特別有價值。若有人加入錯誤的規則，例如同時有 `x/x → 1` 和 `0/x → 0`，遇到 `0/0` 就會推出 `0 = 1`，這個檢查會立刻抓到。[練習 C](./practice-c-mini-egraph.md) 會要你親手做一次。

## 真正的 egg

egg 是 Rust 函式庫，上面的每個元件都有對應。

```bash
cargo new eggdemo && cd eggdemo && cargo add egg@0.11.0
```

`src/main.rs`：

```rust
use egg::{rewrite as rw, *};

define_language! {
    enum Math {
        Num(i64),
        "+" = Add([Id; 2]),
        "*" = Mul([Id; 2]),
        "/" = Div([Id; 2]),
        "<<" = Shl([Id; 2]),
        Symbol(Symbol),
    }
}

#[derive(Default)]
struct ConstFold;
impl Analysis<Math> for ConstFold {
    type Data = Option<i64>;                          // None 代表「不知道是不是常數」

    fn make(egraph: &mut EGraph<Math, Self>, enode: &Math, _id: Id) -> Self::Data {
        let c = |id: &Id| egraph[*id].data;
        match enode {
            Math::Num(n) => Some(*n),
            Math::Add([a, b]) => c(a)?.checked_add(c(b)?),
            Math::Mul([a, b]) => c(a)?.checked_mul(c(b)?),
            _ => None,
        }
    }
    fn merge(&mut self, a: &mut Self::Data, b: Self::Data) -> DidMerge {
        merge_option(a, b, |x, y| { assert_eq!(*x, y, "同一類有兩個常數"); DidMerge(false, false) })
    }
    fn modify(egraph: &mut EGraph<Math, Self>, id: Id) {
        if let Some(n) = egraph[id].data {
            let added = egraph.add(Math::Num(n));
            egraph.union(id, added);
        }
    }
}

fn nonzero(v: &str) -> impl Fn(&mut EGraph<Math, ConstFold>, Id, &Subst) -> bool {
    let v: Var = v.parse().unwrap();
    move |g, _, s| matches!(g[s[v]].data, Some(n) if n != 0)
}

struct Cost;                                          // 教學用的相對成本
impl CostFunction<Math> for Cost {
    type Cost = usize;
    fn cost<C: FnMut(Id) -> usize>(&mut self, e: &Math, mut costs: C) -> usize {
        let own = match e { Math::Div(_) => 20, Math::Mul(_) => 3, Math::Add(_) | Math::Shl(_) => 1, _ => 0 };
        e.fold(own, |sum, id| sum + costs(id))
    }
}

fn main() {
    let rules: Vec<Rewrite<Math, ConstFold>> = vec![
        rw!("comm-add";     "(+ ?a ?b)"        => "(+ ?b ?a)"),
        rw!("comm-mul";     "(* ?a ?b)"        => "(* ?b ?a)"),
        rw!("assoc-add";    "(+ (+ ?a ?b) ?c)" => "(+ ?a (+ ?b ?c))"),
        rw!("mul-to-shift"; "(* ?x 2)"         => "(<< ?x 1)"),
        rw!("reassoc";      "(/ (* ?x ?y) ?z)" => "(* ?x (/ ?y ?z))"),
        rw!("mul-one";      "(* ?x 1)"         => "?x"),
        rw!("div-self";     "(/ ?x ?x)"        => "1" if nonzero("?x")),
    ];
    for s in std::env::args().skip(1) {
        let start: RecExpr<Math> = s.parse().unwrap();
        let runner = Runner::default().with_expr(&start).run(&rules);
        let (cost, best) = Extractor::new(&runner.egraph, Cost).find_best(runner.roots[0]);
        println!("{start}  =>  {best}   成本 {cost}");
        println!("    {:?}，{} 輪，{} 個 e-class，{} 個 e-node", runner.stop_reason.unwrap(),
                 runner.iterations.len(), runner.egraph.number_of_classes(), runner.egraph.total_size());
    }
}
```

```bash
cargo run --release -- "(/ (* a 2) 2)" "(* (+ x (+ 3 (* 2 2))) 2)" "(/ x x)"
```

```
(/ (* a 2) 2)  =>  a   成本 0
    IterationLimit(30)，30 輪，59 個 e-class，904 個 e-node
(* (+ x (+ 3 (* 2 2))) 2)  =>  (<< (+ x 7) 1)   成本 2
    Saturated，4 輪，10 個 e-class，23 個 e-node
(/ x x)  =>  (/ x x)   成本 20
    Saturated，1 輪，2 個 e-class，2 個 e-node
```

逐行看：

- 第一個答案正確，但停止原因是 `IterationLimit(30)`，**沒有飽和**。和 `demo1` 相比多了 `comm-mul`，它和 `reassoc` 互相餵食，不斷產生 `1/2`、`(1/2)/2` 這類新值。答案對，不代表搜完了。
- 第二個靠常數分析把 `3 + 2*2` 收成 7，再用結合律推出 `x + 7`。
- 第三個原封不動，因為分析不知道 `x` 是否為零。這正是我們要的。

`Runner` 的預設上限是 30 輪、10000 個節點、5 秒；`BackoffScheduler` 的預設是門檻 1000、禁賽 5 輪（查自 0.11.0 的原始碼）。

## egglog：把 Datalog 加進來

egg 的條件要寫成 Rust 函式。**egglog**（PLDI 2023）把 equality saturation 與 Datalog 合成一種語言，讓「x 不是零」這種事實本身也由規則推導。`lib.egg`：

```lisp
(datatype Math
  (Num i64)
  (Var String)
  (Mul Math Math)
  (Div Math Math)
  (Shl Math Math))
(relation nonzero (Math))
(rule ((= e (Num n)) (!= n 0)) ((nonzero e)))
(rewrite (Mul x (Num 2)) (Shl x (Num 1)))
(rewrite (Div (Mul x y) z) (Mul x (Div y z)))
(rewrite (Div x x) (Num 1) :when ((nonzero x)))
(rewrite (Mul x (Num 1)) x)

(let $e (Div (Mul (Var "a") (Num 2)) (Num 2)))
(run 10)
(check (= $e (Var "a")))
(extract $e)
```

用 Python 套件執行（`run_egglog.py`）：

```python
import sys
from egglog.bindings import EGraph
g = EGraph()
for out in g.run_program(*g.parse_program(open(sys.argv[1]).read())):
    print(out)
```

`python3 run_egglog.py lib.egg` 印出 `(Var "a")`，中間的 `check` 也通過。`check` 失敗會丟出錯誤，所以它可以當測試用。`nonzero` 是一個關係，由 `rule` 推導；`:when` 用它當條件。

egglog 的 e-matching 用資料庫的 join 來做（relational e-matching，POPL 2022），而不是像我們的 `ematch` 逐層回溯。

## 真實案例：Cranelift 的 aegraph

Cranelift 是 Wasmtime 的編譯器後端，它把 e-graph 用在**正式環境的 JIT**，編譯時間以毫秒計較。完整的 equality saturation 太慢，它改用 **aegraph（acyclic e-graph）**：

- **建立節點時立刻套用規則**，把新舊寫法用 union 節點綁在一起，之後不再回頭更新使用者。
- 因此**沒有 rebuild、沒有 parent 清單**，圖也永遠無環，一趟就能完成 extraction（用樹成本）。
- 有副作用的指令留在 CFG 骨架，只有純運算進入圖中。放回 CFG 時順便得到 GVN、LICM 與 DCE。
- **沒有一般性的交換律、結合律規則**，規則目錄的 README 明確要求避免。原始碼中每次最多取 5 個改寫、每個 e-class 最多 5 個 e-node。

這個小程式（`licm.clif`）把 `v0 * v0` 放在迴圈裡：

```
function %b(i32, i32) -> i32 {
block0(v0: i32, v1: i32):
    v2 = iconst.i32 1
    jump block1(v2, v1)
block1(v3: i32, v4: i32):
    v5 = imul v0, v0          ; 迴圈內不變
    v6 = iadd v3, v5
    v7 = iconst.i32 1
    v8 = isub v4, v7
    brif v8, block1(v6, v8), block2(v6)
block2(v9: i32):
    return v9
}
```

跑最佳化的 Rust 程式（`cargo add cranelift@0.139.1 cranelift-reader@0.139.1`）：

```rust
use cranelift::codegen::{control::ControlPlane, settings, Context};
use cranelift::prelude::Configurable;

fn main() {
    let text = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let mut flags = settings::builder();
    flags.set("opt_level", "speed").unwrap();
    let isa = cranelift::codegen::isa::lookup_by_name("x86_64").unwrap()
        .finish(settings::Flags::new(flags)).unwrap();
    for func in cranelift_reader::parse_functions(&text).unwrap() {
        let mut ctx = Context::for_function(func);
        ctx.optimize(&*isa, &mut ControlPlane::default()).unwrap();
        println!("{}", ctx.func.display());
    }
}
```

輸出的主要部分：

```
block0(v0: i32, v1: i32):
    v2 = iconst.i32 1
    v5 = imul v0, v0
    jump block1(v2, v1)  ; v2 = 1

block1(v3: i32, v4: i32):
    v10 = iconst.i32 1
    v11 = isub v4, v10  ; v10 = 1
    v6 = iadd v3, v5
    brif v11, block1(v6, v11), block2
...
```

乘法被移到迴圈外，但 pipeline 裡沒有一個叫 LICM 的 pass：它是「把純運算放回最外層能放的位置」的副產品。

### 值得記住的反高潮

2026 年 4 月，作者 Chris Fallin 發表了評估。整個架構比傳統 pipeline 產生的程式快約 2%，編譯時間多約 7–8%。但其中「一個值保留多種寫法」這件事，只貢獻約 0.1% 的執行速度；平均每個 e-class 只有 1.13 個 e-node。他的結論是：功勞主要來自純運算浮動的 IR 架構（和 [Ch 31](./31-sea-of-nodes.md) 有關），而不是多重表示。

他也提出原因：輸入的 Wasm 多半已經最佳化過，而且規則偏向單向清理，刻意不含 AC。換句話說，**e-graph 的價值取決於規則之間是否真的有取捨**。硬體設計、浮點精度、線性代數這些領域有，日常的 peephole 不一定有。

## 對比與取捨

| 方案 | 找到最佳解的能力 | 編譯時間 | 代表 |
|---|---|---|---|
| 破壞式 worklist | 受規則順序影響 | 低 | LLVM instcombine |
| aegraph | 單趟，看不到反向傳來的等式 | 低到中 | Cranelift |
| 有上限的 equality saturation | 通常不錯，無保證 | 中到高 | egg、egglog |
| 飽和 + ILP | 相對於規則集與成本模型是最佳 | 可能很高 | 離線最佳化、硬體 |

**什麼時候不該用？** 改寫主要涉及控制流或記憶體副作用、規則幾乎都是單向化簡，或是編譯時間預算很緊時，傳統做法通常更划算。

## 踩雷集錦

1. **「飽和就是最佳」**：只相對於你給的**規則集**與**成本函式**。缺一條規則，它不會替你發明。
2. **「沒飽和就是失敗」**：實務上多半碰到上限就停，取出的仍是正確的式子，因為每條等式都成立。提早停只影響好壞，不影響對錯。
3. **不健全的規則**：上限救不了錯誤的等式。每條規則都該用 SMT 求解器驗證，做法見 [Ch 26](./26-superoptimization.md)。
4. **忘了整數語意**：`x*(y/z)` 的重組、`x/x → 1` 都要條件。從數學課本抄規則最容易踩到。
5. **用樹成本評估共用很多的程式**：它會高估共用子式的代價，選出 DAG 意義下較差的解。
6. **樣式變數沒檢查重複**：`(/ ?x ?x)` 若不比對兩次綁定，會把 `a/b` 化簡成 1。

## 進階：再往深一層

- **控制流**：Tate 等人的原始系統 Peggy 用一種叫 PEG 的 IR，把迴圈也表示成運算式，才能放進 e-graph。代價是轉回 CFG 很複雜。
- **規則合成**：規則可以自動找。列舉小式子、用測試輸入分群、再用求解器證明，就是下一章的技術反過來用。

## 動手練習

1. 把 `demo1.py` 的 `/` 成本改成 0。結果還是 `a` 嗎？為什麼？
2. 在 `demo2.py` 拿掉 `assoc`，先猜 n = 6 時的節點數再執行。
3. 把 `demo3.py` 的 backoff 門檻改成 20、60、2000，觀察節點數與答案。再改成 0：哪些規則永遠跑不到？答案變成什麼？
4. 把 `main.rs` 的 `comm-mul` 拿掉，再跑第一個式子。停止原因變了嗎？為什麼？

## 本章重點整理

- Equality saturation = 找配對、套用、rebuild 的迴圈，最後才用成本取出。
- AC 規則讓 e-graph 指數成長，所以需要上限與排程。
- 最佳 DAG extraction 是 NP-hard，實務上多用樹成本近似。

## 自我檢核

- [ ] 不看筆記，說明為什麼要「先找完所有配對，再套用」。
- [ ] 有人說「e-graph 消滅了 phase ordering」，你會加上哪些前提？
- [ ] 用自己的話解釋樹成本為什麼看不出 {S1, S4} 比較好。
- [ ] Cranelift 放棄 rebuild 失去了什麼？為什麼它的規則集讓這個損失很小？

## 延伸閱讀

### 論文

- **[egg: Fast and Extensible Equality Saturation](https://arxiv.org/abs/2004.03082)** — Willsey 等，POPL（2021）
  - **讀哪裡**：Section 4 的 e-class analysis 與 Section 5 的實作；Section 6 的案例可挑一個讀。Section 3 已在上一章讀過。
  - **前提知識**：本章的 `make`／`merge`／`modify`。
- **[Equality Saturation: A New Approach to Optimization](https://arxiv.org/abs/1012.1802)** — Tate、Stepp、Tatlock、Lerner（POPL 2009；連結為期刊版）
  - **讀哪裡**：前段的動機與例子，看它如何把迴圈放進 e-graph。
  - **前提知識**：SSA 與迴圈不變量。
- **[Better Together: Unifying Datalog and Equality Saturation](https://arxiv.org/abs/2304.04332)** — Zhang 等，PLDI（2023）
  - **讀哪裡**：前段用例子說明 Datalog 與 e-graph 各缺什麼。
  - **前提知識**：聽過 Datalog 的規則寫法。

### 技術文章

- **[The acyclic e-graph: Cranelift's mid-end optimizer](https://cfallin.org/blog/2026/04/09/aegraph/)** — Chris Fallin（2026）
  - **讀哪裡**：「Evaluation」與「Discussion」一定要讀，本章引用的數字都在那裡。
  - **為什麼值得讀**：作者公開檢討自己的設計，誠實得少見。前提是讀完本章。
- **[The E-graph extraction problem is NP-complete](https://effect.systems/blog/egraph-extraction.html)** — Yihong Zhang（2023）
  - **讀哪裡**：整篇，很短。附有集合覆蓋歸約的圖。
  - **前提知識**：知道歸約（reduction）是什麼。
- **[egglog tutorial](https://egraphs-good.github.io/egglog-tutorial/01-basics.html)** — egglog 團隊
  - **讀哪裡**：第 1 章基本語法、第 4 章排程、第 5 章成本與取出。
  - **前提知識**：會讀 S-expression。

e-graph 能找到的東西，被規則集框死。如果連規則都不想寫，只給「要算什麼」，能不能直接搜尋出最好的程式？

→ [Ch 26 Superoptimization：STOKE 與 Souper](./26-superoptimization.md)
