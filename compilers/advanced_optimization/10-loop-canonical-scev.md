# Ch 10 — 迴圈正規化與 SCEV

> **目標**：能從 CFG 認出迴圈，說明 LLVM 為什麼要先把迴圈整理成固定形狀，並讀懂 SCEV 對「變數怎麼變、迴圈跑幾次」給出的答案。

> **環境**：LLVM 23.1.8，WSL2 Ubuntu 22.04（x86-64）。`opt` 的輸出格式會隨版本改變，不同版本的文字可能略有差異。

## 為什麼需要這個？

程式的時間大多花在迴圈裡，所以 Part 2 整個部分都在談迴圈。但編譯器看到的不是 `for`。到了 IR，`for`、`while`、`do-while`、`goto` 都變成基本區塊和跳躍。

最直接的做法，是讓每個迴圈 pass 自己處理各種形狀：入口有三個、回頭的路有兩條、出口和別人共用……這樣每個 pass 都要重寫同一套特例，漏掉一種就是 bug。

LLVM 選了另一條路：

1. 先用一個 pass 把迴圈**整理成固定形狀**（正規化，canonicalization）。後面的 pass 只處理這一種。
2. 再用一個分析回答所有迴圈 pass 都會問的兩個問題：**這個變數第 k 圈是多少？迴圈總共跑幾圈？** 這個分析叫 SCEV（Scalar Evolution，純量演化）。

這一章依序講這兩件事。

## 先建立直覺

把迴圈想成一條環形跑道：

```
        外面的路
            │
      ┌─────▼─────┐
      │ preheader │   進場前的準備區。只走一次，適合先做「每圈都一樣」的事
      └─────┬─────┘
      ┌─────▼─────┐
  ┌──►│  header   │   跑道唯一的入口。每一圈都會經過
  │   └─────┬─────┘
  │   ┌─────▼─────┐
  │   │   body    │──────┐
  │   └─────┬─────┘      │ 離開跑道
  │   ┌─────▼─────┐   ┌──▼───┐
  └───│   latch   │   │ exit │   只有從跑道出來的人會到這裡
      └───────────┘   └──────┘
        回頭那條邊叫 back edge
```

正規化就是把場地修成這張圖：一定有準備區、只有一條回頭路、出口不和外面的人共用。

SCEV 則是場邊的計時員。它不用真的跑完，看規則就能寫出「第 k 圈時，里程是 `4k + 2`」。

> 如果你對基本區塊、支配（dominance）和 phi 還不熟，先回看 [Ch 4 — CFG、支配關係與 SSA](./04-cfg-dominance-ssa.md)。IR 語法見 [Ch 3](./03-llvm-ir.md)。

## Natural loop：什麼才算迴圈

圖上的任何一個環都算迴圈嗎？不算。編譯器要的是**自然迴圈（natural loop）**，定義分兩步：

1. **Back edge**：一條邊 `u → h`，而且 `h` 支配 `u`。意思是要到 `u` 一定先經過 `h`。
2. **這條邊的自然迴圈**：`h`，加上所有「不經過 `h` 就能走到 `u`」的區塊。

`h` 叫 **header**，`u` 叫 **latch**。支配條件保證迴圈只有一個入口，就是 header。

為什麼堅持單一入口？因為「在迴圈開始前先做某件事」要有地方放。如果可以從中間跳進來，準備工作就會被繞過。用 `goto` 跳進迴圈中間會造出這種多入口的環，稱為 irreducible（不可歸約）的控制流；LLVM 的 `LoopInfo` 不把它當迴圈，下面談的最佳化也就不會發生。

多條 back edge 指向同一個 header 時，`LoopInfo` 把它們合併成同一個迴圈。所以一個迴圈可以有多個 latch，這正是需要整理的情況之一。

## Loop-simplify：修好場地

我們手寫一個合法、但形狀不方便的迴圈。它從兩個地方進入 header，也從兩個地方回頭：

```llvm
; 一個合法、但形狀不方便的迴圈
define i32 @messy(ptr %p, i32 %n, i1 %c) {
entry:
  br i1 %c, label %header, label %other
other:
  br label %header
header:
  %i = phi i32 [ 0, %entry ], [ 1, %other ], [ %i.a, %a ], [ %i.b, %b ]
  %done = icmp sge i32 %i, %n
  br i1 %done, label %out, label %body
body:
  %q = getelementptr inbounds i32, ptr %p, i32 %i
  %v = load i32, ptr %q
  %odd = trunc i32 %v to i1
  br i1 %odd, label %a, label %b
a:
  %i.a = add nsw i32 %i, 1
  br label %header
b:
  %i.b = add nsw i32 %i, 2
  br label %header
out:
  ret i32 %i
}
```

讓 `LoopInfo` 看一眼，跑完 `loop-simplify` 再看一次：

```bash
opt -passes='print<loops>' -disable-output messy.ll
opt -passes='loop-simplify,print<loops>' -S messy.ll -o messy2.ll
```

```
整理前：
Loop info for function 'messy':
Loop at depth 1 containing: %header<header><exiting>,%body,%b<latch>,%a<latch>
整理後：
Loop info for function 'messy':
Loop at depth 1 containing: %header<header><exiting>,%body,%b,%a,%header.backedge<latch>
```

原本 `%a` 和 `%b` 都是 latch。整理後只剩一個 `%header.backedge`。打開 `messy2.ll` 看新增的兩個區塊：

```llvm
header.preheader:                                 ; preds = %entry, %other
  %i.ph = phi i32 [ 1, %other ], [ 0, %entry ]
  br label %header

header:                                           ; preds = %header.backedge, %header.preheader
  %i = phi i32 [ %i.ph, %header.preheader ], [ %i.be, %header.backedge ]
...
header.backedge:                                  ; preds = %a, %b
  %i.be = phi i32 [ %i.a, %a ], [ %i.b, %b ]
  br label %header
```

原本 header 的四路 phi 被拆成三個 phi：進場的值先在 preheader 合併，回頭的值先在 latch 合併。header 的 phi 永遠只剩兩個輸入：「初值」和「下一圈的值」。後面的 SCEV 就是靠這個形狀認出歸納變數。

**Loop-simplify form** 保證三件事：

| 保證 | 沒有它會怎樣 |
|---|---|
| 有 preheader，它只通往 header | 要外提的指令沒地方放 |
| 只有一條 back edge（一個 latch） | 「一圈的結尾」不只一處，改步進或複製迴圈體時每處都要改 |
| 出口專用（dedicated exits）：exit block 的前驅都在迴圈內 | 在出口補程式碼，會影響從別處來的執行路徑 |

它**不保證**迴圈會變快。多出的空區塊通常會在後面被 `simplifycfg` 清掉。

## Loop-rotate：把 while 變成 do-while

接著看一個常見的迴圈。每圈都要讀一次 `*k`：

```c
float weigh(float *a, int n, float *k) {
    float s = 0;
    for (int i = 0; i < n; i++)
        s += a[i] * *k;
    return s;
}
```

`*k` 在迴圈裡沒有人改它，看起來每圈都一樣。把每圈都一樣的計算搬到迴圈外，叫 **LICM（Loop-Invariant Code Motion，迴圈不變量外提）**。我們用下面這個小腳本產生還沒最佳化的 IR。`-disable-O0-optnone` 是為了不讓 clang 在函式上標記「禁止最佳化」：

```bash
clang -O0 -Xclang -disable-O0-optnone -fno-discard-value-names $2 -S -emit-llvm $1.c -o - |
  opt -passes='mem2reg,instcombine' -S -o $1.ll
```

```bash
bash ir.sh weigh
opt -passes='loop-mssa(licm)' -S weigh.ll
```

`loop-mssa(...)` 表示這組迴圈 pass 需要 MemorySSA，也就是記憶體版的 SSA。寫成 `loop(licm)` 會直接失敗：`LLVM ERROR: LICM requires MemorySSA (loop-mssa)`。

結果，`*k` 還留在迴圈裡（節錄）：

```llvm
for.cond:                                         ; preds = %for.inc, %entry
  ...
  %cmp = icmp slt i32 %i.0, %n
  br i1 %cmp, label %for.body, label %for.end
...
for.inc:                                          ; preds = %for.body
  ...
  %0 = load float, ptr %arrayidx, align 4
  %1 = load float, ptr %k, align 4
```

LICM 沒有偷懶。想像呼叫端傳 `n = 0`、`k = NULL`：原程式一圈都不跑，不會碰 `k`，完全合法。如果把 `load %k` 搬到 preheader，它就會先解參考空指標。

所以外提一個 load，除了「值不變」，還要「提前執行是安全的」。`while` 形狀的迴圈先檢查條件才進 body，body 裡的指令不保證會執行。

**Loop rotation** 換一個形狀來解決：

```
   旋轉前 (while)                    旋轉後 (guard + do-while)

   preheader                         if (0 < n) ──否──► exit
      │                                 │是
      ▼                              preheader   ← 走到這裡，body 保證會跑
   ┌►header: i < n ? ──否──► exit        │
   │   │是                               ▼
   │  body                            ┌►body
   └──latch                           └─latch: i+1 < n ? ──否──► exit
```

條件檢查被複製一份放到最前面，稱為 guard；原本的檢查移到尾端。

```bash
opt -passes='loop-mssa(loop-rotate,licm)' -S weigh.ll
```

```llvm
entry:
  %cmp1 = icmp slt i32 0, %n
  br i1 %cmp1, label %for.body.lr.ph, label %for.end

for.body.lr.ph:                                   ; preds = %entry
  %0 = load float, ptr %k, align 4
  br label %for.body
...
```

這次 `*k` 被搬到 `%for.body.lr.ph`，也就是 guard 之後的 preheader。能走到這裡，表示 `n > 0`，第一圈一定會跑，所以 `*k` 本來就會被讀。

旋轉還有另一個好處：每圈少一次跳躍，因為檢查和回頭合併成同一個條件跳躍。

代價是多一份條件檢查的程式碼。如果 header 裡有很多指令，複製就不划算，`loop-rotate` 對能複製的 header 大小設有上限。

**為什麼不讓 LICM 自己加 guard？** 那樣每個需要「body 至少執行一次」的 pass 都要自己做一遍。抽成獨立的正規化步驟，大家都能用。

## LCSSA：替離開迴圈的值設海關

`messy` 的迴圈結束後回傳 `%i`。這個 `%i` 定義在迴圈內，卻在迴圈外被使用。看 `lcssa` 怎麼改：

```bash
opt -passes='loop-simplify,lcssa' -S messy.ll
```

```llvm
out:                                              ; preds = %header
  %i.lcssa = phi i32 [ %i, %header ]
  ret i32 %i.lcssa
```

多了一個只有一個輸入的 phi，看起來是廢話。它的用途是**集中管理出口**。

LCSSA（Loop-Closed SSA）要求：迴圈內定義的值若在迴圈外使用，必須先經過出口的 phi。假設我們要複製迴圈體，複製後同一個 `%i` 有兩個版本：

- 沒有 LCSSA：得走遍整個函式，找出所有用到 `%i` 的地方，決定各自該用哪一版，必要時插入新的 phi。
- 有 LCSSA：外面的人都用 `%i.lcssa`。只要在這個 phi 多加一個輸入，其他地方不必動。

所以它不是最佳化，而是讓改動「關在迴圈內」的約定。

迴圈 pass 的 adaptor（`loop(...)`、`loop-mssa(...)`）會先跑 loop-simplify 和 LCSSA。因此前面只寫 `licm`，輸出裡也會出現 `.lcssa`。

## 底層機制：SCEV 怎麼表示「會變的值」

形狀整齊之後，SCEV 就能工作。先看三個小函式：

```c
void line(int *a, int n) {
    for (int i = 0; i < n; i++)
        a[4 * i + 2] = i;
}
int tri(int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += i;
    return s;
}
void by3(char *p) {
    for (int i = 0; i < 100; i += 3)
        p[i] = 0;
}
```

人看 `4 * i + 2`，會說「從 2 開始，每圈加 4」。SCEV 也這樣記，寫成：

```
{起點,+,每圈增加量}<所在迴圈>
```

這叫 **add recurrence（加法遞迴式，AddRec）**。第 k 圈（從 0 算）的值是「起點 + 增加量 × k」。

增加量自己也可以再變。`tri` 的 `s` 第一圈加 0、第二圈加 1、第三圈加 2，寫成 `{0,+,0,+,1}`：起點 0，第一次的增加量是 0，而增加量每圈再加 1。

一般式 `{a,+,b,+,c}` 在第 k 圈的值是：

```
a·C(k,0) + b·C(k,1) + c·C(k,2)     其中 C(k,2) = k(k-1)/2
```

代入 `{0,+,0,+,1}` 得到 `k(k-1)/2`，正是 `0+1+…+(k-1)`。

用二項式係數而不是 `k²` 這種冪次，是因為計算時用加法就夠：每圈把後一項加到前一項。這個想法來自符號計算的 chains of recurrences（Bachmann、Wang、Zima，1994），原本用來加速函式在等距點上的求值；`ScalarEvolution.cpp` 的檔頭把它列為參考文獻。

SCEV 建立 AddRec 的過程，可以從 header 的 phi 看出來：

```
%i = phi [ 0, preheader ], [ %inc, latch ]     ← 初值是 0
%inc = add %i, 1                               ← 回頭的值 = 自己 + 1
                    │
                    ▼
        {0,+,1}：起點 0，步進 1
                    │  其他運算直接在式子上做
                    ▼
  4 * {0,+,1} + 2  =  {0,+,4} + 2  =  {2,+,4}
```

這裡用到「phi 只有兩個輸入」這個形狀。`loop-simplify` 做的整理，在這裡收成果。

## 用 opt 印出 SCEV

原始輸出每行很長，還帶有值域資訊。我們用腳本留下重點：

```bash
# 用法：bash scev.sh "<passes>" <檔名不含 .ll>；去掉值域與 disposition，只留運算式與出口值
opt -passes="$1" -disable-output $2.ll 2>&1 |
  sed -E 's/ U: .*Exits: /   | 出口值 /; s/\t+LoopDispositions.*//'
```

```bash
bash ir.sh scev
bash scev.sh 'loop(loop-rotate),print<scalar-evolution>' scev
```

`line` 的部分：

```
Printing analysis 'Scalar Evolution Analysis' for function 'line':
Classifying expressions for: @line
  %i.02 = phi i32 [ 0, %for.body.lr.ph ], [ %inc, %for.inc ]
  -->  {0,+,1}<nuw><nsw><%for.body>   | 出口值 (-1 + %n)
  %mul = shl nsw i32 %i.02, 2
  -->  {0,+,4}<nuw><nsw><%for.body>   | 出口值 (-4 + (4 * %n))
  %0 = zext nneg i32 %mul to i64
  -->  {0,+,4}<nuw><nsw><%for.body>   | 出口值 (4 * (zext i32 (-1 + %n) to i64))<nuw><nsw>
  %1 = getelementptr inbounds nuw [4 x i8], ptr %a, i64 %0
  -->  {%a,+,16}<nuw><%for.body>   | 出口值 ((16 * (zext i32 (-1 + %n) to i64))<nuw><nsw> + %a)
  %arrayidx = getelementptr inbounds nuw i8, ptr %1, i64 8
  -->  {(8 + %a),+,16}<nuw><%for.body>   | 出口值 (8 + (16 * (zext i32 (-1 + %n) to i64))<nuw><nsw> + %a)
  %inc = add nuw nsw i32 %i.02, 1
  -->  {1,+,1}<nuw><nsw><%for.body>   | 出口值 %n
Determining loop execution counts for: @line
Loop %for.body: backedge-taken count is (-1 + %n)
Loop %for.body: constant max backedge-taken count is i32 2147483646
Loop %for.body: symbolic max backedge-taken count is (-1 + %n)
Loop %for.body: Trip multiple is 1
```

逐項讀：

- `%i.02` 是 `{0,+,1}`，`%mul` 是 `{0,+,4}`。
- `%arrayidx` 是 `{(8 + %a),+,16}`：位址從 `a + 8` 開始（索引 2 × 4 bytes），每圈前進 16 bytes（索引步進 4 × 4 bytes）。[Ch 11](./11-dependence-analysis.md) 的相依性分析和 [Ch 15](./15-loop-vectorization-vplan.md) 的向量化都從這種位址式子出發。
- `<nuw><nsw>` 表示遞迴過程不會發生無號／有號溢位。
- 「出口值」是迴圈結束那一圈的值。

### Trip count 有兩種算法

最後幾行講次數。LLVM 主要用 **backedge-taken count（BTC）**，也就是「回頭幾次」。這裡是 `n - 1`。

為什麼不直接講圈數？比較同一個 `by3` 旋轉前後：

```
旋轉前：
Loop %for.cond: backedge-taken count is i32 34
Loop %for.cond: Trip multiple is 35
旋轉後：
Loop %for.body: backedge-taken count is i32 33
Loop %for.body: Trip multiple is 34
```

原始碼沒變，body 都跑 34 圈（0、3、…、99）。旋轉前，header 多檢查一次才離開，所以 header 執行 35 次、回頭 34 次。旋轉後，body 就是 header，執行 34 次、回頭 33 次。

所以看到 BTC 時，先問迴圈轉過了沒。**header 執行次數 = BTC + 1** 永遠成立，但只有旋轉後，它才等於 body 的圈數。

其他兩行：

- **constant max**：保證不超過的常數上限。`line` 的 `n` 未知，但它是有號 `int`，所以上限是 2147483646。
- **Trip multiple**：圈數一定是這個數的倍數。展開時若知道是 4 的倍數，就不需要處理剩餘的圈。

### 沒有正規化會怎樣

拿掉 `loop-rotate`，同一個 `line`：

```bash
bash scev.sh 'print<scalar-evolution>' scev
```

```
  %mul = shl nsw i32 %i.0, 2
  -->  {0,+,4}<%for.cond>   | 出口值 (4 * (0 smax %n))
  %0 = zext nneg i32 %mul to i64
  -->  (zext i32 {0,+,4}<%for.cond> to i64)   | 出口值 (zext i32 (4 * (0 smax %n)) to i64)
  %1 = getelementptr inbounds nuw [4 x i8], ptr %a, i64 %0
  -->  ((4 * (zext i32 {0,+,4}<%for.cond> to i64))<nuw><nsw> + %a)   | 出口值 ((4 * (zext i32 (4 * (0 smax %n)) to i64))<nuw><nsw> + %a)
```

`%mul` 少了 `<nsw>`，後面的 `zext` 卡在式子中間，位址不再是乾淨的 AddRec。

原因在 header 會多算一次。未旋轉時，AddRec 要涵蓋 `i = n` 那次檢查，此時 `4 * n` 可能溢位。`shl nsw` 寫在 body 裡，只能保證 body 有執行的圈。SCEV 無法證明不溢位，就不能把「先乘再擴成 64 位元」換成「在 64 位元裡遞增」。

旋轉後，每個 AddRec 涵蓋的圈 body 都真的執行，`nsw` 的保證就能用上。**正規化影響的不只是形狀，也影響分析的精確度。**

> `nsw` 的承諾和 poison 的意義見 [Ch 8 — UB、poison 與 freeze](./08-ub-poison-freeze.md)。

## SCEV 的成果：迴圈消失

`tri` 的迴圈在加總 0 到 n-1。SCEV 已經知道出口值的公式，`indvars` 就能用公式取代它：

```bash
opt -passes='loop(loop-rotate,indvars,loop-deletion),instcombine' -S scev.ll
```

```llvm
for.cond.for.end_crit_edge:                       ; preds = %for.body.lr.ph
  %0 = add nsw i32 %n, -1
  %1 = zext i32 %0 to i33
  %2 = add nsw i32 %n, -2
  %3 = zext i32 %2 to i33
  %4 = mul i33 %1, %3
  %5 = lshr i33 %4, 1
  %6 = trunc nuw i33 %5 to i32
  %7 = add i32 %n, %6
  %8 = add i32 %7, -1
```

節錄的是計算部分。迴圈不見了，剩下 `(n-1)(n-2)/2 + n - 1`，等於 `n(n-1)/2`。

注意 `i33`：兩個 32 位元數相乘後要除以 2，如果在 32 位元裡先乘，最高位會丟掉，除完就錯了。多留一個位元，才能保證除以 2 之後的低 32 位元正確。這種奇怪的位元寬度，常是 SCEV 展開公式留下的痕跡。

## 算不出來的時候：CouldNotCompute

SCEV 不是萬能的。看三個邊界例子：

```c
struct node { struct node *next; int v; };
int len(struct node *p) {
    int n = 0;
    while (p) { n++; p = p->next; }
    return n;
}
int find(int *a, int key) {
    int i;
    for (i = 0; i < 64; i++)
        if (a[i] == key) break;
    return i;
}
void le(char *p, unsigned n) {
    for (unsigned i = 0; i <= n; i++)
        p[i] = 0;
}
```

```bash
bash ir.sh scev2
bash scev.sh 'print<scalar-evolution>' scev2
```

### 走鏈結串列：完全沒有規律

```
  %p.addr.0 = phi ptr [ %p, %entry ], [ %0, %while.body ]
  -->  %p.addr.0   | 出口值 <<Unknown>>
...
Determining loop execution counts for: @len
Loop %while.cond: Unpredictable backedge-taken count.
Loop %while.cond: Unpredictable constant max backedge-taken count.
Loop %while.cond: Unpredictable symbolic max backedge-taken count.
```

`p` 的下一個值來自記憶體，沒有起點加步進的關係，所以 SCEV 把它當成不透明的 `%p.addr.0`（內部叫 `SCEVUnknown`），次數是 Unpredictable。

但計數器 `n` 仍然是 `{0,+,1}`。**變數有沒有規律**和**次數算不算得出來**，是兩個獨立的問題。

### 提早離開：精確次數不知道，上限知道

```
Determining loop execution counts for: @find
Loop %for.cond: <multiple exits> Unpredictable backedge-taken count.
  exit count for for.cond: i32 64
  exit count for for.body: ***COULDNOTCOMPUTE***
Loop %for.cond: constant max backedge-taken count is i32 64
...
```

`find` 有兩個出口。`i < 64` 那個算得出來；`a[i] == key` 要看資料，所以標 `***COULDNOTCOMPUTE***`。

C++ API 裡，這個結果是 `SCEVCouldNotCompute` 物件。不過「最多 64 次」仍然成立，足以證明 `i` 不超過 64，或決定要不要完全展開。

### 可能是無限迴圈：C 標準幫了忙

`le` 寫的是 `i <= n`，兩者都是無號數。如果 `n` 是 `UINT_MAX`，`i` 永遠不會大於它，迴圈不會停。但 SCEV 仍給出答案：

```
Determining loop execution counts for: @le
Loop %for.cond: backedge-taken count is (1 + %n)
...
```

依據是 C11 6.8.5 第 6 段：控制運算式不是常數、迴圈本體又沒有 I/O、`volatile`、atomic 或同步操作時，實作可以假設它會結束。clang 把這件事寫進 IR 的 `mustprogress`。關掉這個假設再看：

```bash
bash ir.sh scev2 -fno-finite-loops
opt -passes='print<scalar-evolution>' -disable-output scev2.ll
```

```
Determining loop execution counts for: @le
Loop %for.cond: Unpredictable backedge-taken count.
...
Loop %for.cond: Predicated backedge-taken count is (1 + (zext i32 %n to i64))<nuw><nsw>
 Predicates:
    {0,+,1}<%for.cond> Added Flags: <nusw>
...
```

精確次數沒了，換成一個**帶前提的**次數：「如果 `{0,+,1}` 不發生無號溢位，次數就是 n + 1」。向量化可以在執行時先檢查這個前提，成立才走快的版本。

對寫程式的人，結論很實際：能用 `<` 就別用 `<=`，避免把編譯器推向這種角落。

## 對比與取捨

| 正規化 | 做什麼 | 誰受益 | 代價 |
|---|---|---|---|
| loop-simplify | 補 preheader、合併 latch、專用出口 | 幾乎所有迴圈 pass | 多幾個空區塊 |
| loop-rotate | `while` 變成 guard + `do-while` | LICM、SCEV、向量化 | 複製一份 header |
| LCSSA | 出口補 phi | 會複製或改寫迴圈的 pass | 多一些 phi |
| indvars | 整理歸納變數、代入出口值 | 展開、刪除、向量化 | 展開的公式可能比迴圈貴，需要成本判斷 |

為什麼不乾脆設計一個「迴圈」指令，讓前端直接保留 `for`？MLIR 的 `scf.for` 和 `affine.for` 就是這樣做，見 [Ch 40](./40-mlir-dialects.md)。LLVM IR 選擇只有 CFG，好處是所有語言、所有控制流都能表示；代價是要花力氣把迴圈找回來。

## 踩雷集錦

1. **「值每圈都一樣，就能外提」**：還要確定提前執行是安全的。會出錯的 load、除法，都需要「迴圈至少跑一圈」或其他證明。
2. **「backedge-taken count 就是圈數」**：它是回頭的次數。旋轉前等於 body 圈數，旋轉後是 body 圈數減 1。
3. **「SCEV 算不出次數，就什麼都不知道」**：它可能仍有常數上限、帶前提的次數，或是把個別變數寫成 AddRec。
4. **「LCSSA 的單輸入 phi 是冗餘，應該刪掉」**：`instcombine` 之類的 pass 可能會清掉它們，下一個迴圈 pass 再補回來。寫迴圈 pass 時不要自己刪。
5. **「直接對 `-O0` 的 IR 跑迴圈 pass」**：clang 會標上 `optnone`，pass 會被略過；變數也還在 `alloca` 裡，SCEV 看不到 phi。先加 `-Xclang -disable-O0-optnone`，再跑 `mem2reg`。

## 進階：在自己的 pass 裡問 SCEV

[Ch 9](./09-first-llvm-pass.md) 寫過 plugin 骨架。加上兩個分析，就能查詢迴圈資訊：

```cpp
struct TripCount : PassInfoMixin<TripCount> {
  PreservedAnalyses run(Function &F, FunctionAnalysisManager &AM) {
    auto &LI = AM.getResult<LoopAnalysis>(F);
    auto &SE = AM.getResult<ScalarEvolutionAnalysis>(F);
    for (Loop *L : LI.getLoopsInPreorder()) {
      const SCEV *BTC = SE.getBackedgeTakenCount(L);
      errs() << F.getName() << ": 深度 " << L->getLoopDepth()
             << " simplify=" << L->isLoopSimplifyForm()
             << " rotated=" << L->isRotatedForm() << " backedge=";
      if (isa<SCEVCouldNotCompute>(BTC)) errs() << "算不出來\n";
      else errs() << *BTC << "\n";
    }
    return PreservedAnalyses::all();        // 只看不改
  }
  static bool isRequired() { return true; }
};
```

其餘部分沿用 Ch 9 的骨架。除了骨架的標頭檔，還要 `#include` `llvm/Analysis/LoopInfo.h` 和 `llvm/Analysis/ScalarEvolution.h`，並在註冊的 callback 裡把名稱設成 `tripcount`：

```bash
clang++ -shared -fPIC $(llvm-config --cxxflags) TripCount.cpp -o TripCount.so
opt -load-pass-plugin=./TripCount.so -passes=tripcount -disable-output scev.ll
# 再換成 'loop(loop-rotate),tripcount' 跑一次 scev.ll；messy.ll 同樣跑整理前、整理後
opt -load-pass-plugin=./TripCount.so -passes='loop-simplify,tripcount' -disable-output messy.ll
```

```
line: 深度 1 simplify=1 rotated=0 backedge=(0 smax %n)
tri: 深度 1 simplify=1 rotated=0 backedge=(0 smax %n)
by3: 深度 1 simplify=1 rotated=0 backedge=34
line: 深度 1 simplify=1 rotated=1 backedge=(-1 + %n)
tri: 深度 1 simplify=1 rotated=1 backedge=(-1 + %n)
by3: 深度 1 simplify=1 rotated=1 backedge=33
messy: 深度 1 simplify=0 rotated=0 backedge=算不出來
messy: 深度 1 simplify=1 rotated=0 backedge=算不出來
```

`messy` 整理完形狀，次數仍然算不出來：它有時加 1、有時加 2，要看陣列內容。正規化讓分析有機會成功，不能讓沒有規律的東西變出規律。

另外，比較兩個 SCEV 是否相同時，直接比指標就好。LLVM 對同樣形狀的式子只建立一個物件。

## 動手練習

1. 把 `by3` 的條件改成 `i != 100`，先猜 BTC 是多少，再執行。（3 除不盡 100，這個迴圈一定會走到 UB。）
2. 把 `weigh` 的迴圈改成 `do { ... } while (i < n);`，只跑 `loop-mssa(licm)`，看 `*k` 會不會被外提。
3. 把 `tri` 的 `s += i` 改成 `s += i * i`，觀察 AddRec 多了幾項。出口值還算得出來嗎？
4. 在 `weigh` 的迴圈裡加一行 `a[i] = s;`，再跑旋轉加 LICM。`*k` 還在 preheader 嗎？用 [Ch 7](./07-alias-analysis.md) 的概念解釋。

<details>
<summary>對照結果（LLVM 23.1.8 實測）</summary>

1. 旋轉後 BTC 是 32，也就是 33 圈。SCEV 相信 `nuw`：既然不會溢位又不能無限跑，`i` 就必定剛好等於 100，於是直接算 100 / 3。前提是假的，答案也就沒有意義。
2. 會。`do-while` 天生就是旋轉過的形狀，`load %k` 出現在 `entry`。
3. `i * i` 是 `{0,+,1,+,2}`，`s` 是四項的 `{0,+,0,+,1,+,2}`，出口值仍算得出來。
4. 不在。`a` 和 `k` 可能指向同一塊記憶體，寫入 `a[i]` 可能改掉 `*k`。

</details>

## 本章重點整理

- 自然迴圈由 back edge 定義，header 支配 latch，保證單一入口。
- loop-simplify、loop-rotate、LCSSA 都不直接加速程式，它們讓後續 pass 能假設固定形狀。
- 旋轉後，preheader 等於「body 一定會執行」的位置，LICM 才能安全外提 load。
- SCEV 用 `{起點,+,步進}` 表示變數，再由它推出次數、出口值與記憶體位址的規律。
- 算不出精確次數時，仍可能有上限或帶前提的答案。

## 自我檢核

- [ ] 不看圖，能畫出 preheader、header、latch、exit 的關係，並說出每一個存在的理由嗎？
- [ ] 如果有人問「為什麼 `n = 0` 會讓 LICM 不能外提 load」，你會怎麼舉例？
- [ ] 給你 `{3,+,2,+,2}`，能手算第 4 圈的值嗎？（答案：3 + 2×4 + 2×6 = 23）
- [ ] 同一個迴圈旋轉前後，為什麼 BTC 差 1？
- [ ] 想一個你工作中的迴圈：SCEV 算得出它的次數嗎？卡在哪個變數？

## 延伸閱讀

### 官方文件

- **[LLVM Loop Terminology (and Canonical Forms)](https://llvm.org/docs/LoopTerminology.html)**
  - **讀哪裡**：「Loop Simplify Form」「Loop Closed SSA」「Rotated Loops」三節
  - **能學到什麼**：每種形狀的正式定義，以及 trip count 和 backedge-taken count 的差別，附有多入口、多出口的圖
  - **前提知識**：本章的 header、latch、phi

### 投影片

- **[Scalar Evolution - Demystified](https://llvm.org/devmtg/2018-04/slides/Absar-ScalarEvolution.pdf)** — Javed Absar（EuroLLVM 2018）
  - **讀哪裡**：前半的 AddRec 例子，以及計算 trip count 的部分
  - **能學到什麼**：用圖一步步走過 SCEV 建立式子的過程，補上本章略過的摺疊規則
  - **前提知識**：能讀 LLVM IR；API 細節以你手上的版本為準

### 論文

- **[Effective Simplification of CR expressions](https://www.singular.uni-kl.de/zca/Reports_on_ca/11/paper_html/node1.html)** — Reports on Computer Algebra No. 11（連結是第 1 節的網頁版）
  - **核心貢獻**：討論怎麼化簡 chains of recurrences，讓求值的成本更低。1994 年的原始論文要從 ACM 取得，這篇可以直接線上看
  - **讀哪裡**：第 1 節就夠。它把一個多項式改寫成 `{起點,+,步進}` 再遞迴求值，記號和 SCEV 相同；後面的成本指標可以跳過
  - **前提知識**：多項式；不需要編譯器背景

### 原始碼

- **[ScalarEvolution.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Analysis/ScalarEvolution.cpp)**
  - **讀哪裡**：先讀檔頭註解，再找 `createAddRecFromPHI` 和 `computeBackedgeTakenCount`
  - **能學到什麼**：phi 怎麼變成 AddRec，多個出口的次數怎麼合併
  - **前提知識**：本章全部，加上 [Ch 9](./09-first-llvm-pass.md) 的 LLVM C++ 用法

知道每個位址怎麼隨迴圈變化之後，下一個問題是：兩次存取會不會碰到同一格？這決定迴圈能不能重排。

→ [Ch 11 — 相依性分析：距離與方向向量](./11-dependence-analysis.md)
