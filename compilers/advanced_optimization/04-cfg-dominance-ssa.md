# Ch 4 — CFG、支配關係與 SSA

> **目標**：能從 C 畫出控制流圖和支配樹，指出每個變數的 phi 該放在哪裡並說明理由，最後用自己的小程式算出和 LLVM 一致的答案。

> **環境**：LLVM 23.1.8、Python 3.10，x86-64 Linux。先執行 `source ~/advopt/env.sh`（見 [Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

[Ch 3](./03-llvm-ir.md) 結尾留了一個問題：`mem2reg` 把堆疊變數變成暫存器時，怎麼知道 phi 該放在哪個區塊？

放太少，程式就錯了。放太多，每個區塊替每個變數都放一個，程式是對的，但 IR 會膨脹到難以分析。我們要的是「剛好需要的地方」。

這個問題曾經卡住 SSA 很久。1980 年代末，研究者已經知道「每個變數只賦值一次」對最佳化很有幫助，但不知道怎麼有效率地轉換成這種形式。Cytron 等五位作者在 1991 年的論文給出答案。他們的關鍵觀念叫 **dominance frontier**，這一章就是要把它弄懂。

這裡建立直覺並做出可用的實作。嚴格證明和更快的演算法在 [ssa_optimizations](../ssa_optimizations/README.md)，需要時我們會指路。

## 先建立直覺

想像一座城市，只有一個入口。每個路口是一段程式，道路是可能的跳躍。

```
            [城門]
              |
           [大橋]  <---------+
            /   \            |
       [市場]   [出口]       |
        /   \                |
   [麵店]   [茶店]           |
        \   /                |
        [廣場] --------------+
```

- 去市場，**一定**要先過大橋，沒有別的路。大橋「支配」市場。
- 去廣場，可以走麵店，也可以走茶店。麵店**不**支配廣場，但市場支配廣場。
- 有人在麵店把旗子換成紅色，在茶店換成藍色。走到廣場時，旗子是什麼顏色？要看你從哪條路來。**廣場是兩種說法第一次相遇的地方**，所以要在這裡放一塊告示牌：「從麵店來是紅，從茶店來是藍」。

那塊告示牌就是 phi。整章的內容，是把「第一次相遇的地方」變成可以計算的定義。

這個比喻有一個限制：城市裡的路你可能這輩子只走一次，程式的迴圈會反覆繞回大橋。所以大橋也可能需要告示牌：「第一次來是白色，繞回來的是廣場決定的顏色」。

## 控制流圖：把 C 變成圖

**控制流圖**（control-flow graph，CFG）的節點是 basic block，邊表示「執行完這塊，下一個可能是那塊」。我們用這個函式貫穿全章：

```c
/* mix.c：正數累加，其他的扣 1 */
int mix(const int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) {
        if (a[i] > 0)
            s = s + a[i];
        else
            s = s - 1;
    }
    return s;
}
```

畫法分兩步。**第一步，找出每個區塊的開頭**，稱為 leader：

1. 函式的第一行。
2. 任何跳躍的目的地。
3. 緊接在跳躍後面的那一行。

從一個 leader 到下一個 leader 之前，就是一個 basic block。**第二步，依跳躍連線。** C 的結構有固定的形狀：

```
 if / else               for / while                 break

    [條件]                 [條件] <----+            [條件] <--+
    /    \                 /    \      |            /    \    |
 [then] [else]          [離開] [本體]--+         [離開] [本體]--+
    \    /                                          ^       |
    [匯合]                                          +-break-+
```

套到 `mix`，得到七個區塊：

```
              entry:  s=0, i=0
                |
                v
     +------> head:   i < n ?
     |         /  \
     |     是 /    \ 否
     |       v      v
     |     body    exit:  return s
     |   a[i]>0?
     |     /  \
     |    v    v
     |  then   else
     | s=s+a[i]  s=s-1
     |     \  /
     |      v
     +---- join:  i=i+1
```

從 `join` 回到 `head` 的邊叫 **back edge**（回邊）。有了它，圖上才會出現迴圈。

LLVM 可以幫你核對：

```console
$ clang -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -S -emit-llvm -o mix.ll mix.c
$ opt -S -passes=mem2reg mix.ll -o mix.ssa.ll
$ opt -disable-output -passes=dot-cfg-only mix.ssa.ll
Writing '.mix.dot'...
```

`.mix.dot` 是 Graphviz 格式的圖，注意檔名開頭有一個點，`ls` 預設看不到。有裝 Graphviz 的話，`dot -Tpng .mix.dot -o mix.png` 可以轉成圖片（書中環境沒有裝，這行**未實測**）；也可以貼到線上的 Graphviz 檢視器。

clang 用的名字和我們不同：`head` 是 `for.cond`，`body` 是 `for.body`，`then`／`else` 是 `if.then`／`if.else`，`exit` 是 `for.end`。`join` 被切成兩塊：`if.end`，以及專門做 `i++` 的 `for.inc`。

## 支配關係：一定會先經過誰

**定義**：如果從入口到區塊 B 的**每一條**路徑都經過 A，就說 **A 支配 B**（A dominates B）。每個區塊都支配自己。A 支配 B 且 A ≠ B，叫**嚴格支配**。

用 `mix` 檢查幾個：

| 問題 | 答案 | 理由 |
|---|---|---|
| `head` 支配 `then`？ | 是 | 進迴圈一定先過 `head` |
| `then` 支配 `join`？ | 否 | 可以走 `else` 過去 |
| `body` 支配 `join`？ | 是 | 兩條路都從 `body` 分出來 |
| `join` 支配 `head`？ | 否 | 第一次從 `entry` 進來，還沒到過 `join` |

最後一題最容易錯。「第二圈以後確實先經過 `join`」沒錯，但支配要求**每一條**路徑，包括第一次進來的那一條。

### 為什麼編譯器在意這件事？

因為支配就是「一定已經算過」的保證。[Ch 3](./03-llvm-ir.md) 的 verifier 罵過我們 `Instruction does not dominate all uses!`，意思就是：你使用一個值的地方，有一條路徑沒有先經過它的定義。

最佳化也靠它。看這個函式：

```c
/* gvn.c */
int f(int a, int b, int c) {
    int x = a + b;
    if (c)
        return a + b;
    a = 3;
    return x + (a + b);
}
```

`a + b` 出現三次。跑完 `mem2reg,gvn`（GVN 負責消除重複計算，見 [Ch 6](./06-scalar-optimizations.md)）：

```llvm
entry:
  %add = add nsw i32 %a, %b
  ...
if.then:                                          ; preds = %entry
  br label %return

if.end:                                           ; preds = %entry
  %add2 = add nsw i32 3, %b
  %add3 = add nsw i32 %add, %add2
  br label %return

return:                                           ; preds = %if.end, %if.then
  %retval.0 = phi i32 [ %add, %if.then ], [ %add3, %if.end ]
```

第二次的 `a + b` 直接重用 `%add`，因為 `entry` 支配 `if.then`，值一定算過了。第三次沒有重用，因為那時 `a` 已經是 3，它在 IR 裡根本是另一個值。

### 支配樹

每個區塊（入口除外）都有一個**最近的**嚴格支配者，叫 **immediate dominator**（直接支配者，idom）。把每個區塊掛在它的 idom 底下，就得到**支配樹**（dominator tree）：

```
   CFG（可能的走法）               支配樹（一定先經過誰）

        entry                          entry
          |                              |
   +--> head                           head
   |    /  \                           /  \
   |  body  exit                    body   exit
   |  /  \                         / | \
   | then else                 then join else
   |  \  /
   +- join
```

注意 `join` 掛在 `body` 底下，而不是 `then` 或 `else` 底下。支配樹**不是** CFG 刪掉幾條邊，兩者的邊意義不同。

支配樹讓查詢變得方便：A 支配 B，等於 A 是 B 在樹上的祖先（或就是 B 自己）。

## SSA：為什麼要讓變數只賦值一次

**SSA**（static single assignment，靜態單一賦值）是一種規則：在程式的**文字**上，每個變數恰好有一個賦值的地方。「靜態」是指看程式碼，不是看執行過程；迴圈裡的一行可以執行很多次，但它仍然是一個定義。

沒有 SSA 的時候，問「這裡的 `s` 是誰算的？」要做一輪分析，因為 `s` 有三個地方賦值：

```
非 SSA                                SSA

s = 0                                 s0 = 0
...                                   ...
s = s + a[i]     這個 s 是誰的？      s2 = s1 + a[i]     s1 只有一個定義
s = s - 1                             s3 = s1 - 1
return s         三個都有可能         return s1          名字就是答案
```

以前的編譯器要另外維護 use-def chain（每個使用處指向所有可能定義的清單）。若有 m 個定義匯合後再被 n 個地方使用，就需要 m × n 條連結。SSA 在匯合處放一個 phi，變成 m 條進、n 條出，而且名字本身就是連結。

代價是要放 phi、要維持規則，而且最後得把 phi 拆掉才能變成機器碼。LLVM 與 GCC 都選擇付這個代價。替代路線也存在，例如 [Ch 31](./31-sea-of-nodes.md) 的 Sea of Nodes，不過它同樣建立在 SSA 的概念上。

## 底層機制：phi 該放在哪裡

### 從一個定義的勢力範圍想起

假設區塊 X 對變數賦值。這個新值能管到哪裡？

- 在 X **嚴格支配**的區塊裡，走到那裡一定經過 X，所以 X 的值（或之後更新的值）是唯一的來源，**不需要 phi**。
- 走出這個範圍的**第一步**，會踏進一個「也可以不經過 X 就到達」的區塊。在那裡，X 的值會遇到別人的值，**需要 phi**。

第二種區塊的集合，就是 X 的 **dominance frontier**（支配邊界），寫作 DF(X)。

> **定義**：Y 屬於 DF(X)，若 X 支配 Y 的某個前驅，但 X **不**嚴格支配 Y。

「支配某個前驅」表示你從 X 的地盤走到了門口，「不嚴格支配 Y」表示跨出門就不是它的地盤了。

```
        +---- X 的地盤 ----+
        |  X               |
        |  |  \            |
        |  A   B           |        其他路徑
        +--|---------------+            |
           |                            |
           +---------> Y <--------------+      Y 在 DF(X) 裡
```

### 手算 mix

- **DF(then)**：`then` 支配自己，自己是 `join` 的前驅；但 `then` 不支配 `join`。所以 DF(then) = {join}。`else` 同理。
- **DF(join)**：`join` 是 `head` 的前驅，但不支配 `head`。DF(join) = {head}。
- **DF(head)**：`head` 支配 `join`，`join` 是 `head` 的前驅。`head` 支配自己，但不是**嚴格**支配。所以 DF(head) = {head}。

最後一個很有意思：**迴圈開頭會出現在自己的邊界上**。定義裡「嚴格」兩個字就是為了它。迴圈中改過的值會繞回來，和初始值相遇在自己的門口。

### phi 會引發更多 phi

現在替 `s` 找位置。它在 `entry`、`then`、`else` 賦值：

1. DF(then) 與 DF(else) 給出 `join`，在 `join` 放 phi。
2. 這個 phi **本身就是一次新的賦值**。所以要再看 DF(join) = {head}，在 `head` 也放 phi。
3. `head` 的 phi 也是賦值，DF(head) = {head}，已經放過了，結束。

如果只做第一步，`head` 就會漏掉，迴圈第二圈會讀到錯的 `s`。這種「一直做到沒有新東西」的過程叫 **iterated dominance frontier**（迭代支配邊界）。[Ch 5](./05-dataflow-analysis.md) 會看到同一種「反覆做到不變」的模式，它叫不動點。

## 動手實作：domtool.py

把剛才的手算寫成程式，不需要任何套件：

```python
"""domtool.py：算支配樹、dominance frontier 與 phi 的位置。"""

# CFG：每個 block 指向它的後繼
CFG = {
    "entry": ["head"],
    "head":  ["body", "exit"],
    "body":  ["then", "else"],
    "then":  ["join"],
    "else":  ["join"],
    "join":  ["head"],
    "exit":  [],
}
ENTRY = "entry"
# 哪些 block 對變數賦值（只看賦值，不看讀取）
DEFS = {
    "i": {"entry", "join"},
    "s": {"entry", "then", "else"},
}

def predecessors(cfg):
    preds = {b: [] for b in cfg}
    for b, succs in cfg.items():
        for s in succs:
            preds[s].append(b)
    return preds

def dominators(cfg, entry):
    """dom[b] = 所有支配 b 的 block。反覆縮小，直到不再改變。"""
    preds = predecessors(cfg)
    dom = {b: set(cfg) for b in cfg}      # 先假設人人都支配 b
    dom[entry] = {entry}
    rounds, changed = 0, True
    while changed:
        changed = False
        rounds += 1
        for b in cfg:
            if b == entry:
                continue
            new = {b} | set.intersection(*(dom[p] for p in preds[b]))
            if new != dom[b]:
                dom[b], changed = new, True
    return dom, rounds

def idoms(dom, entry):
    """最近的嚴格支配者：它自己的支配者數量最多。"""
    return {b: max(dom[b] - {b}, key=lambda d: len(dom[d]))
            for b in dom if b != entry}

def frontiers(cfg, idom, entry):
    """從每個匯合點的前驅往上爬，爬到匯合點的 idom 為止。"""
    df = {b: set() for b in cfg}
    for b, preds in predecessors(cfg).items():
        if len(preds) < 2:
            continue
        for runner in preds:
            while runner != idom.get(b):
                df[runner].add(b)
                runner = idom[runner]
    return df

def phi_blocks(defs, df):
    """phi 本身也是賦值，所以放了 phi 的 block 要再處理一次。"""
    phis, work = set(), list(defs)
    while work:
        for b in df[work.pop()]:
            if b not in phis:
                phis.add(b)
                work.append(b)
    return phis

def show_tree(idom, node, depth=0):
    print("  " * depth + node)
    for b, parent in idom.items():
        if parent == node:
            show_tree(idom, b, depth + 1)

if __name__ == "__main__":
    dom, rounds = dominators(CFG, ENTRY)
    idom = idoms(dom, ENTRY)
    df = frontiers(CFG, idom, ENTRY)
    print(f"dominator tree（{rounds} 輪收斂）")
    show_tree(idom, ENTRY)
    print("dominance frontier")
    for b in CFG:
        print(f"  DF({b}) = {sorted(df[b])}")
    print("phi")
    for v, d in DEFS.items():
        print(f"  {v}: 賦值在 {sorted(d)} -> phi 在 {sorted(phi_blocks(d, df))}")
```

```console
$ python3 domtool.py
dominator tree（2 輪收斂）
entry
  head
    body
      then
      else
      join
    exit
dominance frontier
  DF(entry) = []
  DF(head) = ['head']
  DF(body) = ['head']
  DF(then) = ['join']
  DF(else) = ['join']
  DF(join) = ['head']
  DF(exit) = []
phi
  i: 賦值在 ['entry', 'join'] -> phi 在 ['head']
  s: 賦值在 ['else', 'entry', 'then'] -> phi 在 ['head', 'join']
```

三個函式值得細看：

- **`dominators`** 的核心是一行：支配 b 的人，等於支配**所有**前驅的人的交集，再加上 b 自己。為什麼先假設「人人都支配 b」再縮小？因為有迴圈時，`head` 的前驅 `join` 還沒算過。從最大的集合開始，每一輪只刪掉有反證的，剩下的就是正確答案。若從空集合開始，交集會把該留下的也刪掉。
- **`frontiers`** 用的是 Cooper、Harvey、Kennedy 的作法。DF 只會出現在有兩個以上前驅的區塊，所以從匯合點的每個前驅往支配樹上方爬。沿途每個區塊都支配那個前驅，又不嚴格支配匯合點，正好符合定義。爬到匯合點的 idom 就停。
- **`phi_blocks`** 用一個待辦清單處理連鎖反應。

### 和 LLVM 對答案

```console
$ opt -disable-output -passes='print<domfrontier>' mix.ssa.ll
DominanceFrontier for function: mix
  ...
  DomFrontier for BB %for.cond is:	 %for.cond
  DomFrontier for BB %for.body is:	 %for.cond
  DomFrontier for BB %if.else is:	 %if.end
  DomFrontier for BB %for.inc is:	 %for.cond
  DomFrontier for BB %if.end is:	 %for.cond
  DomFrontier for BB %if.then is:	 %if.end
```

換成我們的名字，每一行都一致。支配樹用 `-passes='print<domtree>'` 印，也相同。再看 `mem2reg` 真正放的 phi：

```llvm
for.cond:                                         ; preds = %for.inc, %entry
  %s.0 = phi i32 [ 0, %entry ], [ %s.1, %for.inc ]
  %i.0 = phi i32 [ 0, %entry ], [ %inc, %for.inc ]
  ...
if.end:                                           ; preds = %if.else, %if.then
  %s.1 = phi i32 [ %add, %if.then ], [ %sub, %if.else ]
```

`s` 在 `head` 和 `join` 各一個，`i` 只在 `head` 一個，和 `domtool.py` 算的一樣。

### 放好 phi 之後：重新命名

位置決定後，還要決定每個使用處該用哪個名字。做法是沿著支配樹從上往下走，替每個變數記住「目前最新的名字」：

1. 遇到賦值或 phi，取新名字，設為最新。
2. 遇到使用，換成最新的名字。
3. 離開區塊前，把最新的名字填進後繼區塊 phi 的對應格子。
4. 走完一個子樹，恢復進入前的名字。

第 4 步是沿著支配樹走的原因：在 `then` 取的名字，走到兄弟 `else` 時不能算數。完整推導見 [φ-node 插入](../ssa_optimizations/05-phi-insertion.md)。

## 對比與取捨：phi 要放多少

| 形式 | 規則 | 優點 | 缺點 |
|---|---|---|---|
| 每塊每變數都放 | 不用計算 | 一定正確 | phi 數量爆炸 |
| Minimal SSA | 迭代支配邊界 | 不必知道變數在哪裡被讀 | 會放沒人用的 phi |
| Pruned SSA | 再加上「之後還會被讀」 | phi 最少 | 要多做活躍性分析 |

`domtool.py` 算的是 minimal。假設迴圈本體有一個暫時變數 `int v = a[i];`，只在同一圈使用。它在 `body` 賦值，DF(body) = {head}，於是 `domtool.py` 會說要在 `head` 放 phi。但沒有人需要上一圈的 `v`，這個 phi 是多餘的。

我們實際編譯了加上 `int v = a[i];` 的版本，`mem2reg` 之後仍然只有原本那三個 phi。LLVM 的 `PromoteMemoryToRegister.cpp` 會先用 `ComputeLiveInBlocks` 找出進入時變數仍有用的區塊，只在那些地方放。所以它是 pruned。

「之後還會被讀」叫活躍（live），計算方法是 [Ch 5](./05-dataflow-analysis.md) 的例子之一。

## 踩雷集錦

1. **「A 在程式碼裡寫在 B 前面，所以 A 支配 B」**：順序不算數，要看路徑。`then` 寫在 `join` 前面，但不支配它。
2. **「有兩個前驅就要放 phi」**：要看變數。`join` 有兩個前驅，但 `i` 在兩邊都沒改，就不需要 phi。
3. **「算一次 DF 就夠了」**：phi 也是賦值，要迭代。`s` 在 `head` 的 phi 就是第二輪才找到的。
4. **「未初始化的變數，phi 會填 0」**：不會，那一格是未定義值，最佳化器可以任選。看這個有 bug 的函式：

   ```c
   int uninit(int c) { int x; if (c) x = 7; return x; }
   ```

   `mem2reg` 之後是 `ret i32 7`，**連 `c` 都不看了**。它的推理是：一邊是 7，另一邊隨便什麼都行，那就都選 7。你以為的「垃圾值」變成了「消失的條件判斷」，[Ch 8](./08-ub-poison-freeze.md) 會說明這類推理的邊界。
5. **忘了走不到的區塊**：在 `CFG` 加一行 `"dead": ["exit"]`，沒有任何人跳到 `dead`，`domtool.py` 會以 `TypeError: unbound method set.intersection() needs an argument` 當掉。沒有前驅，就沒有東西可以取交集。真實的編譯器會先刪掉走不到的區塊，或給它特別規則。

## 進階：再往深一層

**LLVM 用什麼演算法？** 很多教材寫 LLVM 使用 Lengauer-Tarjan。我們查了 23.1.8 的 `GenericDomTreeConstruction.h`，檔頭註解寫的是 **Semi-NCA**，並說明它最壞情況是 O(n²)，但實務上通常比簡化版的 Lengauer-Tarjan 稍快。另外，它支援增量更新：pass 改了幾條邊，不必整棵重算。經典版本的推導可看 [支配樹算法](../ssa_optimizations/03-dominator-tree-algorithm.md)，拿來理解原理仍然很有價值。

**處理順序影響速度，不影響答案。** `CFG` 字典剛好照執行順序排列，`dominators` 兩輪就收斂，第二輪還只是確認沒有變化。把字典反過來排，需要 5 輪，結果相同。資料流分析因此偏好「前驅先處理」的順序，稱為 reverse postorder。

**兩個入口的迴圈。** 用 `goto` 可以寫出沒有單一開頭的迴圈：

```c
int irr(int x, int n) {
    if (x) goto B;
A:  n -= 3;
B:  n -= 1;
    if (n > 0) goto A;
    return n;
}
```

A 和 B 互相到得了，卻誰也不支配誰。這種圖稱為 **irreducible**。LLVM 的 `print<loops>` 對它**一個迴圈都沒列**，因為 LLVM 要求迴圈有一個支配全部成員的開頭；`print<cycles>` 則會列出 `entries(A B)`。後果很實際：依賴 loop 結構的最佳化（Part 2 的大部分）會跳過這種程式碼。

## 動手練習

1. 先手算，再用工具驗證。替下面的函式畫 CFG、支配樹，並找出 `i` 的 phi 位置：

   ```c
   int find(const int *a, int n, int key) {
       int i = 0;
       while (i < n) {
           if (a[i] == key)
               break;
           i++;
       }
       return i;
   }
   ```

2. 修改 `dominators`，讓它忽略從入口走不到的區塊，使上面的 `dead` 例子不再當掉。
3. 替 `domtool.py` 加上剪枝：多一個 `LIVE_IN` 字典，記錄每個變數在哪些區塊開頭仍有用，只在那些區塊放 phi。

<details>
<summary>練習 1 參考解答</summary>

LLVM 的輸出（節錄）：

```
  [1] %entry
    [2] %while.cond
      [3] %while.body
        [4] %if.then
        [4] %if.end
      [3] %while.end

  DomFrontier for BB %while.body is:	 %while.cond %while.end
  DomFrontier for BB %while.cond is:	 %while.cond
  DomFrontier for BB %if.then is:	 %while.end
  DomFrontier for BB %if.end is:	 %while.cond
```

`i` 在 `entry` 與 `if.end`（做 `i++`）賦值。DF(if.end) = {while.cond}，DF(while.cond) = {while.cond}，所以只在 `while.cond` 放一個 phi。

`while.end` 有兩個前驅（正常結束與 `break`），但不需要 `i` 的 phi：兩條路上的 `i` 都是 `while.cond` 的那一個，沒有不同的說法要調解。

</details>

<details>
<summary>練習 2 參考解答</summary>

寫一個 `reachable(cfg, entry)`：從入口開始，用待辦清單把走得到的區塊收進集合，再回傳只含這些區塊的新字典。呼叫其他函式之前先套用它。走得到的區塊的後繼必定也走得到，所以不必過濾後繼清單。

我們照這個作法實測，加了 `dead` 的圖過濾後剩原本的 7 個區塊，同樣 2 輪收斂。

</details>

## 本章重點整理

- CFG 描述可能的走法，支配樹描述一定先經過誰。支配就是「值一定算過」的保證。
- SSA 讓名字等於定義，使用處不必再搜尋是誰算的。
- phi 放在迭代支配邊界：定義的勢力範圍結束、不同的值第一次相遇的地方。
- LLVM 的 `mem2reg` 另外檢查變數之後是否還會用到，避免多餘的 phi。

## 自我檢核

- [ ] 蓋住本章，畫出「迴圈裡有一個 if」的 CFG 與支配樹，並說明兩張圖的邊有什麼不同
- [ ] 不用「支配邊界」這個詞，向同事解釋為什麼迴圈開頭需要 phi
- [ ] 為什麼計算支配關係要從「人人都支配」開始縮小，而不是從空集合開始？
- [ ] 找一段你寫過的程式，挑一個在兩個分支都被修改的變數，指出它的 phi 會在哪裡

## 延伸閱讀

### 論文

- **[Efficiently Computing Static Single Assignment Form and the Control Dependence Graph](https://www.cs.utexas.edu/~pingali/CS380C/2010/papers/ssaCytron.pdf)** — Cytron、Ferrante、Rosen、Wegman、Zadeck，ACM TOPLAS（1991）
  - **讀哪裡**：前言，以及講 dominance frontier 與 phi 位置的部分；控制相依的後半可先跳過
  - **學到什麼**：迭代支配邊界恰好等於所需位置的證明
  - **前提知識**：本章全部
- **[A Simple, Fast Dominance Algorithm](https://www.cs.tufts.edu/~nr/cs257/archive/keith-cooper/dom14.pdf)** — Cooper、Harvey、Kennedy（Rice University）
  - **讀哪裡**：整篇，很好讀
  - **學到什麼**：`domtool.py` 兩個演算法的出處，以及怎麼把集合換成樹，做得更快
  - **前提知識**：本章的 `dominators` 與 `frontiers`
- **[Simple and Efficient Construction of Static Single Assignment Form](https://pp.ipd.kit.edu/uploads/publikationen/braun13cc.pdf)** — Braun 等，CC（2013）
  - **讀哪裡**：第 2 節的演算法
  - **學到什麼**：不算支配樹也能建出 SSA，適合在意編譯速度的 JIT；做 [練習 D](./practice-d-mini-jit.md) 時可以參考
  - **前提知識**：知道 phi 的作用，看得懂遞迴

### 官方文件

- **[LLVM Loop Terminology](https://llvm.org/docs/LoopTerminology.html)**
  - **讀哪裡**：「Loop Definition」與「Terminology」
  - **學到什麼**：header、latch、back edge 的正式定義，Part 2 會一直用到
  - **前提知識**：支配關係

- **本 repo 的 ssa_optimizations**：[支配關係](../ssa_optimizations/02-dominance.md) 補充後支配，[支配邊界](../ssa_optimizations/04-dominance-frontier.md) 有更完整的推導，[SSA 解構](../ssa_optimizations/06-ssa-deconstruction.md) 說明最後怎麼拆掉 phi。前提知識是本章。

我們已經兩次用到「反覆計算直到不變」：一次算支配，一次放 phi。下一章把這個模式變成通用工具。

→ [Ch 5 資料流分析：格與不動點](./05-dataflow-analysis.md)
