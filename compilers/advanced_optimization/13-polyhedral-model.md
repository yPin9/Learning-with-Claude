# Ch 13 — Polyhedral（上）：用整數集合表示迴圈

> **目標**：能把一個小迴圈寫成三樣東西：有哪些點要跑、每個點碰哪些格子、什麼時候跑；再由它們算出精確的相依。

> **環境**：islpy 2026.2.2（isl 的 Python 介面）、Python 3.10、LLVM 23.1.8，WSL2 Ubuntu 22.04。

## 為什麼需要這個？

[Ch 12](./12-loop-transformations.md) 的轉換各有名字、各有規則：交換看對調後的方向，切塊看負分量，合併看跨迴圈距離。實際的程式往往需要好幾個一起做，例如「先推斜，再合併，再切塊」。這時會遇到三個麻煩：

1. 每做一步都要重新檢查合法性，檢查方法還不一樣。
2. 中間步驟可能暫時不合法，但整串做完其實合法。
3. 做完兩三步後，迴圈界限充滿 `min`、`max`，人和編譯器都很難再往下改。

問題出在我們一直在改**迴圈的文字**。Polyhedral model（多面體模型）換一個對象：不改文字，改**執行計畫**。

它把迴圈拆成幾個數學物件，在上面決定新的執行順序，最後才一次產生新的迴圈。Feautrier 在 1991 年前後的一系列論文奠定了相依分析與排程的基礎，後來的 Pluto、GCC 的 Graphite、LLVM 的 Polly 都走這條路。

這一章只做前半：學會怎麼表示。下一章才改順序。

## 先建立直覺

想像你是工地主任，手上有三張紙：

```
 1. 工作清單              2. 材料表                 3. 時刻表
 (iteration domain)      (access relation)         (schedule)

 S(1,1) S(1,2) S(1,3)    S(i,j) 要用 A[i-1][j]     S(1,1) → 第 1 天
 S(2,1) S(2,2) S(2,3)           要用 A[i][j-1]     S(1,2) → 第 2 天
 S(3,1) S(3,2) S(3,3)           產出 A[i][j]       ...
```

- 換施工順序，改第 3 張就好。
- 新時刻表行不行，要看第 2 張：材料做好之前不能用。
- 第 1 張不變，因為要做的事一件都不能少。

普通的 `for` 迴圈把三張紙揉成一團。Polyhedral 的第一步就是把它們分開。

這個比喻的限制：工地可以兩個人同時做事，時刻表也能排同一時刻。這在模型裡同樣成立，代表可以平行，我們在下一章處理。

## 手算一次：3 × 3 的小例子

整章使用這個迴圈，取 `N = 4`：

```c
for (int i = 1; i < N; i++)
    for (int j = 1; j < N; j++)
S:      A[i][j] = A[i-1][j] + A[i][j-1];
```

`S` 是敘述的名字。`S(2,3)` 表示 `i = 2, j = 3` 時執行的那一次，叫做一個**敘述實例（statement instance）**。原始碼只有一個 S，執行時有 9 個實例。

### 第一張紙：iteration domain

把 9 個點畫出來：

```
  j
  3 │  ●   ●   ●
  2 │  ●   ●   ●
  1 │  ●   ●   ●
    └──────────────
       1   2   3    i
```

不用逐一列出，用不等式描述就好：

```
D = { S[i,j] : 1 ≤ i < N  且  1 ≤ j < N }
```

這就是 **iteration domain（迭代域）**。每個不等式切掉平面的一半，剩下的區域是多邊形；維度更高就是多面體，名字由此而來。我們要的是區域裡的**整數點**，不是整塊區域。

`N` 是**參數**：執行前不知道，但執行期間不變。式子對所有 `N` 都成立，這是和上一章窮舉法的主要差別。

### 第二張紙：access relation

```
寫：S[i,j] → A[i,j]
讀：S[i,j] → A[i-1,j]
    S[i,j] → A[i,j-1]
```

箭頭左邊是「誰」，右邊是「碰哪一格」。這叫 **access relation（存取關係）**。一個實例可以讀很多格，所以用關係（一對多），不用函數。

拿 `S(2,3)` 代入：寫 `A[2,3]`，讀 `A[1,3]` 和 `A[2,2]`。

### 第三張紙：schedule

```
S[i,j] → [i, j]
```

右邊是「時間」。時間可以是一串數字，像「第 i 天、第 j 小時」。比較先後時，先比第一個，相同再比第二個，和查字典一樣，這叫**字典序（lexicographic order）**。

原始的雙層迴圈，時刻表正好是 `[i, j]`。如果改成 `[j, i]`，就是迴圈交換。**交換兩層迴圈，在這裡只是對調兩個字母。**

## 用 islpy 寫下來

isl（Integer Set Library）是 Sven Verdoolaege 寫的 C 函式庫，專門操作這種集合與關係。Polly、GCC Graphite 都用它。islpy 是它的 Python 介面，字串語法幾乎就是上面的數學式：

```python
import islpy as isl
D = isl.Set("[N] -> { S[i,j] : 1 <= i < N and 1 <= j < N }")
W = isl.Map("[N] -> { S[i,j] -> A[i,j] }")
R = isl.UnionMap("[N] -> { S[i,j] -> A[i-1,j]; S[i,j] -> A[i,j-1] }")
N4 = isl.Set("[N] -> { : N = 4 }")

def points(s):
    out = []
    s.intersect_params(N4).foreach_point(
        lambda p: out.append(tuple(
            p.get_coordinate_val(isl.dim_type.set, k).to_python()
            for k in range(s.dim(isl.dim_type.set)))))
    return sorted(out)

print("D  =", D)
print("點 :", points(D))
print("讀取的範圍:", R.intersect_domain(D.to_union_set()).range().coalesce())
one = isl.UnionSet("[N] -> { S[2,3] }")
print("S[2,3] 讀:", one.apply(R))
print("S[2,3] 寫:", one.apply(W.to_union_map()))
```

```
D  = [N] -> { S[i, j] : 0 < i < N and 0 < j < N }
點 : [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3)]
讀取的範圍: [N] -> { A[i0, i1] : 0 <= i0 < N and 0 <= i1 < N and ((i0 > 0 and i1 <= -2 + N) or (i0 <= -2 + N and i1 > 0)) }
S[2,3] 讀: [N] -> { A[1, 3]; A[2, 2] }
S[2,3] 寫: [N] -> { A[2, 3] }
```

語法對照：

| 寫法 | 意思 |
|---|---|
| `[N] -> { ... }` | `N` 是參數 |
| `{ S[i,j] : 條件 }` | 集合（Set）：滿足條件的整數點 |
| `{ S[i,j] -> A[i,j] }` | 關係（Map）：從左邊對應到右邊 |
| `UnionSet`、`UnionMap` | 可以裝不同名字的東西，例如多個敘述或多個陣列 |

「讀取的範圍」那行值得細看。它說讀到的格子包含兩條邊界和內部，但不含兩個角：`A[0][0]` 和 `A[N-1][N-1]`。isl 直接算出整個迴圈會碰到的記憶體形狀，不必跑任何一圈。

### 迴圈形狀不一定是方的

三角形、有步進的迴圈都能表示，但有些不行：

```python
import islpy as isl
for s in ["{ S[i,j] : 0 <= i < 10 and 0 <= j <= i }",
          "{ S[i] : 0 <= i < 20 and i mod 3 = 1 }",
          "[n] -> { S[i] -> A[n*i] }",
          "{ S[i,j] -> A[i*j] }"]:
    try:
        print("OK  ", (isl.Map if "->  A" in s or "-> A" in s else isl.Set)(s))
    except Exception as e:
        print("FAIL", s, "|", str(e).splitlines()[0])
```

```
OK   { S[i, j] : 0 <= i <= 9 and 0 <= j <= i }
OK   { S[i] : (-1 + i) mod 3 = 0 and 0 <= i <= 19 }
FAIL [n] -> { S[i] -> A[n*i] } | call to isl_map_read_from_str failed: syntax error in /project/isl/isl_stream.c:149
FAIL { S[i,j] -> A[i*j] } | call to isl_map_read_from_str failed: syntax error in /project/isl/isl_stream.c:149
```

後兩個失敗，因為兩個變數相乘不是**仿射（affine）**。仿射指「變數乘常數、相加、再加常數」，例如 `2*i + 3*j - 1`。isl 處理的語言叫 Presburger 算術：整數的加法、比較、整除取餘、且／或／非，以及「存在」，但**沒有變數乘變數**。

為什麼要自我設限？因為加上一般的乘法後，「這組式子有沒有整數解」就變成不可判定的問題，沒有任何演算法能對所有輸入都回答。限制在仿射範圍內，每個問題都保證有答案。

## 從三張紙算出相依

這是整套方法的核心。上一章用迴圈窮舉每一對，現在只用集合運算。

問題：**哪個實例寫的值，會被哪個實例讀到同一格？** 用一條鏈來想：

```
  S(寫的人) ──W──► A[某格] ◄──R── S(讀的人)
```

順著 W 走到格子，再**倒著**走 R 回到讀的人，就連起來了：

```
同一格 = W 接上 R 的反向
flow   = 同一格  ∩  寫的時間早於讀的時間
```

### 先手算

寫 `S(i,j)` 碰 `A[i,j]`。誰讀 `A[i,j]`？

- 透過 `A[i'-1, j']` 讀：`i'-1 = i`、`j' = j`，所以是 `S(i+1, j)`。
- 透過 `A[i', j'-1]` 讀：`i' = i`、`j'-1 = j`，所以是 `S(i, j+1)`。

加上兩端都要在 domain 內：第一種需要 `i+1 < N`，所以 `i ≤ N-2`。

### 再用 isl 算

```python
import islpy as isl
D = isl.UnionSet("[N] -> { S[i,j] : 1 <= i < N and 1 <= j < N }")
W = isl.UnionMap("[N] -> { S[i,j] -> A[i,j] }").intersect_domain(D)
T = isl.UnionMap("[N] -> { S[i,j] -> [i,j] }").intersect_domain(D)
before = T.lex_lt_union_map(T)             # 左邊的執行時間嚴格早於右邊
total = isl.UnionMap("{ }")

for name, text in [("上", "A[i-1,j]"), ("左", "A[i,j-1]")]:
    R = isl.UnionMap("[N] -> { S[i,j] -> %s }" % text).intersect_domain(D)
    same_cell = W.apply_range(R.reverse())  # 寫者 -> 讀同一格的人
    flow = same_cell.intersect(before)
    total = total.union(flow)
    print(name, "flow:", flow.coalesce())
    print(name, "距離:", flow.deltas().coalesce())
print("合併印出:", total.coalesce())
```

```
上 flow: [N] -> { S[i, j] -> S[i' = 1 + i, j' = j] : 0 < i <= -2 + N and 0 < j < N }
上 距離: [N] -> { S[i = 1, j = 0] : N >= 3 }
左 flow: [N] -> { S[i, j] -> S[i' = i, j' = 1 + j] : 0 < i < N and 0 < j <= -2 + N }
左 距離: [N] -> { S[i = 0, j = 1] : N >= 3 }
合併印出: [N] -> { S[i, j] -> S[i', j' = 1 + i + j - i'] : i > 0 and j > 0 and i' >= i and 2 - N + i + j <= i' <= 1 + i and i' < N }
```

前四行和手算完全一致。逐步對照程式：

| 程式 | 意思 |
|---|---|
| `R.reverse()` | 箭頭倒過來：格子 → 讀的人 |
| `W.apply_range(...)` | 接上去：寫的人 → 格子 → 讀的人 |
| `T.lex_lt_union_map(T)` | 所有「左邊時間早於右邊」的配對 |
| `.intersect(before)` | 兩個條件都要成立 |
| `.deltas()` | 目的減來源，就是上一章的距離向量 |

`flow` 是一個集合，裝著所有相依的配對。它也是由不等式圍出來的，所以叫 **dependence polyhedron（相依多面體）**。

最後一行把兩個方向合併印出，變成難讀的樣子。那是 `coalesce()` 合併的結果，等價於前兩條的聯集：令 `i' = i+1` 得 `j' = j`，令 `i' = i` 得 `j' = j+1`。**看不懂 isl 的輸出時，先把關係拆小，再個別印。**

### 比距離向量多了什麼？

上一章的 `(1, 0)` 只說「有這種箭頭」。相依多面體還說了**哪些點有這種箭頭**，例如 `i = N-1` 那一列沒有往下的箭頭。邊界、三角形、只在某些圈發生的相依，都能精確保留。

## 相依測試變成「集合是不是空的」

上一章的 GCD、Banerjee 都只能說「確定無」或「可能有」。現在可以得到精確答案：

```python
import islpy as isl
def conflict(name, dom, f, g):
    """A[f(i)] = ... A[g(i)] ...：列出不同迭代碰同一格的 (i, i')"""
    D = isl.Set(dom)
    W = isl.Map(f"[N] -> {{ S[i] -> A[{f}] }}").intersect_domain(D)
    R = isl.Map(f"[N] -> {{ S[i] -> A[{g}] }}").intersect_domain(D)
    dep = W.apply_range(R.reverse()).intersect(isl.Map("[N] -> { S[i] -> S[k] : i != k }"))
    print(f"{name:14s} empty={dep.is_empty()}  {dep.coalesce()}")

box = "[N] -> { S[i] : 0 <= i < N }"
conflict("2i / 2i+1", box, "2i", "2i+1")
conflict("i / i+100", "{ S[i] : 0 <= i < 50 }", "i", "i+100")
conflict("i / 9-i", "{ S[i] : 0 <= i < 10 }", "i", "9-i")
conflict("4i / 2i+6", "{ S[i] : 0 <= i < 10 }", "4i", "2i+6")
```

```
2i / 2i+1      empty=True  [N] -> { S[i] -> S[i'] : false }
i / i+100      empty=True  [N] -> { S[i] -> S[i'] : false }
i / 9-i        empty=False  [N] -> { S[i] -> S[i' = 9 - i] : 0 <= i <= 9 }
4i / 2i+6      empty=False  [N] -> { S[i] -> S[i' = -3 + 2i] : 4 <= i <= 6; S[i = 2] -> S[i' = 1] }
```

- 第一列是 GCD 的例子，第二列是 Banerjee 的例子，都直接得到空集合。
- `i / 9-i`：折返的存取，距離不固定，仍能精確描述。
- `4i / 2i+6`：寫在 `i = 2` 的格子由 `i = 1` 讀，`i = 4..6` 則往後傳。上一章窮舉的結果多了 `(3, 3)`，這裡因為條件要求 `i ≠ k` 而排除。

代價是計算量。變數與限制變多時，isl 的運算可能非常慢，所以 Polly 等工具都會設計算上限，超過就放棄。

## 以位址計，還是以數值計？

看一個用暫存變數傳值的迴圈：

```c
for (int i = 0; i < N; i++) {
S:  t = a[i];
U:  b[i] = t;
}
```

`t` 只有一格，所有圈都共用它。用剛才的方法，每個 S 都和後面所有的 U 有相依，因為碰到同一個位址。

但 `U(3)` 真正拿到的值，只來自 `S(3)`。更早寫的值都被蓋掉了。

這是兩種不同的相依：

- **memory-based（以位址計）**：碰到同一格就算。
- **value-based（以數值計）**：只算「最後一次寫入」，也就是資料真正的來源。這個分析叫 **array dataflow analysis**。

isl 直接支援後者：

```python
import islpy as isl
def flow_of(dom, w, r, sched):
    D = isl.UnionSet(dom)
    W = isl.UnionMap(w).intersect_domain(D)
    R = isl.UnionMap(r).intersect_domain(D)
    T = isl.UnionMap(sched).intersect_domain(D)
    mem = W.apply_range(R.reverse()).intersect(T.lex_lt_union_map(T))
    info = isl.UnionAccessInfo.from_sink(R).set_must_source(W).set_schedule_map(T)
    val = info.compute_flow().get_must_dependence()
    return mem.coalesce(), val.coalesce()

# for i: { S: t = a[i];  U: b[i] = t; }
mem, val = flow_of("[N] -> { S[i] : 0 <= i < N; U[i] : 0 <= i < N }",
                   "[N] -> { S[i] -> t[] }", "[N] -> { U[i] -> t[] }",
                   "[N] -> { S[i] -> [i,0]; U[i] -> [i,1] }")
print("以位址計:", mem)
print("以數值計:", val)
```

```
以位址計: [N] -> { S[i] -> U[i'] : i >= 0 and i <= i' < N }
以數值計: [N] -> { S[i] -> U[i' = i] : 0 <= i < N }
```

第一行是三角形：每個 `S[i]` 連到所有 `i' ≥ i`。第二行只剩對角線。

第一種告訴你「在不改變儲存方式的前提下，順序受什麼限制」。第二種告訴你「資料本身的流動」。如果把 `t` 擴充成 `t[i]`，每圈一格，第一種就會縮成第二種，迴圈也就能平行。

**產生程式時，若沿用原本的儲存方式，就必須遵守第一種**，包括 anti 和 output。只看數值相依就重排，會把還沒用完的 `t` 蓋掉。這是初學時最容易犯的錯。

## 底層機制：時刻表怎麼看出平行

把同一個迴圈的時刻表換成 `S[i,j] → [i+j]`，列出每個時刻有誰：

```python
import islpy as isl
D = isl.UnionSet("{ S[i,j] : 1 <= i < 4 and 1 <= j < 4 }")
wave = isl.UnionMap("{ S[i,j] -> [i+j] }").intersect_domain(D)
for t in range(2, 7):
    now = wave.intersect_range(isl.UnionSet("{ [%d] }" % t)).domain()
    out = []
    now.foreach_point(lambda p: out.append(p.to_str().strip("{ }")))
    print(t, sorted(out))
```

```
2 ['S[1, 1]']
3 ['S[1, 2]', 'S[2, 1]']
4 ['S[1, 3]', 'S[2, 2]', 'S[3, 1]']
5 ['S[2, 3]', 'S[3, 2]']
6 ['S[3, 3]']
```

左邊是時刻，右邊是在那一刻執行的實例。畫在原圖上是一條條斜線：

```
  j
  3 │  4   5   6         數字是 i+j，也就是執行的時刻
  2 │  3   4   5         同一條斜線上的點，彼此沒有箭頭
  1 │  2   3   4
    └──────────────
       1   2   3    i
```

這叫 **wavefront（波前）**。時刻 4 的三個點可以同時執行。

檢查一下：兩種箭頭 `(1,0)` 和 `(0,1)`，走一步 `i+j` 都剛好加 1。所以每個箭頭都從早的時刻指向晚的時刻，時刻表合法。

原本的迴圈兩層都攜帶相依，任何一層都不能直接平行。換一張時刻表，平行就出現了。**平行度一直都在相依裡，只是原來的順序看不出來。** 怎麼自動找出這種時刻表，是下一章的內容。

## 多個敘述怎麼排

同一張時刻表要能排不同的敘述。在時間裡加常數維度就行：

```c
for (i = 0; i < N; i++) {
S:  t = a[i];          S[i] → [i, 0]
U:  b[i] = t;          U[i] → [i, 1]
}
```

第 i 圈裡，S 排在 0，U 排在 1。如果是前後兩個獨立的迴圈，就把常數放到最前面：

```
S[i] → [0, i]          先跑完所有 S
U[i] → [1, i]          再跑所有 U
```

所以迴圈的合併與拆分，在這裡是「常數放在 i 的前面還是後面」。

這種攤平的表示容易理解。isl 內部另有 **schedule tree（排程樹）**，用樹狀結構記錄同樣的資訊，方便只改其中一部分，下一章會看到。

## 哪些程式能放進這個模型

能用本章方法表示的程式片段叫 **SCoP（Static Control Part）**，條件大致是：

- 迴圈界限和 `if` 條件，是外層變數與參數的仿射式。
- 陣列下標是仿射式。
- 沒有會產生未知副作用的函式呼叫，陣列之間的別名關係清楚。

Polly 能告訴你它認出哪些 SCoP。下一章會確認官方安裝包內含 Polly；這裡先借用它的偵測功能：

```c
#define N 1000
double A[N][N], B[N], C[N]; int idx[N];
void affine(void)   { for (int i = 0; i < N; i++) for (int j = 0; j <= i; j++) A[i][j] = B[i] + C[j]; }
void indirect(void) { for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) A[idx[i]][j] = B[i] + C[j]; }
void product(void)  { for (int i = 0; i < 30; i++) for (int j = 0; j < 30; j++) B[i * j] = C[j] + i; }
```

```bash
clang -O3 -mllvm -polly -mllvm -polly-print-detect -S -o /dev/null pol3.c
```

```
Detected Scops in Function affine
Valid Region for Scop: %1 => %7

Detected Scops in Function indirect

Detected Scops in Function product
```

三角形迴圈可以；間接下標和 `i * j` 不行，整個函式都沒有 SCoP。

所以 polyhedral 適合矩陣運算、stencil（每格由鄰居算出）、影像處理、神經網路層這類規律的計算。雜湊表、樹、字串處理都不在範圍內。它不是通用最佳化器，而是特定領域的強力工具。

## 對比與取捨

| | 方向向量（Ch 11–12） | Polyhedral |
|---|---|---|
| 相依的表示 | 每種箭頭一個符號 | 精確到每一對實例 |
| 轉換 | 一個一個命名、分別檢查 | 換一張時刻表，一次檢查 |
| 適用範圍 | 較寬，可用 `*` 表示未知 | 只限仿射 |
| 分析成本 | 低 | 可能很高 |
| 產生程式 | 改寫原本的迴圈 | 從時刻表重新生成 |

為什麼不用實數的多面體就好？實數版本的線性規劃快得多。但 `2x = 2y + 1` 在實數範圍有解，在整數範圍沒有；迴圈只有整數圈。忽略這點雖然安全，卻會多出假的相依。

## 踩雷集錦

1. **「domain 是陣列的形狀」**：它是**執行了哪些實例**。同一格陣列可以被很多點碰到，陣列形狀要從 access relation 的值域看。
2. **「schedule 的數字是迴圈變數」**：它是時間。生成程式時才會變成新的迴圈變數，和原本的 `i`、`j` 可以完全不同。
3. **「用了精確分析，就能處理任何程式」**：精確只在仿射範圍內成立。`A[idx[i]]` 若要納入，只能當成「可能碰任何一格」，又回到保守近似。
4. **「只要數值相依對了就好」**：沿用原本的儲存時，anti 與 output 也要遵守。
5. **「isl 印出的式子和我手算的不同，所以錯了」**：同一個集合有很多寫法。用 `is_equal()` 比較，不要比字串。

## 進階：排除變數與投影

「哪些寫的實例有人讀？」這個問題，等於把相依多面體沿著「讀的人」那幾個維度壓扁，叫**投影**。在實數範圍可以用 Fourier-Motzkin 消去法；整數範圍會出現新的麻煩。

例如 `{ [x] : 存在 y 使 x = 2y }`，壓掉 `y` 後剩下「偶數」，單靠不等式寫不出來，必須引入整除條件。islpy 輸出裡的 `mod`、`floor`、`exists` 都是這樣來的。

所以 isl 的「集合」實際上是「多個帶整除條件的整數多面體的聯集」。聯集的塊數可能愈算愈多，這是它變慢的主要原因之一，`coalesce()` 就是用來把塊數合併回來。

想試的話：

```python
import islpy as isl
m = isl.Map("{ S[i] -> A[2i] : 0 <= i < 5 }")
print(m.range())
```

```
{ A[i0] : (i0) mod 2 = 0 and 0 <= i0 <= 8 }
```

## 動手練習

1. 手寫 `for (i = 0; i < N; i++) for (j = 0; j <= i; j++)` 的 domain，畫出 `N = 4` 的圖，再用 `foreach_point` 列出所有點，確認有 10 個。
2. 對 `A[i][j] = A[i-1][j+1]`，手算 flow 的關係式與距離，再改 `p13_b.py` 驗證。
3. 把 `p13_c.py` 改成 `t[i]`（每圈一格），確認兩種相依變得一樣。
4. 對練習 2 的迴圈，時刻表 `S[i,j] → [i+j]` 還合法嗎？先用距離向量推，下一章會用程式驗證。

<details>
<summary>答案</summary>

1. `[N] -> { S[i,j] : 0 <= i < N and 0 <= j <= i }`。
2. `S[i,j] -> S[i+1,j-1]`，距離 `(1, -1)`。
3. 都是 `S[i] -> U[i]`。
4. 不合法。`(1, -1)` 讓 `i+j` 的變化是 0，來源和目的排在同一時刻。

</details>

## 本章重點整理

- 三張紙：domain 說要跑哪些實例，access relation 說碰哪些格子，schedule 說什麼時候跑。
- 相依等於「寫」接上「讀的反向」，再加上時間先後的限制。
- 相依測試變成檢查集合是否為空，在仿射範圍內是精確的。
- 以位址計的相依限制重排；以數值計的相依描述真正的資料流。
- 沒有變數乘變數，是為了保證每個問題都能算出答案。

## 自我檢核

- [ ] 不看筆記，能把一個雙層迴圈寫成 domain、access、schedule 嗎？
- [ ] 能用自己的話解釋「W 接上 R 的反向」為什麼得到相依嗎？
- [ ] 有人問「為什麼 isl 不支援 `i*j`」，你怎麼回答？
- [ ] 能舉出一個以位址計有相依、以數值計沒有的例子嗎？
- [ ] 你手邊的程式裡，哪一段可能是 SCoP？哪個條件最容易不成立？

## 延伸閱讀

### 教材

- **[Presburger Formulas and Polyhedral Compilation](https://libisl.sourceforge.io/tutorial.pdf)** — Sven Verdoolaege（v0.02，2021 年版）
  - **讀哪裡**：先讀「Sets of Named Integer Tuples」和「Polyhedral Model」兩章；「Presburger Sets and Relations」當語法參考查
  - **能學到什麼**：isl 作者親自說明每個運算的精確定義，並區分 dependence analysis 與 dataflow analysis
  - **前提知識**：集合與關係的基本符號；本章讀完即可開始

### 官方文件

- **[isl manual](https://libisl.sourceforge.io/user.html)**
  - **讀哪裡**：從目錄跳到「Schedule Trees」，下一章會用到；其餘在遇到函式時再查
  - **能學到什麼**：islpy 的方法名稱大多由 C 函式名對應而來，查到 `isl_union_map_apply_range` 就知道 `apply_range` 的語意
  - **前提知識**：能讀 C 函式宣告

### 論文

- **[The Omega Test](https://www.cs.umd.edu/~pugh/papers/omega.pdf)** — William Pugh（1991／1992 擴充版）
  - **核心貢獻**：示範整數限制下的消去與投影怎麼做
  - **讀哪裡**：「Projection of Integer Programming Problems」與「Using projection」兩節
  - **和本章的關聯**：補足「進階」一節的投影演算法；isl 用的演算法不同，但要解的問題相同
  - **前提知識**：[Ch 11](./11-dependence-analysis.md)

現在我們有了表示法，也能算出精確的相依。接下來把時刻表當成未知數，讓電腦找一張更好的。

→ [Ch 14 — Polyhedral（下）：排程、Pluto 與 Polly](./14-polyhedral-scheduling.md)
