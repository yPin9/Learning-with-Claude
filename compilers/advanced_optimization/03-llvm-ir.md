# Ch 3 — LLVM IR 讀寫

> **目標**：能逐行讀懂一個函式的 LLVM IR，自己寫一小段並執行，也能用 `opt` 只跑一個 pass，看它改了什麼。

> **環境**：LLVM 23.1.8，x86-64 Linux。先執行 `source ~/advopt/env.sh`（見 [Ch 0](./00-environment-setup.md)）。IR 的文字格式會隨版本改變，舊文章的寫法可能不同。

## 為什麼需要這個？

[Ch 2](./02-reading-compiler-output.md) 看的是起點（C）和終點（組語）。最佳化發生在中間。

早期的編譯器常把「某個語言」和「某顆 CPU」綁在一起。支援 M 種語言和 N 種 CPU，就要寫 M × N 份最佳化。解法是在中間放一種共用的表示：前端只負責翻譯成它，後端只負責從它產生機器碼，最佳化只寫一次。這就是中間表示（intermediate representation，IR）。

那為什麼不直接在 C 上最佳化？C 有太多寫法表達同一件事：`a[i]`、`*(a+i)`、`for`、`while`、`goto`。每個分析都要處理所有寫法。為什麼不在組語上做？組語已經分配好暫存器，型別也沒了，看不出兩個 `rax` 是不是同一個變數。IR 剛好在中間：**寫法統一，資訊還在**。

Chris Lattner 與 Vikram Adve 在 2004 年的論文裡把 LLVM 描述成一套能在編譯、連結、執行各階段分析程式的架構。能做到這點，關鍵是 IR 有完整定義：它可以存成文字、存成二進位檔，也可以在記憶體裡，三種形式等價。

## 先建立直覺

把 LLVM IR 想成**一種有型別、暫存器用不完的組語**：

- 像組語：一行一個動作，用跳躍組成迴圈。
- 不像組語：每個值都有型別；暫存器要多少有多少，用 `%名字` 表示；而且**每個 `%名字` 只能被賦值一次**。

只能賦值一次，讀起來就像數學等式。看到 `%add`，全函式只有一個地方定義它，不必追問「現在是哪一次的 `%add`」。

一份 IR 檔案的結構像一層套一層的盒子：

```
Module（一個 .ll 檔，對應一個 .c）
├── 全域變數      @fmt = private constant ...
├── 函式宣告      declare i32 @printf(ptr, ...)
└── Function      define i32 @clamp(i32 %x) { ... }
    ├── Basic block  entry:
    │   ├── Instruction   %neg = icmp slt i32 %x, 0
    │   └── Terminator    br i1 %neg, label %done, label %check
    ├── Basic block  check:
    └── Basic block  done:
```

- **Module**（模組）：一個編譯單位。
- **Function**（函式）：`@` 開頭的是全域名稱，`%` 開頭的是函式內的區域名稱。
- **Basic block**（基本區塊）：只能從第一行進、從最後一行出的一段指令。
- **Terminator**（終結指令）：每個區塊的最後一行，決定接下來去哪，例如 `br` 與 `ret`。每個區塊都必須恰好有一個，放在最後。

## 自己寫一段 IR

先寫再讀，印象比較深。下面把數字限制在 0 到 255 之間，存成 `hand.ll`：

```llvm
; hand.ll：自己寫的 IR
@fmt = private constant [14 x i8] c"clamp(%d)=%d\0A\00"

declare i32 @printf(ptr, ...)

define i32 @clamp(i32 %x) {
entry:
  %neg = icmp slt i32 %x, 0
  br i1 %neg, label %done, label %check

check:
  %big = icmp sgt i32 %x, 255
  %hi = select i1 %big, i32 255, i32 %x
  br label %done

done:
  %r = phi i32 [ 0, %entry ], [ %hi, %check ]
  ret i32 %r
}

define i32 @main() {
  %a = call i32 @clamp(i32 -5)
  %1 = call i32 (ptr, ...) @printf(ptr @fmt, i32 -5, i32 %a)
  %b = call i32 @clamp(i32 300)
  %2 = call i32 (ptr, ...) @printf(ptr @fmt, i32 300, i32 %b)
  ret i32 0
}
```

`lli` 可以直接執行 IR：

```console
$ opt -passes=verify -disable-output hand.ll && lli hand.ll
clamp(-5)=0
clamp(300)=255
```

逐項解釋：

| 寫法 | 意思 |
|---|---|
| `i32`、`i8`、`i1` | 32、8、1 位元的整數。`i1` 就是布林值 |
| `ptr` | 指標，不記錄指向什麼型別 |
| `[14 x i8]` | 14 個 `i8` 的陣列。字串 12 個字元，加上換行 `\0A` 與結尾 `\00` |
| `icmp slt i32 %x, 0` | 整數比較，signed less than，結果是 `i1` |
| `br i1 %neg, label %done, label %check` | 真就去 `done`，假就去 `check` |
| `select i1 %big, i32 255, i32 %x` | 條件成立取 255，否則取 `%x`，如同 C 的 `?:` |
| `phi` | 依「從哪個區塊來」選值，下面詳述 |

IR 的整數**沒有分有號、無號**，兩者都是 `i32`。差別在指令：`slt` 是有號比較，`ult` 是無號比較；`sdiv` 和 `udiv` 也是一對。

### 故意寫錯

verifier（驗證器）是你學 IR 最好的老師。試三種錯誤：

```console
$ sed 's/ret i32 %r/ret i32 %hi/' hand.ll > bad1.ll; opt -passes=verify -disable-output bad1.ll
Instruction does not dominate all uses!
  %hi = select i1 %big, i32 255, i32 %x
  ret i32 %hi
opt: bad1.ll: error: input module is broken!

$ sed 's/, \[ %hi, %check \]//' hand.ll > bad2.ll; opt -passes=verify -disable-output bad2.ll
PHINode should have one entry for each predecessor of its parent basic block!
  %r = phi i32 [ 0, %entry ]
opt: bad2.ll: error: input module is broken!

$ sed 's/%hi = select/%big = select/' hand.ll > bad3.ll; opt -passes=verify -disable-output bad3.ll
opt: bad3.ll:13:3: error: multiple definition of local value named 'big'
...
```

- 第一個：從 `entry` 直接到 `done` 時，`%hi` 根本沒算過。「dominate」（支配）是下一章的主角，意思是「一定先經過」。
- 第二個：`done` 有兩個來源，`phi` 就必須交代兩個值。
- 第三個：同一個名字定義兩次，違反「只能賦值一次」。

## 從 C 產生 IR

```c
/* max.c */
int larger(int a, int b) {
    int r;
    if (a > b)
        r = a * 2;
    else
        r = b + 7;
    return r;
}
```

```console
$ clang -O0 -Xclang -disable-O0-optnone -fno-discard-value-names -S -emit-llvm -o max.ll max.c
```

`-S -emit-llvm` 表示輸出文字格式的 IR。`-fno-discard-value-names` 保留 `%a`、`%if.then` 這些好讀的名字，否則會變成 `%0`、`%1`。`-Xclang -disable-O0-optnone` 的作用等一下說明。

```llvm
define dso_local i32 @larger(i32 noundef %a, i32 noundef %b) #0 {
entry:
  %a.addr = alloca i32, align 4
  %b.addr = alloca i32, align 4
  %r = alloca i32, align 4
  store i32 %a, ptr %a.addr, align 4
  store i32 %b, ptr %b.addr, align 4
  %0 = load i32, ptr %a.addr, align 4
  %1 = load i32, ptr %b.addr, align 4
  %cmp = icmp sgt i32 %0, %1
  br i1 %cmp, label %if.then, label %if.else

if.then:                                          ; preds = %entry
  %2 = load i32, ptr %a.addr, align 4
  %mul = mul nsw i32 %2, 2
  store i32 %mul, ptr %r, align 4
  br label %if.end

if.else:                                          ; preds = %entry
  %3 = load i32, ptr %b.addr, align 4
  %add = add nsw i32 %3, 7
  store i32 %add, ptr %r, align 4
  br label %if.end

if.end:                                           ; preds = %if.else, %if.then
  %4 = load i32, ptr %r, align 4
  ret i32 %4
}
```

`alloca` 在堆疊上配置一格空間，回傳它的位址。前端遇到區域變數一律這樣處理：配置、寫入、要用時再讀。這解釋了 Ch 2 裡 `-O0` 組語為什麼一直讀寫堆疊。

前端為什麼這麼偷懶？`r` 在兩個分支被賦了不同值，但 `%名字` 只能賦值一次。前端把 `r` 放進記憶體就避開了這個限制，因為**記憶體可以重複寫**。把它變好看是最佳化器的工作。

幾個修飾詞先知道意思即可：`dso_local` 是連結屬性，`noundef` 表示這個參數不會是未定義的值，`#0` 指向檔案尾端的一組函式屬性，`; preds =` 是工具加的註解，列出前驅區塊。

## 底層機制：mem2reg 與 phi

`mem2reg`（memory to register）負責把這些堆疊變數變回暫存器：

```console
$ opt -S -passes=mem2reg max.ll
```

```llvm
define dso_local i32 @larger(i32 noundef %a, i32 noundef %b) #0 {
entry:
  %cmp = icmp sgt i32 %a, %b
  br i1 %cmp, label %if.then, label %if.else

if.then:                                          ; preds = %entry
  %mul = mul nsw i32 %a, 2
  br label %if.end

if.else:                                          ; preds = %entry
  %add = add nsw i32 %b, 7
  br label %if.end

if.end:                                           ; preds = %if.else, %if.then
  %r.0 = phi i32 [ %mul, %if.then ], [ %add, %if.else ]
  ret i32 %r.0
}
```

`alloca`、`load`、`store` 全部不見了。取而代之的是 `phi`：

```
        if.then:  %mul = ...          if.else:  %add = ...
                    \                    /
              從這條邊來，取 %mul   從這條邊來，取 %add
                      \                /
                 if.end:  %r.0 = phi [%mul, %if.then], [%add, %if.else]
```

**phi 不是一次函式呼叫，也不讀取兩個值再挑一個。** 把它想成掛在**邊**上的賦值：控制流沿著 `if.then → if.end` 走過來時，順便做了 `%r.0 = %mul`。CPU 沒有 phi 指令，後端最後會把它變成 `mov`，或讓兩邊用同一個暫存器，連 `mov` 都省掉。

由此得到兩條格式規則：phi 必須放在區塊的最前面；每個前驅恰好對應一項。

### 迴圈裡的 phi

Ch 2 的 `sum` 經過相同處理之後：

```llvm
for.cond:                                         ; preds = %for.inc, %entry
  %s.0 = phi i32 [ 0, %entry ], [ %add, %for.inc ]
  %i.0 = phi i32 [ 0, %entry ], [ %inc, %for.inc ]
  %cmp = icmp slt i32 %i.0, %n
  br i1 %cmp, label %for.body, label %for.end

for.body:                                         ; preds = %for.cond
  %idxprom = sext i32 %i.0 to i64
  %arrayidx = getelementptr inbounds i32, ptr %a, i64 %idxprom
  %0 = load i32, ptr %arrayidx, align 4
  %add = add nsw i32 %s.0, %0
  br label %for.inc

for.inc:                                          ; preds = %for.body
  %inc = add nsw i32 %i.0, 1
  br label %for.cond, !llvm.loop !5
```

第一行讀作：「從 `entry` 第一次進來時 `s` 是 0；從 `for.inc` 繞回來時 `s` 是上一圈算出的 `%add`」。

這裡 `%s.0` 用到 `%add`，`%add` 又用到 `%s.0`，看起來互相定義。它們不矛盾，因為 phi 取的是**上一圈**的值。在 IR 裡看到這種環，就代表找到了一個跨圈攜帶的變數。Part 2 會一直用到這個觀察。

`sext`（sign extend）把 32 位元的 `i` 擴充成 64 位元，因為位址是 64 位元。

### phi 還是 select？

再多跑一個 `simplifycfg`，分支就消失了：

```console
$ opt -S -passes='mem2reg,simplifycfg' max.ll
```

```llvm
  %cmp = icmp sgt i32 %a, %b
  %mul = mul nsw i32 %a, 2
  %add = add nsw i32 %b, 7
  %r.0 = select i1 %cmp, i32 %mul, i32 %add
  ret i32 %r.0
```

`select` 把兩邊**都先算好**再選一個。兩邊都很便宜時，這比可能預測錯誤的分支好。但有些東西不能提前算，例如除法：除數是 0 時會觸發例外。我們拿一個 `if (c) return a / b; else return 0;` 的 IR 跑 `simplifycfg`，它保留了分支：

```llvm
entry:
  br i1 %c, label %yes, label %end

yes:                                              ; preds = %entry
  %q = sdiv i32 %a, %b
  br label %end

end:                                              ; preds = %entry, %yes
  %r = phi i32 [ %q, %yes ], [ 0, %entry ]
```

## 指標與 GEP

`getelementptr`（簡稱 GEP）是最多人誤解的指令。先記住一句話：**GEP 只算位址，從不讀寫記憶體。** 它等於 C 的 `&p[i].field`。

```c
/* gep.c */
struct Node { int id; char tag; long vals[4]; };

long pick(struct Node *p, long i) { return p[i].vals[2]; }
```

用同樣的旗標產生 IR 再跑 `mem2reg`：

```llvm
%struct.Node = type { i32, i8, [4 x i64] }

  %arrayidx = getelementptr inbounds %struct.Node, ptr %p, i64 %i
  %vals = getelementptr inbounds nuw %struct.Node, ptr %arrayidx, i32 0, i32 2
  %arrayidx1 = getelementptr inbounds [4 x i64], ptr %vals, i64 0, i64 2
  %0 = load i64, ptr %arrayidx1, align 8
```

第一個引數是「用什麼型別來解釋這塊記憶體」，後面是一層層的索引：

```
getelementptr %struct.Node, ptr %arrayidx, i32 0, i32 2
              |                            |      '-- 結構的第 2 個欄位（從 0 數）：vals
              |                            '--------- 移動 0 個 Node：留在原地
              '-------------------------------------- 一個 Node 佔 40 bytes
```

**第一個索引永遠是「以整個型別為單位移動指標」**，像 `p + 0`。後面的索引才進到型別裡面。常見的困惑「為什麼開頭要多一個 0」，答案就在這裡。

`struct Node` 佔 40 bytes：`id` 4、`tag` 1、對齊用的填充 3、`vals` 32。`-O1` 之後，IR 會改用位移表示：

```llvm
  %arrayidx = getelementptr inbounds [40 x i8], ptr %p, i64 %i
  %arrayidx1 = getelementptr inbounds nuw i8, ptr %arrayidx, i64 24
```

24 是 `vals` 的起點 8，加上兩個 `long` 的 16。結構的名字消失了，因為對最佳化來說位移就夠了。這也證明 GEP 裡的型別只是計算工具，不是記憶體真正的型別。

**Opaque pointer**：舊版 IR 的指標帶有型別，像 `i32*`。那個型別對語意沒有作用，卻迫使前端產生大量 `bitcast` 轉型指令。LLVM 後來統一改用不透明的 `ptr`，讀寫的型別寫在 `load i64` 這種指令上。看到 `i32*`、`bitcast` 滿天飛的教學，就知道它是舊版。LLVM 23 的 `opt` 仍讀得懂 `i32*`，但會直接轉成 `ptr`。

## nsw 與它的朋友

剛才的加法都寫成 `add nsw`。`nsw` 是 no signed wrap，意思是前端向最佳化器**保證**「這個有號加法不會溢位」。C 的有號溢位是未定義行為，所以 clang 敢加上它；無號數可以繞回，就沒有：

```llvm
  %2 = add nsw i32 %0, 1        ; int      a + 1
  %2 = add i32 %0, 1            ; unsigned a + 1
```

這個標記能換到什麼？手寫兩個只差 `nsw` 的函式：

```llvm
define i1 @with_nsw(i32 %x) {
  %y = add nsw i32 %x, 1
  %c = icmp sgt i32 %y, %x
  ret i1 %c
}
; @without_nsw 相同，只是沒有 nsw
```

跑 `opt -S -passes=instcombine`：

```llvm
define i1 @with_nsw(i32 %x) {
  ret i1 true
}

define i1 @without_nsw(i32 %x) {
  %c = icmp ne i32 %x, 2147483647
  ret i1 %c
}
```

有 `nsw`，`x + 1 > x` 永遠成立。沒有的話，要排除最大值 2147483647（2³¹ − 1）的情況。Ch 1 的 `grows(INT_MAX)` 印出 1，原因就在這一個標記。

| 旗標 | 出現在 | 保證 |
|---|---|---|
| `nsw` / `nuw` | `add`、`sub`、`mul`、`shl` | 有號／無號運算不繞回 |
| `inbounds` | GEP | 位址沒有離開原本的物件 |
| `exact` | `sdiv`、`lshr` 等 | 除得盡，沒有餘數 |

保證被違反時會怎樣？結果變成一種叫 poison 的特殊值。[Ch 8](./08-ub-poison-freeze.md) 會完整說明，現在先記得它們是承諾，不是檢查。

## opt：只跑你要的 pass

| 想做的事 | 指令 |
|---|---|
| 跑一個 pass | `opt -S -passes=mem2reg a.ll` |
| 依序跑多個 | `opt -S -passes='mem2reg,instcombine' a.ll` |
| 跑整條 O2 | `opt -S -passes='default<O2>' a.ll` |
| 每個有改動的 pass 都印出來 | `opt -passes='default<O2>' -print-changed=quiet -disable-output a.ll` |
| 只檢查格式 | `opt -passes=verify -disable-output a.ll` |
| 列出所有 pass | `opt --print-passes` |

`-S` 輸出文字格式，不加會得到二進位的 bitcode。

Pass 分層級，層級要對：module 包含 function，function 包含 loop。`opt` 會幫你補上外層，但**同一層不能混放**：

```console
$ opt -disable-output -passes='mem2reg,inline' sum.ll
opt: unknown function pass 'inline'
```

`mem2reg` 是 function pass，所以整串被當成 function 層級，而 `inline` 不屬於這一層。明確寫出層級就沒有歧義：`-passes='function(mem2reg),inline'`。

### optnone 陷阱

幾乎每個初學者都會遇到這件事。用普通的 `-O0` 產生 IR，再跑 `mem2reg`：

```console
$ clang -O0 -S -emit-llvm -o max0.ll max.c
$ opt -S -passes=mem2reg max0.ll       # 函式本體一模一樣，也沒有錯誤訊息
```

打開除錯輸出，它才承認自己什麼都沒做：

```console
$ opt -disable-output -debug-pass-manager -passes=mem2reg max0.ll
...
Skipping pass PromotePass on larger due to optnone attribute
```

`-O0` 會替每個函式加上 `optnone` 屬性，要求所有最佳化跳過它。`-Xclang -disable-O0-optnone` 叫 clang 不要加，本課之後產生 IR 都會帶上它。

## 對比與取捨

| 產生 IR 的方式 | 得到什麼 | 適合 |
|---|---|---|
| `clang -O0` | 有 `optnone`，pass 不會動它 | 幾乎不適合拿來做實驗 |
| `clang -O0 -Xclang -disable-O0-optnone` | 最原始的 IR，可以被最佳化 | **逐個 pass 觀察**，本課預設 |
| `clang -O1 -Xclang -disable-llvm-passes` | 同樣未最佳化，但帶有 `!tbaa`、lifetime 等資訊 | 之後要跑完整 O2 管線時 |
| `clang -O2` | 最佳化後的結果 | 看最終樣子 |

第三種多出來的資訊會影響別名分析，結果更接近真實的 `-O2`。代價是 IR 比較吵，不適合初學。

## 踩雷集錦

1. **「pass 沒改變任何東西，表示程式已經最好了」**：先確認沒有 `optnone`。用 `-debug-pass-manager` 看它有沒有被跳過。
2. **「GEP 會存取記憶體」**：不會。它只做位址加法，真正的存取是後面的 `load` 或 `store`。
3. **「phi 會執行兩邊的運算」**：會兩邊都算的是 `select`。phi 只取實際走過來那條邊的值。
4. **「`nsw` 會檢查溢位」**：相反，它是告訴最佳化器「不用擔心溢位」。真的溢位時不會有任何通知。
5. **複製網路上的 `opt -mem2reg`**：舊語法已移除，會得到 ``The `opt -passname` syntax for the new pass manager is not supported``。改用 `-passes=mem2reg`。

## 進階：再往深一層

**看著一個函式被逐步改寫。** 對 `max.ll` 跑整條 O2，只列出有改動的 pass：

```console
$ opt -disable-output -passes='default<O2>' -print-changed=quiet max.ll 2>&1 | grep '^\*\*\*'
*** IR Dump After SROAPass on larger ***
*** IR Dump After GlobalOptPass on [module] ***
*** IR Dump After InstCombinePass on larger ***
*** IR Dump After SimplifyCFGPass on larger ***
*** IR Dump After PostOrderFunctionAttrsPass on (larger) ***
```

一百多個 pass，只有五個真的改了東西。注意第一個不是 `mem2reg` 而是 `SROA`（scalar replacement of aggregates）。它是加強版：先把結構和陣列拆成一個個純量，再用相同的方法升到暫存器。拿掉 `grep` 就能看到每一步的完整 IR。這是研究「到底是哪個 pass 做的」最有效的方法。

**哪些變數升不上去？** `mem2reg` 只處理位址沒有外流、只被整個讀寫的 `alloca`。把 `&y` 傳給別的函式，`y` 就得留在記憶體，因為對方可能透過指標修改它。所以在熱迴圈裡取區域變數的位址，有時會讓整串最佳化失效。

## 動手練習

1. 寫一個 IR 函式 `@abs(i32 %x)`，用 `br` 加 `phi` 完成，再寫 `main` 印出結果。跑 `simplifycfg` 看它變成什麼。
2. 從 `max.ll` 刪掉 `if.then` 最後的 `br label %if.end`，讀 `opt` 的錯誤訊息。它抱怨的位置是哪一行？為什麼不是你刪掉的那一行？
3. 寫一個 C 函式，區域變數的位址傳給外部函式，確認 `mem2reg` 之後 `alloca` 還在。

<details>
<summary>練習 1 參考解答</summary>

```llvm
@fmt = private constant [4 x i8] c"%d\0A\00"
declare i32 @printf(ptr, ...)

define i32 @abs(i32 %x) {
entry:
  %neg = icmp slt i32 %x, 0
  br i1 %neg, label %flip, label %done
flip:
  %m = sub i32 0, %x
  br label %done
done:
  %r = phi i32 [ %x, %entry ], [ %m, %flip ]
  ret i32 %r
}

define i32 @main() {
  %a = call i32 @abs(i32 -7)
  %1 = call i32 (ptr, ...) @printf(ptr @fmt, i32 %a)
  ret i32 0
}
```

`lli` 印出 7。這裡的 `sub` 故意不加 `nsw`，因為 `%x` 是最小的 `i32` 時，`0 - x` 會溢位。加上 `nsw` 就是向最佳化器承諾這種輸入不會出現。

</details>

## 本章重點整理

- IR 是有型別、暫存器無限、每個名字只賦值一次的組語；結構是 module、function、basic block、instruction。
- 前端把變數放進 `alloca`，`mem2reg`／`SROA` 再升成暫存器，並在匯合處放 phi。
- GEP 只算位址；`nsw`、`inbounds` 是對最佳化器的承諾。
- 做實驗要避開 `optnone`。

## 自我檢核

- [ ] 不看筆記，畫出一個 `for` 迴圈的四個 basic block，標出 phi 放在哪一塊、每一項的來源
- [ ] 有人問「GEP 開頭那個 0 是做什麼的」，你會怎麼解釋？
- [ ] 說明 phi 與 select 的差別，並舉一個不能把 phi 換成 select 的例子
- [ ] `opt` 跑完毫無變化，你會檢查哪些事？

## 延伸閱讀

### 論文

- **[LLVM: A Compilation Framework for Lifelong Program Analysis & Transformation](https://llvm.org/pubs/2004-01-30-CGO-LLVM.html)** — Lattner、Adve，CGO（2004）
  - **讀哪裡**：前言，以及介紹程式表示法的第 2 節
  - **學到什麼**：為什麼 IR 要有型別、為什麼把記憶體和暫存器分開
  - **前提知識**：本章。論文裡的指標還帶型別，語法和現在不同

### 官方文件

- **[LLVM Language Reference](https://llvm.org/docs/LangRef.html)**
  - **讀哪裡**：查 `phi`、`getelementptr`、`add` 各自的小節，不要從頭讀
  - **學到什麼**：每條指令的精確語意，有爭議時以它為準
  - **前提知識**：本章的 IR 語法
- **[The Often Misunderstood GEP Instruction](https://llvm.org/docs/GetElementPtr.html)**
  - **讀哪裡**：「What is the first index of the GEP instruction?」到「What is dereferenced by GEP?」
  - **學到什麼**：GEP 的各種疑難雜症
  - **前提知識**：本章的 GEP 一節
- **[Opaque Pointers](https://llvm.org/docs/OpaquePointers.html)**
  - **讀哪裡**：開頭說明動機的部分
  - **學到什麼**：為什麼拿掉指標型別，以及讀舊教材時怎麼換算
  - **前提知識**：看過 `load`、`store`

### 部落格

- **[A Gentle Introduction to LLVM IR](https://mcyoung.xyz/2023/08/01/llvm-ir/)** — mcyoung（2023）
  - **讀哪裡**：整篇，篇幅較長，可分次讀
  - **學到什麼**：更多指令的實例，適合當本章的第二次複習
  - **前提知識**：會 C，看過組語

我們看到 `mem2reg` 神奇地在正確的地方放了 phi。它怎麼知道該放哪裡？

→ [Ch 4 CFG、支配關係與 SSA](./04-cfg-dominance-ssa.md)
