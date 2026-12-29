# Ch 31 — Sea of Nodes 與 CFG 式 IR

> **目標**：能讀懂 Sea of Nodes 圖上的三種邊，親手把一張沒有順序的圖排回 basic block，並且能說明 V8 為什麼用了它十年之後決定換回 CFG 式 IR。

> **環境**：Node 26.15.1（V8 14.6.202.34）、Python 3.10。圖形輸出的 phase 名稱與格式屬於 V8 內部細節，換版本可能不同。

## 為什麼需要這個？

[Ch 4](./04-cfg-dominance-ssa.md) 的 SSA 已經把「值從哪來」講清楚了，但指令仍然**住在某個 basic block 裡，而且有前後順序**。看這段：

```
entry:
  t1 = a * 2
  t2 = b * 2
  br c, L1, L2
```

`t1` 與 `t2` 誰先算都一樣，也可以延後到真正用到的分支再算。IR 卻寫死了一個順序。這個順序不是程式的要求，是文字排列的副產品，但每個最佳化都得面對它：

- GVN 找到兩個相同的運算在不同 block，還要問「保留哪一個？位置支配另一個嗎？」
- 迴圈不變量外提是一個獨立的 pass，工作內容就是把指令搬到別的 block。
- 每次搬動都要維護「定義支配使用」。

1995 年，Cliff Click 提出另一個方向：**純運算根本不要指定位置**。它只記自己需要哪些輸入，浮在圖裡；等最佳化全部做完，再由一個演算法統一決定放哪裡。這種 IR 叫 **Sea of Nodes（SoN）**。同一年他發表的論文把這兩件事分成 Global Value Numbering 與 Global Code Motion：前者完全不管位置，後者只管位置。

HotSpot 的 C2 用了這套設計，V8 的 Turbofan 也採用它的變體。Turbofan 取代的是 Crankshaft（2013 年時 V8 唯一的最佳化編譯器），後者是 CFG 式 IR。所以 V8 的歷史是繞了一圈：CFG → SoN → CFG。這章要弄清楚兩次轉向的理由。

## 先建立直覺

想像廚房接到一張訂單。

- **CFG 式 IR** 像逐步食譜：先切洋蔥，再燒水，再打蛋。照著做一定對，但看不出哪些步驟可以對調。
- **Sea of Nodes** 像相依關係圖：炒蛋需要蛋液與熱鍋，熱鍋需要點火。切洋蔥和燒水之間沒有線，誰先都行。

相依圖保留了自由度，代價是**它不能直接執行**。最後仍然得有人把它排成一二三四。

```
     CFG 式 SSA                          Sea of Nodes
 ┌─ entry ──────────┐             Start ──▶ If ──▶ True ──▶ Region ──▶ Return
 │ t1 = mul a, b    │               │                          ▲          ▲
 │ br c, L1, L2     │               └────────── False ─────────┘          │
 └──┬───────────┬───┘                                                     │
 ┌─ L1 ──────┐  │                   a ─┐                                  │
 │ t2=add t1,1│  │                      ├─▶ Mul ─▶ Add ─▶ Phi ─────────────┘
 └──┬────────┘  │                   b ─┘                 ▲
 ┌─ L2 ─────────▼┐                                       └── 值
 │ phi, ret      │                  Mul 不屬於任何 block，它只有輸入
 └───────────────┘
```

食譜比喻的限制：廚房的步驟都是必要的，SoN 圖上卻可能有「只有某條路徑才需要」的運算。決定要不要提早做它，是排程時最微妙的部分。

## 三種邊

SoN 裡節點之間的邊依用途分成三類。前兩類是 Click 的原始設計就有的概念，V8 把第三類獨立成一種邊：

| 邊 | 意義 | 沒有它會怎樣 |
|---|---|---|
| **value** | A 用到 B 算出的值 | 沒有輸入，無法計算 |
| **control** | A 只在 B 成立的路徑上才能執行 | 分支、迴圈、返回會失去意義 |
| **effect** | A 必須在 B 的副作用之後 | 記憶體讀寫順序會亂 |

為什麼需要 effect 邊？考慮：

```js
arr[0] = 42;
let x = arr[a];     // a 可能是 0
```

讀取不使用寫入的「值」，兩者之間沒有 value 邊。只靠 value 邊，排程器可以把讀取放到寫入之前，得到錯的 `x`。effect 邊把所有會碰到外部狀態的操作串成一條鏈，保住它們的順序。分支會讓鏈分岔，匯合處用 **EffectPhi** 接回來，和 Phi 接回值是同一個道理。

三類邊寫清楚後，一個節點能不能移動就變成圖上的性質：

- 只有 value 輸入：**純節點**，自由漂浮。
- 有 effect 或 control 輸入：被固定在鏈上，不能漂過前後鄰居。

請記住這句話，後面 V8 的困擾全都從它來。

## 看真的圖

```js
function f(o, x, c) {
  const k = x * 3;          // 純計算
  if (c) o.v = k;           // 有副作用
  return o.v + k;
}
%PrepareFunctionForOptimization(f);
f({ v: 1 }, 2, true); f({ v: 1 }, 2, false);
%OptimizeFunctionOnNextCall(f);
console.log(f({ v: 1 }, 2, true));
```

`--trace-turbo` 會把每個階段的圖寫成 JSON，通常用 V8 的 Turbolizer 網頁工具看。這裡寫一個小腳本直接印文字：

```python
# python3 dump.py turbo/turbo-f-0.json <階段名>
import json, sys
doc = json.load(open(sys.argv[1]))
phase = next(p for p in doc["phases"] if p["name"] == sys.argv[2])
if phase["type"] == "schedule":
    print(phase["data"]); sys.exit()
g = phase["data"]
if phase["type"] == "graph":
    ins = {n["id"]: {"value": [], "effect": [], "control": [], "frame-state": [], "context": []} for n in g["nodes"]}
    for e in g["edges"]:
        ins[e["target"]].setdefault(e["type"], []).append(e["source"])
    for n in sorted(g["nodes"], key=lambda n: n["id"]):
        i = ins[n["id"]]
        print(f'{n["id"]:>3} {n["label"][:44]:<45} v={i["value"]} e={i["effect"]} c={i["control"]}'
              + (f'  : {n["type"]}' if n.get("type") else ""))
else:
    blocks = {b["id"]: b for b in g["blocks"]}
    cur = None
    for n in g["nodes"]:
        if n["block_id"] != cur:
            cur = n["block_id"]; b = blocks[cur]
            print(f'B{cur} ({b["type"]}) <- {["B%d" % p for p in b["predecessors"]]}')
        src = [e["source"] for e in g["edges"] if e["target"] == n["id"]]
        print(f'  {n["id"]:>3} {n["title"][:60]:<61} {src}')
```

```console
$ mkdir turbo
$ node --allow-natives-syntax --trace-turbo --trace-turbo-filter=f --trace-turbo-path=turbo son.js
$ python3 dump.py turbo/turbo-f-0.json V8.TFTypedLowering
 10 JSStackCheck[JSFunctionEntry]                 v=[] e=[0] c=[0]
 16 Checkpoint                                    v=[] e=[10] c=[10]
 18 NumberConstant[3]                             v=[] e=[] c=[]  : Range(3, 3)
 19 SpeculativeNumberMultiply[SignedSmall]        v=[3, 18] e=[16] c=[10]  : Number
 20 ToBoolean                                     v=[4] e=[] c=[]  : Boolean
 21 Branch[Unspecified, None]                     v=[20] e=[] c=[10]
 22 IfFalse                                       v=[] e=[] c=[21]
 23 Merge                                         v=[] e=[] c=[22, 24]
 24 IfTrue                                        v=[] e=[] c=[21]
 28 EffectPhi                                     v=[] e=[19, 45] c=[23]
 29 Checkpoint                                    v=[] e=[28] c=[23]
 36 SpeculativeSmallIntegerAdd[SignedSmall]       v=[47, 19] e=[47] c=[23]  : Range(-9007199254740991, 9007199254740991)
 38 Return                                        v=[37, 36] e=[36] c=[23]
 43 CheckMaps[None, ...]                          v=[2] e=[19] c=[24]
 44 CheckSmi[...]                                 v=[19] e=[43] c=[24]  : Signed32
 45 StoreField[+24]                               v=[2, 44] e=[44] c=[24]
 46 CheckMaps[None, ...]                          v=[2] e=[29] c=[23]
 47 LoadField[+24]                                v=[2] e=[46] c=[23]  : Signed32
...
```

（已刪去參數、常數與 FrameState 相關節點。`v`、`e`、`c` 是三種輸入的節點編號。）

沿著 `e=` 走，會得到這條鏈：

```
0 ─▶ 10 StackCheck ─▶ 16 Checkpoint ─▶ 19 Multiply ─┬─▶ 43 CheckMaps ─▶ 44 CheckSmi ─▶ 45 Store ─┐
                                                    └────────────────────────────────────────────┴▶ 28 EffectPhi
   28 ─▶ 29 Checkpoint ─▶ 46 CheckMaps ─▶ 47 LoadField ─▶ 36 Add ─▶ 38 Return
```

**`x * 3` 也在 effect 鏈上。** 在 C 裡它是純運算，在投機的 JavaScript 裡它帶著 guard：`x` 不是小整數就 deopt。deopt 依賴前一個 Checkpoint 的狀態（[Ch 30](./30-speculation-deopt.md)），所以它不能漂走。數一數，整張圖真正自由的只剩常數、參數與 `ToBoolean`。

圖的控制邊也照原樣映出 CFG：`Branch` 分成 `IfTrue`、`IfFalse`，再由 `Merge` 接回。

## 底層機制：把海排回陸地

機器碼是線性的，所以 SoN 一定需要**排程（scheduling）**這一步。Click 的 Global Code Motion 分三步：

1. **排早（schedule early）**：每個純節點最早能放在哪？所有輸入都算好的、支配樹上最深的那個 block。
2. **排晚（schedule late）**：最晚能放在哪？所有使用者的最低共同祖先（支配樹上的 LCA）。Phi 的使用點算在**對應的前驅 block**，不是 Phi 所在的 block。
3. **在兩者之間挑**：從最晚的位置沿支配樹往上走到最早的位置，選**迴圈深度最淺**的；同樣淺就選較晚的。

```
        early ●  Start（迴圈深度 0）   ← 迴圈不變量會停在這裡
              │
              ●  Loop （深度 1）
              │
              ●  body （深度 1）
              │
        late  ●  then （深度 1）      ← 只在這條路徑使用的值會停在這裡
```

這一步同時完成了兩個傳統 pass 的工作：往上移出迴圈就是 LICM，往下沉到分支裡就是 code sinking。GVN 與死碼消除在排程之前就由圖本身完成了。

### 自己做一個

被編譯的程式是：

```c
s = 0;
for (i = 0; i < n; i = i + 1) {
  t = a * b;                      // 結果沒人用
  if (i & c) s = s + (a * b + 7); // 又算一次 a * b
}
return s;
```

先看建圖的核心。純節點以「運算 + 輸入」當鍵查表，所以**重複的運算從一開始就建不出來**：

```python
def pure(self, op, *ins, val=None):           # 沒有控制輸入，同運算同輸入就是同一個節點
    key = (op, tuple(i.id for i in ins), val)
    if key not in self.table: self.table[key] = self.add(op, *ins, val=val)
    return self.table[key]
```

在 CFG 式 IR 做同樣的事要先確認支配關係。這裡完全不必，因為節點還沒有位置。

決定位置的部分在 `schedule` 裡：`sched_early` 算最早的位置，`place` 先對所有使用者取 LCA 得到最晚的位置，再沿支配樹往上挑。

<details>
<summary>完整程式 son.py（建圖、支配樹、排程、執行驗證）</summary>

```python
# son.py：迷你 Sea of Nodes：建圖時 GVN，再用 Click 的 early/late 排程放回 CFG
import itertools, operator

PINNED = {"Start", "Region", "Loop", "If", "True", "False", "Phi", "Return"}
OPS = {"Add": operator.add, "Mul": operator.mul, "Lt": operator.lt, "And": operator.and_}

class Node:
    ids = itertools.count()
    def __init__(self, op, ins, ctrl=None, val=None):
        self.id, self.op, self.ins, self.ctrl, self.val = next(Node.ids), op, ins, ctrl, val
        self.block = None
    def __repr__(self): return f"%{self.id}"

class Graph:
    def __init__(self): self.nodes, self.table = [], {}
    def add(self, op, *ins, ctrl=None, val=None):
        n = Node(op, list(ins), ctrl, val)
        self.nodes.append(n)
        return n
    def pure(self, op, *ins, val=None):           # 沒有控制輸入，同運算同輸入就是同一個節點
        key = (op, tuple(i.id for i in ins), val)
        if key not in self.table: self.table[key] = self.add(op, *ins, val=val)
        return self.table[key]

def build():
    """s=0; for(i=0;i<n;i=i+1){ t=a*b; if(i&c) s = s + (a*b + 7); }  return s;"""
    g = Graph()
    start = g.add("Start")
    a, b, c, n = (g.pure("Param", val=v) for v in "abcn")
    zero, one, seven = (g.pure("Const", val=v) for v in (0, 1, 7))
    loop = g.add("Loop", ctrl=[start])            # 回邊稍後補
    i = g.add("Phi", zero, ctrl=loop)
    s = g.add("Phi", zero, ctrl=loop)
    head = g.add("If", g.pure("Lt", i, n), ctrl=loop)
    body, exit_ = g.add("True", ctrl=head), g.add("False", ctrl=head)
    t = g.pure("Mul", a, b)                       # 迴圈內第一個 a*b，結果沒人用
    cond = g.add("If", g.pure("And", i, c), ctrl=body)
    yes, no = g.add("True", ctrl=cond), g.add("False", ctrl=cond)
    t2 = g.pure("Mul", a, b)                      # 第二個 a*b
    print("兩個 a*b 是同一個節點：", t is t2)
    s2 = g.pure("Add", s, g.pure("Add", t2, seven))
    merge = g.add("Region", ctrl=[yes, no])
    s3 = g.add("Phi", s2, s, ctrl=merge)
    i2 = g.pure("Add", i, one)
    loop.ctrl.append(merge); i.ins.append(i2); s.ins.append(s3)
    return g, g.add("Return", s, ctrl=exit_)

# ---- 控制骨架：每個控制節點當成一個 block ----
BLOCK_HEADS = {"Start", "Loop", "Region", "True", "False"}

def head_of(c):                                   # 控制節點屬於哪個 block
    while c.op not in BLOCK_HEADS: c = c.ctrl
    return c

class CFG:
    def __init__(self, g, ret):
        self.blocks = [n for n in g.nodes if n.op in BLOCK_HEADS]
        self.idom = {self.blocks[0]: None}
        for b in self.blocks[1:]:                 # 結構化程式：依建立順序就能算 idom
            preds = b.ctrl if isinstance(b.ctrl, list) else [b.ctrl]
            preds = [head_of(p) for p in preds]
            d = preds[0]
            for p in preds[1:]:
                if p in self.idom: d = self.lca(d, p)   # 回邊的來源還沒處理，跳過
            self.idom[b] = d
        self.loop_depth = {}
        for b in self.blocks:
            up = self.idom[b]
            self.loop_depth[b] = (b.op == "Loop") + (self.loop_depth[up] if up else 0)
        for b in self.blocks:                     # 迴圈出口不算在迴圈裡
            if b.op == "False" and b.ctrl.ctrl.op == "Loop":
                self.loop_depth[b] -= 1
    def depth(self, b):
        d = 0
        while self.idom[b]: b, d = self.idom[b], d + 1
        return d
    def lca(self, a, b):
        while a is not b:
            if self.depth(a) >= self.depth(b): a = self.idom[a]
            else: b = self.idom[b]
        return a

def schedule(g, cfg, ret, policy):
    early, uses = {}, {}
    # 從 Return 與控制節點走得到的才是活的，其餘自然消失（DCE）
    live, work = set(), [ret] + [n for n in g.nodes if n.op == "If"]
    while work:
        n = work.pop()
        if n in live: continue
        live.add(n)
        work += n.ins
        for i, x in enumerate(n.ins): uses.setdefault(x, []).append((n, i))
    def sched_early(n):                           # 所有輸入都算好的最淺 block
        if n in early: return early[n]
        if n.op in PINNED: early[n] = head_of(n.ctrl); return early[n]
        best = cfg.blocks[0]
        for x in n.ins:
            e = sched_early(x)
            if cfg.depth(e) > cfg.depth(best): best = e
        early[n] = best
        return best
    def use_block(user, i):                       # Phi 的使用點在對應的前驅 block
        if user.op == "Phi":
            preds = user.ctrl.ctrl
            return head_of(preds[i])
        return place(user)
    def place(n):
        if n.block: return n.block
        if n.op in PINNED: n.block = head_of(n.ctrl); return n.block
        late = None
        for u, i in uses[n]:
            b = use_block(u, i)
            late = b if late is None else cfg.lca(late, b)
        lo = sched_early(n)
        best = b = lo if policy == "early" else late
        while policy == "click" and b is not lo:  # 沿支配樹往上，挑迴圈最淺的
            b = cfg.idom[b]
            if cfg.loop_depth[b] < cfg.loop_depth[best]: best = b
        n.block = best
        return best
    for n in g.nodes: n.block = None
    for n in live: place(n)
    return live

def run(g, cfg, ret, live, env):
    """照排好的 block 執行，回傳 (結果, 各純運算執行次數)。"""
    val, count = {}, {}
    order = {b: [] for b in cfg.blocks}
    for b in cfg.blocks:
        todo = [n for n in live if n.block is b and n.op not in PINNED]
        done = set()
        while todo:                               # block 內拓撲排序
            n = min((n for n in todo if not any(x in todo for x in n.ins)), key=lambda n: n.id)
            todo.remove(n); order[b].append(n)
    b, prev = cfg.blocks[0], None
    succ = {}
    for x in cfg.blocks[1:]:
        for p in (x.ctrl if isinstance(x.ctrl, list) else [x.ctrl]):
            if p.op != "If": succ[head_of(p)] = x
    ifs = {head_of(n.ctrl): n for n in g.nodes if n.op == "If"}
    arms = {(n.ctrl, n.op): n for n in cfg.blocks if n.op in ("True", "False")}
    while True:
        if b.op in ("Loop", "Region"):
            k = [head_of(p) for p in b.ctrl].index(prev)
            phis = [n for n in live if n.op == "Phi" and n.ctrl is b]
            new = {p: val[p.ins[k]] for p in phis}   # 同時讀完再同時寫
            val.update(new)
        for n in order[b]:
            if n.op == "Param": val[n] = env[n.val]
            elif n.op == "Const": val[n] = n.val
            else:
                val[n] = OPS[n.op](*(val[x] for x in n.ins))
                count[n] = count.get(n, 0) + 1
        if head_of(ret.ctrl) is b: return val[ret.ins[0]], count
        prev = b
        b = arms[ifs[b], "True" if val[ifs[b].ins[0]] else "False"] if b in ifs else succ[b]

def reference(a, b, c, n):
    s = 0
    for i in range(n):
        if i & c: s += a * b + 7
    return s

if __name__ == "__main__":
    g, ret = build()
    cfg = CFG(g, ret)
    name = {b: f"B{k}({b.op})" for k, b in enumerate(cfg.blocks)}
    for policy in ("early", "late", "click"):
        live = schedule(g, cfg, ret, policy)
        print(f"\n== {policy}")
        for b in cfg.blocks:
            ns = [f"{n}={n.op}({', '.join(map(str, n.ins)) or n.val})"
                  for n in g.nodes if n in live and n.block is b and n.op not in PINNED]
            print(f"  {name[b]:<11} 迴圈深度 {cfg.loop_depth[b]}  {'; '.join(ns)}")
        for c in (1, 0):
            env = dict(a=3, b=5, c=c, n=100)
            got, count = run(g, cfg, ret, live, env)
            assert got == reference(**env)
            pretty = {f"{n}{n.op}": k for n, k in sorted(count.items(), key=lambda kv: kv[0].id)}
            print(f"  c={c}: 結果 {got}，總運算 {sum(count.values())}，{pretty}")
```

</details>

程式會用三種策略排程，**真的執行排好的結果**，與直接寫的 Python 版本比對，並統計每個運算跑了幾次。輸入是 `a=3, b=5, n=100`；`c=1` 時一半的圈數進入 `if`，`c=0` 時從不進入：

```console
$ python3 son.py
兩個 a*b 是同一個節點： True

== early
  B0(Start)   迴圈深度 0  ...; %15=Mul(%1, %2); %20=Add(%15, %7)
  B1(Loop)    迴圈深度 1  %11=Lt(%9, %4); %16=And(%9, %3); %21=Add(%10, %20); %24=Add(%9, %6)
  ...
  c=1: 結果 1100，總運算 406，{'%11Lt': 101, '%15Mul': 1, '%16And': 101, '%20Add': 1, '%21Add': 101, '%24Add': 101}
  c=0: 結果 0，總運算 406，{'%11Lt': 101, '%15Mul': 1, '%16And': 101, '%20Add': 1, '%21Add': 101, '%24Add': 101}

== late
  B0(Start)   迴圈深度 0  %5=Const(0)
  B1(Loop)    迴圈深度 1  %4=Param(n); %11=Lt(%9, %4)
  B2(True)    迴圈深度 1  %3=Param(c); %16=And(%9, %3)
  B4(True)    迴圈深度 1  ...; %15=Mul(%1, %2); %20=Add(%15, %7); %21=Add(%10, %20)
  B6(Region)  迴圈深度 1  %6=Const(1); %24=Add(%9, %6)
  c=1: 結果 1100，總運算 451，{'%11Lt': 101, '%15Mul': 50, '%16And': 100, '%20Add': 50, '%21Add': 50, '%24Add': 100}
  c=0: 結果 0，總運算 301，{'%11Lt': 101, '%16And': 100, '%24Add': 100}

== click
  B0(Start)   迴圈深度 0  ...; %15=Mul(%1, %2); %20=Add(%15, %7)
  B1(Loop)    迴圈深度 1  %11=Lt(%9, %4)
  B2(True)    迴圈深度 1  %16=And(%9, %3)
  B4(True)    迴圈深度 1  %21=Add(%10, %20)
  B6(Region)  迴圈深度 1  %24=Add(%9, %6)
  c=1: 結果 1100，總運算 353，{'%11Lt': 101, '%15Mul': 1, '%16And': 100, '%20Add': 1, '%21Add': 50, '%24Add': 100}
  c=0: 結果 0，總運算 303，{'%11Lt': 101, '%15Mul': 1, '%16And': 100, '%20Add': 1, '%24Add': 100}
```

三個觀察：

- **early 太急**：`s + ...` 每圈都算，即使那圈不進 `if`。
- **late 太晚**：`a * b` 沉進迴圈裡的分支，算了 50 次。
- **click 兩邊都顧到**：`a * b + 7` 上到迴圈外，`s + ...` 留在分支內。

但看 `c=0`：click 是 303，late 是 301。分支從沒執行過，click 仍在迴圈外白算了乘法與加法。這是**投機執行**，只有在運算不會出錯、也沒有副作用時才能這麼做。把乘法換成除法，`b` 為 0 時就會多出一個原程式沒有的例外，這樣的節點必須帶 control 輸入釘住。「往上移」不是免費的，圖不會替你判斷。

## V8 為什麼離開

2025 年 3 月，V8 的 Darius Mercadier 發表〈Land ahoy: leaving the Sea of Nodes〉，列出十年經驗的結論。歸納成三句話是**太複雜、太受限、編譯太慢**。逐項對照剛才看到的東西：

**自由漂浮的節點太少。** 我們數過：JavaScript 的運算多半會檢查、會 deopt、會碰 heap，因此都在 effect 或 control 鏈上。文章的說法是，SoN 實際上只是「純節點會漂浮的 CFG」。付了整套複雜度，享受到的自由卻很有限。

**effect 鏈與 control 鏈要手工維護。** CFG 式 IR 裡，把一個操作換成「先檢查、再分支、兩邊各做一件事」，順序隱含在 block 裡。SoN 裡每次都要把兩條鏈切開、重接。接錯一條不會立刻壞，某次排程剛好把節點放到不該放的位置才出事。

**控制流相關的型別難以利用。** 文章舉的例子是：

```js
if (x < 42) { y = x + 1; }   // 這裡 x + 1 不可能溢位
```

在 CFG 裡，走到加法時必定處於 `x < 42` 的分支。在 SoN 裡，加法若是漂浮的，**它不在任何分支裡**，「`x < 42`」這個事實無處可掛。[Ch 33](./33-range-analysis-bce.md) 會用 V8 的實際輸出展示這個現象。

**找不到好的走訪順序。** CFG 可以照 reverse post-order 走，走到一個 block 時前驅大多處理過了。SoN 從輸入走還是從使用者走都有節點還沒準備好，只能反覆重訪。他們量到平均每 20 次造訪才有 1 次真的改動節點。

**cache 不友善。** 圖就地修改，新節點散落在記憶體各處。文章的數字是 L1 data cache miss 平均約為新 IR 的 3 倍，某些階段到 7 倍，估計最多佔編譯時間的 5%，作者自己也說這個估計有點粗略。

換掉之後，他們說編譯時間減為一半；其中新的 load elimination 最多快 190 倍，作者同時說明那來自較好的最壞情況複雜度，在大圖上容易出現這種差距。這些都是 V8 團隊在自己的程式碼上的量測，不是 SoN 對 CFG 的普遍定論。

### 新的樣子：Turboshaft

Turboshaft 是 CFG 式 IR：操作依 block 連續存放，順序就是陣列順序，沒有 effect 邊。在本章的 Node 版本，我們可以在同一次編譯裡看到兩者交接。階段清單是：

```console
V8.TFBytecodeGraphBuilder     graph              ← Sea of Nodes
V8.TFInlining                 graph
V8.TFTyper                    graph
V8.TFTypedLowering            graph
V8.TFLoadElimination          graph
V8.TFEscapeAnalysis           graph
V8.TFSimplifiedLowering       graph
...
schedule                      schedule           ← 排程，離開 SoN
V8.TFTurboshaftBuildGraph     turboshaft_graph   ← 之後都是 CFG
V8.TFTurboshaftMachineLowering turboshaft_graph
...
```

同一個函式在 Turboshaft 的開頭：

```console
$ python3 dump.py turbo/turbo-f-0.json V8.TFTurboshaftBuildGraph
B0 (MERGE) <- []
   ...
   12 JSStackCheck                                                  [11, 8]
   13 FrameState                                                    [7, 1, 3, 4, 6, 0, 4]
   16 ConvertJSPrimitiveToUntaggedOrDeopt                           [4, 13]
   18 Constant                                                      []
   19 WordBinopDeoptOnOverflow                                      [16, 18, 13]
   22 TruncateJSPrimitiveToUntagged                                 [6]
   23 Branch                                                        [22]
B1 (BLOCK) <- ['B0']
   25 Goto                                                          []
B2 (BLOCK) <- ['B0']
   26 ObjectIs                                                      [3]
   27 DeoptimizeIf                                                  [26, 13]
   28 CheckMaps                                                     [3, 13]
   31 ConvertUntaggedToJSPrimitive                                  [19]
   32 Store                                                         [3, 31]
   33 Goto                                                          []
B3 (MERGE) <- ['B1', 'B2']
   ...
```

方括號裡只剩 value 輸入。順序看位置，控制流看 block，讀起來就是一般的 SSA。每個可能 deopt 的操作直接引用它的 `FrameState`（例如 `13`），不用沿 effect 鏈往回找 Checkpoint。

### 現況

依文章發表時的說法，Turbofan 的 JavaScript 後端與整條 WebAssembly 管線都已使用 Turboshaft，剩下的 SoN 是 JavaScript 前端與 builtin 管線，前端由 Maglev 接手。Maglev 從一開始就是 CFG 式 IR。我們在 Node 26.15.1 看到的正是這個過渡狀態：預設前半段仍是 SoN。加上 `--turbolev` 則改用 Maglev 的圖接 Turboshaft。V8 主幹在 2026-12-15 把這個組合設為預設（見 [Ch 28](./28-jit-tiered-compilation.md) 的現況小節）。

## 對比與取捨

| | CFG 式 SSA（LLVM、Maglev、Turboshaft） | Sea of Nodes（HotSpot C2、舊 Turbofan） |
|---|---|---|
| 純運算的位置 | 固定在某個 block | 不指定，最後才決定 |
| GVN、死碼消除 | 要考慮支配關係 | 建圖時順便完成 |
| LICM、sinking | 獨立的 pass | 由排程統一處理 |
| 與路徑有關的事實 | 自然：走到這個 block 就成立 | 漂浮節點沒有所在路徑，得另外釘住 |
| 插入新的控制流 | 切開 block 即可 | 要重接 control 與 effect |
| 除錯 | 可以從上往下讀 | 需要圖形工具，離原始碼與機器碼都遠 |
| 適合的程式 | 副作用與檢查多 | 純運算多、型別已知 |

最後一列很重要：**「V8 放棄了」不等於「SoN 是錯的」。** HotSpot C2 至今仍以它為核心。Java 有靜態型別，整數加法不會 deopt，純節點的比例比 JavaScript 高。Graal 走中間路線：圖上分成固定節點與漂浮節點，固定的部分保留順序。

兩種選擇也沒有誰能做、誰不能做的差別。同一個最佳化在兩邊都寫得出來，差在**哪些事要花力氣**。

## 踩雷集錦

1. **「SoN 沒有控制流圖」**：有。控制節點與控制邊構成的骨架就是 CFG，少掉的是純運算對 block 的歸屬。
2. **「SoN 沒有順序，所以可以自動平行化」**：effect 鏈就是順序。漂浮的自由只屬於純節點。
3. **「排早一定比較好，早算早有」**：會延長值的存活時間、增加暫存器壓力，也會在不需要的路徑上白算。
4. **「Phi 的使用點在 Phi 所在的 block」**：在對應的前驅。弄錯會把只有一條邊需要的運算提到匯合點之前的共同祖先，或違反支配關係。
5. **「排程找到的位置在語意上一定安全」**：對可能陷入（trap）或 deopt 的運算不成立。它們要有 control 或 effect 輸入。
6. **「圖上沒有邊，就代表兩者互不影響」**：只有在 IR 的建構者把所有相依都畫出來時才成立。漏畫一條 effect 邊，就是一個 miscompile。

## 進階：再往深一層

- **多條 effect 鏈**：把不同別名類別的記憶體分到不同鏈上，互不干擾的讀寫就能重排。C2 以記憶體切片做到這件事。V8 的文章說單一鏈已經很容易出錯，所以沒有嘗試。
- **e-graph 是更極端的版本**：SoN 不決定「放哪裡」，[Ch 24](./24-egraph.md) 的 e-graph 連「選哪個等價寫法」也不決定，兩者都在最後用一個 extraction 或 scheduling 步驟收尾。延後決定可以換來自由，但最後那一步會變難，道理相同。
- **anti-dependence**：把讀取也做成漂浮節點時，它依賴某個記憶體版本，卻沒有任何邊阻止排程器把它放到**下一次寫入之後**。C2 的排程要額外處理這種反相依。V8 讓讀取也推進 effect 鏈，避開了問題，也放棄了自由度。

## 動手練習

1. 在 `son.py` 的迴圈裡加入 `u = a * b * i`，並在 `if` 裡使用它。先預測 click 策略把兩個乘法放在哪個 block。

<details>
<summary>核對方向</summary>

`a * b` 不依賴 `i`，最早可到 Start，會被移到迴圈外。乘上 `i` 的那個最早只能在 Loop，範圍內迴圈深度都是 1，沒有更淺的選擇，所以留在最晚的位置，也就是 `if` 內。注意結合順序：寫成 `a * (b * i)` 就兩個都留在迴圈裡，SoN 不會自動替你重新結合。

</details>

2. 把 `use_block` 對 Phi 的特殊處理拿掉，直接回傳 `place(user)`，執行 `son.py`。`early` 沒事，`late` 會以 `KeyError` 中斷，因為 Phi 的初值被排進迴圈頭，第一次進入時還沒算。說明為什麼 `early` 不受影響。
3. 對 `son.js` 改成 `const k = x | 0;`，重新輸出圖，看 `k` 還在不在 effect 鏈上。再把參數改成一律傳小整數與偶爾傳字串各做一次。

## 本章重點整理

- SoN 讓純節點沒有位置，GVN 與死碼消除因此變得直接；代價是必須排程，且一切順序要靠 effect 與 control 邊明講。
- Click 的排程在「最早」與「最晚」之間挑迴圈最淺的位置，一次完成 LICM 與 sinking。
- JavaScript 的操作大多帶檢查或副作用，漂浮的節點很少，V8 因此回到 CFG 式的 Maglev 與 Turboshaft。
- IR 的好壞取決於它要表達的語言，以及編譯器最常做的事。

## 自我檢核

- [ ] 給你一段有讀寫與分支的程式，能畫出三種邊
- [ ] 不看程式碼，說明 early 與 late 各自怎麼算，以及為什麼要看迴圈深度
- [ ] 有人說「SoN 比較先進，V8 是退步」，你會怎麼回應？
- [ ] 能解釋為什麼漂浮節點難以利用 `if (x < 42)` 這種資訊
- [ ] 如果要替一個純函數語言設計 IR，你會選哪一種？理由是什麼？

## 延伸閱讀

### 論文

- **[Global Code Motion / Global Value Numbering](https://bernsteinbear.com/assets/img/click-gvn.pdf)** — Cliff Click，PLDI（1995）
  - **讀哪裡**：排早、排晚與挑選位置的虛擬碼，對照本章的 `son.py`
  - **能學到什麼**：本章演算法的原始版本。需要支配樹的概念
- **[A Simple Graph-Based Intermediate Representation](https://www.oracle.com/technetwork/java/javase/tech/c2-ir95-150110.pdf)** — Click、Paleczny，ACM SIGPLAN Workshop on Intermediate Representations（1995）
  - **讀哪裡**：第 2、3 節的 IR 與執行模型
  - **能學到什麼**：控制與資料用同一種節點表示的理由。讀完本章即可
- **[The Java HotSpot Server Compiler](https://www.usenix.org/legacy/events/jvm01/full_papers/paleczny/paleczny.pdf)** — Paleczny、Vick、Click，JVM '01（2001）
  - **讀哪裡**：描述編譯階段的部分
  - **能學到什麼**：SoN 在正式產品裡的完整管線。細節屬於當年的版本

### 技術文章與實作

- **[Land ahoy: leaving the Sea of Nodes](https://v8.dev/blog/leaving-the-sea-of-nodes)** — Darius Mercadier，V8 Blog（2025）
  - **讀哪裡**：整篇，特別是「Too many nodes are on the effect chain」與「Control-flow dependent typing is limited」
  - **能學到什麼**：本章 V8 段落的來源，圖例比這裡多。讀完本章就能看懂
- **[SeaOfNodes/Simple](https://github.com/SeaOfNodes/Simple)** — Cliff Click 等
  - **讀哪裡**：照章節順序，每章是一個可執行的 Java 編譯器；講記憶體與排程的章節和本章最相關
  - **能學到什麼**：支持者怎麼用 SoN 解決這些問題。與上一篇對照閱讀，結論由你自己下

IR 只是舞台。下一章看一個在這個舞台上收益很大的最佳化：把物件整個變不見。

→ [Ch 32 逃逸分析與 scalar replacement](./32-escape-analysis.md)
