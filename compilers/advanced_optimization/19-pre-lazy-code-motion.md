# Ch 19 — 部分冗餘消除（PRE）與 Lazy Code Motion

> **目標**：看懂「只在某些路徑上重複」的計算怎麼被消掉，能手推 Lazy Code Motion 的四個資料流分析，並能預測 LLVM 的 GVN 什麼時候會做、什麼時候會放棄。

> **環境**：LLVM 23.1.8、GCC 11、Python 3.10，WSL2 Ubuntu 22.04（x86-64）。開始前先 `source ~/advopt/env.sh`。

## 為什麼需要這個？

[Ch 6 — 純量最佳化](./06-scalar-optimizations.md) 的 GVN 能刪掉重複計算，但它有一個條件：先前那次計算必須在**每一條**路徑上都做過。看這段程式：

```c
int g(int);

int diamond(int a, int b, int c) {
    int x = 0;
    if (c)
        x = g(a * b);
    return x + a * b;
}
```

`c` 不為 0 時，`a * b` 算了兩次；`c` 為 0 時只算一次。最後那個 `a * b` 不能刪，因為 `c` 為 0 的路徑還沒有人算過它。

這叫**部分冗餘（partial redundancy）**：一個運算式在某些路徑上重複，在其他路徑上不重複。相對地，每條路徑上都重複的叫**完全冗餘（full redundancy）**，那是 GVN 本來就能處理的。

早期編譯器把相關問題拆開處理：公共子運算式消除（CSE）管完全冗餘，迴圈不變式外提（LICM）管迴圈。1979 年 Morel 與 Renvoise 在 CACM 提出一個統一的看法：迴圈不變式也是部分冗餘。第二圈以後的計算是重複的，第一圈不是。一套分析就能同時處理兩者，這就是**部分冗餘消除（Partial Redundancy Elimination，PRE）**。

他們的方法有兩個問題。第一，資料流方程式是雙向的，資訊要同時往前和往後傳，難懂也難求解。第二，它會把計算搬得比需要的更早，暫存器因此被佔用更久。1992 年 Knoop、Rüthing 與 Steffen 的 **Lazy Code Motion（LCM）** 把它拆成一串單向分析，並且保證計算「能多晚就多晚」。

## 先建立直覺

把「刪掉」換成「補上」來想。右邊缺一次計算，我們就在右邊補一次；補完之後，匯合點的計算變成完全冗餘，可以刪掉。

```
        改寫前                          改寫後

     ┌─ entry ─┐                     ┌─ entry ─┐
     ▼         ▼                     ▼         ▼
  t=a*b     （沒算）              t=a*b     t=a*b   ← 補在這裡
  x=g(t)      │                   x=g(t)      │
     └────┬────┘                     └────┬────┘
          ▼                               ▼
     y = a*b                           y = t        ← 變成完全冗餘，刪掉

   左路徑 2 次，右路徑 1 次         左路徑 1 次，右路徑 1 次
```

右路徑的次數沒有增加，左路徑少一次。這就是 PRE 的承諾：**沒有任何一條路徑會變得更慢，至少有一條變快**。這裡的「慢」只算運算次數，暫存器壓力另計，後面會回來談。

補的位置有三個要求，後面的四個分析都在回答它們：

| 要求 | 違反了會怎樣 |
|---|---|
| **安全**：補的那一點，往後每條路徑都一定會用到這個值 | 某條路徑多算一次；若是除法還可能多出一次除以零 |
| **划算**：補完之後，原來的計算真的能刪 | 白忙一場 |
| **夠晚**：在前兩項成立下盡量往後 | 值太早算好，佔著暫存器等人用 |

> 本章會大量用到前向／後向分析、交集與聯集的匯合運算。不熟的話先回看 [Ch 5 — 資料流分析](./05-dataflow-analysis.md)。

## 關鍵邊：有時候沒有地方可以補

「補在右邊」假設右邊有一個專屬的區塊。看另一個形狀：

```
     entry
     ┌──┴──┐
     ▼     ▼
     L     P ──────┐
  x=a+b    │       │
     │     │       ▼
     └──┬──┘       Q   （這裡不用 a+b）
        ▼
        J
     y=a+b
```

要讓 J 的 `a+b` 變成完全冗餘，得在從 P 過來的路上補一次。

- 補在 J 的開頭？那和原來一樣，左路徑仍然算兩次。
- 補在 P 的結尾？走到 Q 的路徑白算一次，違反「安全」。

正確的位置是 P→J 這條**邊**上。P 有兩個後繼，J 有兩個前驅，這種邊叫**關鍵邊（critical edge）**：它的起點有多個後繼，終點有多個前驅，因此兩端都沒有「只屬於這條邊」的區塊。解法是在邊上插一個空區塊，稱為**分割關鍵邊（critical edge splitting）**。

Lazy Code Motion 的教科書版本更乾脆：凡是進入「有多個前驅的區塊」的邊，全部先插一個空區塊。沒用到的空區塊之後會被 CFG 簡化清掉。

## Lazy Code Motion 的四個分析

LCM 有幾種等價的寫法。1992 年的原始論文以節點為單位；隔年 Drechsler 與 Stadel 發表了以邊為單位的變形，《Engineering a Compiler》採用的就是那一版。我們用《Compilers: Principles, Techniques, and Tools》（俗稱龍書，第二版 9.5 節）的四趟版本，因為每一趟都對應一個直白的問題。

約定：每個區塊最多一條敘述。`use[B]` 是 B 計算的運算式，`kill[B]` 是 B 改掉了某個運算元、因此失效的運算式。

**第一趟：anticipated（預期，也叫 down-safe）** — 從這一點往後，每條路徑都會在運算元被改掉之前算到它嗎？後向分析，匯合用交集。

```
OUT[B] = ∩ IN[S]，S 是 B 的後繼          IN[B] = use[B] ∪ (OUT[B] − kill[B])
```

這一趟回答「安全」。只有在 anticipated 的點補計算，才不會有路徑白算。

**第二趟：available（可用）** — 假設我們在每個 anticipated 的點都先算好，走到這裡時值已經在手上了嗎？前向分析，交集。

```
IN[B] = ∩ OUT[P]，P 是 B 的前驅          OUT[B] = (anticipated[B].in ∪ IN[B]) − kill[B]
earliest[B] = anticipated[B].in − available[B].in
```

`earliest` 是最早可以補的位置：安全，而且之前還沒有人算過。只做到這裡就停手，叫 **busy code motion**。它的運算次數已經是最少，但值會活得很久。

**第三趟：postponable（可延後）** — 從 `earliest` 開始往後延，能延到這裡而不錯過任何一次使用嗎？前向分析，交集。

```
IN[B] = ∩ OUT[P]                         OUT[B] = (earliest[B] ∪ IN[B]) − use[B]
latest[B] = (earliest[B] ∪ postponable[B].in)
            ∩ (use[B] ∪ ¬(∩ (earliest[S] ∪ postponable[S].in)))，S 是 B 的後繼
```

`latest` 是延後的終點：這裡還可以放，但要嘛 B 馬上就要用，要嘛有某個後繼已經不能放了。

**第四趟：used（會被用到）** — 補在這裡之後，值還會在**這個區塊以外**被用到嗎？後向分析，這次匯合用聯集，因為只要有一條路徑用到就算。

```
OUT[B] = ∪ IN[S]                         IN[B] = (use[B] ∪ OUT[B]) − latest[B]
```

如果 `latest` 剛好在唯一的使用點，那麼 `t = a+b; x = t` 只多了一次搬移，沒有好處。這一趟把這種**孤立（isolated）**的情況濾掉。

最後的改寫規則：

```
在 B 開頭插入 t = e      若 e ∈ latest[B] ∩ used[B].out
把 B 裡的 e 換成 t       若 e ∈ use[B] ∩ (¬latest[B] ∪ used[B].out)
```

四趟全是單向分析，每一趟都能用位元向量做，和普通的 available expressions 一樣便宜。這正是 LCM 相對於 Morel–Renvoise 雙向方程式的主要貢獻。

## 動手：可以跑的 LCM

下面是完整實作。`solve` 是通用的不動點求解器，四趟分析各呼叫它一次。存成 `lcm.py`：

```python
"""Lazy Code Motion：每個區塊最多一條敘述 (dst, a, op, b)。"""
import random

class CFG:
    def __init__(self, stmts, edges, entry="entry", exit="exit"):
        self.stmt = dict(stmts)              # 區塊名 -> 敘述或 None
        self.edges = list(edges)
        self.entry, self.exit = entry, exit
    def succ(self, b): return [t for s, t in self.edges if s == b]
    def pred(self, b): return [s for s, t in self.edges if t == b]

    def split_join_edges(self):
        """在「進入多前驅區塊」的每條邊上插一個空區塊。"""
        for s, t in [e for e in self.edges if len(self.pred(e[1])) > 1]:
            mid = f"{s}>{t}"
            self.stmt[mid] = None
            i = self.edges.index((s, t))
            self.edges[i:i+1] = [(s, mid), (mid, t)]

def expr(st): return st[1:] if st else None

def solve(g, forward, meet, transfer, universe):
    """通用的不動點求解器；回傳 (進入端, 離開端)，方向以執行順序為準。"""
    first, before = (g.entry, g.pred) if forward else (g.exit, g.succ)
    top = set(universe) if meet == "and" else set()
    IN  = {b: set(top) for b in g.stmt}
    OUT = {b: set(top) for b in g.stmt}
    changed = True
    while changed:
        changed = False
        for b in g.stmt:
            srcs = [OUT[p] for p in before(b)]
            if b == first:      x = set()          # 邊界外沒有任何事實
            elif meet == "and": x = set.intersection(*srcs) if srcs else set(top)
            else:               x = set().union(*srcs)
            y = transfer(b, x)
            if x != IN[b] or y != OUT[b]:
                IN[b], OUT[b], changed = x, y, True
    return (IN, OUT) if forward else (OUT, IN)

def lcm(g):
    g.split_join_edges()
    U = {expr(s) for s in g.stmt.values()} - {None}
    use  = {b: {expr(s)} - {None} for b, s in g.stmt.items()}
    kill = {b: {e for e in U if s and s[0] in (e[0], e[2])}
            for b, s in g.stmt.items()}
    # 1. anticipated（down-safe）：後向，交集
    ant_in, _ = solve(g, False, "and",
        lambda b, out: use[b] | (out - kill[b]), U)
    # 2. available（假設在每個 anticipated 的點都已算過）：前向，交集
    av_in, _ = solve(g, True, "and",
        lambda b, i: (ant_in[b] | i) - kill[b], U)
    earliest = {b: ant_in[b] - av_in[b] for b in g.stmt}
    # 3. postponable：前向，交集
    pp_in, _ = solve(g, True, "and",
        lambda b, i: (earliest[b] | i) - use[b], U)
    cand = {b: earliest[b] | pp_in[b] for b in g.stmt}
    latest = {}
    for b in g.stmt:
        ss = g.succ(b)
        all_succ = set.intersection(*[cand[s] for s in ss]) if ss else set(U)
        latest[b] = cand[b] & (use[b] | (U - all_succ))
    # 4. used：後向，聯集
    _, used_out = solve(g, False, "or",
        lambda b, out: (use[b] | out) - latest[b], U)
    insert  = {b: latest[b] & used_out[b] for b in g.stmt}
    replace = {b: use[b] & ((U - latest[b]) | used_out[b]) for b in g.stmt}
    facts = dict(anticipated=ant_in, available=av_in, earliest=earliest,
                 postponable=pp_in, latest=latest, used_out=used_out)
    return insert, replace, facts

def report(title, g):
    print(f"== {title}")
    insert, replace, f = lcm(g)
    print(f"{'block':<12}{'stmt':<8}" + "".join(f"{k:<13}" for k in f))
    for b, s in g.stmt.items():
        text = s[0] + "=" + "".join(s[1:]) if s else "-"
        print(f"{b:<12}{text:<8}" +
              "".join(f"{','.join(map(''.join, sorted(v[b]))) or '.':<13}" for v in f.values()))
    for b in g.stmt:
        for x in map("".join, sorted(insert[b])):  print(f"  {b}: 開頭插入 t[{x}] = {x}")
        for x in map("".join, sorted(replace[b])): print(f"  {b}: 改成 {g.stmt[b][0]} = t[{x}]")

def run(g, path, insert=None, replace=None):
    """沿 path 執行，回傳 (最後的變數值, 求值次數)。"""
    env = {v: i + 3 for i, v in enumerate("abcdxyz")}
    temp, n = {}, 0
    def ev(e):
        return env[e[0]] + env[e[2]] if e[1] == "+" else env[e[0]] * env[e[2]]
    for b in path:
        for e in (insert[b] if insert else ()):
            temp[e] = ev(e); n += 1
        s = g.stmt[b]
        if s is None: continue
        e = expr(s)
        if replace and e in replace[b]: env[s[0]] = temp[e]
        else: env[s[0]] = ev(e); n += 1
    return env, n

def fuzz(rounds, seed=1):
    rng = random.Random(seed); paths = saved = 0
    for _ in range(rounds):
        names = ["entry"] + [f"n{i}" for i in range(6)] + ["exit"]
        pool = [("x","a","+","b"), ("y","a","+","b"), ("a","a","+","b"),
                ("a","c","*","d"), ("z","c","*","d"), None]
        st = {n: rng.choice(pool) for n in names}
        st["entry"] = st["exit"] = None
        ed = {(names[i], names[i+1]) for i in range(7)}
        for _ in range(4):
            ed.add((rng.choice(names[:-1]), rng.choice(names[1:])))
        g = CFG(st, sorted(ed))
        ins, rep, _ = lcm(g)
        for _ in range(20):
            p = ["entry"]
            while p[-1] != "exit" and len(p) < 60: p.append(rng.choice(g.succ(p[-1])))
            if p[-1] != "exit": continue
            (e0, n0), (e1, n1) = run(g, p), run(g, p, ins, rep)
            assert e0 == e1, (st, ed, p)
            assert n1 <= n0, (st, ed, p, n0, n1)
            paths += 1; saved += n0 - n1
    print(f"fuzz: {rounds} 個 CFG、{paths} 條路徑，語意相同且求值次數從未增加；共省下 {saved} 次")

ADD = ("a", "+", "b")
if __name__ == "__main__":
    report("例一：菱形的部分冗餘", CFG(
        {"entry": None, "L": ("x",)+ADD, "R": None, "J": ("y",)+ADD, "exit": None},
        [("entry","L"), ("entry","R"), ("L","J"), ("R","J"), ("J","exit")]))
    report("例二：關鍵邊", CFG(
        {"entry": None, "L": ("x",)+ADD, "P": None, "Q": None, "J": ("y",)+ADD, "exit": None},
        [("entry","L"), ("entry","P"), ("L","J"), ("P","J"), ("P","Q"), ("Q","exit"), ("J","exit")]))
    report("例三：do-while 裡的不變式", CFG(
        {"entry": None, "body": ("x",)+ADD, "exit": None},
        [("entry","body"), ("body","body"), ("body","exit")]))
    report("例四：while 裡的不變式", CFG(
        {"entry": None, "head": None, "body": ("x",)+ADD, "exit": None},
        [("entry","head"), ("head","body"), ("body","head"), ("head","exit")]))
    fuzz(3000)
```

執行 `python3 lcm.py`。先看例一，也就是開頭的菱形：

```
== 例一：菱形的部分冗餘
block       stmt    anticipated  available    earliest     postponable  latest       used_out
entry       -       a+b          .            a+b          .            .            .
L           x=a+b   a+b          a+b          .            a+b          a+b          a+b
R           -       a+b          a+b          .            a+b          .            .
J           y=a+b   a+b          a+b          .            .            .            .
exit        -       .            a+b          .            .            .            .
L>J         -       a+b          a+b          .            .            .            a+b
R>J         -       a+b          a+b          .            a+b          a+b          a+b
  L: 開頭插入 t[a+b] = a+b
  L: 改成 x = t[a+b]
  J: 改成 y = t[a+b]
  R>J: 開頭插入 t[a+b] = a+b
```

照欄位由左往右讀，可以看到「懶惰」是怎麼發生的：

1. `anticipated` 在 `entry` 就成立，因為兩條路最後都會用到 `a+b`。
2. 所以 `earliest` 是 `entry`。busy code motion 會停在這裡，值從 `entry` 一路活到 `J`。
3. `postponable` 把它往後推：左邊推到 `L`，右邊推過 `R`，到 `R>J`。
4. `latest` 剛好是「再不算就來不及」的兩個點。插入點和我們手畫的圖一致。

例二是關鍵邊。程式印出的插入點是 `L` 和 `P>J`。`P>J` 就是被分割出來的區塊。`P` 的 `anticipated` 是空的，因為往 `Q` 的路徑不會用到 `a+b`。分析自己拒絕了「補在 P」這個錯誤答案。

### 迴圈不變式是特例

例三和例四把同一個 `x = a+b` 放進兩種迴圈：

```
== 例三：do-while 裡的不變式
block       stmt    anticipated  available    earliest     postponable  latest       used_out
entry       -       a+b          .            a+b          .            .            .
body        x=a+b   a+b          a+b          .            .            .            a+b
...
entry>body  -       a+b          a+b          .            a+b          a+b          a+b
body>body   -       a+b          a+b          .            .            .            a+b
  body: 改成 x = t[a+b]
  entry>body: 開頭插入 t[a+b] = a+b
== 例四：while 裡的不變式
block       stmt    anticipated  available    earliest     postponable  latest       used_out
entry       -       .            .            .            .            .            .
head        -       .            .            .            .            .            .
body        x=a+b   a+b          .            a+b          .            a+b          .
...
```

`do-while` 版本的計算被移到 `entry>body`，那正是迴圈的 preheader。我們沒有寫任何和迴圈有關的程式，LICM 自己掉出來了。

`while` 版本則**完全沒有動**。迴圈可能一圈都不跑，所以在 `entry` 並不 anticipated；先算好的話，零圈的路徑就多算一次。這說明了一件事：編譯器先做 **loop rotation**（把 `while` 轉成 `if` 加 `do-while`，見 [Ch 10](./10-loop-canonical-scev.md)），不只是為了少一次跳躍，也是在替後面的程式碼移動製造安全的位置。

### 怎麼相信它是對的

最後一行是隨機測試：

```
fuzz: 3000 個 CFG、58879 條路徑，語意相同且求值次數從未增加；共省下 181255 次
```

`fuzz` 產生隨機 CFG（含會改掉自己運算元的 `a = a+b`），隨機走路徑，對每條路徑檢查兩件事：變數的最終值相同，而且求值次數沒有增加。這是測試，不是證明，但足以抓到把交集寫成聯集這類錯誤。你可以動手驗證：把第一趟的 `"and"` 改成 `"or"`，看 `assert` 多快跳出來。

## LLVM 怎麼做：GVN 裡的 PRE

LLVM **不跑**完整的 LCM。它的 `GVNPass` 在消除完全冗餘之後，順手處理兩種部分冗餘：

- **scalar PRE**：純運算（加減乘除等）。原始碼註解寫得很直接：「only trying to solve the basic diamond case」。
- **load PRE**：從記憶體讀值。實務上比前者重要，因為 load 比加法貴。

### Before → after

`diamond` 前面已經列過。先把它轉成 SSA，但不跑其他最佳化：

```bash
clang -O1 -S -emit-llvm -Xclang -disable-llvm-passes -fno-discard-value-names pre.c -o raw.ll
opt -S -passes='sroa,simplifycfg<no-hoist-common-insts;no-sink-common-insts>' raw.ll -o before.ll
opt -S -passes='gvn<no-scalar-pre;no-load-pre>' before.ll    # 只有 GVN
opt -S -passes=gvn before.ll                                 # GVN 加 PRE
```

關掉 PRE 時，`%mul1` 原封不動：

```llvm
if.then:                                          ; preds = %entry
  %mul = mul nsw i32 %a, %b
  %call = call i32 @g(i32 noundef %mul)
  br label %if.end

if.end:                                           ; preds = %if.then, %entry
  %x.0 = phi i32 [ %call, %if.then ], [ 0, %entry ]
  %mul1 = mul nsw i32 %a, %b
  %add = add nsw i32 %x.0, %mul1
  ret i32 %add
```

打開 PRE：

```llvm
entry:
  %tobool = icmp ne i32 %c, 0
  br i1 %tobool, label %if.then, label %entry.if.end_crit_edge

entry.if.end_crit_edge:                           ; preds = %entry
  %.pre = mul nsw i32 %a, %b
  br label %if.end

if.then:                                          ; preds = %entry
  %mul = mul nsw i32 %a, %b
  %call = call i32 @g(i32 noundef %mul)
  br label %if.end

if.end:                                           ; preds = %entry.if.end_crit_edge, %if.then
  %mul1.pre-phi = phi i32 [ %.pre, %entry.if.end_crit_edge ], [ %mul, %if.then ]
  %x.0 = phi i32 [ %call, %if.then ], [ 0, %entry.if.end_crit_edge ]
  %add = add nsw i32 %x.0, %mul1.pre-phi
  ret i32 %add
```

逐項對照剛學的東西：`entry → if.end` 是關鍵邊，所以先被分割成 `entry.if.end_crit_edge`；缺少的計算補在那裡，名字是 `%.pre`；匯合點用 `phi` 把兩邊的值接起來。看到 `.pre`、`.pre-phi`、`_crit_edge` 這三種名字，就知道 PRE 來過。

GCC 的 PRE 是另一條路。它的 `tree-ssa-pre.cc` 註解說明流程是先算 AVAIL 與 ANTIC 集合，再插入計算，形成 GVN-PRE（VanDrunen 與 Hosking，CC 2004）。同一支程式用 `gcc -O2 -fdump-tree-pre-details` 編譯，dump 裡可以看到：

```
Found partial redundancy for expression {mult_expr,a_7(D),b_8(D)} (0001)
Inserted _12 = a_7(D) * b_8(D);
```

### LLVM 何時放棄

讀 `GVNPass::performScalarPRE` 可以整理出這些限制：

| 條件 | 為什麼 |
|---|---|
| 需要在兩個以上的前驅補計算就放棄 | 避免程式碼變大 |
| 比較指令（`icmp`／`fcmp`）不做 | 多出的 `phi` 會逼後端把 CPU 旗標搬進一般暫存器 |
| `getelementptr` 不做 | 位址計算通常能併進 load 的定址模式，拉長它的生命期反而浪費暫存器 |
| 缺值的前驅是迴圈回邊（backedge）就放棄 | 註解說在回邊上做並不安全 |

第一條可以驗證。三個前驅裡有兩個沒有值：

```llvm
; switch 分到 L、M、D 三個區塊，只有 L 算過 %x = mul i32 %a, %b
J:                                                ; preds = %D, %M, %L
  %s = phi i32 [ %x, %L ], [ 1, %M ], [ 2, %D ]
  %y = mul i32 %a, %b
```

`opt -S -passes=gvn` 之後，`J` 裡的 `%y = mul i32 %a, %b` 還在。LCM 會在 M 和 D 各補一次，讓 L 路徑少算一次；LLVM 覺得靜態指令數增加不值得。**理論上最佳**和**工程上採用**是兩回事。

### 除法與「可能不返回的呼叫」

`anticipated` 分析有個隱藏前提：控制流真的會走到後面。把除法放在一個呼叫後面：

```llvm
J:
  %s = phi i32 [ %x, %L ], [ 1, %R ]
  call void @g()                    ; g 可能呼叫 exit，或陷入無窮迴圈
  %y = sdiv i32 %a, %b
```

跑完 GVN，`%y` 沒有被處理。如果 `g()` 會結束程式，原程式根本不會執行到除法；把除法補到 `R`，`%b` 為 0 時就憑空多出一次崩潰。拿掉 `call void @g()` 再跑一次，PRE 立刻生效：

```llvm
R:                                                ; preds = %entry
  %.pre = sdiv i32 %a, %b
  br label %J

J:                                                ; preds = %R, %L
  %y.pre-phi = phi i32 [ %.pre, %R ], [ %x, %L ]
```

原始碼把這種「執行到我不代表會執行到下一條」的指令叫 implicit control flow（ICF）。加法沒有這個問題，因為提前執行加法不會有可觀察的副作用。

## Load PRE：真正影響效能的那個

一個常見的迴圈：每圈讀同一個上限，偶爾呼叫一個可能改掉它的函式。

```c
void refresh(void);
long sum(const int *limit, const int *v, int n) {
    long s = 0;
    for (int i = 0; i < n; i++) {
        s += *limit;                       // 每圈都讀
        if (__builtin_expect(v[i] < 0, 0))
            refresh();                     // 可能改掉 *limit
    }
    return s;
}
```

LICM 不能把 `*limit` 移出去，因為 `refresh()` 可能改它。但它是部分冗餘的：沒有呼叫 `refresh()` 的那一圈，值不會變。理想的結果是「進迴圈前讀一次，每次 `refresh()` 之後再讀一次」。

你可能預期 `clang -O2` 會做到。實際上沒有，它還給了理由：

```
$ clang -O2 -c loop.c -o /dev/null -Rpass-missed=gvn
loop.c:5:14: remark: load of type i32 not eliminated [-Rpass-missed=gvn]
    5 |         s += *limit;                       // 每圈都讀
      |              ^
```

把 `limit` 從指標參數改成全域變數 `extern int limit;`，其他不動，就成功了：

```llvm
for.body.preheader:                               ; preds = %entry
  %wide.trip.count = zext nneg i32 %n to i64
  %.pre11 = load i32, ptr @limit, align 4, !tbaa !9
  br label %for.body
...
if.then:                                          ; preds = %for.body
  tail call void @refresh() #2
  %.pre = load i32, ptr @limit, align 4, !tbaa !9
  br label %for.inc
```

差別在哪？答案在 `performLoopLoadPRE` 裡的這幾行：

```cpp
  // Make sure the memory at this pointer cannot be freed, therefore we can
  // safely reload from it after clobber.
  if (LoadPtr->canBeFreed())
    return false;
```

假設 `refresh()` 裡把 `limit` 指向的記憶體 `free` 掉，而且這剛好是最後一圈。原程式不會再讀 `*limit`，完全合法；補了 load 之後就變成 use-after-free。指標參數有這個可能，全域變數沒有。

所以這個 missed optimization 不是編譯器笨，是它缺一個你知道、它不知道的事實。你可以自己改寫：

```c
    int lim = n > 0 ? *limit : 0;
    for (int i = 0; i < n; i++) {
        s += lim;
        if (__builtin_expect(v[i] < 0, 0)) { refresh(); lim = *limit; }
    }
```

這樣寫就是由你擔保「`refresh()` 之後 `limit` 仍可讀」。擔保錯了，bug 是你的。

`performLoopLoadPRE` 還有其他限制：load 要在迴圈的 header，會改掉記憶體的區塊最多一個，而且那個區塊不能是每圈必經的。改寫沒生效時，照著這張清單查。

## 對比與取捨

| 方案 | 能處理 | 代價 | 誰在用 |
|---|---|---|---|
| GVN／CSE | 完全冗餘 | 最低 | 幾乎所有編譯器 |
| LICM | 迴圈不變式 | 需要迴圈結構資訊 | 幾乎所有編譯器 |
| Busy code motion | 部分冗餘，運算次數最少 | 暫存器生命期長 | 主要是教學上的中間步驟 |
| Lazy Code Motion | 同上，生命期最短 | 要分割邊、跑四趟分析；以語法比對運算式 | GCC 的 `lcm.cc` 是給多個 pass 共用的 LCM 求解器 |
| GVN-PRE | 用值編號比對，能認出寫法不同但值相同的運算式 | 實作較複雜 | GCC 的 `tree-ssa-pre.cc` |
| LLVM GVN 的 PRE | 菱形、單一缺口、特定迴圈 load | 漏掉需要多處插入的情況 | LLVM 預設 `-O2` |

LLVM 為什麼不做完整的 LCM？從原始碼看得到的理由是程式碼大小：註解反覆強調不想在多個前驅插入。經典 LCM 又以「運算式長得一樣」為單位，SSA 裡每個值只定義一次，`a+b` 的不同副本往往有不同的運算元名字，要先有值編號才能比對。

## 踩雷集錦

1. **以為冗餘的計算一定會被 GVN 刪掉**：GVN 只刪完全冗餘。只要有一條路徑沒算過，就要靠 PRE，而 PRE 有一長串放棄條件。
2. **以為 PRE 會讓程式碼變小**：它通常是搬移，不是刪除。`diamond` 改寫前後都是兩條 `mul`，省的是動態次數。
3. **以為迴圈裡讀 `*p` 一定會被提出去**：只要迴圈裡有看不穿的呼叫，指標參數就可能被改或被釋放。用 `-Rpass-missed=gvn` 確認，不要猜。
4. **照抄舊文章的 `gvn<no-pre>`**：23.1.8 會回報 `invalid GVN pass parameter 'pre'`，現在的名字是 `no-scalar-pre`。`opt --print-passes` 會列出目前可用的參數。
5. **忘了分割關鍵邊**：自己寫 pass 時把計算插在前驅的結尾，在有關鍵邊的 CFG 上會讓別條路徑多算。如果是 load 或除法，那就不是變慢，而是 miscompile。
6. **以為 `newgvn` 是更強的替代品**：在 23.1.8 對 `before.ll` 跑 `-passes=newgvn`，`diamond` 的第二個 `mul` 原樣留著。它的值編號演算法較新，但在這個例子裡沒有做 PRE。

## 進階：再往深一層

**投機 PRE。** 如果你有執行數據，知道右路徑幾乎不走，就可以違反「安全」這一條：讓冷路徑多算一次，換熱路徑少算一次。這叫 speculative PRE，只能用在提前執行沒有副作用的運算上。執行數據從哪裡來，就是下一章的主題。

**LLVM 有時選 busy 而不是 lazy。** 把 `diamond` 的乘法換成 `*p`（一邊有 load，另一邊沒有，匯合後再 load 一次），LLVM 不會分割關鍵邊，而是把 load 直接提到 `entry`，兩條路共用。原始碼裡的 `findLoadToHoistIntoPred` 專門處理這種形狀：靜態指令少一條，代價是值活得久一點。

**最佳性的範圍。** LCM 的「最佳」有精確的前提：把運算式當成不透明的字串、不改變 CFG 的分支結構、不投機。在這些前提下，沒有別的安全搬法能讓任何一條路徑算得更少，也沒有別的搬法能在次數相同時讓暫時變數活得更短。放寬任何一個前提都可能做得更好。

**暫存器壓力。** `loop2.c` 的組語裡，load PRE 之後 `limit` 的值佔了一個暫存器，而且因為跨越 `refresh()` 呼叫，還得用 callee-saved 的 `%ebp`。暫存器夠用時這是賺的；不夠時，省下的 load 會變成 spill 的 reload，等於沒省。LCM 強調「懶」，原因就在這裡。

## 動手練習

1. 把 `lcm.py` 的 `earliest` 直接當插入點，不做第三趟，實作 busy code motion。用 `fuzz` 確認兩者的求值次數相同，再統計暫時變數活過幾個區塊。
2. 替例四的 CFG 手動做 loop rotation，加一個 `guard` 區塊，重跑 LCM，看插入點出現在哪裡。
3. 在 `loop.c` 的迴圈裡加第二個 `if (...) refresh();`，再看全域變數版本的 load PRE 還在不在。先對照上面的限制清單預測。

<details>
<summary>第 2 題提示</summary>

rotation 之後的 CFG 是 `entry → guard`，`guard → body` 或 `guard → exit`，`body → body` 或 `body → exit`。計算會落在 `guard>body` 這個區塊，因為從那裡開始 `a+b` 才是 anticipated。跳過迴圈的路徑不受影響。

</details>

## 本章重點整理

- 部分冗餘是「某些路徑上重複」。做法是在缺的路徑補一次，讓它變成完全冗餘再刪。
- LCM 用四趟單向分析依序回答：安全嗎、最早在哪、能延到哪、值得嗎。
- 關鍵邊的兩端都沒有專屬區塊，要先分割才有地方插入。
- LLVM 的 PRE 是保守的子集。load PRE 常被「指標可能被釋放」擋住。

## 自我檢核

- [ ] 不看筆記，畫一個有關鍵邊的 CFG，說明為什麼補在兩端都不對
- [ ] 能解釋為什麼 `while` 迴圈的不變式在 `entry` 不 anticipated，以及 loop rotation 怎麼解決
- [ ] 有人問「busy 和 lazy code motion 的運算次數一樣，那 lazy 好在哪？」你會怎麼回答？
- [ ] 能說出三種 LLVM 會放棄 PRE 的情況，並替每一種講出理由
- [ ] 想一個你寫過、在迴圈裡重複讀指標的程式，判斷 load PRE 會不會成功

## 延伸閱讀

### 論文

- **[Optimal Code Motion: Theory and Practice](https://doi.org/10.1145/183432.183443)** — Knoop、Rüthing、Steffen，ACM TOPLAS 16(4)（1994）。這是 PLDI 1992〈Lazy Code Motion〉的期刊版
  - **讀哪裡**：先讀前面的導論與動機例子，再看演算法；證明可以跳過
  - **能學到什麼**：本章說的「最佳」在論文裡的精確定義
  - **前提知識**：本章的四個分析
- **[Value-Based Partial Redundancy Elimination](https://hosking.github.io/links/VanDrunen+2004CC.pdf)** — VanDrunen、Hosking，CC（2004）
  - **讀哪裡**：導論裡比較 PRE 與 GVN 各自漏掉什麼的部分
  - **能學到什麼**：GCC 的 GVN-PRE 從哪裡來，以及為什麼要把值編號和 PRE 合在一起
  - **前提知識**：Ch 6 的 GVN

### 文章與講義

- **[Lazy Code Motion（Comp 512 投影片）](https://www.cs.utexas.edu/~pingali/CS380C/2016/lectures/LazyCodeMotion.pdf)** — Cooper、Torczon，Rice University
  - **讀哪裡**：EARLIEST、LATER、INSERT／DELETE 的方程式
  - **能學到什麼**：以邊為單位的版本，可以和本章以區塊為單位的四趟對照
  - **前提知識**：Ch 5 的資料流方程式
- **[Lazy Code Motion（CS 6120 課程部落格）](https://www.cs.cornell.edu/courses/cs6120/2019fa/blog/lazy-code-motion/)** — Cornell University（2019）
  - **讀哪裡**：整篇（作者 Ryan Doenges）
  - **能學到什麼**：用 OCaml 在教學用 IR（Bril）上實作 LCM 的過程，包括「同一個運算式要存進同一個暫存變數」這種論文不會強調的實作限制
  - **前提知識**：讀完本章即可

### 原始碼

- **[GVN.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Transforms/Scalar/GVN.cpp)**
  - **讀哪裡**：`performScalarPRE`、`PerformLoadPRE`、`performLoopLoadPRE` 三個函式
  - **能學到什麼**：每個「放棄」旁邊幾乎都有註解說明理由，本章的限制清單就是從這裡整理的
  - **前提知識**：Ch 9 寫過一次 pass

PRE 只敢做「不讓任何路徑變慢」的事，因為它不知道哪條路徑比較常走。下一章把這個資訊交給編譯器。

→ [Ch 20 PGO：用執行數據指導最佳化](./20-pgo.md)
