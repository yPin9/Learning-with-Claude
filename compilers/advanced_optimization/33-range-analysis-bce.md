# Ch 33 — 範圍分析與邊界檢查消除

> **目標**：能手算一段迴圈裡每個變數的區間，寫出有 widening、narrowing 與分支精煉的區間分析，並用它安全地刪掉多餘的邊界檢查；同時知道這個分析錯一格會發生什麼事。

> **環境**：Python 3.10、clang/opt 23.1.8、Node 26.15.1（V8 14.6.202.34），WSL2 Ubuntu 22.04，Ryzen 7 5700G。

## 為什麼需要這個？

記憶體安全的語言會在每次陣列存取前檢查索引：

```
if (!(0 <= i && i < a.length)) 丟例外 / panic / deopt;
讀 a[i]
```

單次檢查是一個比較加一個分支，不貴。代價在別的地方：檢查讓迴圈多了出口，而且丟例外是可觀察的行為，**前面的寫入必須已經完成、後面的寫入必須還沒發生**。這會限制重排與向量化。

C 的做法是不檢查，把責任交給程式設計師，結果就是幾十年的緩衝區溢位。安全語言的做法是保留檢查，再請編譯器把**能證明一定成立**的刪掉，這叫**邊界檢查消除（bounds check elimination，BCE）**。

```c
for (i = 0; i < n; i++) s += a[i];     // 長度就是 n
```

人一眼看出檢查是多餘的。編譯器怎麼「看出來」？它要算出 `i` 在這一行可能是哪些值。最常用的答案形式是一個區間 `[lo, hi]`，這就是**範圍分析（range analysis）**，也叫區間分析（interval analysis）。

理論基礎來自 Cousot 夫婦 1977 年的抽象解釋（abstract interpretation）：用一個比較粗的世界模擬程式，只要粗的世界永遠涵蓋真實世界，結論就可信。本章的 widening 與 narrowing 都出自那篇論文。

## 先建立直覺

想像你要替一條路設限高桿。你不可能量過每台車，只知道「經過這裡的車，高度在 2 到 4 公尺之間」。

- 說「2 到 5 公尺」：也對，只是沒那麼有用。橋淨高 4.5 公尺，你得多做一次現場檢查。
- 說「2 到 3 公尺」：**錯了**。有人依此拆掉檢查，4 公尺的車就撞上去。

兩種誤差的後果完全不對稱：

```
        真實可能的值      ├────────────┤
 太寬（安全、不精確）  ├──────────────────────┤     → 少刪幾個檢查，慢一點
 太窄（不健全）           ├───────┤                 → 刪掉不該刪的檢查，越界
```

範圍分析的鐵律是**寧寬勿窄**。每一個設計都要問：這個結果有沒有涵蓋所有可能？

## 區間格

[Ch 5](./05-dataflow-analysis.md) 說過，資料流分析需要一個格、一個合併運算，與每條指令的轉移函數。區間的版本是：

| 元素 | 意思 |
|---|---|
| ⊥（bottom） | 沒有任何值，程式到不了這裡 |
| `[lo, hi]` | 介於兩者之間，含端點 |
| ⊤（top）= `[-2³¹, 2³¹-1]` | 任何 int32 都可能 |

- **合併（join）**：兩條路徑匯合，取涵蓋兩者的最小區間。`[0,3] ⊔ [10,12] = [0,12]`。中間的 4 到 9 是憑空多出來的，這就是不精確的來源。
- **交集（meet）**：得知新事實時縮小。`[0,12] ⊓ [5,20] = [5,12]`。

轉移函數照端點計算：

| 運算 | 結果 | 注意 |
|---|---|---|
| `x + y` | `[x.lo+y.lo, x.hi+y.hi]` | 可能超出 int32 就回到 ⊤ |
| `x - y` | `[x.lo-y.hi, x.hi-y.lo]` | 減數的端點要**交叉** |
| `x * y` | 四個端點乘積的最小與最大 | 負數會翻轉大小 |
| `x & m`，m 是非負常數 | `[0, m]`，`x` 非負時可再取 `min(m, x.hi)` | 不論 `x` 是什麼都成立 |

最後一列很有用：`t[i & 15]` 配上長度 16 的表，不必知道 `i` 的任何事。

第一列的「回到 ⊤」最容易忘。int32 會環繞，`2147483647 + 1` 是 `-2147483648`。用無限精度的數學算出 `[1, 2147483648]` 再截斷成 `[1, 2147483647]`，就漏掉了那個負數。

## 底層機制一：從分支學到東西

光看賦值，`i` 只會變大。真正提供上界的是分支：

```
          i ∈ [0, 100]
        if (i < 100)
        ┌────┴─────┐
      成立         不成立
   i ∈ [0, 99]    i ∈ [100, 100]
```

**同一個變數在不同的邊上有不同範圍。** 分析因此把環境掛在 CFG 的邊上，而不是掛在變數上。規則是把條件轉成區間再取交集：

| 條件成立 | `x` 縮小成 |
|---|---|
| `x < y` | `x ⊓ [-∞, y.hi - 1]` |
| `x <= y` | `x ⊓ [-∞, y.hi]` |
| `x > y` | `x ⊓ [y.lo + 1, +∞]` |
| `x >= y` | `x ⊓ [y.lo, +∞]` |

不成立的邊用相反的條件：`<` 的反面是 `>=`。`y` 也可以反過來精煉。注意用的是 `y.hi`，不是 `y` 的某個代表值：`y` 最大可能是 `y.hi`，所以 `x` 最多到 `y.hi - 1`。

那個 **`- 1`** 就是整章的要害。放進 `<=` 的那一列，分析就會宣稱一個太窄的範圍。

## 底層機制二：widening 與 narrowing

迴圈讓分析必須迭代。`for (i = 0; i < 100; i++)` 在迴圈頭的範圍是：

```
第 1 輪 [0,0]   第 2 輪 [0,1]   第 3 輪 [0,2]  ...  第 101 輪 [0,100]
```

它會停，但要 101 輪。上界若是 10 億，就要 10 億輪。Ch 5 的終止論證靠「格的高度有限」，區間格的高度雖有限，卻是 2³² 級的，實務上等於不會停。

**Widening** 是刻意跳過去：在迴圈頭，若某一端這次又變動了，就直接推到極限。

```
 [0,0]  →  看到上界在長大  →  [0, 2147483647]    一步到底，保證很快停
```

結果一定太寬，但仍然涵蓋真實值，所以安全。接著 **narrowing** 往回收：不再推極限，重算一兩輪普通的轉移函數，讓分支條件把範圍切回來。

```
 迴圈頭 [0, MAX] ─ i<100 ─▶ 本體 [0,99] ─ i+1 ─▶ [1,100]
 迴圈頭重算 = [0,0] ⊔ [1,100] = [0,100]
```

從一個安全的結果往下走，每一步仍然安全，所以 narrowing **隨時可以停**，停早了只是不夠精確。

## 可以跑的實作

```python
# ranges.py：區間分析 + 邊界檢查消除（BCE）
I32_MIN, I32_MAX = -2**31, 2**31 - 1
TOP = (I32_MIN, I32_MAX)                      # 32 位元整數的「什麼都可能」

def join(a, b):
    if a is None: return b                    # None 是 bottom：這裡到不了
    if b is None: return a
    return (min(a[0], b[0]), max(a[1], b[1]))
def meet(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None
def widen(old, new):                          # 哪一端還在動，就直接推到底
    if old is None: return new
    if new is None: return old
    return (old[0] if new[0] >= old[0] else I32_MIN,
            old[1] if new[1] <= old[1] else I32_MAX)

def clamp(lo, hi):                            # 可能溢位就放棄，回到 TOP
    return (lo, hi) if I32_MIN <= lo and hi <= I32_MAX else TOP
def transfer(op, x, y):
    if op == "add": return clamp(x[0] + y[0], x[1] + y[1])
    if op == "sub": return clamp(x[0] - y[1], x[1] - y[0])
    if op == "mul":
        c = [p * q for p in x for q in y]
        return clamp(min(c), max(c))
    if op == "and" and y[0] == y[1] >= 0:     # x & 常數遮罩
        return (0, min(y[1], x[1]) if x[0] >= 0 else y[1])
    return TOP

NEG = {"<": ">=", ">=": "<", "<=": ">", ">": "<="}
def refine(x, op, y):
    """已知 x op y 成立，回傳縮小後的 x。None 代表這條邊走不到。"""
    if op == "<":  return meet(x, (I32_MIN, y[1] - 1))
    if op == "<=": return meet(x, (I32_MIN, y[1]))
    if op == ">":  return meet(x, (y[0] + 1, I32_MAX))
    if op == ">=": return meet(x, (y[0], I32_MAX))
FLIP = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}

class Analysis:
    def __init__(self, prog, widening=True, narrowing=2, refine=refine):
        self.p, self.widening, self.refine = prog, widening, refine
        self.steps, self.log = 0, []
        self.inp = {b: None for b in prog}    # 每個 block 入口的環境
        self.edge = {}                        # (來源, 目的) -> 環境
        self.solve(narrowing)
    def get(self, env, v): return (v, v) if isinstance(v, int) else env.get(v, TOP)
    def step(self, env, ins):                 # 一條指令的轉移函數，直接改 env
        if ins[0] == "param": env[ins[1]] = ins[2]
        elif ins[0] == "check":               # 通過檢查之後，索引必定合法
            legal = (0, self.get(env, ins[2])[1] - 1)
            r = meet(self.get(env, ins[1]), legal)
            if isinstance(ins[1], str) and r: env[ins[1]] = r
        elif ins[0] == "mov": env[ins[1]] = self.get(env, ins[2])
        else:
            op, dst, x, y = ins
            env[dst] = transfer(op, self.get(env, x), self.get(env, y))
    def flow(self, b):
        """算出離開 b 的每條邊帶出去的環境。"""
        env, t = dict(self.inp[b]), self.p[b]["term"]
        for ins in self.p[b]["code"]: self.step(env, ins)
        if t[0] == "jmp": yield t[1], env
        if t[0] == "br":
            _, x, op, y, yes, no = t
            for target, o in ((yes, op), (no, NEG[op])):
                e = dict(env); rx, ry = self.get(env, x), self.get(env, y)
                nx, ny = self.refine(rx, o, ry), self.refine(ry, FLIP[o], rx)
                if nx is None or ny is None: e = None
                else:
                    if not isinstance(x, int): e[x] = nx
                    if not isinstance(y, int): e[y] = ny
                yield target, e
    def merged(self, b):
        envs = [e for (s, d), e in self.edge.items() if d == b and e is not None]
        if not envs: return None
        keys = set.intersection(*(set(e) for e in envs))
        out = {}
        for k in keys:
            r = None
            for e in envs: r = join(r, e[k])
            out[k] = r
        return out
    def solve(self, narrowing):
        entry = next(iter(self.p)); self.inp[entry] = {}
        work = [entry]
        while work:                           # 上升階段：只會變大
            b = work.pop(0); self.steps += 1
            for d, e in self.flow(b):
                self.edge[b, d] = e
                new, old = self.merged(d), self.inp[d]
                if new is None: continue
                if self.widening and self.p[d].get("loop") and old is not None:
                    new = {k: widen(old[k], new[k]) for k in new if k in old}
                if new != old:
                    self.inp[d] = new
                    if self.p[d].get("loop"): self.log.append(dict(new))
                    if d not in work: work.append(d)
        for _ in range(narrowing):            # 下降階段：重算幾輪，拿回精度
            for b in self.p:
                if self.inp[b] is None: continue
                for d, e in self.flow(b): self.edge[b, d] = e
                if b != entry: self.inp[b] = self.merged(b)
    def eliminate(self):
        """回傳可以刪掉的檢查，以 (block, 指令位置) 表示。"""
        gone = set()
        for b, blk in self.p.items():
            if self.inp[b] is None: continue
            env = dict(self.inp[b])
            for k, ins in enumerate(blk["code"]):
                if ins[0] == "check":
                    i, n = self.get(env, ins[1]), self.get(env, ins[2])
                    if 0 <= i[0] and i[1] < n[0]: gone.add((b, k))
                self.step(env, ins)
        return gone

def run(prog, args, gone=(), fuel=100000):
    """直譯執行；被刪掉的檢查不做，但會記錄真正越界的次數。"""
    env, b, silent = dict(args), next(iter(prog)), 0
    val = lambda v: v if isinstance(v, int) else env[v]
    ops = {"add": lambda x, y: x + y, "sub": lambda x, y: x - y,
           "mul": lambda x, y: x * y, "and": lambda x, y: x & y}
    cmp = {"<": lambda x, y: x < y, "<=": lambda x, y: x <= y,
           ">": lambda x, y: x > y, ">=": lambda x, y: x >= y}
    while True:
        for k, ins in enumerate(prog[b]["code"]):
            fuel -= 1
            if ins[0] == "check":
                if not 0 <= val(ins[1]) < val(ins[2]):
                    if (b, k) not in gone: return "攔下越界", silent
                    silent += 1               # 檢查被刪了，沒人攔
            elif ins[0] == "mov": env[ins[1]] = val(ins[2])
            elif ins[0] != "param":           # 模擬 int32 環繞
                r = ops[ins[0]](val(ins[2]), val(ins[3]))
                env[ins[1]] = (r + 2**31) % 2**32 - 2**31
        t = prog[b]["term"]
        if t[0] == "ret" or fuel <= 0: return "正常結束", silent
        b = t[1] if t[0] == "jmp" else (t[4] if cmp[t[2]](val(t[1]), val(t[3])) else t[5])
```

三個設計理由：

- **環境掛在邊上**（`self.edge`），因為分支兩側的範圍不同。
- **只在標了 `loop` 的 block 做 widening。** 每個 block 都做也安全，但會白白丟掉精度。
- **`check` 本身也提供資訊**：程式若通過檢查，索引必定合法，所以之後同一個索引的檢查是多餘的。

示範程式：

```python
# ranges_demo.py
import random
from ranges import Analysis, run, refine, meet, I32_MIN, TOP

def loop(limit, length, op="<", step=1, params=()):
    """for (i = 0; i op limit; i += step) a[i];   陣列長度是 length"""
    return {
        "entry": {"code": [*params, ("mov", "i", 0)], "term": ("jmp", "head")},
        "head":  {"code": [], "loop": True, "term": ("br", "i", op, limit, "body", "exit")},
        "body":  {"code": [("check", "i", length), ("add", "i", "i", step)], "term": ("jmp", "head")},
        "exit":  {"code": [], "term": ("ret",)},
    }
def at_check(a, block="body"):
    env = dict(a.inp[block]); return env["i"]

print("== 1. 迴圈 i < 100，長度 100")
p = loop(100, 100)
for w, n in ((False, 0), (True, 0), (True, 2)):
    a = Analysis(p, widening=w, narrowing=n)
    print(f"widening={w!s:<5} narrowing={n}: 處理 {a.steps:>3} 個 block，"
          f"迴圈頭 {a.inp['head']['i']}，檢查點 {at_check(a)}，出口 {at_check(a, 'exit')}，可刪 {a.eliminate()}")

print("== 2. 界線差一：i <= 100")
a = Analysis(loop(100, 100, "<="))
print("檢查點 i =", at_check(a), "可刪", a.eliminate(), "執行：", run(loop(100, 100, "<="), {}, a.eliminate()))

print("== 3. 長度是參數 n，i < n")
q = loop("n", "n", params=[("param", "n", (0, 1000))])
a = Analysis(q)
print("檢查點 i =", at_check(a), " n =", a.inp["body"]["n"], "可刪", a.eliminate())

print("== 4. 加法可能環繞：if (x >= 0 && x + 1 < 100) a[x + 1]")
r = {
    "entry": {"code": [("param", "x", TOP)], "term": ("br", "x", ">=", 0, "next", "exit")},
    "next":  {"code": [("add", "i", "x", 1)], "term": ("br", "i", "<", 100, "body", "exit")},
    "body":  {"code": [("check", "i", 100)], "term": ("ret",)},
    "exit":  {"code": [], "term": ("ret",)},
}
a = Analysis(r)
print("檢查點 i =", at_check(a), "可刪", a.eliminate(), " x = 2^31-1 時：", run(r, {"x": 2**31 - 1}, a.eliminate()))

print("== 5. 把精煉寫錯一格")
def bad_refine(x, op, y):
    if op == "<=": return meet(x, (I32_MIN, y[1] - 1))      # 錯：<= 當成 <
    return refine(x, op, y)
b = loop(100, 100, "<=")
a = Analysis(b, refine=bad_refine)
print("分析宣稱 i =", at_check(a), "可刪", a.eliminate(), "執行：", run(b, {}, a.eliminate()))

print("== 6. 隨機比對：分析宣稱可刪的檢查，執行時絕不能越界")
def fuzz(refine_fn, rounds=3000, seed=1):
    rng, bad = random.Random(seed), 0
    for _ in range(rounds):
        lim, length = rng.randint(1, 40), rng.randint(1, 40)
        p = loop(lim, length, rng.choice(["<", "<="]), rng.randint(1, 5))
        silent = run(p, {}, Analysis(p, refine=refine_fn).eliminate())[1]
        bad += silent > 0
    return bad
print("正確版違規", fuzz(refine), "次；寫錯版違規", fuzz(bad_refine), "次")
```

```console
$ python3 ranges_demo.py
== 1. 迴圈 i < 100，長度 100
widening=False narrowing=0: 處理 203 個 block，迴圈頭 (0, 100)，檢查點 (0, 99)，出口 (100, 100)，可刪 {('body', 0)}
widening=True  narrowing=0: 處理   6 個 block，迴圈頭 (0, 2147483647)，檢查點 (0, 99)，出口 (100, 2147483647)，可刪 {('body', 0)}
widening=True  narrowing=2: 處理   6 個 block，迴圈頭 (0, 100)，檢查點 (0, 99)，出口 (100, 100)，可刪 {('body', 0)}
== 2. 界線差一：i <= 100
檢查點 i = (0, 100) 可刪 set() 執行： ('攔下越界', 0)
== 3. 長度是參數 n，i < n
檢查點 i = (0, 999)  n = (1, 1000) 可刪 set()
== 4. 加法可能環繞：if (x >= 0 && x + 1 < 100) a[x + 1]
檢查點 i = (-2147483648, 99) 可刪 set()  x = 2^31-1 時： ('攔下越界', 0)
== 5. 把精煉寫錯一格
分析宣稱 i = (0, 99) 可刪 {('body', 0)} 執行： ('正常結束', 1)
== 6. 隨機比對：分析宣稱可刪的檢查，執行時絕不能越界
正確版違規 0 次；寫錯版違規 16 次
```

逐項看：

**1.** 不用 widening 要處理 203 次 block，用了只要 6 次。沒有 narrowing 時，迴圈頭與出口停在 21 億，但檢查點已經是 `(0, 99)`，因為分支精煉剛好就在檢查之前。narrowing 救回的是**迴圈之後**的程式：出口從 `(100, 2147483647)` 收成 `(100, 100)`。

**2.** `i <= 100` 配上長度 100，是經典的差一錯誤。分析得到 `(0, 100)`，拒絕刪除，執行時檢查攔下了第 101 次存取。**程式有 bug，編譯器仍然是對的。**

**3.** 長度是參數 `n`，檢查明明多餘，區間分析卻證不出來。它只知道 `i ∈ [0, 999]`、`n ∈ [1, 1000]`，兩個獨立的區間表達不出「`i` 永遠小於 `n`」這個**關係**。下一節處理這件事。

**4.** 直覺上 `x >= 0` 就有 `x + 1 >= 1`，再加上 `< 100`，檢查似乎多餘。但 `x = 2³¹-1` 時加法環繞成 `-2³¹`，它確實小於 100。分析在加法那裡回到 ⊤，只留下上界 99，下界仍是最小的負數，檢查保留，也確實攔下了。

**5.** 把 `<=` 誤當成 `<`，只差一格。分析宣稱 `i ∈ [0, 99]`，刪掉檢查，然後執行「正常結束」，附帶 **1 次沒人攔下的越界**。沒有例外、沒有錯誤訊息。

**6.** 隨機產生 3000 個迴圈，比對「宣稱可刪」與「實際執行」。正確版 0 次違規，錯誤版 16 次，只佔 0.5%。這類 bug 平常不會現身，要剛好碰到上界與長度相等的情況。

> 第 5 項先記住就好。範圍算錯，刪掉的是**保護記憶體安全的那道檢查**，這正是 JIT 漏洞的一大來源。[Ch 37](./37-jit-vulnerabilities.md) 會從防禦與分析的角度解剖它。

## 超越區間：關係型的事實

要證明第 3 項，得記住 `i < n` 這種變數之間的關係。做法依精確度與成本排列：

| 抽象 | 能表達 | 成本 |
|---|---|---|
| 區間 | `lo <= x <= hi` | 每個變數常數大小 |
| 差值限制 | `x - y <= c` | 變成圖上的最短路徑問題 |
| Octagon | `±x ± y <= c` | 變數數量的平方到立方 |
| Polyhedra | 任意線性不等式（[Ch 13](./13-polyhedral-model.md)） | 最壞情況指數 |

2000 年的 ABCD 演算法選了第二種，而且只在**需要時**查詢：想刪某個檢查，才去問「`i - length` 的上界是不是小於 0」。它專為 JIT 設計，因為 JIT 付不起替所有變數算出所有關係的時間。

### LLVM 怎麼做

C 沒有內建檢查，我們用巨集模擬：

```c
#include <stddef.h>
__attribute__((noreturn)) void oob(void);
#define AT(a, n, i) (*((size_t)(i) < (n) ? &(a)[i] : (oob(), &(a)[0])))

int sum_all(const int *a, size_t n) {          /* i < n 已由迴圈條件保證 */
  int s = 0;
  for (size_t i = 0; i < n; i++) s += AT(a, n, i);
  return s;
}
int masked(const int *a, size_t i) {           /* i & 7 必小於 16 */
  return AT(a, 16, i & 7);
}
int first_k(const int *a, size_t n, size_t k) { /* k 與 n 沒有關係 */
  int s = 0;
  for (size_t i = 0; i < k; i++) s += AT(a, n, i);
  return s;
}
int hoisted(const int *a, size_t n, size_t k) { /* 先檢查一次 */
  if (k > n) oob();
  int s = 0;
  for (size_t i = 0; i < k; i++) s += AT(a, n, i);
  return s;
}
void fill_k(int *a, size_t n, size_t k) {       /* 每圈都有寫入 */
  for (size_t i = 0; i < k; i++) AT(a, n, i) = 7;
}
void fill_hoisted(int *a, size_t n, size_t k) {
  if (k > n) oob();
  for (size_t i = 0; i < k; i++) AT(a, n, i) = 7;
}
```

`clang -O2` 之後哪些還留著對 `oob` 的呼叫？

| 函式 | 結果 | 關鍵 |
|---|---|---|
| `sum_all` | 檢查消失 | 檢查條件與迴圈條件是同一個 `i < n` |
| `masked` | 檢查消失 | `i & 7` 的範圍小於 16 |
| `hoisted` | 迴圈內消失，只剩函式開頭那次 | 由 `k <= n` 與 `i < k` 推出 `i < n` |
| `first_k` | **迴圈內也消失**，變成迴圈前檢查一次 | 見下文 |
| `fill_k` | 迴圈內仍檢查 | 見下文 |

前三個符合預期。`-mllvm -print-changed` 顯示 `sum_all` 與 `masked` 的檢查在很前面的 `EarlyCSEPass` 就不見了。LLVM 另有專門處理這類問題的 pass：`correlated-propagation` 用值的範圍，`constraint-elimination` 處理線性不等式的推導。

`first_k` 出乎我們原本的預期。`k` 與 `n` 沒有關係，不可能證明檢查多餘。LLVM 卻產生：

```llvm
5:                                                ; preds = %3
  %6 = add i64 %2, -1
  %7 = icmp ugt i64 %1, %6            ; n > k - 1？
  br i1 %7, label %10, label %18      ; 迴圈開始前決定一次
```

它沒有證明檢查成立，而是**把檢查移到迴圈前面**。本來要跑到第 `n` 圈才失敗，現在一開始就失敗。為什麼可以？因為迴圈本體只有讀取，早失敗與晚失敗之間沒有任何可觀察的差別。

`fill_k` 每圈都寫入記憶體。若在第 `n` 圈失敗，前 `n` 個元素必須已經寫好；提早失敗會少掉這些寫入。所以檢查留在迴圈裡：

```llvm
6:                                                ; preds = %3, %9
  %7 = phi i64 [ %11, %9 ], [ 0, %3 ]
  %8 = icmp eq i64 %7, %1
  br i1 %8, label %13, label %9       ; 每圈都問
```

想要快，就像 `fill_hoisted` 自己把檢查提到前面，等於由你聲明「提早失敗也可以接受」。這在 Rust 裡常見的寫法是先切出 `&mut a[..k]` 再走訪。

量一下（4096 個 `int`，`clang -O2` 且允許向量化，呼叫 20000 次取最小值，連續執行多次的典型結果）：

```console
sum_all         240 ns
first_k         250 ns
fill_k          511 ns
fill_hoisted    270 ns
```

`fill_k` 慢了將近一倍，但比想像中好。`-Rpass=loop-vectorize` 說五個迴圈**全部**都向量化了，包含留有檢查的 `fill_k`：兩個出口的圈數都算得出來，LLVM 可以在向量迴圈外處理提早離開的部分。「有邊界檢查就不能向量化」這句老話，在這個版本的這個例子上不成立。

## V8 的範圍分析

V8 的 Turbofan 替每個節點標上型別，數字型別帶有範圍。在 `V8.TFTyper` 階段看 `br.js`：

```js
// 迴圈界線 < a.length 與不相關界線的比較
function f(a, i) { i = i & 7; let j = i * 2 + 1; if (j < 10) j = j + 5; return j; }
%PrepareFunctionForOptimization(f); f(0, 1); f(0, 7); %OptimizeFunctionOnNextCall(f); f(0, 3);
```

```console
$ node --allow-natives-syntax --trace-turbo --trace-turbo-filter=f --trace-turbo-path=t3 br.js
$ python3 dump.py t3/*.json V8.TFTyper        # dump.py 見 Ch 31，節錄
 18 SpeculativeNumberBitwiseAnd[SignedSmall]      v=[3, 17] e=[15] c=[9]  : Range(0, 7)
 20 SpeculativeNumberMultiply[SignedSmall]        v=[18, 19] e=[18] c=[9]  : Range(0, 14)
 22 SpeculativeSmallIntegerAdd[SignedSmall]       v=[20, 21] e=[20] c=[9]  : Range(1, 15)
 24 SpeculativeNumberLessThan[SignedSmall]        v=[22, 23] e=[22] c=[9]  : Boolean
 29 IfTrue                                        v=[] e=[] c=[25]
 32 SpeculativeSmallIntegerAdd[SignedSmall]       v=[22, 31] e=[24] c=[29]  : Range(6, 20)
```

前三行與我們的轉移函數一致：`& 7` 得 `[0,7]`，乘 2 得 `[0,14]`，加 1 得 `[1,15]`。

第 32 號節點是 `if (j < 10)` 裡面的 `j + 5`。在分支內 `j ∈ [1, 9]`，結果應是 `[6, 14]`，V8 卻給了 `[6, 20]`。**它沒有使用分支條件。** 這正是 [Ch 31](./31-sea-of-nodes.md) 說的問題：在 Sea of Nodes 上，範圍掛在節點而不是邊上，`j` 是同一個節點，在分支內外只能有同一個範圍。結果仍然安全，只是比較寬。

### V8 刻意不刪檢查

現在看一個 V8 也能證明的例子：

```js
function lit(i) { const t = [10, 11, 12, 13, 14, 15, 16, 17]; return t[i & 7]; }
function str(i) { return "abcdefgh".charCodeAt(i & 7); }
function lit9(i) { const t = [10, 11, 12, 13, 14, 15, 16, 17]; return t[i & 15]; }
for (const f of [lit, str, lit9]) { %PrepareFunctionForOptimization(f); f(3); f(4); %OptimizeFunctionOnNextCall(f); f(5); }
```

`lit` 的索引是 `Range(0, 7)`，長度是 `Range(8, 8)`，條件完全滿足。但產生的機器碼是：

```asm
andl rdx,0x7
cmpb dl,0x8            ; 檢查還在
jnc  <+0x8c>
movq rcx,0x3ff957b96ee9
movq rax,[rcx+rdx*8+0xf]
...
8c:  int3l             ; 失敗就立刻中止行程，不是 deopt
```

V8 明明證出多餘，仍把檢查留下。原始碼 `simplified-lowering.cc` 說明了邏輯：

```cpp
if (index_type.IsNone() || length_type.IsNone() ||
    (index_type.Min() >= 0.0 &&
     index_type.Max() < length_type.Min())) {
  // The bounds check is redundant if we already know that
  // the index is within the bounds of [0.0, length[.
  if (v8_flags.turbo_typer_hardening) {
    new_flags |= CheckBoundsFlag::kAbortOnOutOfBounds;
  } else {
    DeferReplacement(node, NodeProperties::GetValueInput(node, 0));
```

`else` 那邊就是本章的 BCE。`turbo_typer_hardening` 在這個版本固定為 true，說明文字是「防範已知的 typer 不一致利用手法的額外邊界檢查（盡力而為）」。

換句話說，V8 的立場是：**我們相信範圍分析大致正確，但不把記憶體安全押在它上面。** 如果分析說不可能失敗的檢查真的失敗了，那一定是編譯器有 bug，最安全的反應是當場停下。代價是每次存取多一個比較與一個幾乎不跳的分支。

對照沒有證明成功的 `lit9`（`i & 15`、長度 8），同一個檢查失敗時走的是 deopt，因為那是正常會發生的情況。

## 對比與取捨

| 策略 | 需要的證據 | 風險 | 例子 |
|---|---|---|---|
| 每次都檢查 | 無 | 無 | 直譯器 |
| 證明後刪除 | 健全的分析 | 分析有 bug 就越界 | LLVM、本章的 `eliminate` |
| 移到迴圈前 | 提早失敗不可觀察，或失敗可以 deopt | 移動條件判斷錯 | `first_k`、支援投機的 JIT |
| 證明後仍保留，失敗就中止 | 分析用來決定失敗行為 | 多一點執行時間 | V8 |
| 用硬體隔開 | 位址空間夠大 | 依賴記憶體配置方式 | WebAssembly 的 guard region |

JIT 有一個 AOT 沒有的選項：迴圈前檢查若失敗，可以 deopt 回直譯器慢慢跑，讓例外在正確的那一圈丟出。所以 JIT 即使迴圈裡有寫入，也能提早檢查。這是 [Ch 30](./30-speculation-deopt.md) 的機制替傳統最佳化放寬限制的例子。

## 踩雷集錦

1. **「範圍越精確越好」**：越**正確**越好。太寬只是慢，太窄會出事。兩者不能拿來互相交換。
2. **「加法把端點相加就好」**：忘了環繞。`[1, MAX] + 1` 的真實結果包含負數。
3. **「減法是 lo 減 lo、hi 減 hi」**：`[0,10] - [0,10]` 這樣算會得到 `[0,0]`，正確是 `[-10,10]`。
4. **「i < n 而且長度是 n，區間分析一定能刪」**：區間記不住關係。能刪是因為有別的分析。
5. **「無號比較可以直接套有號的規則」**：`(unsigned)i < n` 一次涵蓋 `i >= 0` 與 `i < n`，是常見的檢查寫法，但精煉時要先確認 `n` 本身非負。
6. **「整數的規則可以套到浮點」**：JavaScript 的數字還有 NaN 與 -0。`!(x < 10)` 對 NaN 成立，卻不代表 `x >= 10`。範圍之外還要記錄「可不可能是 NaN」。
7. **「刪檢查只影響那一次存取」**：很多分析在檢查之後就認定索引合法，錯誤會往下游傳播。

## 進階：再往深一層

- **帶門檻的 widening**：不直接推到極限，而是依序嘗試程式裡出現過的常數，例如 10、100、1024。多跑幾輪，換到 narrowing 收不回來的精度。
- **已知位元**：LLVM 同時追蹤每個位元是 0、1 或未知。`x * 4` 的最低兩位一定是 0，區間表達不出這件事，反過來區間也能表達位元說不出的上下界，兩者互相補充。
- **SCEV 與範圍**：[Ch 10](./10-loop-canonical-scev.md) 的 SCEV 直接知道 `i` 是 `{0,+,1}`、迴圈跑幾次，不必迭代。對規則的迴圈，它給出的範圍比 widening 再 narrowing 更直接。區間分析的價值在於不規則的控制流也能處理。

## 動手練習

1. 在 `ranges.py` 加入 `shr`（算術右移常數）。寫下轉移函數，再擴充 `fuzz` 產生它。

<details>
<summary>提示</summary>

對固定的非負位移量，算術右移是單調函數，端點各自右移即可，負數也成立。Python 的 `>>` 就是算術右移。位移量若不是常數，先回傳 ⊤，確定測試通過後再求精確。

</details>

2. 把 `transfer` 的 `clamp` 改成「超出就截斷到邊界」，重跑示範的第 4 項。你會看到檢查被刪，而且出現 1 次沒人攔下的越界。說明為什麼第 6 項的隨機測試仍然顯示 0 次違規，再改進 `fuzz` 讓它抓得到。
3. 替 `Analysis` 加上最簡單的關係：在邊上記住「已知 `i < n`」的配對，賦值給其中任一方時刪除。用它解決第 3 項。

## 本章重點整理

- 範圍分析是區間格上的資料流分析，結論必須涵蓋所有可能的執行。
- 分支精煉提供上界，widening 保證很快停下，narrowing 收回精度。
- 區間表達不了變數之間的關係；LLVM 用條件推導與迴圈前檢查補足。
- 刪錯一個檢查就是越界。V8 因此選擇保留已證明多餘的檢查，失敗時中止行程。

## 自我檢核

- [ ] 手算 `for (i = 10; i > 0; i -= 3) a[i]` 在檢查點的範圍，並說明 widening 會往哪一端推
- [ ] 不看表格，寫出 `x <= y` 成立與不成立時，`x` 各自縮小成什麼
- [ ] 能解釋為什麼 `first_k` 的檢查可以外提，`fill_k` 不行
- [ ] 有人說「我們的分析測了三千個例子都沒問題」，你會怎麼回應？
- [ ] 能替 V8「證明了還留著檢查」的決定辯護，也能提出反方理由

## 延伸閱讀

### 論文

- **[Abstract Interpretation: A Unified Lattice Model for Static Analysis of Programs](https://www.di.ens.fr/~cousot/publications.www/CousotCousot-POPL-77-ACM-p238--252-1977.pdf)** — Patrick Cousot、Radhia Cousot，POPL（1977）
  - **讀哪裡**：引言，以及談 widening 與 narrowing 的部分，文中用整數區間當例子
  - **能學到什麼**：為什麼這兩個運算保證安全與終止。需要格的概念；掃描檔，符號較老派
- **[ABCD: Eliminating Array Bounds Checks on Demand](https://bernsteinbear.com/assets/img/abcd.pdf)** — Bodík、Gupta、Sarkar，PLDI（2000）
  - **讀哪裡**：把限制寫成圖、再把證明轉成最短路徑的段落
  - **能學到什麼**：用很低的成本處理 `i < n` 這種關係。先懂 SSA

### 原始碼

- **[ConstraintElimination.cpp（LLVM 23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Transforms/Scalar/ConstraintElimination.cpp)**
  - **讀哪裡**：檔案開頭的說明，再看怎麼把支配目前位置的條件加進限制系統
  - **能學到什麼**：關係型推導在產品編譯器裡的樣子。需要會讀 LLVM C++（[Ch 9](./09-first-llvm-pass.md)）
- **[simplified-lowering.cc（V8 14.6）](https://github.com/v8/v8/blob/14.6.202.34/src/compiler/simplified-lowering.cc)**
  - **讀哪裡**：`VisitCheckBounds`
  - **能學到什麼**：本章引用的那段判斷，以及索引與長度型別的各種組合

直譯、回饋、guard、deopt、範圍都有了。接下來把它們拼成一個真的會產生機器碼的小系統。

→ [練習 D 有 guard 與 deopt 的 mini JIT](./practice-d-mini-jit.md)
