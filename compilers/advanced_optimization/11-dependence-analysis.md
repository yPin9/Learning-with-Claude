# Ch 11 — 相依性分析：距離與方向向量

> **目標**：能畫出迴圈的迭代空間，手算兩次存取之間的距離與方向向量，並用 GCD test、Banerjee test 判斷相依存不存在。

> **環境**：LLVM 23.1.8、Python 3.10，WSL2 Ubuntu 22.04（x86-64）。

## 為什麼需要這個？

編譯器想改迴圈的執行順序：先跑外層變成先跑內層、一次跑八圈、切成小塊跑。這些改動能快很多，但前提是**結果不能變**。

什麼情況下，兩圈對調會改變結果？只有它們碰到同一格記憶體，而且至少一個是寫入。

最保守的做法是「有寫入就不准動」，這樣幾乎什麼都不能做。1970 年代起，為了讓 Fortran 程式在向量機上自動平行化，研究者開始系統地回答更精細的問題：**哪一圈和哪一圈有關？相隔多遠？** 這就是相依性分析（dependence analysis）。

[Ch 7](./07-alias-analysis.md) 的別名分析回答「這兩個指標會不會指到同一塊」。這一章的問題更細：已經知道是同一個陣列，**第幾圈的 `A[i][j]` 和第幾圈的 `A[i-1][j]` 是同一格？**

## 先建立直覺

把每一圈想成方格紙上的一個點，執行順序是一列一列、由左到右：

```c
for (int i = 1; i < 4; i++)
    for (int j = 1; j < 4; j++)
        A[i][j] = A[i-1][j] + A[i][j-1];
```

```
          j=1      j=2      j=3
 i=1     (1,1) ──► (1,2) ──► (1,3)
           │        │        │
           ▼        ▼        ▼
 i=2     (2,1) ──► (2,2) ──► (2,3)
           │        │        │
           ▼        ▼        ▼
 i=3     (3,1) ──► (3,2) ──► (3,3)

 箭頭：先算出來的值 ──► 之後要用它的那一圈
```

這張方格紙叫**迭代空間（iteration space）**，每個點是**迭代向量** `(i, j)`。注意它畫的是「圈」，不是陣列的格子。

規則只有一條：**可以用任何順序走這些點，但不能逆著箭頭走。**

直著走（先跑完 j=1 那一行）可以，箭頭都順。倒著走不行。所以只要知道箭頭長什麼樣，就知道能做哪些轉換。

## 三種相依，加一種不算數的

設 S 先執行、T 後執行，兩者碰到同一格：

| 種類 | S → T | 例子 | 對調會怎樣 |
|---|---|---|---|
| **flow**（真相依，RAW） | 寫 → 讀 | `x = 1; y = x;` | T 讀到舊值 |
| **anti**（反相依，WAR） | 讀 → 寫 | `y = x; x = 1;` | S 讀到新值 |
| **output**（輸出相依，WAW） | 寫 → 寫 | `x = 1; x = 2;` | 最後留下的值錯了 |
| input（RAR） | 讀 → 讀 | `y = x; z = x;` | 沒事，不限制順序 |

flow 是「資料真的從這裡傳到那裡」，躲不掉。anti 和 output 只是共用了儲存位置，換個變數名就能消除。[SSA](./04-cfg-dominance-ssa.md) 對純量做的正是這件事：每次賦值換一個新名字。陣列沒有這種待遇，所以迴圈分析三種都要管。

input 相依不影響正確性，但它表示「這格資料會再用一次」，對 cache 有意義，[Ch 14](./14-polyhedral-scheduling.md) 會用到。

## 距離向量與方向向量

箭頭從 `(i, j)` 指到 `(i', j')`，相減就是**距離向量**：

```
d = (i' - i, j' - j)
```

上面的例子：

- `A[i][j]` 在 `(i, j)` 寫，下一列的 `A[i-1][j]` 在 `(i+1, j)` 讀，距離 `(1, 0)`。
- 同一格也被 `A[i][j-1]` 在 `(i, j+1)` 讀，距離 `(0, 1)`。

很多時候距離不固定，或算不出來，只知道正負。這時用**方向向量**，每個分量用一個符號：

| 符號 | 意思 | 距離分量 |
|---|---|---|
| `<` | 來源的迴圈變數比較小（往前） | 正 |
| `=` | 同一圈 | 0 |
| `>` | 來源比較大（往後） | 負 |
| `*` | 不知道，三種都可能 | 任意 |

符號比的是**來源和目的的迴圈變數**，`i < i'`，不是距離和 0 比。距離 `+1` 對應 `<`，這是最常搞混的地方。

### 合法的向量必定「字典序為正」

原程式裡，來源先執行。所以距離向量由左往右看，**第一個不是 0 的分量一定是正的**。這叫字典序為正（lexicographically positive）。

- `(1, -3)`：可以。外層往前一圈，內層往後退沒關係。
- `(0, -1)`：不可能。同一個外層圈內，來源不會在目的後面。
- `(0, 0)`：同一圈內的相依，順序由敘述的前後決定。

算出 `(0, -1)` 時，表示你把來源和目的弄反了：反過來是 `(0, 1)`，種類也要跟著換（flow 變 anti，anti 變 flow）。

第一個非零分量在第幾層，就說相依被**第幾層迴圈攜帶（carried）**。`(1, 0)` 由外層攜帶，`(0, 1)` 由內層攜帶。如果某層迴圈沒有攜帶任何相依，那層的每一圈就可以同時跑。

## 動手：窮舉分析器

迴圈界限都是小常數時，最可靠的方法是真的走一遍，記錄每一格被誰碰過。這段程式可當作標準答案：

```python
from itertools import product
from math import gcd

# 一個下標是 (ci, cj, c0)，代表 ci*i + cj*j + c0
def value(sub, it):
    return sub[0] * it[0] + sub[1] * it[1] + sub[2]

def cell(acc, it):
    return (acc[1],) + tuple(value(s, it) for s in acc[2])

def direction(d):
    return "(" + ",".join("<" if x > 0 else "=" if x == 0 else ">" for x in d) + ")"

def brute(accesses, ni, nj):
    """accesses 依執行順序排列；回傳 {(種類, 方向): {距離, ...}}"""
    trace = [(it, k, acc) for it in product(range(ni), range(nj))
                          for k, acc in enumerate(accesses)]
    by_cell = {}
    for it, k, acc in trace:                  # trace 已是執行順序
        by_cell.setdefault(cell(acc, it), []).append((it, acc[0]))
    found = {}
    names = {("W", "R"): "flow", ("R", "W"): "anti", ("W", "W"): "output"}
    for events in by_cell.values():
        for a in range(len(events)):
            for b in range(a + 1, len(events)):
                (src, ks), (dst, kd) = events[a], events[b]
                if (ks, kd) not in names: continue        # R,R 不限制順序
                d = tuple(y - x for x, y in zip(src, dst))
                found.setdefault((names[ks, kd], direction(d)), set()).add(d)
    return found

def show(title, accesses, ni=6, nj=6):
    print(title)
    found = brute(accesses, ni, nj)
    if not found: print("  沒有相依")
    for (kind, dirs), ds in sorted(found.items()):
        ds = sorted(ds)
        more = f" ... 共 {len(ds)} 種" if len(ds) > 3 else ""
        print(f"  {kind:6s} {dirs}  距離 {', '.join(map(str, ds[:3]))}{more}")

I, J = (1, 0, 0), (0, 1, 0)
def off(s, k): return (s[0], s[1], s[2] + k)

if __name__ == "__main__":
    show("A[i][j] = A[i-1][j] + A[i][j-1]",
         [("R", "A", [off(I, -1), J]), ("R", "A", [I, off(J, -1)]), ("W", "A", [I, J])])
    show("A[i][j] = A[i-1][j+1]",
         [("R", "A", [off(I, -1), off(J, 1)]), ("W", "A", [I, J])])
    show("A[i][j] = A[i+1][j]",
         [("R", "A", [off(I, 1), J]), ("W", "A", [I, J])])
    show("s[i] += B[i][j]",
         [("R", "s", [I]), ("R", "B", [I, J]), ("W", "s", [I])])
    show("A[i+j] = A[i+j] + 1",
         [("R", "A", [(1, 1, 0)]), ("W", "A", [(1, 1, 0)])])
```

```bash
python3 dep.py
```

```
A[i][j] = A[i-1][j] + A[i][j-1]
  flow   (<,=)  距離 (1, 0)
  flow   (=,<)  距離 (0, 1)
A[i][j] = A[i-1][j+1]
  flow   (<,>)  距離 (1, -1)
A[i][j] = A[i+1][j]
  anti   (<,=)  距離 (1, 0)
s[i] += B[i][j]
  anti   (=,<)  距離 (0, 1), (0, 2), (0, 3) ... 共 5 種
  anti   (=,=)  距離 (0, 0)
  flow   (=,<)  距離 (0, 1), (0, 2), (0, 3) ... 共 5 種
  output (=,<)  距離 (0, 1), (0, 2), (0, 3) ... 共 5 種
A[i+j] = A[i+j] + 1
  anti   (<,>)  距離 (1, -1), (2, -2), (3, -3) ... 共 5 種
  anti   (=,=)  距離 (0, 0)
  flow   (<,>)  距離 (1, -1), (2, -2), (3, -3) ... 共 5 種
  output (<,>)  距離 (1, -1), (2, -2), (3, -3) ... 共 5 種
```

幾個值得停下來看的結果：

- **`A[i-1][j+1]` 的距離是 `(1, -1)`**，方向 `(<, >)`。箭頭往左下斜。這種相依會擋住迴圈交換，是下一章的主角。
- **`A[i+1][j]` 是 anti**。讀的是「還沒被寫到」的下一列，之後才被覆寫。原始碼長得幾乎一樣，只差正負號，相依種類就變了。
- **`s[i] += B[i][j]` 有 `(0, 1)` 到 `(0, 5)`**。同一個 `s[i]` 被整排 j 反覆讀寫，距離不固定，所以用方向 `(=, <)` 表示。
- **`A[i+j]` 的距離是 `(1,-1)`、`(2,-2)`……** 二維迭代空間寫到一維陣列，許多圈落在同一格。

窮舉的缺點也清楚：迴圈界限是 `n` 時走不完，而編譯器通常不知道 `n`。

## 底層機制：把問題變成方程式

編譯器的做法，是把「會不會碰到同一格」寫成方程式。一層迴圈，寫 `A[a·x + p]`、讀 `A[b·y + q]`：

```
同一格   ⇔   a·x + p = b·y + q   ⇔   a·x - b·y = q - p
                                     其中 x、y 是整數，且在迴圈範圍內
```

有解，就可能有相依；證明無解，就確定獨立。

這是有範圍限制的整數方程，也就是**整數規劃（integer programming）**的可行性問題。維度不固定時，它是 NP-complete。所以傳統編譯器先用便宜的測試篩：每個測試只能說「**確定無**」或「**可能有**」。說可能有時就當成有，寧可少做最佳化，也不能做錯。

這和 [Ch 5](./05-dataflow-analysis.md) 的保守近似是同一個原則。

### GCD test：不看範圍，只看整除

`a·x - b·y` 的值一定是 `gcd(a, b)` 的倍數。如果右邊 `q - p` 不是，就不可能有整數解。

例如寫 `A[2x]`、讀 `A[2y+1]`：`2x - 2y = 1`，左邊永遠是偶數，無解。白話說，一個只碰偶數格，一個只碰奇數格。

弱點是它不看迴圈範圍。而且多數下標的係數是 1，`gcd` 是 1，什麼都整除，測了等於沒測。

### Banerjee test：不看整數，只看範圍

反過來，假裝 x、y 可以是任意實數，計算 `a·x - b·y` 在迴圈範圍內的最小值和最大值。右邊不在這個區間內，就無解。

例如寫 `A[x]`、讀 `A[y+100]`，兩者都是 0 到 49：`x - y` 介於 -49 和 49，不可能等於 100，無解。

弱點是它忘了 x、y 必須是整數。

兩個測試各看一半：

```python
from math import gcd
from itertools import product

def gcd_test(a, b, c):
    """a*x - b*y = c 有沒有整數解（完全不看迴圈上下界）"""
    g = gcd(a, b)
    return c == 0 if g == 0 else c % g == 0

def span(coef, lo, hi):
    return (coef * lo, coef * hi) if coef >= 0 else (coef * hi, coef * lo)

def banerjee(a, b, c, lo, hi):
    """a*x - b*y 在 lo<=x,y<=hi 的實數範圍有沒有涵蓋 c"""
    x0, x1 = span(a, lo, hi)
    y0, y1 = span(-b, lo, hi)
    return x0 + y0 <= c <= x1 + y1

def exact(a, b, c, lo, hi):
    return [(x, y) for x, y in product(range(lo, hi + 1), repeat=2) if a * x - b * y == c]

# 寫 A[a*x + p]，讀 A[b*y + q]：碰同一格 <=> a*x - b*y = q - p
cases = [("A[2x]   vs A[2y+1]",   2, 0, 2, 1,   0, 9),
         ("A[x]    vs A[y+100]",  1, 0, 1, 100, 0, 49),
         ("A[7x]   vs A[5y+1]",   7, 0, 5, 1,   0, 2),
         ("A[4x]   vs A[2y+6]",   4, 0, 2, 6,   0, 9)]
print(f"{'':22s}{'GCD':8s}{'Banerjee':10s}真正的解 (x,y)")
for name, a, p, b, q, lo, hi in cases:
    c = q - p
    g = "可能" if gcd_test(a, b, c) else "無"
    n = "可能" if banerjee(a, b, c, lo, hi) else "無"
    print(f"{name:22s}{g:6s}{n:8s}  {exact(a, b, c, lo, hi)}")
```

```
                      GCD     Banerjee  真正的解 (x,y)
A[2x]   vs A[2y+1]    無     可能        []
A[x]    vs A[y+100]   可能    無         []
A[7x]   vs A[5y+1]    可能    可能        []
A[4x]   vs A[2y+6]    可能    可能        [(2, 1), (3, 3), (4, 5), (5, 7), (6, 9)]
```

第一列只有 GCD 抓得到，第二列只有 Banerjee 抓得到。

第三列兩個都說「可能」，實際上沒有解：`7x - 5y = 1` 的整數解是 `x = 3, y = 4` 等等，都超出 0 到 2。這就是便宜測試的代價：**漏掉的獨立，會變成少做的最佳化，不會變成錯誤。**

第四列真的有解，而且 `(2, 1)` 是寫的圈在後，`(4, 5)` 是寫的圈在前。同一對存取同時有 anti 和 flow。

### 實務上怎麼排

Goff、Kennedy、Tseng 在 1991 年統計真實的 Fortran 程式，發現多數下標很單純，不需要昂貴的方法。他們依下標裡有幾個迴圈變數來分類：

| 分類 | 例子 | 處理方式 |
|---|---|---|
| ZIV（零個變數） | `A[3]` vs `A[5]` | 直接比常數 |
| SIV（一個變數） | `A[i]` vs `A[i-1]` | 直接解出精確距離 |
| MIV（多個變數） | `A[i+j]` vs `A[i+j-1]` | GCD、Banerjee，再逐一試方向 |

最常見的是 strong SIV：兩邊係數相同，`a·x + p` 和 `a·y + q`。距離等於 `(p - q) / a`。能整除而且不超過迴圈圈數，就有相依。`A[i]` 寫、`A[i-1]` 讀，距離是 `(0 - (-1)) / 1 = 1`。

LLVM 的 `DependenceAnalysis.cpp` 檔頭寫明，它是這篇論文方法的（不完整）實作。

## 對照 LLVM 的 DependenceAnalysis

LLVM 有印出分析結果的 pass。測試檔：

```c
#define N 100
void up_left(int A[N][N]) {
    for (int i = 1; i < N; i++)
        for (int j = 1; j < N; j++)
            A[i][j] = A[i-1][j] + A[i][j-1];
}
void skewed(int A[N][N]) {
    for (int i = 1; i < N; i++)
        for (int j = 0; j < N - 1; j++)
            A[i][j] = A[i-1][j+1];
}
void odd_even(int *A) {
    for (int i = 0; i < N; i++)
        A[2*i] = A[2*i+1];
}
void far_apart(int *A) {
    for (int i = 0; i < 50; i++)
        A[i] = A[i+100];
}
void coupled(int A[N][N]) {
    for (int i = 0; i < N - 1; i++)
        A[i][i] = A[i][i+1];
}
void indirect(int *A, int *idx) {
    for (int i = 0; i < N; i++)
        A[idx[i]] = A[i] + 1;
}
void two_ptr(int *A, int *B) {
    for (int i = 0; i < N; i++)
        A[i] = B[i];
}
void two_restrict(int *restrict A, int *restrict B) {
    for (int i = 0; i < N; i++)
        A[i] = B[i];
}
```

腳本先做 SSA、旋轉迴圈，再整理歸納變數（見 [Ch 10](./10-loop-canonical-scev.md)），最後印出相依。這裡用 `-O1 -Xclang -disable-llvm-passes`，讓前端保留型別別名資訊（TBAA）但不做最佳化；`sed` 去掉干擾閱讀的 metadata：

```bash
clang -O1 -Xclang -disable-llvm-passes -fno-discard-value-names -S -emit-llvm $1 -o - |
  opt -passes='mem2reg,instcombine,loop(loop-rotate,indvars),print<da>' -disable-output 2>&1 |
  sed -E 's/, !tbaa ![0-9]+//g; s/, align [0-9]+//g'
```

```bash
bash da.sh dep.c
```

`up_left` 的結果，順序是程式裡先出現的指令在前：

```
Printing analysis 'Dependence Analysis' for function 'up_left':
Src:  %1 = load i32, ptr %arrayidx6 --> Dst:  %1 = load i32, ptr %arrayidx6
  da analyze - none!
Src:  %1 = load i32, ptr %arrayidx6 --> Dst:  %3 = load i32, ptr %arrayidx11
  da analyze - input [-1 1]!
Src:  %1 = load i32, ptr %arrayidx6 --> Dst:  store i32 %add, ptr %arrayidx15
  da analyze - anti [-1 0]!
Src:  %3 = load i32, ptr %arrayidx11 --> Dst:  %3 = load i32, ptr %arrayidx11
  da analyze - none!
Src:  %3 = load i32, ptr %arrayidx11 --> Dst:  store i32 %add, ptr %arrayidx15
  da analyze - anti [0 -1]!
Src:  store i32 %add, ptr %arrayidx15 --> Dst:  store i32 %add, ptr %arrayidx15
  da analyze - none!
```

LLVM 對**每一對**存取印一行。四個讀法重點：

1. **`none!`**：證明獨立，或同一個指令在不同圈不會撞在一起。
2. **`[-1 0]`**：距離向量。因為 load 在程式文字裡先出現，LLVM 以它為 Src，算出來是負的。照前面的規則反過來：**store → load，flow，距離 `(1, 0)`**。它標示的 `anti` 只描述「Src 是讀、Dst 是寫」，不是正規化後的種類。
3. **`[0 -1]`** 同理，是距離 `(0, 1)` 的 flow。
4. `input` 只在讀讀之間出現，不限制順序。

和窮舉分析器的 `(1, 0)`、`(0, 1)` 一致。

其他函式只看 load → store 那一行：

| 函式 | LLVM 的答案 | 解釋 |
|---|---|---|
| `skewed` | `anti [-1 1]` | 反過來是 flow `(1, -1)` |
| `odd_even` | `none` | 偶數格、奇數格不相交 |
| `far_apart` | `none` | 範圍不相交 |
| `coupled` | `none` | 兩個下標要同時成立才算 |
| `two_ptr` | `confused` | `A`、`B` 可能重疊 |
| `two_restrict` | `none` | `restrict` 保證不重疊 |

`confused!` 的意思是「連問題都列不出來」，使用者必須當作任意相依。`two_ptr` 只差一個 `restrict`，答案就從 `confused` 變成 `none`。**相依性分析的上限，常由別名分析決定。**

`coupled` 也值得手算一次。寫 `A[i][i]`、讀 `A[i][i+1]`。逐個下標看都有解：`x = y`、`x = y + 1`。但兩條要**同時**成立，就矛盾了。每個下標分開測試會失去這種資訊，合起來看才精確。

### 下標來自記憶體：間接存取

```
Src:  %0 = load i32, ptr %arrayidx --> Dst:  store i32 %add, ptr %arrayidx4
  da analyze - anti [*|<]!
Src:  %1 = load i32, ptr %arrayidx2 --> Dst:  %1 = load i32, ptr %arrayidx2
  da analyze - none!
Src:  %1 = load i32, ptr %arrayidx2 --> Dst:  store i32 %add, ptr %arrayidx4
  da analyze - confused!
Src:  store i32 %add, ptr %arrayidx4 --> Dst:  store i32 %add, ptr %arrayidx4
  da analyze - output [*]!
```

`A[idx[i]]` 的位址由另一個陣列決定，編譯期無從得知。store 對自己的相依是 `output [*]`：任何兩圈都可能寫到同一格。

`[*|<]` 的 `|<` 是 LLVM 的註記，表示這個相依也可能發生在同一圈之內，它不是另一個方向。

## 為什麼難：四道牆

1. **非仿射（non-affine）下標**：`A[i*j]`、`A[idx[i]]`、`A[i % n]`。方程式不再是線性的，上面的方法都用不上。
2. **符號未知**：`A[i]` vs `A[i + n]`，獨立與否要看 `n` 和圈數。編譯器可能產生執行期檢查，分出快、慢兩條路。
3. **指標別名**：不知道是不是同一個陣列，下標再清楚也沒用。
4. **攤平的多維陣列**：`A[i*n + j]` 在 IR 只剩一個位址式。要先還原成二維（delinearization），而還原時得證明 `0 <= j < n`，否則 `j` 可能跨到下一列。

精確方法是存在的。Pugh 的 Omega test（1991）能精確處理整數仿射限制，最壞情況很慢，但在常見程式上夠快。[Ch 13](./13-polyhedral-model.md) 用的 isl 走的也是精確整數集合這條路。

## 對比與取捨

| 方法 | 結論 | 成本 | 用在哪 |
|---|---|---|---|
| 窮舉 | 精確 | 與圈數成正比 | 教學、測試分析器 |
| GCD | 只能證明獨立 | 極低 | 步進大於 1 的下標 |
| Banerjee | 只能證明獨立，可加方向限制 | 低 | 界限已知 |
| SIV 專用測試 | 常數係數下可精確求出距離 | 低 | 多數真實下標 |
| 整數集合（Omega、isl） | 仿射範圍內精確 | 可能很高 | 多面體編譯 |
| 執行期檢查 | 執行時才知道 | 每次進迴圈都要付 | 向量化的別名檢查 |

為什麼 LLVM 不全面改用精確方法？主要是編譯時間：一般程式裡，分析會跑在大量迴圈上，而大部分迴圈用便宜的測試就有答案。

另外要知道，LLVM 的迴圈向量化用的是另一套 `LoopAccessAnalysis`，只關心最內層，並能產生執行期檢查；本章的 `DependenceAnalysis` 給 loop interchange、unroll-and-jam 等巢狀迴圈轉換使用。

## 踩雷集錦

1. **「`<` 表示距離小於 0」**：相反。`<` 是來源的迴圈變數較小，距離為正。
2. **「兩個存取的下標不同，就沒有相依」**：`A[i]` 和 `A[i-1]` 在**不同圈**會碰到同一格。要比的是「某個 i 的左邊」和「某個 i' 的右邊」。
3. **「GCD test 說可能，所以有相依」**：它只能證明沒有。「可能」是投降，不是證據。
4. **「LLVM 印 `anti [-1 0]`，所以是反相依」**：負距離代表 Src 和 Dst 的執行順序相反，要自己反轉，種類也跟著換。
5. **「anti 和 output 不是真的資料傳遞，可以忽略」**：可以靠改名消除，但在消除之前仍然限制順序。

## 進階：帶方向的 Banerjee

單純問「有沒有相依」不夠，轉換還要知道方向。做法是把方向加進限制，再測一次。`A[4x]` vs `A[2y+6]` 可以分三次問：

```
 只允許 x < y：4x - 2y = 6 有解嗎？  → (4,5) → 有，flow
 只允許 x = y：                      → (3,3) → 有，同一圈
 只允許 x > y：                      → (2,1) → 有，anti
```

多層迴圈就形成一棵樹：先固定第一層的方向，仍可能有解才往下展開第二層。每層三個分支，n 層最多 3ⁿ 種。LLVM 因此設了深度上限，旗標是 `-da-miv-max-level-threshold`，23.1.8 的預設值是 7。

如果某個方向在上層已被證明無解，整個子樹都可以剪掉，所以平常不會真的走到 3ⁿ。

## 動手練習

1. 不跑程式，寫出 `A[i][j] = A[i-1][j-1] + A[i-1][j+1]` 的所有距離向量，並畫在方格紙上。再用 `dep.py` 對答案。
2. 用 `dep.py` 加一個例子：`A[2*i][j] = A[i][j]`。距離是固定的嗎？方向呢？
3. 在 `tests.py` 找一組 GCD 和 Banerjee 都說「可能」、但沒有解的新例子。
4. 把 `dep.c` 的 `up_left` 改成一維攤平：`void f(int *A, int n)`，存取 `A[i*n + j]`。看 LLVM 還能不能給出距離。

<details>
<summary>第 1、2、4 題的答案</summary>

1. `(1, 1)` 和 `(1, -1)`，都是 flow。
2. 不固定。寫在第 x 圈、讀在第 y 圈，`2x = y`，距離是 `(x, 0)`。`x = 0` 時同一圈內先讀後寫，是 anti `(=, =)`；`x > 0` 時是 flow `(<, =)`。
4. 在 23.1.8 給出 `anti [* *|<]`，每個分量都不知道。改用 C 的可變長度陣列 `int A[n][n]` 也一樣。列寬是編譯期常數時（例如 `int A[N][N]`）才有精確距離。寫效能關鍵的核心時，這是值得知道的差別。

</details>

## 本章重點整理

- 迭代空間的點是「圈」，箭頭是相依；任何重排都不能逆著箭頭走。
- flow、anti、output 會限制順序，input 不會。
- 距離向量是目的減來源；字典序一定為正。
- GCD 看整除、Banerjee 看範圍，兩者都只能證明「沒有」。
- 真正的障礙常是別名、非仿射下標與未知符號，而不是方程式本身。

## 自我檢核

- [ ] 不看筆記，能畫出 `A[i][j] = A[i-1][j+1]` 的迭代空間和箭頭嗎？
- [ ] 能解釋為什麼 `(0, -1)` 不會是合法的距離向量嗎？
- [ ] 有人說「係數都是 1 時 GCD test 沒用」，你同意嗎？為什麼？
- [ ] 看到 `anti [-1 1]`，能立刻說出正規化後的種類和距離嗎？
- [ ] 想一段你寫過的雙層迴圈，列出它的相依。編譯器會卡在四道牆的哪一道？

## 延伸閱讀

### 論文

- **[Practical Dependence Testing](https://bibtex.github.io/PLDI-1991-GoffKT.html)** — Goff、Kennedy、Tseng，PLDI（1991）
  - **核心貢獻**：把下標分成 ZIV、SIV、MIV，對常見情況用便宜又精確的測試，並用真實程式統計支持這個做法。連結是書目頁，附 DOI
  - **讀哪裡**：分類的定義和 SIV 測試；MIV 的 Delta test 可以第二輪再看
  - **和本章的關聯**：LLVM `DependenceAnalysis` 的藍圖
  - **前提知識**：本章的距離與方向向量

- **[The Omega Test](https://www.cs.umd.edu/~pugh/papers/omega.pdf)** — William Pugh，Supercomputing（1991），連結為 CACM 1992 年的擴充版
  - **核心貢獻**：把 Fourier-Motzkin 消去法改造成能精確處理整數的演算法，並說明實務上夠快
  - **讀哪裡**：「The Omega test」與「Using projection」中關於方向和距離向量的部分；多項式時間界限的證明可跳過
  - **前提知識**：線性不等式、消去變數的概念

### 原始碼

- **[DependenceAnalysis.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Analysis/DependenceAnalysis.cpp)**
  - **讀哪裡**：檔頭註解，再找 `strongSIVtest` 和 `gcdMIVtest`
  - **能學到什麼**：真實實作怎麼處理溢位、符號與 delinearization
  - **前提知識**：[Ch 10](./10-loop-canonical-scev.md) 的 AddRec

### 書籍

- **《Optimizing Compilers for Modern Architectures》** — Allen、Kennedy（Morgan Kaufmann，2001）
  - **讀哪幾章**：第 2 章（相依的理論）與第 3 章（相依測試）。硬體例子舊了，理論仍適用
  - **能學到什麼**：本章所有定義的完整版與證明

有了箭頭，就能判斷哪些轉換合法。下一章把它用在交換、切塊與合併，並量出差多少。

→ [Ch 12 — Interchange、tiling、fusion](./12-loop-transformations.md)
