# Ch 14 — Polyhedral（下）：排程、Pluto 與 Polly

> **目標**：能檢查任意一張時刻表合不合法，手算 Pluto 如何挑出可切塊的方向，並用 isl 算排程、產生 C 程式、量出效果。

> **環境**：islpy 2026.2.2、LLVM 23.1.8（官方預編譯包內含 Polly）、WSL2 Ubuntu 22.04，AMD Ryzen 7 5700G（L3 16 MiB）。計時時機器上有其他工作，看倍數即可。

## 為什麼需要這個？

[Ch 13](./13-polyhedral-model.md) 把迴圈拆成 domain、access、schedule 三張紙。現在換掉第三張。

看一個實際會遇到的問題：一維熱傳導（Jacobi stencil）。每個時間步，每格變成自己和左右鄰居的平均：

```c
for (int t = 0; t < T; t++)
    for (int i = 1; i < N - 1; i++)
        A[(t+1)%2][i] = (A[t%2][i-1] + A[t%2][i] + A[t%2][i+1]) / 3;
```

陣列大於 cache 時，每個時間步都要把整個陣列從記憶體搬一遍。256 步就搬 256 遍。

直覺的改法是一次多算幾個時間步，再換下一段，也就是對 `(t, i)` 切塊。可是第 `t+1` 步的左邊緣，需要第 `t` 步隔壁塊還沒算的值，直接切會算錯。

有一種切法是對的：**把每個時間步往右挪一格，再切**。本章會讓電腦自己找到它，最後的量測快了約十倍。

自動找轉換的歷史大致分兩段。Feautrier 在 1992 年用線性規劃求排程，目標是把平行度挖到最大，但沒有直接考慮 cache。Bondhugula 等人在 2008 年的 Pluto 換了目標：找**適合切塊、而且相依距離短**的方向，同時顧到平行與局部性。

## 先建立直覺

把時間步往上畫，箭頭表示「這個值要給誰用」：

```
 t+1    ●     ●     ●          每個點需要正下方、左下、右下三個點
        ▲ ▖ ▗ ▲ ▖ ▗ ▲          相依距離 (Δt, Δi) = (1,-1) (1,0) (1,1)
 t      ●     ●     ●

 直接切成方塊：                 先推斜再切：

 │  塊 1  │  塊 2  │            ╱  塊 1  ╱  塊 2  ╱
 │        │        │           ╱         ╱         ╱
   塊 1 要塊 2 的值（左傾箭頭）     所有箭頭都往右或往上
   塊 2 也要塊 1 的值              塊 1 做完才做塊 2，不會互等
   → 互相等待，無解
```

推斜（skewing）不改變計算，只是換一個座標看同樣的點。令新座標 `i' = t + i`，三個距離變成：

```
(1, -1) → (1, 0)
(1,  0) → (1, 1)
(1,  1) → (1, 2)
```

負的分量消失了，符合 [Ch 12](./12-loop-transformations.md) 的切塊條件。剩下的問題是：電腦怎麼想到要用 `t + i`？

## 合法排程的條件

寫成一條式子。`θ` 是時刻表，對每一個從 S 到 T 的相依：

```
θ(S)  ≺  θ(T)          ≺ 是字典序的「早於」
```

不管是交換、反轉、推斜，還是它們的任意組合，都用這一條檢查。

程式裡，我們反過來找**違反的配對**：相依集合裡，來源的時刻沒有早於目的的那些。集合是空的，就合法：

```python
import islpy as isl
def bad_pairs(dep, sched):
    """回傳新排程下『來源沒有早於目的』的相依實例"""
    T = isl.UnionMap(sched)
    not_before = T.lex_ge_union_map(T)     # θ(左) >= θ(右)
    return dep.intersect(not_before).coalesce()

def check(title, dep, scheds):
    print(title)
    dep = isl.UnionMap(dep)
    for name, s in scheds:
        bad = bad_pairs(dep, s)
        print(f"  {name:10s} {'合法' if bad.is_empty() else '不合法: ' + bad.to_str()}")

common = [("原順序",   "{ S[i,j] -> [i,j] }"),
          ("交換",     "{ S[i,j] -> [j,i] }"),
          ("反轉 j",   "{ S[i,j] -> [i,-j] }"),
          ("波前 i+j", "{ S[i,j] -> [i+j,i] }"),
          ("只給 i+j", "{ S[i,j] -> [i+j] }")]
check("A[i][j] = A[i-1][j] + A[i][j-1]",
      "[N] -> { S[i,j] -> S[i+1,j] : 1<=i<N-1 and 1<=j<N; S[i,j] -> S[i,j+1] : 1<=i<N and 1<=j<N-1 }", common)
check("A[i][j] = A[i-1][j+1]",
      "[N] -> { S[i,j] -> S[i+1,j-1] : 1<=i<N-1 and 2<=j<N }", common)
```

```
A[i][j] = A[i-1][j] + A[i][j-1]
  原順序        合法
  交換         合法
  反轉 j       不合法: [N] -> { S[i, j] -> S[i, 1 + j] : 0 < i < N and 0 < j <= -2 + N }
  波前 i+j     合法
  只給 i+j     合法
A[i][j] = A[i-1][j+1]
  原順序        合法
  交換         不合法: [N] -> { S[i, j] -> S[1 + i, -1 + j] : 0 < i <= -2 + N and 2 <= j < N }
  反轉 j       合法
  波前 i+j     合法
  只給 i+j     不合法: [N] -> { S[i, j] -> S[1 + i, -1 + j] : 0 < i <= -2 + N and 2 <= j < N }
```

對照前兩章：

- 「上＋左」的交換合法，`(1,-1)` 的交換不合法，和方向向量的結論相同。不合法時，isl 還會列出**哪些點**出錯。
- 「反轉 j」對第一個迴圈不合法，對第二個卻合法。`(1, -1)` 反轉後是 `(1, 1)`。
- 「只給 i+j」只有一維時間。對 `(1,-1)`，來源和目的排在同一時刻，沒有先後，所以不合法；補上第二維 `i` 就能分出先後。

第一個迴圈的「只給 i+j」合法，意思是同一時刻的點都可以平行。這就是上一章的波前。

## 切塊需要更強的條件

合法排程只要求「整串時間」字典序為正，後面的分量可以是負的。切塊則要求參與切塊的**每一列**都不倒退：

```
對每一列 φ、每一個相依 S → T：   φ(T) - φ(S) ≥ 0
```

為什麼？切塊後先比塊的編號 `⌊φ/大小⌋`。每一列都不倒退，塊的編號就不會倒退，兩個塊不會互等。

滿足這個條件的一組連續列叫 **permutable band**：這幾層可以任意對調，也可以一起切塊。

## Pluto 的想法：把時刻表當未知數

設新的一列是 `φ(t, i) = c₁·t + c₂·i`，`c₁`、`c₂` 是要找的整數。對距離 `d = (Δt, Δi)`，相依在這一列的距離是：

```
φ(T) - φ(S) = c₁·Δt + c₂·Δi = c · d
```

Pluto 做兩件事：

1. **限制**：每個相依都要 `c·d ≥ 0`，才能切塊。
2. **目標**：讓最大的 `c·d` 愈小愈好。

第二點是關鍵。`c·d` 是「產生」到「使用」在這個方向上隔多遠。愈近，值還留在 cache 的機會愈大；距離為 0 時，完全不需要跨塊傳遞。**一個目標同時照顧局部性與平行化。**

### 手算 Jacobi

三個距離代入：

```
(1,-1)：c₁ - c₂ ≥ 0
(1, 0)：c₁      ≥ 0        →  c₁ ≥ |c₂|
(1, 1)：c₁ + c₂ ≥ 0
```

第一列，試小的係數，`(0,0)` 不算：

| c | 三個 c·d | 最大值 |
|---|---|---|
| (1, 0) | 1, 1, 1 | **1** |
| (1, 1) | 0, 1, 2 | 2 |
| (0, 1) | -1, 0, 1 | 不合格 |

選 `(1, 0)`，也就是 `φ₁ = t`。

第二列必須和第一列線性獨立，否則兩列說的是同一件事，不同的點會擠在同一時刻。剩下最小的是 `(1, 1)`，也就是 `φ₂ = t + i`。

所以時刻表是 `[t, t + i]`。**推斜不是事先寫好的規則，而是求解的結果。**

### 用程式窮舉

```python
from itertools import product
def dot(c, d): return sum(x*y for x, y in zip(c, d))
def rank2(a, b): return a[0]*b[1] - a[1]*b[0] != 0

def mini_pluto(deps, limit=3):
    """二維、常數距離：逐列挑出使最大 c·d 最小、且對所有 d 都 c·d >= 0 的係數"""
    cand = [c for c in product(range(0, limit+1), repeat=2) if c != (0, 0)]
    rows = []
    for level in range(2):
        ok = []
        for c in cand:
            if rows and not rank2(rows[0], c): continue
            ds = [dot(c, d) for d in deps]
            if min(ds) < 0: continue
            ok.append((max(ds), sum(c), c, ds))
        ok.sort()
        cost, _, c, ds = ok[0]
        print(f"  第 {level} 列: c={c}  c·d={ds}  最大距離={cost}  (合格候選 {len(ok)} 個)")
        rows.append(c)
    return rows

print("jacobi-1d", mini_pluto([(1,-1), (1,0), (1,1)]))
print("上+左    ", mini_pluto([(1,0), (0,1)]))
```

```
  第 0 列: c=(1, 0)  c·d=[1, 1, 1]  最大距離=1  (合格候選 9 個)
  第 1 列: c=(1, 1)  c·d=[0, 1, 2]  最大距離=2  (合格候選 6 個)
jacobi-1d [(1, 0), (1, 1)]
  第 0 列: c=(0, 1)  c·d=[0, 1]  最大距離=1  (合格候選 15 個)
  第 1 列: c=(1, 0)  c·d=[1, 0]  最大距離=1  (合格候選 12 個)
上+左     [(0, 1), (1, 0)]
```

和手算相同。第二個例子是上一章的迴圈，不需要推斜，兩個原始方向就能切塊。它選了 `(0, 1)` 在前，是因為兩者成本相同，程式取了排序在前的那個。

### 真正的 Pluto 難在哪

我們的迷你版有三個簡化：

1. **距離是常數。** 一般情況下，相依是一整個多面體，要求「對裡面**所有**點都 `≥ 0`」，等於無限多條限制。Farkas 引理解決了這點：一個仿射式在多面體內恆為非負，若且唯若它能寫成多面體各個不等式的非負組合。於是「對所有點」變成有限條關於係數的線性式。
2. **最大距離是常數。** 真實的距離可能隨 `N` 變大。Pluto 用 `u·N + w` 當上界，先最小化 `u`，再最小化 `w`。
3. **只有一個敘述。** 多個敘述各有自己的係數，要一起求解，這時合併也會自然出現。

最後得到一個整數線性規劃，交給求解器。係數範圍不必靠窮舉。

## 讓 isl 算排程

isl 內建排程器，預設演算法在手冊裡的說明是「與 Pluto 類似」，走不通時會退回 Feautrier 式的步驟。我們提供 domain 和兩種限制：

- **validity**：必須遵守的順序。
- **proximity**：希望排近一點的配對，但不強制。

```python
import islpy as isl
D = isl.UnionSet("[T,N] -> { S[t,i] : 0 <= t < T and 1 <= i < N-1 }")
dep = isl.UnionMap("[T,N] -> { S[t,i] -> S[t+1,k] : i-1 <= k <= i+1 }")
dep = dep.intersect_domain(D).intersect_range(D)

sc = (isl.ScheduleConstraints.on_domain(D)
      .set_validity(dep)       # 一定要遵守的順序
      .set_proximity(dep))     # 希望排得愈近愈好的配對
sched = sc.compute_schedule()

p = isl.Printer.to_str(sched.get_ctx()).set_yaml_style(isl.yaml_style.BLOCK)
print(p.print_schedule(sched).get_str())
ctx = isl.Set("[T,N] -> { : T >= 1 and N >= 3 }")
print(isl.AstBuild.from_context(ctx).node_from_schedule(sched).to_C_str())
```

```
domain: "[T, N] -> { S[t, i] : 0 <= t < T and 0 < i <= -2 + N }"
child:
  schedule: "[T, N] -> [{ S[t, i] -> [(t)] }, { S[t, i] -> [(t + i)] }]"
  permutable: 1
  coincident: [ 1, 1 ]

for (int c0 = 0; c0 < T; c0 += 1)
  for (int c1 = c0 + 1; c1 < N + c0 - 1; c1 += 1)
    S(c0, -c0 + c1);
```

時刻表 `[t, t+i]`，和手算完全一樣。中間印出的是排程樹：

- `domain`：要執行的實例。
- `schedule`：一個 band，有兩維。
- `permutable: 1`：這兩維可以一起切塊。

最後的 C 迴圈由 isl 的 AST 生成器產生，`c0`、`c1` 就是兩維時間。`S(c0, -c0 + c1)` 把時間換回原本的 `(t, i)`，因為 `i = c1 - t`。

輸出裡的 `coincident: [ 1, 1 ]` 是個陷阱。coincident 表示「這一維的距離全為 0，可以平行」。但我們沒有提供 coincidence 限制，所以它**空泛地成立**，不代表能平行。想知道平行性，要另外呼叫 `set_coincidence(dep)`；補上後重跑，這一行就不再出現，代表兩維都不能直接平行。

### Proximity 決定要不要合併

再看一個生產者、消費者的例子：

```python
import islpy as isl
D = isl.UnionSet("[N] -> { P[i] : 0 <= i < N; Q[i] : 0 <= i < N }")
dep = isl.UnionMap("[N] -> { P[i] -> Q[i] : 0 <= i < N }")
ctx = isl.Set("[N] -> { : N >= 1 }")
def show(title, sc):
    ast = isl.AstBuild.from_context(ctx).node_from_schedule(sc.compute_schedule())
    print(title + "\n" + ast.to_C_str())
sc = isl.ScheduleConstraints.on_domain(D).set_validity(dep)
show("只給 validity:", sc)
show("加上 proximity:", sc.set_proximity(dep))
```

```
只給 validity:
{
  for (int c0 = 0; c0 < N; c0 += 1)
    P(c0);
  for (int c0 = 0; c0 < N; c0 += 1)
    Q(c0);
}

加上 proximity:
for (int c0 = 0; c0 < N; c0 += 1) {
  P(c0);
  Q(c0);
}
```

兩種排程都合法。只有合法性時，isl 分成兩個迴圈；告訴它「希望靠近」，就自動合併了。[Ch 12](./12-loop-transformations.md) 的 fusion，在這裡是最小化距離的副產品。

## 切塊、產生程式、量時間

把 band 切成 64 × 1024 的塊，直接將 AST 寫成 C 的函式本體：

```python
"""用 isl 算排程、tile，並把印出的 AST 直接變成 C 的函式本體"""
import sys, islpy as isl
D = isl.UnionSet("[T,N] -> { S[t,i] : 0 <= t < T and 1 <= i < N-1 }")
dep = isl.UnionMap("[T,N] -> { S[t,i] -> S[t+1,k] : i-1 <= k <= i+1 }")
dep = dep.intersect_domain(D).intersect_range(D)
sched = (isl.ScheduleConstraints.on_domain(D)
         .set_validity(dep).set_proximity(dep).compute_schedule())
band = sched.get_root().child(0)
assert band.band_get_permutable()
sizes = isl.MultiVal.zero(band.band_get_space())
for k, v in enumerate((64, 1024)):
    sizes = sizes.set_val(k, isl.Val(v))
tiled = band.band_tile(sizes).get_schedule()
ctx = isl.Set("[T,N] -> { : T >= 1 and N >= 3 }")
body = isl.AstBuild.from_context(ctx).node_from_schedule(tiled).to_C_str()
open(sys.argv[1], "w").write(body)
print(body)
```

```bash
python3 jac.py jac_body.h
```

```c
for (int c0 = 0; c0 < T; c0 += 64)
  for (int c1 = -((c0 + 1025) % 1024) + c0 + 1; c1 <= min(T + N - 3, N + c0 + 61); c1 += 1024)
    for (int c2 = max(0, -N - c0 + c1 + 2); c2 <= min(min(63, T - c0 - 1), -c0 + c1 + 1022); c2 += 1)
      for (int c3 = max(0, c0 - c1 + c2 + 1); c3 <= min(1023, N + c0 - c1 + c2 - 2); c3 += 1)
        S(c0 + c2, -c0 + c1 - c2 + c3);
```

外面兩層走塊，裡面兩層走塊內的點。這些 `min`、`max` 是因為推斜後，邊界的塊不完整。沒有人會想手寫它們，自動產生程式的價值就在這裡。

測試程式定義 `S(t, i)`，並把結果和原始版本**逐位元**比較：

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define N 4000002               /* 兩個 buffer 共 64 MB，遠大於 L3 的 16 MiB */
#define T 256
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
static double A[2][N];
#define S(t, i) A[((t) + 1) & 1][i] = (A[(t) & 1][(i) - 1] + A[(t) & 1][i] + A[(t) & 1][(i) + 1]) * (1.0 / 3.0)
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
static void init(void) { for (int i = 0; i < N; i++) A[0][i] = A[1][i] = i % 97; }
__attribute__((noinline)) void plain(void) {
    for (int t = 0; t < T; t++)
        for (int i = 1; i < N - 1; i++) S(t, i);
}
__attribute__((noinline)) void tiled(void) {
#include "jac_body.h"
}
int main(int argc, char **argv) {
    static double want[N];
    for (int r = 0; r < 3; r++) {
        init(); double t = now(); plain(); printf("plain %.3f s\n", now() - t);
        memcpy(want, A[T & 1], sizeof want);
        init(); t = now(); tiled(); printf("tiled %.3f s  ", now() - t);
        puts(memcmp(want, A[T & 1], sizeof want) ? "結果不同" : "結果逐位元相同");
    }
}
```

```bash
clang -O3 -march=native jac.c -o jac && ./jac
```

```
plain 3.735 s
tiled 0.334 s  結果逐位元相同
plain 3.511 s
tiled 0.297 s  結果逐位元相同
plain 3.205 s
tiled 0.319 s  結果逐位元相同
```

約快十倍，結果逐位元相同。每個塊處理約 1024 格、連續 64 個時間步，資料一直留在 cache。原始版本每一步都要重新搬 64 MB。

倍數與機器狀況有關。原始版本受記憶體頻寬限制，其他程式也在用記憶體時，它會慢得更多，差距會被放大。

### 等等，兩個 buffer 沒問題嗎？

上面算排程時，相依只寫了「前一步的值給下一步用」，也就是以數值計。但程式實際上只有兩列輪流覆寫，還有 anti 和 output 相依。[Ch 13](./13-polyhedral-model.md) 提醒過，沿用原本儲存就必須檢查它們：

```python
import islpy as isl
# 兩個 buffer 輪流用：S[t,i] 讀 A[t%2]，寫 A[(t+1)%2]
D = isl.UnionSet("[T,N] -> { S[t,i] : 0 <= t < T and 1 <= i < N-1 }")
R = isl.UnionMap("[T,N] -> { S[t,i] -> A[t mod 2, k] : i-1 <= k <= i+1 }").intersect_domain(D)
W = isl.UnionMap("[T,N] -> { S[t,i] -> A[(t+1) mod 2, i] }").intersect_domain(D)
O = isl.UnionMap("[T,N] -> { S[t,i] -> [t,i] }").intersect_domain(D)
before = O.lex_lt_union_map(O)
dep = isl.UnionMap("{ }")
for a, b in [(W, R), (R, W), (W, W)]:
    dep = dep.union(a.apply_range(b.reverse()).intersect(before))

def ok(name, sched):
    S = isl.UnionMap(sched)
    bad = dep.intersect(S.lex_ge_union_map(S))
    print(f"{name:12s} {'合法' if bad.is_empty() else '不合法'}")
ok("原順序", "{ S[t,i] -> [t,i] }")
ok("直接 tile", "{ S[t,i] -> [floor(t/4), floor(i/4), t, i] }")
ok("skew+tile", "{ S[t,i] -> [floor(t/4), floor((t+i)/4), t, t+i] }")
S = isl.UnionMap("{ S[t,i] -> [floor(t/4), floor(i/4), t, i] }")
bad = dep.intersect(S.lex_ge_union_map(S)).intersect_params(isl.Set("[T,N] -> { : T = 8 and N = 10 }"))
print("反例:", bad.sample())
```

```
原順序          合法
直接 tile      不合法
skew+tile    合法
反例: [T, N] -> { S[t, i] -> S[t', i'] : T = 8 and N = 10 and t = 6 and i = 8 and t' = 7 and i' = 7 }
```

推斜後的切塊，在真正的雙 buffer 儲存下仍然合法。直接切塊則不合法，反例裡 `S[6,8]` 的值要給 `S[7,7]`，兩者的時間塊相同（`⌊6/4⌋ = ⌊7/4⌋ = 1`），空間塊卻相反：要用值的 `i = 7` 在第 1 塊，先執行；產生值的 `i = 8` 在第 2 塊，後執行。

這次剛好沒事，不代表永遠沒事。**少給相依，isl 不會抱怨，只會給你一份錯的排程。**

## Polly：LLVM 裡的 polyhedral 最佳化器

Polly 是 LLVM 的子專案，流程就是這兩章的內容：

```
LLVM IR ──► 偵測 SCoP ──► 建立 domain / access / schedule
                                      │
                                      ▼
LLVM IR ◄── 產生程式 ◄── isl AST ◄── isl 排程 + 切塊
```

它在不在你手上的 LLVM 裡，要看打包者。Linux 發行版常拆成另外的套件。我們檢查了本課使用的官方預編譯包：23.1.8 的 `clang` 已經內建 Polly，不必載入外掛，加旗標即可：

```c
#define N 1024
double A[N][N], B[N][N], C[N][N];
void matmul(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++)
            for (int k = 0; k < N; k++)
                C[i][j] += A[i][k] * B[k][j];
}
#define T 1000
#define M 4000
double V[T][M];
void jacobi(void) {
    for (int t = 0; t < T - 1; t++)
        for (int i = 1; i < M - 1; i++)
            V[t+1][i] = (V[t][i-1] + V[t][i] + V[t][i+1]) / 3.0;
}
```

```bash
clang -O3 -mllvm -polly -mllvm -polly-print-ast -S -o /dev/null pol.c
```

```
Printing analysis 'Polly - Generate an AST of the SCoP (isl)'%1 => %5' in function 'matmul':
:: isl ast :: matmul :: %1---%5

if (1)

    // 1st level tiling - Tiles
    for (int c0 = 0; c0 <= 31; c0 += 1)
      for (int c1 = 0; c1 <= 31; c1 += 1)
        for (int c2 = 0; c2 <= 31; c2 += 1) {
          // 1st level tiling - Points
          for (int c3 = 0; c3 <= 31; c3 += 1)
            for (int c4 = 0; c4 <= 31; c4 += 1)
              for (int c5 = 0; c5 <= 31; c5 += 1)
                Stmt2(32 * c0 + c3, 32 * c1 + c4, 32 * c2 + c5);
        }

else
    {  /* original code */ }

Printing analysis 'Polly - Generate an AST of the SCoP (isl)'%1 => %7' in function 'jacobi':
:: isl ast :: jacobi :: %1---%7

if (1)

    // 1st level tiling - Tiles
    for (int c0 = 0; c0 <= 31; c0 += 1)
      for (int c1 = c0; c1 <= c0 + 125; c1 += 1) {
        // 1st level tiling - Points
        for (int c2 = max(0, -32 * c0 + 32 * c1 - 3997); c2 <= min(31, -32 * c0 + 998); c2 += 1) {
          if (c1 == c0)
            Stmt0(32 * c0 + c2);
          for (int c3 = max(0, 32 * c0 - 32 * c1 + c2); c3 <= min(31, 32 * c0 - 32 * c1 + c2 + 3997); c3 += 1)
            Stmt1(32 * c0 + c2, -32 * c0 + 32 * c1 - c2 + c3);
        }
      }

else
    {  /* original code */ }
```

逐段看：

- **`matmul`** 被切成 32 × 32 × 32 的塊。
- **`jacobi`** 的塊迴圈 `c1` 從 `c0` 開始，本體是 `Stmt1(32*c0 + c2, -32*c0 + 32*c1 - c2 + c3)`。把時間座標代回去，正是 `[t, t+i]` 推斜再切塊，和我們算出來的相同。
- **`if (1) … else { original code }`** 是 Polly 的執行期檢查。它假設陣列不重疊、下標不溢位等條件；無法在編譯期證明時，條件會寫在這個 `if` 裡，不成立就走原本的程式。

`Stmt0` 是另一個敘述：前面的 pass 把 `V[t][i-1]` 保留在暫存器裡重用，每列開頭要先載入一次。這類純量最佳化會替 Polly 帶來額外的相依。本章開頭的雙 buffer 版本就受此影響，Polly 沒有把它切塊。

### 有沒有變快？

把上面兩個函式放大並計時（`matmul` 為 1024 × 1024；`jacobi` 每列 16002 格、1000 步，在輸出裡叫 `jacobi_full`；取三次最小值）：

```
O3
matmul 11.204 s   jacobi_full 0.0373 s   check 1.06898e+09 46.2545
polly
matmul 2.183 s   jacobi_full 0.0747 s   check 1.06898e+09 46.2545
```

`matmul` 明顯變快：原本最內層沿著 B 的行往下走，切塊並重排後重用變好。

`jacobi` 反而變慢。合理的解釋是：每列只有 `16002 × 8 = 128 KB`，放得進 512 KB 的 L2，相鄰兩個時間步本來就能重用資料，切塊沒有好處可拿，只剩複雜邊界與較短的內層迴圈。我們沒有進一步拆解這個差距。

這是 polyhedral 方法最實際的限制：**排程器知道相依距離，不知道你的陣列有多大、cache 有多大。** 所以 Polly 預設不開啟，適合針對已量測過的熱點使用。

## 對比與取捨

| 工具 | 輸入 | 特點 | 適合 |
|---|---|---|---|
| Pluto | C 原始碼，用 `#pragma scop` 標出 | 輸出仍是 C，能讀、能改 | 研究、固定的 stencil 核心 |
| Polly | LLVM IR | 不限語言、不必標記；但先前的 pass 可能破壞形狀 | 以 clang 為主的專案 |
| isl（直接用） | 自己描述集合 | 最靈活，也最費工 | 寫程式碼產生器、做實驗 |
| 手寫切塊 | C | 完全掌控 | 少數關鍵核心 |
| Halide 類 | 演算法與排程分開寫 | 由人決定排程 | 影像處理，見 [Ch 42](./42-halide-scheduling.md) |

為什麼 polyhedral 沒有成為所有編譯器的預設？三個原因：只涵蓋仿射程式；求解時間可能暴增；成本模型不知道硬體細節。它的想法在別處活了下來，例如 [MLIR 的 affine dialect](./40-mlir-dialects.md) 就借用了 domain 與仿射映射。

## 踩雷集錦

1. **「排程合法，所以可以切塊」**：合法只要求字典序為正。切塊要求 band 的每一維都不為負，看 `permutable`。
2. **「`coincident: 1` 就是能平行」**：沒提供 coincidence 限制時，它是空泛成立的。
3. **「isl 算出來的一定正確」**：它只保證遵守**你給的**相依。漏寫 anti 或 output，它不會知道。
4. **「切塊一定比較快」**：資料本來就在 cache 裡時，只會增加負擔。先量測。
5. **「開了 `-polly` 就會最佳化」**：程式可能根本不是 SCoP。用 `-polly-print-detect` 確認。`-mllvm` 後面的旗標屬於內部選項，換版本可能改名。

## 進階：切塊之後的平行

`[t, t+i]` 的兩維都攜帶相依，切塊後，塊之間仍有先後。不過塊的相依只會往右、往上，正好是上一章「上＋左」的形狀。所以可以再套一次波前：讓塊座標 `c0 + c1` 相同的塊同時執行。

```
 塊的執行時刻        3  4  5
 (c0 + c1)          2  3  4      同一個數字的塊可以交給不同核心
                    1  2  3
```

代價是開頭和結尾只有少數塊可做，核心會閒置。後來的 diamond tiling 改變塊的形狀，讓所有核心一開始就有事做；Pluto 對 stencil 提供這個選項。

塊大小也值得實驗。塊愈大，每塊的重用愈多，但資料可能超出 cache，可平行的塊也變少。`jac.py` 裡的 `(64, 1024)` 是我們選的起點，不是最佳值。

## 動手練習

1. 五點 stencil 讀 `i-2` 到 `i+2`。先手算 Pluto 會選哪個第二列，再改 `p14_b.py` 和 `p14_c.py` 驗證。
2. 把 `jac.py` 的塊改成 `(8, 1024)`、`(64, 128)`、`(256, 1024)`，各量一次。哪個參數影響較大？
3. 故意弄錯：在 `jac.py` 的 `dep` 漏掉一種相依，先試 `i-1 <= k <= i`，再試 `i <= k <= i+1`，各重新產生並執行 `jac`。哪一個會算錯？為什麼排程器沒有警告你？
4. 對你自己的一個雙層迴圈執行 `-polly-print-detect`。如果沒有被認出，找出是哪個條件不成立。

<details>
<summary>第 1 題與第 3 題</summary>

1. 限制變成 `c₁ ≥ 2|c₂|`。第一列仍是 `(1, 0)`，第二列是 `(2, 1)`，也就是 `2t + i`：每個時間步要多挪一格。isl 給出相同的 `[t, 2t + i]`。
3. 漏掉 `(1, 1)` 時結果仍正確，因為剩下的 `(1, -1)` 照樣逼出 `t + i`，而它剛好也滿足漏掉的那條，屬於運氣。漏掉 `(1, -1)` 時，isl 認為直接切塊就好，程式印出「結果不同」。排程器只看得到你給的相依。

</details>

## 本章重點整理

- 所有迴圈轉換共用一條合法性：每個相依的來源時刻早於目的時刻。
- 切塊需要 band 的每一維都不倒退。
- Pluto 把係數當未知數，在 `c·d ≥ 0` 的限制下最小化最大距離；推斜與合併是求解的結果。
- isl 能從限制算出排程並產生程式，但只對你提供的相依負責。
- 官方 LLVM 23.1.8 內含 Polly，預設不啟用；效果取決於資料大小，要量測。

## 自我檢核

- [ ] 不看筆記，能從三個距離推出 Jacobi 要用 `t + i` 嗎？
- [ ] 能解釋「合法排程」和「可切塊」差在哪嗎？舉一個合法但不能切塊的例子。
- [ ] 如果有人問「Pluto 的目標函數為什麼同時對 cache 和平行有利」，你怎麼回答？
- [ ] 雙 buffer 的程式要多檢查哪些相依？不檢查會怎樣？
- [ ] 什麼情況下你**不會**使用 Polly？

## 延伸閱讀

### 論文

- **[A Practical Automatic Polyhedral Parallelizer and Locality Optimizer](https://www.csa.iisc.ac.in/~udayb/publications/uday-pldi08.pdf)** — Bondhugula、Hartono、Ramanujam、Sadayappan，PLDI（2008）
  - **核心貢獻**：Pluto 的原始論文，把可切塊的條件與最小化相依距離合成一個整數線性規劃
  - **讀哪裡**：第 3.1 節（切塊合法性）與第 3.2 節（成本函數與 Farkas 引理）；第 4 節的實務考量第二輪再看
  - **和本章的關聯**：手算 Jacobi 的完整版
  - **前提知識**：線性規劃的概念、[Ch 13](./13-polyhedral-model.md)

### 官方文件

- **[isl manual](https://libisl.sourceforge.io/user.html)**
  - **讀哪裡**：目錄的「Scheduling」與「AST Generation」兩節
  - **能學到什麼**：validity、proximity、coincidence 的精確定義，以及預設演算法何時會退回 Feautrier
  - **前提知識**：本章的排程樹

- **[Using Polly with Clang](https://polly.llvm.org/docs/UsingPollyWithClang.html)**
  - **讀哪裡**：「Optimizing with Polly」與「Further options」
  - **能學到什麼**：限制 Polly 只處理單一函式、關閉切塊、產生 OpenMP 平行程式的旗標
  - **前提知識**：會用 `-mllvm` 傳內部選項；旗標請以手上版本的 `--help-hidden` 為準

### 工具

- **[Pluto](https://github.com/bondhugula/pluto)**
  - **讀哪裡**：README 的使用說明，再看 `examples/` 裡的 Jacobi 類範例，比較 `orig` 與 `tiled` 目標
  - **能學到什麼**：真實工具輸出的程式長什麼樣，以及自訂塊大小、diamond tiling 的用法
  - **前提知識**：能從原始碼編譯工具

到這裡，迴圈的順序已經整理好了。下一章處理最內層：怎麼讓一條指令同時算好幾圈。

→ [Ch 15 — 迴圈向量化與 VPlan](./15-loop-vectorization-vplan.md)
