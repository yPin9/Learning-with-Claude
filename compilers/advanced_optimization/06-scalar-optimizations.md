# Ch 6 — 純量最佳化：SCCP、GVN、DCE

> **目標**：能單獨執行 SCCP、GVN、ADCE、InstCombine，讀懂它們各自改了什麼，並在最佳化沒發生時判斷是哪一個 pass 被什麼擋住。

> **環境**：LLVM/clang 23.1.8，Linux x86-64。本章指令都先執行過 `source ~/advopt/env.sh`。

## 為什麼需要這個？

`-O2` 不是一個最佳化，而是一長串小步驟。每個步驟叫一個 **pass**：讀進 IR，寫出 IR。單獨看，每個 pass 做的事都很有限，有的只會算常數，有的只會刪除沒人用的指令。

為什麼不寫一個無所不能的 pass？因為這些問題混在一起時，很難寫對，也很難維護。拆開之後，每個 pass 可以各自測試、各自論證正確。代價是**順序變得重要**：A 做完才露出 B 的機會，B 做完可能又露出 A 的機會。

所以讀 `-O2` 的結果時，真正有用的問題不是「編譯器夠不夠聰明」，而是「哪一步沒有發生，因此後面都沒發生」。這一章把四個核心 pass 拆下來單獨跑，再把它們接回去。

**純量最佳化（scalar optimization）** 是指處理單一數值的最佳化，相對於處理迴圈結構或向量的那些。

## 先建立直覺：四個各有專長的編輯

想像四個人輪流修改同一份稿子：

```
SCCP          「這句話永遠是真的，另一種情況不會發生，整段劃掉。」
GVN           「這個數字前面算過了，直接引用。」
InstCombine   「這兩句可以併成一句，順便統一寫法。」
DCE / ADCE    「這段沒有人引用，刪掉。」
```

每個人都只看自己擅長的事。GVN 引用了舊的數字之後，新算的那一份就沒人用了，輪到 DCE 上場。SCCP 劃掉一段之後，GVN 才看得出剩下的兩個算式相同。

這個比喻的限制：人會順手修別的錯字，pass 之間的分工則有不少重疊。實際的 GVN 也會摺常數，InstCombine 也會刪死指令。表格上的分工是「誰最擅長」，不是「只有誰會做」。

> 本章的 IR 都是 SSA 形式，會用到 phi 與支配關係。需要複習請看 [Ch 3](./03-llvm-ir.md) 與 [Ch 4](./04-cfg-dominance-ssa.md)。

## SCCP：一邊算常數，一邊刪路徑

**SCCP（Sparse Conditional Constant Propagation，稀疏條件常數傳播）** 解決的問題，用上一章的工具就能看出來。這個迴圈裡，`x` 有可能不是 1 嗎？

```llvm
define i32 @f(i32 %n) {
entry:
  br label %loop

loop:
  %x = phi i32 [ 1, %entry ], [ %x2, %latch ]
  %i = phi i32 [ 0, %entry ], [ %i2, %latch ]
  %is1 = icmp eq i32 %x, 1
  br i1 %is1, label %latch, label %change

change:
  %y = add i32 %x, 1
  br label %latch

latch:
  %x2 = phi i32 [ %x, %loop ], [ %y, %change ]
  %i2 = add i32 %i, 1
  %c = icmp slt i32 %i2, %n
  br i1 %c, label %loop, label %done

done:
  ret i32 %x2
}
```

用人腦想：第一圈 `x` 是 1，所以走 `latch`，`x2` 還是 1。下一圈 `x` 又是 1。`change` 永遠不會執行，函式永遠回傳 1。

把同樣的邏輯寫成 [Ch 5](./05-dataflow-analysis.md) 的小語言，交給我們的 `constprop`，得到的是：

```
x at done: NAC
```

它失敗的原因是把每條邊都當成會走。`change` 算出 2，和 1 在 `latch` 相遇，就掉到 NAC。要知道 `change` 走不到，得先知道 `x` 是 1；要知道 `x` 是 1，得先知道 `change` 走不到。**兩個事實互為前提**，分開做的分析解不開。

SCCP 把兩件事一起做：

```
$ opt -passes=sccp -S sccp.ll
define i32 @f(i32 %n) {
entry:
  br label %loop

loop:                                             ; preds = %latch, %entry
  %i = phi i32 [ 0, %entry ], [ %i2, %latch ]
  br label %latch

latch:                                            ; preds = %loop
  %i2 = add i32 %i, 1
  %c = icmp slt i32 %i2, %n
  br i1 %c, label %loop, label %done

done:                                             ; preds = %latch
  ret i32 1
}
```

`x`、`change`、比較全部消失，回傳值變成常數 1。

### 底層機制：兩個工作列表

SCCP 沿用上一章的三層格（top／常數／NAC，LLVM 的實作還多了範圍等狀態），再加上一個集合：目前已知「走得到的邊」。一開始所有值都是 top，只有 `entry` 走得到。

它維護兩個工作列表，一個放新變成可走的邊，一個放值剛剛改變的 SSA 變數：

| 步驟 | 發生的事 | 結果 |
|---|---|---|
| 1 | 邊 `entry→loop` 可走，計算 phi `x` | 只看可走的邊，`x = 1` |
| 2 | `is1 = (1 == 1)` | `true` |
| 3 | `br` 的條件是常數 | 只把 `loop→latch` 標成可走 |
| 4 | 計算 phi `x2`，`change→latch` 還不可走，忽略它 | `x2 = 1` |
| 5 | `c` 依賴輸入 `n`，是 NAC | `latch→loop` 與 `latch→done` 都標成可走 |
| 6 | 重算 `x`：1 和 `x2 = 1` 合併 | 還是 1，沒有新工作，結束 |

關鍵在第 4 步。phi 忽略目前走不到的邊，這就是名字裡「條件」的意思。「稀疏」則是指值只沿著 SSA 的定義與使用傳遞，不是每個區塊各抄一份。

這是上一章「樂觀起點」的又一次勝利。演算法先假設走不到，等到有證據才推翻。Wegman 與 Zadeck 在 1991 年的論文整理了這個演算法，並說明合併處理比分開做、甚至反覆交替做，能找到更多常數。

驗證最後一句。把其他 pass 重複跑四輪：

```
$ P=gvn,instcombine,simplifycfg
$ opt -passes=$P,$P,$P,$P -S sccp.ll
...
  %x = phi i32 [ 1, %entry ], [ %spec.select, %loop ]
...
  %is1 = icmp eq i32 %x, 1
  %y = add i32 %x, 1
  %spec.select = select i1 %is1, i32 1, i32 %y
...
  ret i32 %spec.select
}
```

`x` 還在，回傳值仍然不是常數。悲觀的 pass 再跑幾次都是悲觀的。

## GVN：給相同的值同一個號碼

**GVN（Global Value Numbering，全域值編號）** 替每個值編號，保證「號碼相同的，值一定相同」。看到新指令時，用 `(運算, 運算元的號碼)` 查表：

- 查得到，而且舊的那個支配（dominate）目前位置：改用舊的值。
- 查不到：發一個新號碼。

```llvm
define i32 @scalar(i32 %a, i32 %b, i1 %c) {
entry:
  %s1 = add i32 %a, %b
  %p1 = mul i32 %s1, %s1
  br i1 %c, label %then, label %done

then:
  %s2 = add i32 %b, %a
  %p2 = mul i32 %s2, %s2
  %d = sub i32 %p1, %p2
  br label %done

done:
  %r = phi i32 [ %p1, %entry ], [ %d, %then ]
  ret i32 %r
}
```

編號的過程：

| 指令 | 查表用的鍵 | 號碼 |
|---|---|---|
| `%a`, `%b` | 參數 | 1, 2 |
| `%s1 = add %a, %b` | (add, 1, 2) | 3 |
| `%p1 = mul %s1, %s1` | (mul, 3, 3) | 4 |
| `%s2 = add %b, %a` | 加法可交換，排序後是 (add, 1, 2) | 3，重複 |
| `%p2 = mul %s2, %s2` | (mul, 3, 3) | 4，重複 |
| `%d = sub %p1, %p2` | 兩個運算元都是 4 | 化簡成 0 |

`opt -passes=gvn` 的結果和手算一致，`then` 區塊被清空（節錄）：

```llvm
then:                                             ; preds = %entry
  br label %done

done:                                             ; preds = %then, %entry
  %r = phi i32 [ %p1, %entry ], [ 0, %then ]
  ret i32 %r
}
```

注意 `%s2` 和 `%s1` 的文字完全不同。比對文字的做法找不到它，比對「值」才行。連鎖效應也是免費的：`%s2` 有了號碼 3，`%p2` 立刻就找得到。

### 分支本身就是事實

```llvm
define i32 @branch_fact(i32 %x, i32 %y) {
entry:
  %e = icmp eq i32 %x, 42
  br i1 %e, label %yes, label %no
yes:
  %r = add i32 %x, %y
  ret i32 %r
no:
  ret i32 0
}
```

在 `yes` 區塊裡，`x` 必定是 42。GVN 把它換進去：

```llvm
yes:                                              ; preds = %entry
  %r = add i32 42, %y
  ret i32 %r
```

請記住這個能力。它合法的前提是「`br` 的條件不可以是 poison」，[Ch 8](./08-ub-poison-freeze.md) 會說明為什麼。

### 記憶體讀取：能不能重用要看中間發生什麼

LLVM 的 GVN 也處理 load。比較兩個函式：

```llvm
define i32 @load_ok(ptr %p) {
  %v1 = load i32, ptr %p
  %v2 = load i32, ptr %p
  %r = add i32 %v1, %v2
  ret i32 %r
}

define i32 @load_blocked(ptr %p) {
  %v1 = load i32, ptr %p
  call void @g()
  %v2 = load i32, ptr %p
  %r = add i32 %v1, %v2
  ret i32 %r
}
```

GVN 刪掉了 `load_ok` 的第二個 load，`load_blocked` 則原封不動。`@g` 是外部函式，它可能改寫 `*p`。remark 也這樣回報（這份 IR 沒有原始碼位置，所以只有內容可讀）：

```
$ opt -passes=gvn -pass-remarks=gvn -pass-remarks-missed=gvn \
      -disable-output gvn.ll
remark: <unknown>:0:0: load of type i32 eliminated
remark: <unknown>:0:0: load of type i32 not eliminated
```

GVN 本身沒有問題，它缺的是「`@g` 不會碰 `*p`」這個事實。提供這種事實的是別名分析，整個 [Ch 7](./07-alias-analysis.md) 都在談它。

如果只有一條來路算過，另一條沒有，叫做部分冗餘。GVN 也能處理其中一些情況，做法是用 phi 把兩邊已知的值接起來。完整的理論見 [Ch 19](./19-pre-lazy-code-motion.md)。

## DCE 與 ADCE：假設有用，還是假設沒用？

**DCE（Dead Code Elimination，死碼消除）** 刪除結果沒人用、又沒有副作用的指令。刪掉一個之後，它的運算元可能也變成沒人用，所以會連鎖往回刪。

但有一種死碼它刪不掉：

```llvm
define i32 @cycle(i32 %n) {
entry:
  br label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %i2, %loop ]
  %dead = phi i32 [ 0, %entry ], [ %dead2, %loop ]
  %dead2 = add i32 %dead, %i
  %i2 = add i32 %i, 1
  %c = icmp slt i32 %i2, %n
  br i1 %c, label %loop, label %done
done:
  ret i32 %i2
}
```

`%dead` 和 `%dead2` 互相使用，形成一個圈。從每個指令自己看，都「有人用我」。跑 `opt -passes=dce`，這個函式原封不動。

**ADCE（Aggressive DCE）** 把預設倒過來：先假設全部都沒用，再從「一定有用」的根出發做標記。根是 return、store、有副作用的呼叫等。被標記的指令，它的運算元也跟著被標記。最後沒被標記的全刪。

```
$ opt -passes=adce -S dce.ll
...
loop:                                             ; preds = %loop, %entry
  %i = phi i32 [ 0, %entry ], [ %i2, %loop ]
  %i2 = add i32 %i, 1
  %c = icmp slt i32 %i2, %n
  br i1 %c, label %loop, label %done
...
```

互相使用的圈沒有任何一端接到根，整圈消失。這和 SCCP 是同一個主題：**樂觀起點能穿過循環**。

ADCE 也用控制相依（control dependence）判斷分支有沒有用。`dce.ll` 的第三個函式：

```llvm
define i32 @control(i32 %x, i1 %c) {
entry:
  br i1 %c, label %t, label %e
t:
  %a = add i32 %x, 1
  br label %j
e:
  %b = add i32 %x, 2
  br label %j
j:
  %m = phi i32 [ %a, %t ], [ %b, %e ]
  ret i32 %x
}
```

兩個分支算出的東西都沒人用，那麼「走哪一邊」也不重要：

```llvm
entry:
  br label %t

t:                                                ; preds = %entry
  br label %j

e:                                                ; No predecessors!
  br label %j
...
```

條件分支變成了無條件跳躍，留下走不到的 `e`。清理空區塊是另一個 pass `simplifycfg` 的工作。

ADCE 不刪什麼？它**不會**自己刪掉整個空迴圈，因為迴圈可能不會停，而「會不會停」需要另外的證據。那是 `loop-deletion` 的工作，下面會用到。

## InstCombine：窺孔改寫與統一寫法

**InstCombine** 每次看一小撮相連的指令，套用大量的代數規則，直到沒有規則可用。它不改變 CFG。

```llvm
define i32 @cancel(i32 %x) {
  %a = add i32 %x, 5
  %b = sub i32 %a, 3
  %c = mul i32 %b, 1
  %d = xor i32 %c, -1
  %e = xor i32 %d, -1
  ret i32 %e
}

define i32 @bits(i32 %x) {
  %a = and i32 %x, 15
  %b = shl i32 %a, 4
  %c = and i32 %b, 240
  %d = udiv i32 %c, 16
  ret i32 %d
}

define i1 @canon(i32 %x) {
  %c = icmp sge i32 %x, 10
  %n = xor i1 %c, true
  ret i1 %n
}
```

```
$ opt -passes=instcombine -S ic.ll
define i32 @cancel(i32 %x) {
  %e = add i32 %x, 2
  ret i32 %e
}

define i32 @bits(i32 %x) {
  %b = and i32 %x, 15
  ret i32 %b
}

define i1 @canon(i32 %x) {
  %c = icmp slt i32 %x, 10
  ret i1 %c
}
```

三個函式各代表一種能力：

- `cancel`：代數化簡。`+5 -3 *1` 併成 `+2`，兩次取反互相抵消。
- `bits`：追蹤每個位元。`x & 15` 只留低 4 位；左移 4 位後落在遮罩 240（二進位 `11110000`）之內，所以第二個 `and` 多餘；除以 16 又移回原位。
- `canon`：**正規化（canonicalization）**。「不是（大於等於 10）」寫成「小於 10」。

正規化的價值不在於比較快。同一件事有十種寫法時，後面的每個 pass 都得認識十種。先統一成一種，其他 pass 只要認得一種。所以 InstCombine 的輸出有時看起來並沒有比較好，那是在替別人鋪路。它是與目標機器無關的 pass，不負責替 x86 挑最快的指令，那是後端的事。

> **實作細節**：在 23.1.8 用 `opt -passes=instcombine` 單獨執行時，預設是 `max-iterations=1;verify-fixpoint`，也就是跑一輪並檢查真的沒有工作剩下。若某份 IR 觸發「沒有到達不動點」的錯誤，可以改用 `instcombine<no-verify-fixpoint>`。

## 組合起來：它們怎麼互相餵食

把 SCCP 的例子包進比較真實的 C：

```c
int feed(int a, int b, int n) {
    int mode = 1, s = 0;
    for (int i = 0; i < n; i++) {
        int t;
        if (mode == 1) {
            t = a * b;
        } else {
            t = a + b;
            mode = 2;
        }
        s += t - b * a;
    }
    return s;
}
```

`mode` 永遠是 1，所以 `t` 永遠是 `a * b`，每圈都加 0，整個函式等於 `return 0`。先產生未最佳化、但已轉成 SSA 的 IR：

```bash
clang -O1 -Xclang -disable-llvm-passes -fno-discard-value-names \
      -emit-llvm -S feed.c -o - | opt -passes=mem2reg -S -o feed.ll
```

接著用這個腳本數指令：

```bash
# 印出每組 pass 跑完後 @feed 剩下的指令數
for p in no-op-function sccp gvn instcombine adce loop-deletion \
         sccp,gvn sccp,gvn,instcombine \
         'sccp,gvn,instcombine,loop(loop-deletion)' \
         'sccp,gvn,instcombine,loop(loop-deletion),simplifycfg' \
         'gvn,instcombine,loop(loop-deletion),simplifycfg,sccp' \
         'gvn,instcombine,adce,gvn,instcombine,adce,gvn,instcombine,adce'; do
  n=$(opt -passes="$p" -S feed.ll |
      awk '/^define/{f=1;next} /^}/{f=0} f&&/^  [^ ]/{n++} END{print n}')
  printf '%3d  %s\n' "$n" "$p"
done
```

（`no-op-function` 是什麼都不做的 pass，用來取得基準。）

```
 22  no-op-function
 16  sccp
 21  gvn
 22  instcombine
 22  adce
 23  loop-deletion
  8  sccp,gvn
  7  sccp,gvn,instcombine
  2  sccp,gvn,instcombine,loop(loop-deletion)
  1  sccp,gvn,instcombine,loop(loop-deletion),simplifycfg
 16  gvn,instcombine,loop(loop-deletion),simplifycfg,sccp
 21  gvn,instcombine,adce,gvn,instcombine,adce,gvn,instcombine,adce
```

單獨跑時，沒有一個 pass 接近答案。`loop-deletion` 甚至多了一個指令，因為它執行前會先把迴圈整理成標準形式。

按照 SCCP 帶頭的順序，每一步都替下一步開路：

```
mode 是不是常數？           sccp        刪掉 else，t 變成單純的 a * b
        │
        v
a*b 和 b*a 相等？           gvn         t - b*a 變成 0，s 變成常數 0
        │
        v
剩下沒人用的乘法            instcombine 刪掉它，迴圈只剩計數器
        │
        v
迴圈沒有任何可觀察的效果     loop-deletion  整個刪掉
        │
        v
只剩空區塊                  simplifycfg 合併成一行 ret i32 0
```

把 SCCP 放到最後，同樣五個 pass 卻停在 16 個指令。GVN 執行的時候，`t` 還是兩條路的 phi，`t - b*a` 看不出是 0。等到 SCCP 揭開答案，已經沒有人來善後。最後一列則說明，GVN、InstCombine、ADCE 三個輪流重複三次也沒有用。

### 順序問題的現實解法

真正的 `-O2` 不去尋找完美順序。它把便宜的清理 pass 反覆插在各處。印出管線並挑出本章相關的 pass：

```bash
opt -passes='default<O2>' -print-pipeline-passes -disable-output feed.ll |
  sed 's/<[^<>]*>//g' | tr -d ')' | tr ',(' '\n\n' |
  grep -xE 'ipsccp|sccp|gvn|instcombine|adce|early-cse|simplifycfg' |
  sort | uniq -c
```

```
      1 adce
      2 early-cse
      1 gvn
      8 instcombine
      1 ipsccp
      1 sccp
      8 simplifycfg
```

InstCombine 和 SimplifyCFG 各出現多次，貴一點的 GVN 只有一次。這是靜態列表，迴圈與呼叫圖的巢狀結構可能讓同一項執行多次。[Ch 23](./23-phase-ordering.md) 專門討論順序，[Ch 24](./24-egraph.md) 則介紹一種不必選順序的做法。

想知道某個函式實際上被誰改過，用 `-print-changed=quiet`：

```bash
opt -passes='default<O2>' -print-changed=quiet -disable-output feed.ll 2>&1 |
  grep '^\*\*\*'
```

```
*** IR Dump After InferFunctionAttrsPass on [module] ***
*** IR Dump After SimplifyCFGPass on feed ***
*** IR Dump After EarlyCSEPass on feed ***
*** IR Dump After IPSCCPPass on [module] ***
*** IR Dump After GlobalOptPass on [module] ***
*** IR Dump After InstCombinePass on feed ***
*** IR Dump After LoopRotatePass on loop %for.cond in function feed ***
*** IR Dump After IndVarSimplifyPass on loop %for.cond in function feed ***
*** IR Dump After GVNPass on feed ***
*** IR Dump After PostOrderFunctionAttrsPass on (feed) ***
```

`-O2` 裡，先出手的是管線前段的 IPSCCP（跨函式版的 SCCP）。診斷「為什麼沒最佳化」時，拿掉 `grep` 就能逐步看每次改動後的 IR。

## 什麼時候會失敗？

擋住這些 pass 的原因大致有四類。前三類看得到明確例子：

```llvm
define i32 @shape(i32 %a, i32 %b, i32 %c) {
  %t1 = add i32 %a, %b
  %u = add i32 %t1, %c
  %t2 = add i32 %b, %c
  %v = add i32 %a, %t2
  %r = xor i32 %u, %v
  ret i32 %r
}

define float @fp(float %x) {
  %r = fadd float %x, 0.0
  ret float %r
}

define i1 @multi(i32 %x) {
  %c = icmp sge i32 %x, 10
  call void @use(i1 %c)
  %n = xor i1 %c, true
  ret i1 %n
}
```

執行 `opt -passes=gvn,instcombine` 之後，三個函式的指令數都沒有減少。

**1. 形狀不同。** `(a+b)+c` 與 `a+(b+c)` 相等，GVN 卻看到不同的鍵。解法是先跑 `reassociate`，把加法鏈排成固定順序。`opt -passes=reassociate,gvn,instcombine` 之後，`shape` 變成 `ret i32 0`。又是正規化替別人鋪路。

**2. 語意不允許。** `x + 0.0` 不能化簡成 `x`，因為 `x` 可能是 `-0.0`，而 `-0.0 + 0.0` 是 `+0.0`。用一個小程式確認，左邊是 `z`，右邊是 `z + 0.0f`：

```
-0 0
```

`fail.ll` 裡另有兩個版本。加上 `nsz`（宣告不在乎零的正負號），或把常數改成 `-0.0`，InstCombine 都會化簡成 `ret float %x`。

**3. 還有別人在用。** `canon` 能把比較反過來，`multi` 卻不行，因為 `%c` 還要傳給 `@use`。硬要改就得同時保留兩個比較，並沒有減少工作。許多規則因此要求中間值只有一個使用者。

**4. 缺少事實。** 前面的 `load_blocked` 就是。指標可能重疊、外部函式可能寫記憶體、有號數可能溢位，都屬於這一類。這也是寫程式的人最能幫上忙的一類。

## 對比與取捨

| Pass | 起點 | 擅長 | 做不到 |
|---|---|---|---|
| SCCP | 樂觀 | 常數與不可達路徑互相依賴 | 非常數的相等關係 |
| GVN | 對迴圈悲觀 | 重複計算、重複 load、分支事實 | 相同但繞著迴圈轉的值 |
| NewGVN | 樂觀 | 上一格 | 預設未啟用 |
| DCE | 悲觀 | 便宜、快速的連鎖刪除 | 互相使用的圈 |
| ADCE | 樂觀 | 圈、沒用的分支 | 證明迴圈會停 |
| InstCombine | 局部改寫 | 代數、位元、正規化 | 需要看整個 CFG 的事實 |

既然樂觀比較強，為什麼不全部改成樂觀的？因為樂觀分析要走到不動點才能動手改，實作更複雜，也更花編譯時間。DCE 便宜，才能到處插。

## 踩雷集錦

1. **「最佳化沒發生，多跑幾次就好」**：悲觀的分析重複執行仍然悲觀。上面不含 SCCP 的組合跑了三輪，還是卡在 21 個指令。
2. **「指令變少就是變快」**：這章用指令數觀察 pass 有沒有動作，它不是效能指標。一次 cache miss 或一個除法，抵得過很多個加法。
3. **「GVN 看到一樣的 load 就會合併」**：中間只要有可能改寫該位址的操作就不行，包括看似無關的函式呼叫。
4. **「`x + 0.0` 一定會被刪掉」**：預設浮點語意下不會。`-ffast-math` 會放行，但它同時放棄其他保證，不要為了一個零就全開。
5. **「InstCombine 的輸出應該就是最快的寫法」**：它的目標是統一形式。看到它把你手調的位元技巧改掉時，先看最後的組語再下結論。
6. **「單獨 `opt -passes=X` 沒反應，代表 `-O2` 也不會做」**：很多 pass 依賴前面的 pass 整理過的形式。直接拿 `clang -O0` 的 IR 測試更糟，變數都還在記憶體，而且函式帶有 `optnone`，多數 pass 會跳過它。

## 進階：樂觀的 GVN

兩個一模一樣的計數器：

```llvm
define i32 @twins(i32 %n) {
entry:
  br label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %i2, %loop ]
  %j = phi i32 [ 0, %entry ], [ %j2, %loop ]
  %i2 = add i32 %i, 1
  %j2 = add i32 %j, 1
  %c = icmp slt i32 %i2, %n
  br i1 %c, label %loop, label %done
done:
  %d = sub i32 %i2, %j2
  ret i32 %d
}
```

GVN 編號 `%i` 時，`%i2` 還沒有號碼，只好給每個 phi 各發一個新號碼。之後 `%i2` 和 `%j2` 也就跟著不同。跑 `opt -passes=gvn` 沒有任何改變。

LLVM 另有一個 `newgvn`，先假設所有值都相等，再逐步拆開。`opt -passes=newgvn` 會刪掉 `%j` 與 `%j2`，並把回傳值換成 0。但它在 23.1.8 仍要用 `--enable-newgvn` 才會加入管線。一個理論上更強的 pass 不見得能取代舊的：舊 GVN 累積了 load 消除與 PRE 等功能，新的要在能力、編譯時間、穩定度上都不退步才行。這是真實編譯器裡常見的處境。

## 動手練習

1. 把 `sccp.ll` 的 `%y = add i32 %x, 1` 改成 `add i32 %x, 0`，再跑我們 Ch 5 的 `constprop`（條件照舊）。密集版這次能找到 `x = 1` 嗎？為什麼？
2. 把 `load_blocked` 裡 `@g` 的宣告改成 `declare void @g() memory(none)`，重跑 GVN。再試 `memory(read)`，並解釋兩者為何都有效。
3. 替 `count.sh` 加上你自己的排列。五個 pass 有 120 種順序，寫一個迴圈找出所有能到達 1 個指令的順序。有沒有哪一種不靠 SCCP 也能成功？

<details>
<summary>解答</summary>

練習 1：找得到。`change` 的結果變成 1，和另一條路的 1 合併後仍是 1。密集版缺的只是「忽略走不到的邊」；兩條邊給出同樣的值時，就不需要這個能力。

練習 2：`memory(none)` 表示不讀不寫，`memory(read)` 表示只讀不寫。load 的重用只怕中間有人寫，所以兩者都讓第二個 load 消失，實測也是如此。
`memory(none)` 的版本還會不會留下這個呼叫？會。它可能不返回或丟出例外；要再加上 `nounwind willreturn` 才能刪。

練習 3：我們測到 14 種。其中一種把 `sccp` 排在最後：`simplifycfg` 先把 if/else 換成 `select`，InstCombine 就能在 phi 與 `select` 之間認出 `mode` 不會變。同一個事實可以用不同形式露出來，所以「一定要靠某個 pass」這種話要先試過再說。

</details>

## 本章重點整理

- SCCP 同時解常數與可達性，因為兩者互為前提。
- GVN 比的是值的號碼，不是文字；對記憶體則依賴別名資訊。
- ADCE 先假設全部沒用，才刪得掉互相使用的死圈。
- InstCombine 的一大任務是正規化，替其他 pass 減少要認識的形式。
- 順序會決定結果。診斷時找出第一個沒發生的步驟。

## 自我檢核

- [ ] 不看筆記，畫出「`x` 是常數」與「分支走不到」互為前提的例子，並說明 SCCP 怎麼打破僵局。
- [ ] 同事說「這兩個 load 明明一樣，編譯器好笨」，你會先檢查哪三件事？
- [ ] DCE 和 ADCE 的差別，和上一章的樂觀／悲觀起點有什麼關係？
- [ ] 為什麼把指令改成「看起來沒有比較快」的形式也算最佳化？
- [ ] 舉一個你會不想讓編譯器化簡的浮點運算式。

## 延伸閱讀

### 論文

- **[Constant Propagation with Conditional Branches](https://people.cs.umass.edu/~emery/classes/cmpsci710-spring2003/p181-wegman.pdf)** — Mark Wegman、F. Kenneth Zadeck，ACM TOPLAS 13(2)，1991
  - **核心貢獻**：把四種常數傳播並排比較，最後得到 SCCP。
  - **讀哪裡**：前半逐一介紹四個演算法的部分，每個都附小例子。讀懂本章的六步表格就能讀。
- **[Global Code Motion / Global Value Numbering](https://bernsteinbear.com/assets/img/click-gvn.pdf)** — Cliff Click，PLDI 1995
  - **核心貢獻**：用雜湊表做值編號，再用獨立的一步決定指令該放在哪個區塊。
  - **讀哪裡**：值編號一節對應本章；程式碼移動一節可以留到讀 [Ch 31](./31-sea-of-nodes.md) 時再看，那是同一位作者的設計。

### 官方文件

- **[InstCombine contributor guide](https://llvm.org/docs/InstCombineContributorGuide.html)** — LLVM 文件
  - **讀哪裡**：「Canonicalization and target-independence」與「Multi-use handling」。
  - **學到什麼**：維護者判斷一條改寫規則該不該收的標準。會寫 pass 之後（[Ch 9](./09-first-llvm-pass.md)）再讀「Proofs」與「Tests」。
- **[LLVM's Analysis and Transform Passes](https://llvm.org/docs/Passes.html)** — LLVM 文件
  - **讀哪裡**：當作字典，查 `adce`、`gvn`、`instcombine`、`sccp` 四條。

### 技術文章

- **[LLVM: The middle-end optimization pipeline](https://www.npopov.com/2023/04/07/LLVM-middle-end-pipeline.html)** — Nikita Popov（LLVM 維護者），2023
  - **讀哪裡**：整篇。說明管線分成哪些階段、為什麼 InstCombine 要出現那麼多次。
  - **注意**：寫於 2023 年，細節以你手上版本的 `-print-pipeline-passes` 為準。

四類失敗裡，「缺少事實」最常見，而最常缺的事實是「這兩個指標不會指到同一塊記憶體」。

→ [Ch 7 別名分析：最佳化最常卡住的地方](./07-alias-analysis.md)
