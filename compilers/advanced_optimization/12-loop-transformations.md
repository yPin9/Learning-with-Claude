# Ch 12 — Interchange、tiling、fusion

> **目標**：能用方向向量判斷一個迴圈轉換合不合法，說出它省下什麼，並知道 `clang -O3` 會替你做哪些、不會做哪些。

> **環境**：LLVM 23.1.8，WSL2 Ubuntu 22.04，AMD Ryzen 7 5700G（每核 L1d 32 KiB、L2 512 KiB，共用 L3 16 MiB）。時間取多次最小值。量測時機器上有其他工作，數字用來看倍數，不是絕對效能。

## 為什麼需要這個？

先看兩段做同一件事的程式，差別只有 `i`、`j` 誰在外層：

```c
for (int j = 0; j < N; j++)              for (int i = 0; i < N; i++)
    for (int i = 0; i < N; i++)              for (int j = 0; j < N; j++)
        A[i][j] = B[i][j] + 1.0f;                A[i][j] = B[i][j] + 1.0f;
```

在 `N = 4096` 時，左邊約 456–649 ms，右邊約 20–24 ms，**差了二十倍以上**。加法次數完全相同。

差別在記憶體。CPU 一次從記憶體搬 64 bytes（一條 cache line，16 個 `float`）。右邊沿著列走，搬一次用 16 個數。左邊每次跳到下一列，搬 16 個只用 1 個，等到要用第 2 個時，那條 line 往往已經被擠掉了。

迴圈轉換處理的就是這類問題：**計算不變，換個順序做。** 早期程式設計師靠手動改寫，程式變得難讀，換一台機器又要重調。編譯器能不能代勞，取決於兩個問題：

1. **合法嗎？** 用 [Ch 11](./11-dependence-analysis.md) 的方向向量回答。
2. **划算嗎？** 用成本模型估計，經常猜不準。

> Cache 的組成與量測細節在 [Ch 17](./17-cache-data-layout.md)。這裡先記住「連續走便宜，跳著走貴」。

## 先建立直覺

把迭代空間當成一塊田，每一格要澆一次水。這些轉換都在改走法：

```
 原本             interchange       tiling             unroll-and-jam
 (先橫後直)        (先直後橫)         (一塊一塊)          (兩列一起橫走)

 → → → →         ↓ ↓ ↓ ↓         ┌1──┐┌2──┐       ⇉ ⇉ ⇉ ⇉
 → → → →         ↓ ↓ ↓ ↓         └───┘└───┘
 → → → →         ↓ ↓ ↓ ↓         ┌3──┐┌4──┐       ⇉ ⇉ ⇉ ⇉
 → → → →         ↓ ↓ ↓ ↓         └───┘└───┘
```

Fusion 和 fission 則處理兩塊田：兩塊同時走一遍，或拆成走兩遍。

不變的規則只有上一章那條：**箭頭的起點必須比終點先走到。**

## Interchange：交換兩層迴圈

### 合法性

交換 i、j 後，距離向量的兩個分量也跟著對調。合法條件是：**對調後，每個向量仍然字典序為正。**

| 相依 | 原本 | 對調後 | 結論 |
|---|---|---|---|
| `(1, 0)` | `(<, =)` | `(=, <)` | 合法 |
| `(0, 1)` | `(=, <)` | `(<, =)` | 合法 |
| `(1, -1)` | `(<, >)` | `(>, <)` | **不合法** |

會出事的只有 `(<, >)`。原本外層往前一圈，內層往後退；對調後變成外層往後退，目的比來源先執行。

光看規則不夠，把不合法的交換真的做一次：

```c
#include <stdio.h>
#include <string.h>
#define N 4
int A[N][N];
void init(void) { for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) A[i][j] = 10 * i + j; }
void show(const char *s) {
    printf("%s\n", s);
    for (int i = 0; i < N; i++) printf("  %2d %2d %2d %2d\n", A[i][0], A[i][1], A[i][2], A[i][3]);
}
int main(void) {
    init();
    for (int i = 1; i < N; i++)
        for (int j = 0; j < N - 1; j++) A[i][j] = A[i-1][j+1];
    show("原順序 i, j");
    init();
    for (int j = 0; j < N - 1; j++)
        for (int i = 1; i < N; i++) A[i][j] = A[i-1][j+1];
    show("交換後 j, i");
}
```

```
原順序 i, j
   0  1  2  3
   1  2  3 13
   2  3 13 23
   3 13 23 33
交換後 j, i
   0  1  2  3
   1  2  3 13
  11 12 13 23
  21 22 23 33
```

第三列第一格，原本是 2，交換後變成 11。值該沿著 `(1, -1)` 的箭頭，從右上一路傳到左下。交換後先處理 `j = 0` 整行，那時右上角的格子還沒更新，讀到的是舊值。

### 判斷程式

把這一章的合法性規則寫成程式，之後每種轉換都會用到：

```python
from itertools import permutations
def positive(d):
    """字典序為正：第一個非 '=' 的分量必須是 '<'；'*' 代表未知，從嚴處理"""
    for x in d:
        if x == "<": return True
        if x in (">", "*"): return False
    return True                         # 全 '='：同一次迭代內，順序由敘述決定

def swap(d, order): return tuple(d[k] for k in order)

def interchange_ok(dirs, order): return all(positive(swap(d, order)) for d in dirs)

def tileable(dirs):                     # 整個巢狀都能 tile 的充分條件
    return all(x in "<=" for d in dirs for x in d)

def unroll_jam_ok(dirs):                # 二層、展開外層
    # 外層 '<' 的相依在 jam 後可能縮成外層 '='，此時內層分量必須不為負
    return all(d[0] == "=" or d[1] in "<=" for d in dirs)

nests = {"上+左   A[i][j]=A[i-1][j]+A[i][j-1]": [("<","="), ("=","<")],
         "右上    A[i][j]=A[i-1][j+1]":         [("<",">")],
         "獨立    A[i][j]=B[i][j]+1":           [],
         "未知    A[idx[i]][j]=...":            [("*","=")]}
for name, dirs in nests.items():
    print(f"{name:42s} 交換={interchange_ok(dirs,(1,0))}  tile={tileable(dirs)}  jam={unroll_jam_ok(dirs)}")
print([o for o in permutations(range(3)) if interchange_ok([("<",">","=")], o)])
```

```
上+左   A[i][j]=A[i-1][j]+A[i][j-1]          交換=True  tile=True  jam=True
右上    A[i][j]=A[i-1][j+1]                  交換=False  tile=False  jam=False
獨立    A[i][j]=B[i][j]+1                    交換=True  tile=True  jam=True
未知    A[idx[i]][j]=...                     交換=False  tile=False  jam=True
[(0, 1, 2), (0, 2, 1), (2, 0, 1)]
```

最後一行處理三層迴圈，相依是 `(<, >, =)`。六種排列中只有三種合法，共同點是 i 仍在 j 前面。推廣到 n 層的規則相同：排列之後，向量的第一個非 `=` 分量必須是 `<`。

`*` 從嚴處理：可能是 `>`，就當成 `>`。「未知」那一列因此不能交換。

### 收益：用硬體計數器看

`loops.c` 收錄本章所有對照組，完整程式在文末的附錄。先編譯，再用 `perf` 只跑其中一個：

```bash
clang -O3 -march=native loops.c -o loops
perf stat -e cycles:u,instructions:u,cache-misses:u,dTLB-load-misses:u ./loops col
```

WSL2 的核心不一定提供硬體計數器，這台可以用；你的 `perf stat` 若顯示 `<not supported>`，就只看時間。下表扣掉初始化（`./loops none`），再除以處理的元素總數：

每個元素平均：

| 版本 | cycles | instructions | cache-misses | dTLB-load-misses |
|---|---|---|---|---|
| `col` | 129.3 | 2.38 | 5.132 | 2.009 |
| `row` | 3.1 | 0.28 | 0.028 | 0.002 |

（TLB 是虛擬位址轉換的快取，每一項對應一個 4 KiB 分頁。）

`col` 的每列相隔 16 KiB，每前進一步就換一個分頁。A、B 兩個陣列各換一次，所以每個元素約有 2 次 dTLB miss。交換後這項幾乎歸零。

`cache-misses` 是通用事件名稱，實際對應哪一層 cache 由 CPU 決定，也可能包含預取造成的請求。適合拿來比較同一台機器上的兩個版本，不要跨機器比。

`instructions` 也變少，因為內層連續之後，編譯器可以用 256-bit 向量，一次處理 8 個 `float`。**交換不只改善 cache，也讓向量化變得可行。**

## Tiling：切成小塊

矩陣轉置無法靠交換解決：

```c
for (int i = 0; i < N; i++)
    for (int j = 0; j < N; j++)
        A[i][j] = B[j][i];
```

無論誰在外層，A 和 B 總有一個是跳著走的。

**Tiling（切塊，也叫 blocking）** 把迭代空間切成小方塊，塊內做完再換下一塊：

```c
for (int ii = 0; ii < N; ii += T)
    for (int jj = 0; jj < N; jj += T)
        for (int i = ii; i < ii + T; i++)      /* N 是 T 的倍數，不必取 min */
            for (int j = jj; j < jj + T; j++)
                A[i][j] = B[j][i];
```

跳著走仍然存在，但塊內只碰 T 列。只要這些 cache line 在換塊之前沒被擠掉，每條 line 的 16 個數都用得到。

每個元素平均：

| 版本 | cycles | instructions | cache-misses | dTLB-load-misses |
|---|---|---|---|---|
| `trans` | 37.2 | 1.38 | 1.676 | 0.977 |
| `trans_tiled` | 18.7 | 2.13 | 0.207 | 0.034 |

時間從 229–347 ms 降到 93–126 ms，每元素的 dTLB miss 從約 1 次降到幾十分之一。指令數反而增加：多了兩層迴圈，每塊又短。**指令變多、時間變短**，再次說明不能只數指令。

### 塊的大小怎麼選

這裡用 `T = 32`：一塊碰 A 的 32 列和 B 的 32 列，每列 32 個 `float` 占 128 bytes，合計 `2 × 32 × 128 = 8 KiB`，放得進 32 KiB 的 L1d。

實際上不能只算容量。`N = 4096` 時，相鄰兩列相距剛好 16 KiB，會對應到同一組 cache set，還沒用滿容量就互相擠掉。這叫 conflict miss，也是 tiling 難以自動調整的原因之一：最佳大小與陣列寬度、cache 結構、TLB 都有關，通常要靠量測決定。

### 合法性

切塊之後，執行順序變成「先比塊，再比塊內」。只要有一個相依的分量是負的，就可能讓兩個塊互相等待對方，沒有任何一塊能先做完。

因此條件比交換更嚴：**要一起切塊的那幾層，每個距離分量都必須 ≥ 0**，也就是只能有 `<` 和 `=`。這樣的一組迴圈叫 **fully permutable（完全可置換）**，因為它們任意排列也都合法。

`(1, -1)` 不符合。但可以先把迭代空間推斜（skewing），讓它變成 `(1, 0)` 再切。[Ch 14](./14-polyhedral-scheduling.md) 會做完整的示範。

## Fusion 與 fission：合併與拆開

### Fusion

```c
#define N 1024
float a[N + 1], b[N + 1], c[N];
void ok(void) {
    for (int i = 0; i < N; i++) b[i] = a[i] * 2.0f;
    for (int i = 0; i < N; i++) c[i] = a[i] + b[i];
}
void ahead(void) {
    for (int i = 0; i < N; i++) b[i] = a[i] * 2.0f;
    for (int i = 0; i < N; i++) c[i] = a[i] + b[i + 1];
}
```

`ok` 可以合併成一個迴圈，`ahead` 不行。差別在相依的方向：

- `ok`：第 i 圈寫 `b[i]`，第二個迴圈的第 i 圈讀它。合併後在同一圈內，先寫後讀，沒問題。
- `ahead`：第二個迴圈的第 i 圈要讀 `b[i+1]`。合併後，第 i 圈就要用第 i+1 圈才寫的值。

規則：把兩個迴圈對齊後，**跨迴圈的相依距離不能是負的**。`ahead` 的距離是 -1，稱為 fusion-preventing dependence（阻止合併的相依）。

LLVM 有合併的 pass，預設關閉。clang 23 提供實驗旗標：

```bash
clang -O3 -fexperimental-loop-fusion -Rpass=loop-fusion \
      -Rpass-missed=loop-fusion -S -o /dev/null fuse_ok.c
```

```
fuse_ok.c:4:5: remark: [ok]:  and : Loops fused [-Rpass=loop-fusion]
fuse_ok.c:8:5: remark: [ahead]:  and : Dependencies prevent fusion [-Rpass-missed=loop-fusion]
```

好處是資料的重複使用。三個 32 MiB 陣列、大於 L3 時（把 `ok` 的 `N` 放大到 8 Mi，並拆成合併、不合併兩版計時），我們量到分開跑 17.7–22.3 ms、合併後 10.9–13.8 ms。分開跑時，第二個迴圈開始前，`a` 和 `b` 的前段早已被擠出 cache，得重新載入。陣列小到全放得進 cache 時，這個好處就不存在。

### Fission

Fission（也叫 loop distribution，迴圈拆分）反過來。常見目的是把擋住向量化的部分隔開：

```c
static inline unsigned mix(unsigned x) {        /* 一串可向量化的整數運算 */
    x ^= x >> 16; x *= 0x85ebca6bu; x ^= x >> 13; x *= 0xc2b2ae35u; return x ^ (x >> 16);
}
#ifdef HEAVY
#define WORK(x) mix(mix(mix(x)))
#else
#define WORK(x) ((x) * 3)
#endif
__attribute__((noinline)) void mixed(void) {    /* d 的遞迴擋住整個迴圈的向量化 */
    for (int i = 1; i < M; i++) { d[i] = (d[i-1] ^ a[i]) * 31; b[i] = WORK(a[i]); }
}
__attribute__((noinline)) void fissioned(void) {
    for (int i = 1; i < M; i++) d[i] = (d[i-1] ^ a[i]) * 31;
    for (int i = 1; i < M; i++) b[i] = WORK(a[i]);
}
```

`d[i]` 依賴 `d[i-1]`，只能一圈一圈算。它和 `b[i]` 綁在一起時，整個迴圈都不能向量化。拆開後，`b` 的那半可以。

外面包的計時程式和附錄相同，`M = 2048`，每個陣列 8 KiB，排除 cache 的影響。

量兩種工作量。輕的 `WORK` 只乘一次，重的（`-DHEAVY`）做三輪位元混合：

```
mixed        1.71 us
fissioned    1.70 us
HEAVY
mixed        6.20 us
fissioned    1.99 us
```

輕的時候**沒有差別**。遞迴那條鏈每圈要等上一圈的結果，合理的解釋是：CPU 在等待時順便就把 `b` 算完了，亂序執行替你做了類似的事。只有當其餘工作超過這條鏈的等待時間，拆分才有收益，這裡約快三倍（機器忙碌時量到二到四倍）。

合法性的條件：**拆開後，後半的敘述不能有相依指回前半**。如果 S2 在第 i 圈寫的值，S1 要在第 i+1 圈讀，兩者就形成循環，不能拆。

合併改善重用，拆分幫助向量化並減少同時使用的暫存器，兩者互為反向。沒有哪個永遠比較好。

## Unroll-and-jam：外層展開，內層合併

矩陣乘向量，每列累加到 `y[i]`：

```c
for (int i = 0; i < 512; i++)
    for (int j = 0; j < 512; j++) y[i] += B[i][j] * x[j];
```

內層是浮點累加，每次加法都要等上一次的結果。編譯器不能把累加拆成好幾條同時進行，因為浮點加法不符合結合律，改變順序會改變結果。

**Unroll-and-jam** 先把外層展開 4 次，得到 4 個內層迴圈，再把它們合併成一個：

```c
__attribute__((noinline)) void matvec_jam4(void) {
    for (int i = 0; i < 512; i += 4)
        for (int j = 0; j < 512; j++) {
            y[i]   += B[i][j]   * x[j];
            y[i+1] += B[i+1][j] * x[j];
            y[i+2] += B[i+2][j] * x[j];
            y[i+3] += B[i+3][j] * x[j];
        }
}
```

現在同一圈有 4 條互不相關的累加鏈，CPU 可以同時處理。每個 `y[i]` 的加法順序沒有改變，結果逐位元相同。

每個元素平均：

| 版本 | cycles | instructions | cache-misses | dTLB-load-misses |
|---|---|---|---|---|
| `matvec` | 5.8 | 2.20 | 0.068 | 0.002 |
| `matvec_jam4` | 1.2 | 1.69 | 0.062 | 0.001 |

時間從 0.34–0.44 ms 降到 0.08–0.10 ms，約四倍。這兩個版本的 cache miss 差不多，收益來自每圈不必互相等待，不是 cache。

**合法性**：展開 u 次再合併，等於把外層相距不到 u 的圈擠進同一圈。如果有相依是 `(<, >)`，且外層距離小於 u，合併後內層就會倒著走，不合法。`(<, =)` 與 `(<, <)` 沒問題。

## 底層機制：LLVM 23 預設做了什麼

這是最容易以訛傳訛的部分，直接問工具。先看 `opt` 的 `-O3`：

```bash
opt -passes='default<O3>' -print-pipeline-passes -disable-output < /dev/null |
  tr ',' '\n' | grep -nE 'loop-(interchange|distribute|unroll|fusion|rotate|vectorize|unroll-and-jam)'
```

```
44:loop-rotate<header-duplication;no-prepare-for-lto;no-check-exit-count>
53:loop-unroll-full)
87:loop(loop-rotate<header-duplication;no-prepare-for-lto;check-exit-count>
89:loop-interchange)
90:loop-distribute
92:loop-vectorize<no-interleave-forced-only;no-vectorize-forced-only;>
101:loop-unroll<O3>
```

`loop-interchange` 在裡面。再對 `clang -O3` 做同樣的事：

```bash
clang -O3 -S -o /dev/null -mllvm -print-pipeline-passes inter.c | tr ',' '\n' |
  grep -nE 'loop-(interchange|distribute|unroll|fusion|rotate|vectorize|unroll-and-jam)'
```

```
45:loop-rotate<header-duplication;no-prepare-for-lto;no-check-exit-count>
54:loop-unroll-full)
88:loop(loop-rotate<header-duplication;no-prepare-for-lto;check-exit-count>
90:loop-distribute
92:loop-vectorize<no-interleave-forced-only;no-vectorize-forced-only;>
101:loop-unroll<O3>
```

**它不見了。** 同一個版本，`opt -O3` 會做 interchange，`clang -O3` 不會。

原因可以在提交紀錄中找到。2026 年 6 月，LLVM 把 pipeline 的預設值改為開啟；但 clang 前端用自己的預設值「關」蓋過它。前端直到 2026 年 8 月底才在主線改成開啟，23.1.8 沒有包含那次修改。

所以在這個版本要自己加 `-floop-interchange`。用三個函式測試：

```c
#define N 1024
double A[N][N], B[N][N], C[N][N];
void copy_t(void) {
    for (int j = 0; j < N; j++)
        for (int i = 0; i < N; i++)
            A[i][j] = B[i][j] + 1.0;
}
void bad(void) {
    for (int j = 0; j < N - 1; j++)
        for (int i = 1; i < N; i++)
            A[i][j] = A[i-1][j+1] + 1.0;
}
void matmul(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++)
            for (int k = 0; k < N; k++)
                C[i][j] += A[i][k] * B[k][j];
}
```

```bash
clang -O3 -Rpass=loop-interchange -Rpass-missed=loop-interchange -S -o /dev/null inter.c
```

沒有任何輸出，因為 pass 根本沒跑。加上旗標：

```
inter.c:5:9: remark: Loop interchanged with enclosing loop. [-Rpass=loop-interchange]
inter.c:10:9: remark: Cannot interchange loops due to dependences. [-Rpass-missed=loop-interchange]
inter.c:16:13: remark: Only inner loops with induction or reduction PHI nodes can be interchanged currently. [-Rpass-missed=loop-interchange]
inter.c:16:13: remark: Only inner loops with induction or reduction PHI nodes can be interchanged currently. [-Rpass-missed=loop-interchange]
```

- `copy_t`：成功。同樣的旗標用在 `loops.c`，`col` 的時間從 456–649 ms 降到 15–40 ms。
- `bad`：相依是 `(<, >)` 型，正確拒絕。
- `matmul`：也失敗，理由卻不是相依。`C[i][j]` 在最內層不變，前面的 pass 已把它提升成暫存器裡的累加，形成 LLVM 目前處理不了的 phi 形狀。**先做的最佳化擋住了後面的**，這是 [Ch 23](./23-phase-ordering.md) 的主題。

其他轉換的現況：

| 轉換 | `clang -O3`（23.1.8） | 怎麼開 |
|---|---|---|
| Loop rotation、展開 | 開 | 預設 |
| Interchange | 關（`opt -O3` 為開） | `-floop-interchange` |
| Distribution | pass 有跑，只處理有標記的迴圈 | `#pragma clang loop distribute(enable)` |
| Fusion | 關 | `-fexperimental-loop-fusion` |
| Unroll-and-jam | 關 | `-mllvm -enable-unroll-and-jam` |
| Tiling | 一般 pipeline 沒有 | 手寫，或 Polly（[Ch 14](./14-polyhedral-scheduling.md)） |

`#pragma` 也不保證有效。只寫 `#pragma unroll_and_jam(4)`、不開 pass，clang 會警告：

```
jam.c:5:5: warning: loop not unroll-and-jammed: the optimizer was unable to perform the requested transformation; the transformation might be disabled or specified as part of an unsupported transformation ordering [-Wpass-failed=transform-warning]
```

為什麼預設這麼保守？除了編譯時間，還有兩個原因。一是正確性：interchange 的開啟提案從 2025 年初討論到 2026 年中，前提之一就是先修好相依性分析的錯誤。二是成本模型：編譯期不知道陣列多大，切塊大小又跟機器有關，猜錯會變慢。

GCC 的選擇不同。本機的 GCC 11.4 用 `gcc -O3 -Q --help=optimizers` 查詢，`-floop-interchange` 和 `-ftree-loop-distribution` 都是開啟的，`-O2` 則關閉。

## 對比與取捨

| 轉換 | 合法條件 | 主要收益 | 主要代價 |
|---|---|---|---|
| Interchange | 對調後仍字典序為正 | 連續存取、可向量化 | 可能破壞原本良好的重用 |
| Tiling | 各分量 ≥ 0 | 重用留在 cache 內 | 迴圈額外負擔、塊大小難選 |
| Fusion | 跨迴圈的距離 ≥ 0 | 重用、較少的迴圈負擔 | 同時使用的陣列變多，可能擋住向量化 |
| Fission | 沒有相依指回前半 | 隔離遞迴、可向量化 | 失去重用 |
| Unroll-and-jam | 不可有短距離的 `(<, >)` | 多條獨立運算鏈、重用暫存器 | 程式變大、暫存器壓力 |

## 踩雷集錦

1. **「`-O3` 會幫我把迴圈順序調好」**：在 clang 23.1.8 不會。寫的時候就讓最右邊的下標在最內層變動。
2. **「有相依就不能交換」**：`(1, 0)` 和 `(0, 1)` 都可以。只有 `(<, >)` 會擋。
3. **「能交換就能 tile」**：對兩層迴圈，若原順序和交換後都合法，才推得出沒有負分量。三層以上要逐一檢查每個分量。
4. **「拆開能向量化，所以一定比較快」**：本章的輕量例子沒有差別。瓶頸在遞迴那條鏈時，向量化其餘部分沒有用。
5. **「用 `opt -O3` 的結果推論 `clang -O3`」**：前端會改 pipeline 選項。要查 clang 的行為，就用 clang 印。

## 進階：非完美巢狀與組合

本章的例子多是**完美巢狀（perfectly nested）**，所有敘述都在最內層。實際程式常在兩層之間夾敘述：

```c
for (i ...) { s = 0; for (j ...) s += A[i][j]; b[i] = s; }
```

這種迴圈不能直接交換，得先把 `s` 擴成陣列、拆成三個迴圈，再交換中間那個。一個目標常需要一串轉換，而中間步驟單獨看可能變慢。

逐個套用「交換、推斜、切塊、合併」，每步都要重新檢查合法性，還要決定順序。Wolf 和 Lam 在 1991 年把交換、反轉、推斜統一成矩陣，再和切塊結合。下一章更進一步：把整個執行順序當成一個數學物件，一次表示所有組合。

## 動手練習

1. 對 `A[i][j] = A[i-1][j-1] + A[i-1][j]`，寫出距離向量，判斷能不能交換、能不能 tile，再用 `legal.py` 確認。
2. 把 `loops.c` 的 `T` 改成 8、16、64、256，畫出時間曲線。哪裡開始變慢？
3. 把 `N` 從 4096 改成 4100（`T` 改成 4 的倍數，例如 20，才能整除），比較 `trans` 的時間，觀察 conflict miss 的影響。
4. 把 `inter.c` 的 `matmul` 改寫成 `i, k, j` 順序，用 `-Rpass=loop-vectorize` 看最內層有沒有向量化。

## 附錄：loops.c

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define N 4096
#define T 32
static float A[N][N], B[N][N], x[N], y[N];
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }

__attribute__((noinline)) void col(void) {      /* 內層沿著行往下走 */
    for (int j = 0; j < N; j++)
        for (int i = 0; i < N; i++) A[i][j] = B[i][j] + 1.0f;
}
__attribute__((noinline)) void row(void) {      /* 交換後：內層沿著列走 */
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) A[i][j] = B[i][j] + 1.0f;
}
__attribute__((noinline)) void trans(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) A[i][j] = B[j][i];
}
__attribute__((noinline)) void trans_tiled(void) {
    for (int ii = 0; ii < N; ii += T)
        for (int jj = 0; jj < N; jj += T)
            for (int i = ii; i < ii + T; i++)   /* N 是 T 的倍數，不必取 min */
                for (int j = jj; j < jj + T; j++) A[i][j] = B[j][i];
}
__attribute__((noinline)) void matvec(void) {
    for (int i = 0; i < 512; i++)
        for (int j = 0; j < 512; j++) y[i] += B[i][j] * x[j];
}
__attribute__((noinline)) void matvec_jam4(void) {
    for (int i = 0; i < 512; i += 4)
        for (int j = 0; j < 512; j++) {
            y[i]   += B[i][j]   * x[j];
            y[i+1] += B[i+1][j] * x[j];
            y[i+2] += B[i+2][j] * x[j];
            y[i+3] += B[i+3][j] * x[j];
        }
}
static void run(const char *name, void (*f)(void), int reps) {
    double best = 1e9;
    for (int r = 0; r < 9; r++) {
        double t = now();
        for (int k = 0; k < reps; k++) f();
        t = (now() - t) / reps;
        if (t < best) best = t;
    }
    printf("%-12s %9.3f ms\n", name, best * 1e3);
}
int main(int argc, char **argv) {
    struct { const char *name; void (*f)(void); int reps; } t[] = {
        {"col", col, 1}, {"row", row, 1}, {"trans", trans, 1}, {"trans_tiled", trans_tiled, 1},
        {"matvec", matvec, 200}, {"matvec_jam4", matvec_jam4, 200} };
    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) B[i][j] = i ^ j;
    for (int i = 0; i < N; i++) x[i] = 1.0f / (i + 1);
    memset(A, 1, sizeof A);
    for (int k = 0; k < 6; k++)
        if (argc < 2 || !strcmp(argv[1], t[k].name)) run(t[k].name, t[k].f, t[k].reps);
    fprintf(stderr, "%g %g\n", A[7][9], y[5]);     /* 讓結果有人用 */
}
```

## 本章重點整理

- 迴圈轉換不減少計算，只改變順序，讓資料重用發生得更早。
- 合法性都回到同一條規則：相依的來源必須先執行。
- 兩層 interchange 只怕 `(<, >)`；tiling 要求每個分量都不為負。
- 收益要分清來源：cache、TLB、向量化，或更多獨立的運算鏈。
- `clang -O3` 在 23.1.8 不做 interchange、fusion、tiling 與 unroll-and-jam。

## 自我檢核

- [ ] 不看表格，能說明 `(<, >)` 為什麼擋住交換嗎？試著舉出會讀到舊值的格子。
- [ ] 如果面試官問「tiling 和 interchange 的合法條件哪個嚴格」，你怎麼回答？
- [ ] 為什麼 unroll-and-jam 不需要 `-ffast-math`，而內層累加的向量化需要？
- [ ] 給你一個拆分後沒變快的迴圈，你會先懷疑什麼？
- [ ] 看看你手上專案的熱點迴圈：最內層變動的是哪個下標？

## 延伸閱讀

### 論文

- **[A Data Locality Optimizing Algorithm](https://suif.stanford.edu/papers/wolf91a.pdf)** — Wolf、Lam，PLDI（1991）
  - **核心貢獻**：把交換、反轉、推斜表示成 unimodular 矩陣，再搭配切塊，並用「重用向量」估計局部性
  - **讀哪裡**：第 2 節（轉換理論）與第 3 節（切塊）；第 4 節的重用量化可以第二輪再看
  - **和本章的關聯**：把合法性從逐項檢查，推廣到矩陣乘上相依向量
  - **前提知識**：矩陣乘法、本章的合法性規則

### 官方文件

- **[LLVM Code Transformation Metadata](https://llvm.org/docs/TransformMetadata.html)**
  - **讀哪裡**：「Pass-Specific Transformation Metadata」裡 Unroll-And-Jam、Loop Distribution、Loop Interchange 三段，以及「Leftover Transformations」
  - **能學到什麼**：`#pragma` 在 IR 裡變成什麼，以及要求沒被執行時為什麼會出現那條警告
  - **前提知識**：IR 的 metadata 語法

### 原始碼與提交

- **[LoopInterchange.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Transforms/Scalar/LoopInterchange.cpp)**
  - **讀哪裡**：搜尋 `OptimizationRemarkMissed`，把每個拒絕理由當成一張清單來讀
  - **能學到什麼**：理論上合法和實作上支援之間差多少
  - **前提知識**：[Ch 10](./10-loop-canonical-scev.md)、[Ch 11](./11-dependence-analysis.md)

- **[clang／flang 預設開啟 loop interchange 的提交](https://lists.llvm.org/pipermail/flang-commits/2026-August/084328.html)** — Madhur Amilkanthwar（2026 年 8 月）
  - **讀哪裡**：開頭的提交說明
  - **能學到什麼**：pipeline 預設值和前端預設值為何不一致，也就是本章看到的差異
  - **前提知識**：無

### 書籍

- **《Optimizing Compilers for Modern Architectures》** — Allen、Kennedy（Morgan Kaufmann，2001）
  - **讀哪幾章**：談 cache 管理與暫存器使用的章節，涵蓋 blocking、fusion、unroll-and-jam
  - **能學到什麼**：每個轉換的完整演算法與證明。書中的機器較舊，條件仍適用

一次做一種轉換，組合起來很快就失控。下一章換一種表示法，讓所有順序都變成同一種東西。

→ [Ch 13 — Polyhedral（上）：用整數集合表示迴圈](./13-polyhedral-model.md)
