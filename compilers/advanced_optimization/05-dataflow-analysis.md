# Ch 5 — 資料流分析：格與不動點

> **目標**：能自己寫出一個資料流分析，說得出它為什麼一定會停、為什麼答案可以信，並判斷它在哪裡會不夠精確。

> **環境**：Python 3.10 以上（只用標準函式庫）；文末用到 clang 23.1.8，Linux x86-64。

## 為什麼需要這個？

最佳化有兩半。一半是「怎麼改」，例如把 `x * 8` 換成 `x << 3`。另一半是「憑什麼可以改」。後者幾乎都要回答一個跨越整個函式的問題：

- 這個變數之後還會被讀嗎？不會的話，算它的那行可以刪。
- 走到這一行時，`k` 是不是永遠等於 4？是的話，可以換成常數。
- 這個 `a * b` 剛剛是不是已經算過？是的話，不必再算。

程式沒有分支時，從頭讀到尾就有答案。有了分支和迴圈，路徑的數量可能是無限多條，逐條檢查行不通。

早期的編譯器替每個問題各寫一套特製演算法，正確性也各自論證。1973 年 Gary Kildall 在第一屆 POPL 發表的論文指出，這些問題有同一個骨架：在控制流程圖上傳遞「事實」，在匯合處合併，重複到不再改變為止。換一組事實和合併規則，就得到另一個分析。這個骨架就是**資料流分析（dataflow analysis）**。

> 本章的基本區塊、前驅與後繼都來自控制流程圖（CFG）。還不熟的話先看 [Ch 4 — CFG、支配關係與 SSA](./04-cfg-dominance-ssa.md)。

## 先建立直覺：在路口傳紙條

把每個基本區塊想成一個路口，每個路口有一位值班的人。他手上有一張紙條，寫著「走到這裡時，我知道哪些事」。

```
           ┌─────────┐
           │  entry  │   k 是 4
           └────┬────┘
                │ 「k=4」
                v
           ┌─────────┐
      ┌───>│  loop   │   收到兩張紙條，要合併
      │    └──┬───┬──┘
「k=?」│       │   └────────> done
      │       v
      │    ┌─────────┐
      └────┤  body   │   依收到的紙條，改寫成新的紙條
           └─────────┘
```

每個人做三件事：

1. 收齊上游的紙條，**合併**成一張。只有每條來路都同意的事才能留下。
2. 依自己區塊裡的指令，**改寫**紙條。
3. 紙條若和上次不同，通知下游重做。

沒有人再改紙條時，工作結束。

麻煩在迴圈：`loop` 要等 `body` 的紙條，`body` 又在等 `loop`。誰先開始？答案是先**樂觀地猜**，再用矛盾修正。這個比喻的限制在於：真人會漏看或猜錯就算了，而演算法必須證明自己「停得下來」而且「停下來時沒有錯」。後面的格與單調性就是用來保證這兩件事。

## 第一個例子：用手做活躍變數

**活躍變數（live variable）**：在某個程式點，如果存在一條往後的路徑，會在 `v` 被覆寫之前讀到它，`v` 在這個點就是活的（live）；否則是死的（dead）。

它有兩個直接用途。暫存器分配要知道哪些值同時活著，才能決定誰可以共用暫存器。死賦值消除則是刪掉「寫了但當下已死」的賦值。

看這個程式，它不是 SSA，同一個變數可以重複賦值：

```
entry:
  n = input
  i = 0
  s = 0
  dbg = n * 2
  jmp loop
loop:
  c = i < n
  br c body done
body:
  t = i * i
  s = s + t
  dbg = t + 1
  i = i + 1
  jmp loop
done:
  ret s
```

先看 `done`：它讀 `s`，所以進入 `done` 時 `s` 是活的。往回看 `body`，從最後一行往上走：

| 指令 | 這行之後活著 | 這行之前活著 |
|---|---|---|
| `i = i + 1` | `{i, s}` | `{i, s}`：`i` 先被殺掉，又因為被讀而加回來 |
| `dbg = t + 1` | `{i, s}` | `{i, s, t}`：`dbg` 不在集合裡，**這行是死的** |
| `s = s + t` | `{i, s, t}` | `{i, s, t}` |
| `t = i * i` | `{i, s, t}` | `{i, s}` |

（第一列的「之後」是假設 `loop` 需要 `{i, s}`，待會你會看到這正是演算法第一輪的猜測。）

資訊從後往前流，因為問題問的是「未來會不會用到」。這叫**後向分析（backward analysis）**。問「過去發生過什麼」的則是**前向分析（forward analysis）**，例如常數傳播。

每個區塊的規則可以寫成一條式子：

```
live-in(B) = use(B) ∪ (live-out(B) − def(B))
live-out(B) = 所有後繼 S 的 live-in(S) 的聯集
```

`use(B)` 是在 B 裡、被 B 自己寫入之前就讀到的變數；`def(B)` 是 B 寫入的變數。第一條就是「改寫紙條」，正式名稱是**轉移函數（transfer function）**。第二條是「合併紙條」，叫做 **meet**。

## 可以跑的框架

把共同骨架抽出來。以下存成 `dataflow.py`：

```python
from collections import deque

OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b,
       "*": lambda a, b: a * b, "<": lambda a, b: int(a < b)}

class CFG:
    """每行一個指令；標籤以冒號結尾；每個區塊最後一行是 br / jmp / ret。"""
    def __init__(self, text):
        self.blocks = {}
        for line in text.strip().splitlines():
            t = line.split()
            if len(t) == 1 and t[0].endswith(":"):
                cur = self.blocks.setdefault(t[0][:-1], [])
            elif t:
                cur.append(t)
        self.entry = next(iter(self.blocks))
        self.succ = {b: self._targets(ins[-1]) for b, ins in self.blocks.items()}
        self.pred = {b: [p for p in self.blocks if b in self.succ[p]]
                     for b in self.blocks}

    @staticmethod
    def _targets(term):
        return {"br": term[2:], "jmp": term[1:], "ret": []}[term[0]]

def defs_uses(ins):
    """回傳 (被寫的變數或 None, 被讀的變數集合)。"""
    if ins[0] == "jmp":
        return None, set()
    if ins[0] == "br":
        return None, {ins[1]}
    if ins[0] == "ret":
        dst, operands = None, ins[1:]
    else:
        dst, operands = ins[0], ins[2:]
    return dst, {x for x in operands if x.isidentifier() and x != "input"}

def solve(cfg, *, forward, boundary, top, meet, transfer, init=None, log=None):
    """回傳 (before, after)：依分析方向，轉移函數之前與之後的事實。
    init 是每個區塊的起始值，省略時用 top。"""
    sources = cfg.pred if forward else cfg.succ     # 從誰收集事實
    targets = cfg.succ if forward else cfg.pred     # 變了要通知誰
    before = {b: top for b in cfg.blocks}
    after = {b: top if init is None else init for b in cfg.blocks}
    order = list(cfg.blocks) if forward else list(reversed(cfg.blocks))
    work = deque(order)
    while work:
        b = work.popleft()
        x = top
        for s in sources[b]:
            x = meet(x, after[s])
        if (b == cfg.entry) if forward else (not cfg.succ[b]):
            x = meet(x, boundary)
        before[b] = x
        new = transfer(cfg.blocks[b], x)
        changed = new != after[b]
        if log is not None:
            log.append((b, x, new, changed))
        if changed:
            after[b] = new
            work.extend(t for t in targets[b] if t not in work)
    return before, after
```

`solve` 完全不知道「活躍」或「常數」是什麼。它只要六樣東西：CFG、方向、邊界值、`top`、`meet`、`transfer`。`work` 是**工作列表（worklist）**，放著需要重算的區塊。一個區塊的結果變了，只有依賴它的區塊需要重算，不必每輪掃過全部區塊。

活躍變數只剩下填空，存成 `liveness.py`：

```python
from dataflow import CFG, defs_uses, solve

PROG = """
entry:
  n = input
  i = 0
  s = 0
  dbg = n * 2
  jmp loop
loop:
  c = i < n
  br c body done
body:
  t = i * i
  s = s + t
  dbg = t + 1
  i = i + 1
  jmp loop
done:
  ret s
"""

def live_transfer(block, live_out):
    live = set(live_out)
    for ins in reversed(block):         # 後向：從最後一行往上走
        dst, uses = defs_uses(ins)
        live.discard(dst)               # 先殺掉定義
        live |= uses                    # 再加入使用；順序不能反
    return frozenset(live)

def liveness(cfg, log=None):
    after_live, before_live = solve(
        cfg, forward=False, boundary=frozenset(), top=frozenset(),
        meet=lambda a, b: a | b, transfer=live_transfer, log=log)
    return before_live, after_live      # 換回程式順序：live-in, live-out

def dead_assignments(cfg, live_out):
    for name, block in cfg.blocks.items():
        live = set(live_out[name])
        for ins in reversed(block):
            dst, uses = defs_uses(ins)
            if dst and dst not in live:
                yield name, " ".join(ins)
            live.discard(dst)
            live |= uses

if __name__ == "__main__":
    fmt = lambda s: "{" + ", ".join(sorted(s)) + "}"
    cfg, log = CFG(PROG), []
    live_in, live_out = liveness(cfg, log)
    print("step block  live-out     live-in      changed")
    for k, (b, out, in_, ch) in enumerate(log, 1):
        print(f"{k:<4} {b:<6} {fmt(out):<12} {fmt(in_):<12} {ch}")
    print()
    for b, text in dead_assignments(cfg, live_out):
        print(f"dead in {b}: {text}")
```

執行 `python3 liveness.py`：

```
step block  live-out     live-in      changed
1    done   {}           {s}          True
2    body   {}           {i, s}       True
3    loop   {i, s}       {i, n, s}    True
4    entry  {i, n, s}    {}           False
5    body   {i, n, s}    {i, n, s}    True
6    loop   {i, n, s}    {i, n, s}    False

dead in entry: dbg = n * 2
dead in body: dbg = t + 1
```

讀這張表：

- 第 2 步處理 `body` 時，`loop` 還沒算過，所以 live-out 是空的。這是**樂觀的猜測**：「先當作後面沒人要用任何東西」。
- 第 3 步 `loop` 發現需要 `{i, n, s}`，推翻了猜測，於是把 `entry` 和 `body` 排回去。`entry` 本來就還在列表裡，不會重複加入。
- 第 5 步 `body` 重算，多了 `n`。第 6 步 `loop` 再算一次，結果沒變，列表清空。

`n` 在 `body` 裡完全沒出現，卻在整個 `body` 期間都活著，因為下一圈的 `loop` 要用它。只看單一區塊看不到這件事。

不想自己寫分析也能驗證。clang 的靜態分析器有同樣的活躍變數分析。把上面的程式逐行改寫成 C（`s.c`）餵給它：

```
$ clang --analyze s.c
s.c:3:7: warning: Value stored to 'dbg' during its initialization is never read [deadcode.DeadStores]
    3 |   int dbg = n * 2;
      |       ^~~   ~~~~~
s.c:7:5: warning: Value stored to 'dbg' is never read [deadcode.DeadStores]
    7 |     dbg = t + 1;
      |     ^     ~~~~~
2 warnings generated.
```

它抓到的兩行，正是我們的兩行 dead。

## 底層機制：為什麼一定會停？

### 把紙條排成高低順序

看常數傳播裡「單一變數」可能的狀態：

```
            top            還沒看到任何值（最樂觀）
     /   /   |   \   \
 ... -1   0   1   2   3 ...   確定是這個常數
     \   \   |   /   /
            NAC            not a constant：不是常數（最保守）
```

這種「任兩個元素都有唯一合併結果」的偏序結構叫做**格（lattice）**。嚴格說，格要求 meet 與它的對偶 join 都存在；資料流分析只用到其中一個，文獻上常叫半格（semilattice）。合併兩張紙條，就是取兩者共同的最高下界：

| a | b | a ⊓ b |
|---|---|---|
| top | 7 | 7 |
| 7 | 7 | 7 |
| 7 | 8 | NAC |
| 7 | NAC | NAC |

整個函式有很多變數，狀態就是「每個變數各一格」的組合，合併時逐變數進行。

活躍變數的格是變數集合。空集合在最上面，因為它做出最大膽的宣稱「全部都死了，都能刪」。meet 是聯集，每次合併都往「更多變數活著」走，也就是往下走。

### 終止的兩個條件

- **單調（monotone）**：轉移函數收到較低的輸入，不能吐出較高的輸出。寫成式子是 `x ⊑ y ⇒ f(x) ⊑ f(y)`。
- **有限高度（finite height）**：從 top 往下走，最多幾步就到底。

所有值從 top 開始。因為單調，每個區塊的輸出只會往下，不會回頭。因為高度有限，每個輸出只能下降有限次。工作列表只在輸出真的改變時才加入新項目，所以迴圈必然結束。

這也給出成本上限。設有 `N` 個區塊、`E` 條邊、格高為 `h`，每個輸出最多變 `h` 次，每次通知相鄰的邊，所以轉移函數最多執行 `N + h·E` 次。常數傳播有 `V` 個變數，每個變數最多下降兩次（top → 常數 → NAC），`h = 2V`。這是最壞情況；上面的例子只跑了 6 次。

這兩個條件少一個就會壞。拿掉單調性，用一個把 0 變 1、把 1 變 0 的轉移函數套在迴圈上，實際跑出來會一直擺盪：

```
still oscillating after 10 transfers: [1, 0, 1, 0, 1, 0]
```

拿掉有限高度的情況，留到「進階」一節。

## 底層機制：為什麼答案可以信？

停下來不代表正確。我們要的保證是**健全（sound）**：分析說「`k` 必定是 4」時，實際執行的任何路徑都不能有反例。反過來，分析可以說「不知道」，那只是少做一點最佳化。

這個論證分兩段。

1. **單步正確**：每個轉移函數都忠實描述它的指令，每次 meet 的結果都不會比任何一個輸入更樂觀。
2. **停止時處處一致**：列表清空時，每個區塊的紙條都等於「合併上游、再套轉移函數」的結果。這樣的狀態叫做**不動點（fixpoint）**。

接著對執行步數做歸納。程式剛進入 `entry` 時，邊界值描述了真實狀態。如果走了 `n` 步時紙條是對的，第 `n+1` 步走的邊一定也被 meet 納入考慮，所以下一張紙條也是對的。於是任何有限長度的執行都被涵蓋，包含迴圈跑一百萬圈。

注意：**跑到一半的結果不能用**。上面第 2 步的 `body` 說 `n` 是死的，那是錯的。樂觀演算法只有在到達不動點後才有意義。編譯器若因為時間預算提前中止，必須把結果整個丟掉，或退回最保守的值。

### 樂觀與悲觀的起點

既然中途結果不能用，為什麼不從最保守的值開始？那樣隨時停都正確。

我們用**可用運算式（available expressions）**比較：某個運算式在每條來路上都算過，而且之後運算元沒被改寫，就叫做可用。下面的 `avail.py` 中，`a * b` 在迴圈前算過，迴圈裡沒人改 `a` 或 `b`，所以 `done` 的那次計算是多餘的。`solve` 的 `init` 參數讓我們替換起始值：

```python
from dataflow import CFG, defs_uses, solve

PROG = """
entry:
  a = input
  b = input
  n = input
  x = a * b
  i = 0
  jmp loop
loop:
  i = i + 1
  c = i < n
  br c loop done
done:
  z = a * b
  ret z
"""

def exprs(block):
    return {tuple(i[2:]) for i in block if len(i) == 5}

def transfer(block, avail):
    avail = set(avail)
    for ins in block:
        if len(ins) == 5:
            avail.add(tuple(ins[2:]))
        dst, _ = defs_uses(ins)
        avail = {e for e in avail if dst not in e}   # 運算元被改寫，運算式失效
    return frozenset(avail)

cfg = CFG(PROG)
universe = frozenset(set().union(*map(exprs, cfg.blocks.values())))
for name, init in (("optimistic", universe), ("pessimistic", frozenset())):
    before, _ = solve(cfg, forward=True, boundary=frozenset(), top=universe,
                      init=init, meet=lambda a, b: a & b, transfer=transfer)
    print(f"{name:<12}", {b: [" ".join(e) for e in sorted(before[b])]
                          for b in ("loop", "done")})
```

```
optimistic   {'loop': ['a * b'], 'done': ['a * b', 'i < n']}
pessimistic  {'loop': [], 'done': ['i < n']}
```

`loop` 的前驅是 `entry` 和它自己。悲觀起點先假設 `loop` 的輸出「什麼都不可用」，取交集時 `a * b` 立刻被刪掉；`loop` 自己不計算 `a * b`，於是輸出裡也沒有它，正好印證了一開始的假設。這個答案沒有錯，但悲觀的假設自我實現，永遠學不到真相。

兩者都是不動點。從 top 出發得到的是**最大不動點（maximal fixpoint, MFP）**，也就是在這套轉移函數下最精確的一個。這就是主流做法選樂觀起點的原因。

## 第二個分析：常數傳播

方向換成前向，格換成每個變數一個 top／常數／NAC。存成 `constprop.py`：

```python
NAC = "NAC"     # not a constant：格的底。變數不在 dict 裡代表 top（還沒看到任何值）

def meet_val(a, b):
    if a is None: return b              # top ⊓ x = x
    if b is None: return a
    return a if a == b else NAC         # 相同常數保留，不同就掉到底

def meet_env(a, b):
    return {v: meet_val(a.get(v), b.get(v)) for v in a.keys() | b.keys()}

def value(tok, env):
    return int(tok) if tok.lstrip("-").isdigit() else env.get(tok)

def const_transfer(block, env_in):
    env = dict(env_in)
    for ins in block:
        if ins[0] in ("br", "jmp", "ret"):
            continue
        dst, rhs = ins[0], ins[2:]
        if rhs == ["input"]:
            env[dst] = NAC
        elif len(rhs) == 1:
            v = value(rhs[0], env)
            if v is not None: env[dst] = v
        else:
            a, b = value(rhs[0], env), value(rhs[2], env)
            if NAC in (a, b): env[dst] = NAC
            elif a is not None and b is not None: env[dst] = OPS[rhs[1]](a, b)
    return env

def constprop(cfg, log=None):
    return solve(cfg, forward=True, boundary={}, top={},
                 meet=meet_env, transfer=const_transfer, log=log)
```

檔案開頭是 `from dataflow import CFG, OPS, solve`。測試程式裡，`k` 每圈都被重新計算，但繞一圈又回到 4：

```
entry:
  n = input
  k = 4
  i = 0
  jmp loop
loop:
  c = i < n
  br c body done
body:
  k2 = k * 2
  k = k2 - 4
  i = i + 1
  jmp loop
done:
  r = k + 1
  ret r
```

和 `liveness.py` 一樣把 `log` 印出來，欄位依序是步驟、區塊、進入時、離開時、是否改變：

```
1  entry  in: (top)                          out: i=0 k=4 n=NAC                        True
2  loop   in: i=0 k=4 n=NAC                  out: c=NAC i=0 k=4 n=NAC                  True
3  body   in: c=NAC i=0 k=4 n=NAC            out: c=NAC i=1 k=4 k2=8 n=NAC             True
4  done   in: c=NAC i=0 k=4 n=NAC            out: c=NAC i=0 k=4 n=NAC r=5              True
5  loop   in: c=NAC i=NAC k=4 k2=8 n=NAC     out: c=NAC i=NAC k=4 k2=8 n=NAC           True
6  body   in: c=NAC i=NAC k=4 k2=8 n=NAC     out: c=NAC i=NAC k=4 k2=8 n=NAC           True
7  done   in: c=NAC i=NAC k=4 k2=8 n=NAC     out: c=NAC i=NAC k=4 k2=8 n=NAC r=5       True
8  loop   in: c=NAC i=NAC k=4 k2=8 n=NAC     out: c=NAC i=NAC k=4 k2=8 n=NAC           False
```

第 2 步是關鍵。`loop` 第一次被處理時，`body` 的輸出還是 top，meet 直接採用 `entry` 的 `k=4`。帶著這個猜測走過 `body`，算出來的 `k` 仍是 4，猜測得到證實。`i` 就沒這麼幸運：第 5 步 0 遇上 1，掉到 NAC。

結論是 `r = k + 1` 一定等於 5，即使 `k` 在迴圈裡被「改寫」了無數次。

## 精確度會在哪裡流失

同一個檔案還有這個菱形：

```
DIAMOND = """
entry:
  p = input
  br p left right
left:
  x = 1
  y = 2
  jmp join
right:
  x = 2
  y = 1
  jmp join
join:
  z = x + y
  ret z
```

```
DIAMOND join out: p=NAC x=NAC y=NAC z=NAC
```

兩條路徑上的 `z` 都是 3，分析卻回答 NAC。因為框架在匯合處**先合併、再計算**：`x` 是 1 或 2，掉到 NAC；`y` 也是；兩個 NAC 相加就沒救了。

如果改成**先沿每條路徑算完、再合併**，會得到 3。這叫做 meet over all paths（MOP）解。滿足 `f(x ⊓ y) = f(x) ⊓ f(y)` 的轉移函數稱為可分配的（distributive），此時 MFP 等於 MOP，先合併沒有損失。活躍變數與可用運算式都可分配；常數傳播不可分配，菱形就是反例。

為什麼不直接算 MOP？迴圈的路徑有無限多條，而 Kam 與 Ullman 在 1977 年證明，對一般的單調框架，不存在能算出 MOP 的演算法。編譯器選擇 MFP，用一點精確度換取保證停止。LLVM 會從別的方向補救，例如 [Ch 6](./06-scalar-optimizations.md) 的 SCCP 會跳過走不到的邊。

## 對比與取捨：四個經典分析

方向和 may／must 兩個選擇，組合出經典的四格：

| 分析 | 方向 | 種類 | meet | 起始 top | 用途 |
|---|---|---|---|---|---|
| 活躍變數 | 後向 | may | 聯集 | 空集合 | 死賦值消除、暫存器分配 |
| 到達定義 | 前向 | may | 聯集 | 空集合 | 這裡讀到的值可能是哪幾行寫的 |
| 可用運算式 | 前向 | must | 交集 | 全部運算式 | 消除重複計算 |
| 非常忙碌運算式 | 後向 | must | 交集 | 全部運算式 | 把計算往前提 |

**may** 分析回答「有沒有任何一條路徑會」，用聯集。**must** 分析回答「是不是每一條路徑都會」，用交集。

判斷該用哪一種，看「說錯哪一邊會出事」。活躍變數若漏報一個活的變數，會刪掉有用的程式碼，所以有一條路徑用到就必須算活。可用運算式若多報一個，會讀到沒算過的值，所以每條路徑都要有。

> **方向的慣例**：編譯器文獻多半像本章這樣，top 是最樂觀，用 meet 往下走。抽象詮釋（abstract interpretation）的文獻把圖倒過來，bottom 是「走不到」，用 join 往上走，top 是「什麼都有可能」。Clang 的資料流文件用後者。兩者等價，但讀文章前先確認作者站在哪一邊。

## 用執行來檢查分析

證明之外，也可以叫程式自己出來對質。寫一個小直譯器執行這些程式，每次進入區塊前呼叫一個檢查函式。以下是其中兩個檢查（節錄，直譯器本身是練習 3）：

```python
    def check_const(b, env):
        global checks
        for v, c in consts[b].items():
            if c != NAC and v in env:
                checks += 1
                assert env[v] == c, (b, v, c, env[v])

    def trash_dead(b, env):             # 把分析說「死了」的變數寫成垃圾
        for v in env:
            if v not in live_in[b]:
                env[v] = rng.randrange(10**6)
```

`check_const` 核對所有「必定是常數」的宣稱。`trash_dead` 更狠：分析說誰死了，就把誰寫成亂數，最後的回傳值仍必須和沒動手腳時相同。三個程式各用 20 個輸入跑過，結果是：

```
ok, 800 constant claims checked
```

把 `live_transfer` 裡「先殺定義、再加使用」兩行對調，這個檢查就會抓到：

```
Traceback (most recent call last):
  ...
    assert run(cfg, inp, trash_dead) == want
AssertionError
```

因為 `s = s + t` 裡的 `s` 被加入後又被殺掉，分析誤以為舊的 `s` 沒人要。測試只能找到反例，不能證明沒有錯。但這種「讓分析的宣稱接受執行檢驗」的想法非常有用，[Ch 35](./35-compiler-fuzzing.md) 會用同樣的精神測試真正的編譯器。

## 踩雷集錦

1. **「從保守值開始比較安全，結果一樣」**：安全是對的，一樣是錯的。遇到迴圈，悲觀起點會自我實現，`avail.py` 第二行就漏掉了 `a * b`。
2. **「分析跑到一半先拿來用」**：樂觀演算法的中間值是未證實的猜測。提前中止就要丟掉結果。
3. **「must 分析的起始值也填空集合」**：對交集來說，空集合是最底，不是 top。除了 `entry` 的邊界值以外，其他區塊要填全集。
4. **「轉移函數的順序無所謂」**：`s = s + t` 同時讀寫 `s`。後向分析要先移除定義再加入使用，前向的可用運算式要先加入運算式再移除被改寫的。
5. **「分析說 NAC 代表它真的會變」**：NAC 只是「我無法證明它是常數」。菱形例子裡的 `z` 永遠是 3。把「不知道」當成「否」，是使用分析結果時最常見的錯。
6. **「沒有出口的函式也能照抄這套後向分析」**：`solve` 把沒有後繼的區塊當作後向邊界。`while (1)` 沒有這種區塊，邊界完全用不上。對活躍變數沒有影響；對後向的 must 分析，全集會一路留下來，要不要接受得另外決定。

## 進階：格的高度無限怎麼辦

把「是不是常數」換成「落在哪個範圍」，就是**區間分析（interval analysis）**。計數器 `i` 從 0 開始，每圈加 1，條件是 `i < n`，`n` 是輸入。假設轉移函數不利用迴圈條件，迴圈頭的區間會這樣變化（取前 12 步就放棄）：

```
plain [(0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 6), (0, 7), (0, 8), (0, 9), (0, 10), (0, 11)] gave up
```

每一步都單調，但這條鏈沒有底。（真實的 32 位元整數有底，但要走約 21 億步，和不會停沒有兩樣。）

標準解法是**加寬（widening）**：在迴圈頭比較新舊區間，哪一邊還在擴張，就直接把那一邊推到無限大。

```
widening [(0, 0), (0, inf), (0, inf)] converged
```

三步收斂，代價是上界的資訊全沒了。加寬由 Patrick 與 Radhia Cousot 在 1977 年的抽象詮釋論文中提出。實務上會再配合迴圈條件把範圍收窄（narrowing）。

這不是冷門理論。JavaScript 引擎用範圍分析決定能不能刪掉陣列邊界檢查。範圍算得太樂觀，記憶體安全就跟著破掉。[Ch 33](./33-range-analysis-bce.md) 與 [Ch 37](./37-jit-vulnerabilities.md) 會回到這裡。

### SSA 讓資料流變稀疏

本章的狀態是「每個區塊 × 每個變數」，叫做**密集（dense）**分析。一千個變數穿過一千個區塊，即使多數區塊沒碰到它們，也要抄來抄去。

SSA 形式下，每個變數只有一個定義，它的常數值不會因位置而異。每個變數記一個格值就夠了，資訊沿著「定義到使用」的邊直接傳遞，這叫**稀疏（sparse）**分析。LLVM 的多數純量最佳化屬於這一種。但活躍變數問的是「在某一點」的性質，仍然需要每個區塊各記一份；LLVM 在產生機器碼、離開 SSA 的階段會用到它。

## 動手練習

1. 把 `body` 裡的 `k = k2 - 4` 改成 `k = k2 - 3`，先用紙筆推 `r` 的結果，再執行確認。
2. 仿照 `avail.py`，用 `solve` 寫出到達定義。事實是 `(變數, 區塊, 行號)` 的集合，寫入變數時先移除該變數的其他定義。在 `liveness.py` 的程式上，進入 `loop` 時 `i` 應該有兩個到達定義。
3. 寫出上一節的直譯器：用 dict 存變數，從 `entry` 開始逐行執行，遇到 `br`／`jmp` 換區塊，遇到 `ret` 回傳。接著故意把 `live_transfer` 改錯，確認 `trash_dead` 抓得到。

<details>
<summary>練習 1 解答</summary>

第一圈算出 `k = 4 * 2 - 3 = 5`，和 `entry` 的 4 在 `loop` 相遇，掉到 NAC，`r` 也跟著是 NAC。

</details>

## 本章重點整理

- 資料流分析有四個旋鈕：方向、格、meet、轉移函數。求解器只有一份。
- 單調加上有限高度保證停止；不動點加上單步正確保證健全。
- 從 top 出發的樂觀解法才能穿過迴圈，但只有走到不動點才能使用。
- MFP 可能比 MOP 粗糙，常數傳播的菱形就是例子。
- 高度無限的格要靠加寬強迫收斂，代價是精確度。

## 自我檢核

- [ ] 不看筆記，能不能向同事說明「為什麼有迴圈也不會跑不完」？兩個條件各自防止什麼？
- [ ] 如果要設計「這個指標在這裡必定非 null」的分析，方向、meet 與起始值各是什麼？說錯哪一邊會出事？
- [ ] 能不能畫出一個五行以內的 CFG，讓悲觀起點輸給樂觀起點？
- [ ] 被問到「`z` 明明是 3，編譯器為什麼看不出來」，你怎麼回答？
- [ ] 什麼情況下你會拒絕使用一份資料流分析的結果？

## 延伸閱讀

### 論文

- **[A Unified Approach to Global Program Optimization](https://doi.org/10.1145/512927.512945)** — Gary A. Kildall，POPL 1973
  - **核心貢獻**：把常數傳播、共同子運算式、活躍變數統一成同一個工作列表演算法。
  - **讀哪裡**：先讀常數傳播的引例與演算法本體；證明可以跳過。前提是看懂本章的 `solve`，它就是同一個東西。
- **[Abstract Interpretation: a Unified Lattice Model…](https://www.di.ens.fr/~cousot/COUSOTpapers/POPL77.shtml)** — Patrick Cousot、Radhia Cousot，POPL 1977
  - **核心貢獻**：說明分析是「程式在抽象世界裡的執行」，並提出加寬。
  - **讀哪裡**：引言，以及談加寬與區間的段落。數學密度高，先讀完下面的教科書再回來比較順。

### 官方文件

- **[Data flow analysis: an informal introduction](https://clang.llvm.org/docs/DataFlowAnalysisIntro.html)** — Clang 文件
  - **讀哪裡**：「Data flow analysis」整節，再挑「Example: finding dead stores」對照本章。它用 join 往上走，方向和本章相反。
  - **學到什麼**：同一套框架如何做成實用的 C++ 檢查工具。前提知識是本章加上一點 C++。

### 書籍

- **[Static Program Analysis](https://cs.au.dk/~amoeller/spa/)** — Anders Møller、Michael I. Schwartzbach（Aarhus University，免費 PDF，持續更新）
  - **讀哪裡**：格理論、單調框架的資料流分析、加寬三章。
  - **學到什麼**：本章省略的完整證明，以及跨函式分析。需要能讀集合記號。

分析給了我們事實。下一章把事實換成實際的改寫：LLVM 的四個純量 pass 如何各自使用資料流，又如何替彼此製造機會。

→ [Ch 6 純量最佳化：SCCP、GVN、DCE](./06-scalar-optimizations.md)
