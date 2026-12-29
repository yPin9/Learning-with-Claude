# Ch 40 — MLIR 與 dialect

> **目標**：能讀懂任何一段 MLIR，說得出 operation、region、block、dialect 各是什麼；會用 `mlir-opt` 跑 pass，並親手寫一個載入到 `mlir-opt` 的 C++ 改寫 pass；能解釋「太早降到低階 IR」會丟掉什麼。

> **環境**：LLVM/MLIR 23.1.8（`mlir-opt`、`mlir-translate`、`clang++`，官方 tarball 內含 MLIR 標頭），WSL2 Ubuntu 22.04 / x86-64。先執行 `source ~/advopt/env.sh`。MLIR 的文字語法與 C++ API 沒有跨版本相容承諾，別的版本可能要改語法。

## 為什麼需要這個？

LLVM IR 很成功，但它只有一個抽象層級：大約是「有型別、有無限暫存器的組語」。C 降到這一層還算自然，換成矩陣運算就不一樣了。一個 `C = A × B`，降到 LLVM IR 之後變成三層基本區塊迴圈、一堆 `getelementptr`、`fmul`、`fadd`。

這時想做 tiling（[Ch 12](./12-loop-transformations.md)），編譯器得先反過來推敲：這三個迴圈的邊界是多少？存取有沒有相依？陣列會不會重疊？[Ch 10](./10-loop-canonical-scev.md)、[Ch 11](./11-dependence-analysis.md)、[Ch 7](./07-alias-analysis.md) 花了三章在做這件事。**前端本來就知道答案，是降低抽象層級時丟掉的。**

所以很多語言在 LLVM IR 上面又各自做了一層 IR：Swift 有 SIL、Rust 有 MIR、Julia 有自己的 typed IR，機器學習框架則有各種計算圖。每一家都重寫一次 SSA 資料結構、文字解析器、pass 管理器、驗證器。MLIR（Multi-Level Intermediate Representation）是 Google 團隊在 2019 年公開的回答：**不要再發明一種 IR，改成提供一套蓋 IR 的基礎建設**，讓不同層級的 IR 共存在同一個檔案、同一套工具裡。

它現在是 LLVM 專案的一部分，Flang（Fortran 前端）、許多機器學習編譯器與硬體設計工具都建在上面。

## 先建立直覺

把編譯想成把一份食譜變成機器手臂的動作清單。

- 單層 IR：第一步就把食譜寫成「手臂往右 3 公分、夾緊、往上 5 公分」。之後有人想「把兩道菜的切菜合併」，已經看不出哪些動作是切菜。
- 多層 IR：先寫「切洋蔥、炒洋蔥」，在這一層合併切菜；再降成「拿刀、下刀十次」，在這一層最佳化下刀順序；最後才變成手臂動作。

```
 linalg.matmul              「這是矩陣乘法」     適合：tiling、fusion、換演算法
      |
 scf.for + memref.load      「這是三層迴圈」     適合：迴圈轉換、向量化
      |
 cf.br + llvm.load          「這是跳躍與載入」   適合：GVN、暫存器分配前的清理
      v
 LLVM IR / 機器碼
        資訊只會往下變少，所以每種最佳化要在資訊還在的那一層做
```

這個比喻的限制：真實的 MLIR 不是整份程式一起換層。同一個函式裡可以同時有高階和低階的 operation，一部分先降、一部分後降。

## 讀懂 MLIR：一個迴圈

存成 `first.mlir`。它把陣列每個元素乘 2 再加總：

```mlir
func.func @sum_scaled(%xs: memref<?xf32>, %n: index) -> f32 {
  %c0 = arith.constant 0 : index
  %c1 = arith.constant 1 : index
  %zero = arith.constant 0.0 : f32
  %two = arith.constant 2.0 : f32
  %sum = scf.for %i = %c0 to %n step %c1 iter_args(%acc = %zero) -> (f32) {
    %x = memref.load %xs[%i] : memref<?xf32>
    %y = arith.mulf %x, %two : f32
    %next = arith.addf %acc, %y : f32
    scf.yield %next : f32
  }
  return %sum : f32
}
```

先認四件事：

- `%x` 是 SSA 值，和 LLVM IR 一樣，只被定義一次（[Ch 4](./04-cfg-dominance-ssa.md)）。
- `func.func`、`arith.mulf`、`scf.for` 的點號前面是 **dialect（方言）** 名稱，後面是 operation 名稱。
- `memref<?xf32>` 是「一塊記憶體的參照」型別，`?` 表示長度到執行期才知道。`index` 是用來當索引的整數，寬度由目標平台決定。
- 迴圈是**一個 operation**，不是一群基本區塊。累加值用 `iter_args` 進去、用 `scf.yield` 交給下一圈，最後成為 `scf.for` 的回傳值。

`mlir-opt first.mlir` 不加任何 pass 時會解析、驗證、再印出來，等於語法檢查。

### 剝掉語法糖

上面的寫法是各個 dialect 自訂的漂亮語法。加上 `--mlir-print-op-generic` 可以看到真正的結構：

```bash
mlir-opt first.mlir --mlir-print-op-generic
```

```mlir
"builtin.module"() ({
  "func.func"() <{function_type = (memref<?xf32>, index) -> f32, sym_name = "sum_scaled"}> ({
  ^bb0(%arg0: memref<?xf32>, %arg1: index):
    %0 = "arith.constant"() <{value = 0 : index}> : () -> index
    %1 = "arith.constant"() <{value = 1 : index}> : () -> index
    %2 = "arith.constant"() <{value = 0.000000e+00 : f32}> : () -> f32
    %3 = "arith.constant"() <{value = 2.000000e+00 : f32}> : () -> f32
    %4 = "scf.for"(%0, %arg1, %1, %2) ({
    ^bb0(%arg2: index, %arg3: f32):
      %5 = "memref.load"(%arg0, %arg2) : (memref<?xf32>, index) -> f32
      %6 = "arith.mulf"(%5, %3) <{fastmath = #arith.fastmath<none>}> : (f32, f32) -> f32
      %7 = "arith.addf"(%arg3, %6) <{fastmath = #arith.fastmath<none>}> : (f32, f32) -> f32
      "scf.yield"(%7) : (f32) -> ()
    }) : (index, index, index, f32) -> f32
    "func.return"(%4) : (f32) -> ()
  }) : () -> ()
}) : () -> ()
```

這才是 MLIR 的本體，而且只有一種東西：operation。模組是 operation，函式是 operation，迴圈是 operation，常數也是。

## 底層機制：四個積木

```
operation  "scf.for"
  ├─ operands     (%0, %arg1, %1, %2)      進來的 SSA 值
  ├─ results      %4                       產生的 SSA 值，可以有零到多個
  ├─ attributes   <{...}>                  編譯期就固定的資料（常數值、旗標、函式名）
  └─ regions      ({ ... })                裡面包的程式，可以有零到多個
        └─ block   ^bb0(%arg2, %arg3):     有參數的基本區塊
              └─ operation ...             再往下遞迴
```

**Operation（操作）** 是唯一的節點種類。MLIR 核心不知道 `scf.for` 是迴圈，它看到的只是「一個名字、一些運算元、一個 region」。

**Region（區域）** 是一串 block，掛在某個 operation 底下。巢狀結構就是這樣來的：LLVM IR 的函式是一張平的 CFG，迴圈要靠分析「找出來」；MLIR 的迴圈可以直接是一個帶 region 的 operation，不會走失。region 的意義由擁有它的 operation 決定：`scf.for` 會重複執行它，`func.func` 等人呼叫才執行。

**Block（區塊）** 是一串 operation，最後一個必須是 terminator（終結指令）。LLVM IR 用 phi，MLIR 用 **block argument（區塊參數）**，兩者是同一件事的兩種寫法：跳過去時順便傳值，像呼叫函式一樣。把 `first.mlir` 降成跳躍就看得到：

```bash
mlir-opt first.mlir --convert-scf-to-cf
```

```mlir
    cf.br ^bb1(%c0, %cst : index, f32)
  ^bb1(%0: index, %1: f32):  // 2 preds: ^bb0, ^bb2
    %2 = arith.cmpi slt, %0, %arg1 : index
    cf.cond_br %2, ^bb2, ^bb3
  ^bb2:  // pred: ^bb1
    %3 = memref.load %arg0[%0] : memref<?xf32>
    %4 = arith.mulf %3, %cst_0 : f32
    %5 = arith.addf %1, %4 : f32
    %6 = arith.addi %0, %c1 : index
    cf.br ^bb1(%6, %5 : index, f32)
  ^bb3:  // pred: ^bb1
    return %1 : f32
```

為什麼不沿用 phi？MLIR 的 Rationale 文件給了幾個理由，其中兩個很實際：phi 必須擠在區塊開頭，而且語意上要「同時」賦值，寫 pass 的人常忘記（你會在 [Final Project](./final-project-optimizing-jit.md) 親手處理這個平行複製問題）；另外，函式參數也可以變成入口區塊的參數，少一個特例。

**Dialect（方言）** 是一組 operation、型別、attribute 的命名空間。它不是一個「層級」，只是分組。常用的有：

| dialect | 放什麼 | 抽象層級 |
|---|---|---|
| `linalg` | 矩陣乘法、逐元素運算等結構化運算 | 高 |
| `tensor` | 不可變的張量值，沒有位址 | 高 |
| `scf` | 結構化控制流程：`for`、`if`、`while` | 中 |
| `vector` | 多維虛擬向量，不綁定硬體寬度 | 中 |
| `memref` | 有位址的緩衝區：配置、讀、寫 | 中 |
| `arith` | 整數與浮點算術 | 中低 |
| `cf` | 基本區塊間的跳躍 | 低 |
| `llvm` | 一對一對應 LLVM IR | 最低 |

`mlir-opt --show-dialects` 會列出這個執行檔註冊的 dialect，我們這份 23.1.8 有 50 個。

### 驗證器：每個 operation 自帶規則

故意把整數和浮點數相加：

```mlir
func.func @bad(%x: i32) -> i32 {
  %f = arith.constant 1.0 : f32
  %y = arith.addi %x, %f : i32
  return %y : i32
}
```

```
bad.mlir:3:23: error: use of value '%f' expects different type than prior uses: 'i32' vs 'f32'
  %y = arith.addi %x, %f : i32
                      ^
```

再看 region 的作用域。迴圈裡定義的值，迴圈外不能用：

```mlir
func.func @leak(%n: index) -> index {
  %c0 = arith.constant 0 : index
  %c1 = arith.constant 1 : index
  scf.for %i = %c0 to %n step %c1 {
    %t = arith.addi %i, %c1 : index
  }
  return %t : index
}
```

```
bad2.mlir:7:10: error: use of undeclared SSA value name
  return %t : index
         ^
```

這和 C 的區塊作用域類似，但理由是 SSA 的支配關係：迴圈可能一圈都沒跑，`%t` 就沒有值。要把值帶出來，得走 `iter_args` / `scf.yield`。每個 pass 跑完後，`mlir-opt` 預設會再驗證一次，寫壞 IR 的 pass 會在當場被抓到，而不是三個 pass 之後才爆炸。

## 為什麼要留在高層？一個可量測的例子

`t = a + b; r = t * b`，都是 1024 個元素的陣列。存成 `fuse.mlir`：

```mlir
#id = affine_map<(d0) -> (d0)>
func.func @f(%a: tensor<1024xf32>, %b: tensor<1024xf32>) -> tensor<1024xf32> {
  %e = tensor.empty() : tensor<1024xf32>
  %t = linalg.generic {indexing_maps = [#id, #id, #id], iterator_types = ["parallel"]}
       ins(%a, %b : tensor<1024xf32>, tensor<1024xf32>) outs(%e : tensor<1024xf32>) {
    ^bb0(%x: f32, %y: f32, %o: f32):
      %s = arith.addf %x, %y : f32
      linalg.yield %s : f32
  } -> tensor<1024xf32>
  %r = linalg.generic {indexing_maps = [#id, #id, #id], iterator_types = ["parallel"]}
       ins(%t, %b : tensor<1024xf32>, tensor<1024xf32>) outs(%e : tensor<1024xf32>) {
    ^bb0(%x: f32, %y: f32, %o: f32):
      %m = arith.mulf %x, %y : f32
      linalg.yield %m : f32
  } -> tensor<1024xf32>
  return %r : tensor<1024xf32>
}
```

`linalg.generic` 說的是：「對每個索引，用 `indexing_maps` 取出元素，跑一次 region。」因為它**明說**兩個運算的索引都是 `d0 -> d0`、迭代器都是 `parallel`，融合（fusion）不必做相依性分析：

```bash
mlir-opt fuse.mlir --linalg-fuse-elementwise-ops
```

```mlir
    %1 = linalg.generic {indexing_maps = [#map, #map, #map], iterator_types = ["parallel"]} ins(%arg0, %arg1 : tensor<1024xf32>, tensor<1024xf32>) outs(%0 : tensor<1024xf32>) {
    ^bb0(%in: f32, %in_0: f32, %out: f32):
      %2 = arith.addf %in, %in_0 : f32
      %3 = arith.mulf %2, %in_0 : f32
      linalg.yield %3 : f32
    } -> tensor<1024xf32>
```

兩次走訪變成一次。如果不在這一層做，交給 LLVM 呢？我們把兩個版本都降到 LLVM IR（降法是 [Ch 41](./41-progressive-lowering.md) 的內容），再用 `opt -O3 -mcpu=x86-64-v3` 處理，數向量化迴圈本體的數量：

| 版本 | `opt -O3` 後的 `vector.body` 數 | IR 行數 |
|---|---|---|
| 先在 linalg 層融合 | 1 | 156 |
| 不融合，直接交給 LLVM | 2 | 307 |

LLVM 的 `-O3` 沒有替我們把兩個迴圈合起來。它有 loop fusion pass，但預設管線沒有啟用。高層資訊沒在當層用掉，就不能指望下一層撿回來。

## 跑 pass：canonicalize 與 CSE

存成 `canon.mlir`，裡面塞了各種多餘的東西：

```mlir
func.func @f(%x: i32, %y: i32) -> i32 {
  %c0 = arith.constant 0 : i32
  %c3 = arith.constant 3 : i32
  %c4 = arith.constant 4 : i32
  %c7 = arith.addi %c3, %c4 : i32
  %a = arith.addi %x, %c0 : i32
  %b = arith.muli %a, %y : i32
  %c = arith.muli %x, %y : i32
  %d = arith.addi %b, %c : i32
  %unused = arith.shli %d, %c4 : i32
  %true = arith.constant true
  %r = scf.if %true -> (i32) {
    %e = arith.addi %d, %c7 : i32
    scf.yield %e : i32
  } else {
    scf.yield %x : i32
  }
  return %r : i32
}
```

先單獨跑 `--canonicalize`：

```mlir
    %c7_i32 = arith.constant 7 : i32
    %0 = arith.muli %arg0, %arg1 : i32
    %1 = arith.muli %arg0, %arg1 : i32
    %2 = arith.addi %0, %1 : i32
    %3 = arith.addi %2, %c7_i32 : i32
    return %3 : i32
```

常數折好了、`x + 0` 消掉了、條件恆真的 `scf.if` 被攤平、沒人用的 `shli` 也不見了。但兩個一樣的 `muli` 還在：合併相同運算是 CSE（common subexpression elimination）的工作。加上 `--cse`：

```bash
mlir-opt canon.mlir --canonicalize --cse
```

```mlir
    %c7_i32 = arith.constant 7 : i32
    %0 = arith.muli %arg0, %arg1 : i32
    %1 = arith.addi %0, %0 : i32
    %2 = arith.addi %1, %c7_i32 : i32
    return %2 : i32
```

如果只跑 `--cse`，兩個乘法**不會**合併，因為其中一個的運算元是 `%x + 0`，在 CSE 眼中和 `%x` 是不同的值。這又是 [Ch 23](./23-phase-ordering.md) 的順序問題。

### 通用 pass 怎麼認得沒看過的 operation？

`canonicalize` 沒有寫死 `arith` 的規則，`cse` 也不知道什麼是乘法。它們問 operation 三種問題：

- **fold**：「你的運算元是這些常數，你能直接給我結果嗎？」
- **canonicalization pattern**：「你有沒有要登記的改寫規則？」
- **trait 與 interface**：「你有沒有副作用？你是不是 terminator？」

Trait 是貼在 operation 上的靜態標籤，例如 `Pure` 表示沒有副作用。Interface 是一組可以呼叫的虛擬函式。這是 MLIR 能擴充的關鍵：新 dialect 回答了這些問題，舊 pass 就能處理它。沒回答呢？往下看。

## 定義自己的 dialect

正式專案用 TableGen 加 C++ 定義 dialect。想先摸一下，可以用 **IRDL**（IR Definition Language）：用 MLIR 自己描述 dialect，執行期載入，不必編譯。存成 `toy.irdl.mlir`：

```mlir
irdl.dialect @toy {
  irdl.operation @smooth {
    %t = irdl.base "!builtin.tensor"
    %w = irdl.base "#builtin.integer"
    irdl.attributes { "radius" = %w }
    irdl.operands(in: %t)
    irdl.results(out: %t)
  }
}
```

這段說：有個 dialect 叫 `toy`，裡面有個 operation 叫 `smooth`，吃一個 tensor、吐一個 tensor，還要有整數 attribute `radius`。`toy_ok.mlir`：

```mlir
func.func @f(%a: tensor<8xf32>) -> tensor<8xf32> {
  %b = "toy.smooth"(%a) {radius = 1 : i64} : (tensor<8xf32>) -> tensor<8xf32>
  return %b : tensor<8xf32>
}
```

不載入定義時，`mlir-opt` 會拒絕：

```
toy_ok.mlir:2:20: error: operation being parsed with an unregistered dialect. If this is intended, please use -allow-unregistered-dialect with the MLIR tool used
```

加上 `--irdl-file=toy.irdl.mlir` 就能解析並原樣印出。把 `{radius = 1 : i64}` 整個刪掉，驗證器會抓到：

```
toy_bad2.mlir:2:8: error: 'toy.smooth' op attribute "radius" is expected but not provided
```

現在做個小實驗：連續寫兩個一模一樣的 `toy.smooth`，旁邊放兩個一模一樣的 `arith.mulf`，跑 `--cse`：

```mlir
    %0 = "toy.smooth"(%arg0) {radius = 1 : i64} : (tensor<8xf32>) -> tensor<8xf32>
    %1 = "toy.smooth"(%arg0) {radius = 1 : i64} : (tensor<8xf32>) -> tensor<8xf32>
    %2 = arith.mulf %arg1, %arg1 : f32
    %3 = arith.addf %2, %2 : f32
```

`mulf` 合併了，`smooth` 沒有。我們沒告訴 MLIR `smooth` 沒有副作用，CSE 就假設最壞情況。**保守是正確的預設值**，和 [Ch 7](./07-alias-analysis.md) 的 may-alias 同一個道理。

## 寫一個改寫 pass

MLIR 的轉換大多寫成 **pattern rewrite（模式改寫）**：描述「看到什麼形狀、換成什麼」，由驅動器負責走訪與重複。下面把 `x * 2^k` 換成 `x << k`。存成 `MulToShift.cpp`：

```cpp
#include "mlir/Dialect/Arith/IR/Arith.h"
#include "mlir/Dialect/Func/IR/FuncOps.h"
#include "mlir/IR/Matchers.h"
#include "mlir/IR/PatternMatch.h"
#include "mlir/Pass/Pass.h"
#include "mlir/Tools/Plugins/PassPlugin.h"
#include "mlir/Transforms/GreedyPatternRewriteDriver.h"
using namespace mlir;

struct MulPow2 : OpRewritePattern<arith::MulIOp> {
  using OpRewritePattern::OpRewritePattern;
  LogicalResult matchAndRewrite(arith::MulIOp op, PatternRewriter &rw) const override {
    APInt c;
    if (!matchPattern(op.getRhs(), m_ConstantInt(&c)) || !c.isPowerOf2())
      return rw.notifyMatchFailure(op, "rhs is not a power-of-two constant");
    Value k = arith::ConstantOp::create(rw, op.getLoc(), rw.getIntegerAttr(op.getType(), c.logBase2()));
    rw.replaceOpWithNewOp<arith::ShLIOp>(op, op.getLhs(), k);
    return success();
  }
};

struct MulToShift : PassWrapper<MulToShift, OperationPass<func::FuncOp>> {
  MLIR_DEFINE_EXPLICIT_INTERNAL_INLINE_TYPE_ID(MulToShift)
  StringRef getArgument() const override { return "mul-to-shift"; }
  StringRef getDescription() const override { return "x * 2^k -> x << k"; }
  void runOnOperation() override {
    RewritePatternSet patterns(&getContext());
    patterns.add<MulPow2>(&getContext());
    if (failed(applyPatternsGreedily(getOperation(), std::move(patterns))))
      signalPassFailure();
  }
};

extern "C" LLVM_ATTRIBUTE_WEAK PassPluginLibraryInfo mlirGetPassPluginInfo() {
  return {MLIR_PLUGIN_API_VERSION, "MulToShift", LLVM_VERSION_STRING,
          [] { PassRegistration<MulToShift>(); }};
}
```

幾個要點：

- `matchAndRewrite` 只有兩種合法結局：**什麼都沒改**並回傳 failure，或改完並回傳 success。先改再回 failure 是常見的 bug 來源。
- 所有修改都透過 `rw`（`PatternRewriter`），不要直接動 operation，否則驅動器不知道有東西變了。
- `notifyMatchFailure` 的訊息在除錯輸出裡看得到，值得好好寫。
- 這條規則對環繞整數算術成立。`arith.muli` 若帶 `overflow<nsw>`，換成不帶旗標的 `shli` 仍正確，只是丟掉了資訊（[Ch 8](./08-ub-poison-freeze.md)）。

編成外掛並載入：

```bash
clang++ -std=c++17 -O1 -fPIC -shared -fno-rtti -I$ADVOPT/llvm/include MulToShift.cpp -o MulToShift.so
mlir-opt mul2.mlir --load-pass-plugin=./MulToShift.so \
  --pass-pipeline='builtin.module(func.func(mul-to-shift))'
```

`mul2.mlir` 算 `x * 8 + y * 6`。輸出：

```mlir
module {
  func.func @g(%arg0: i32, %arg1: i32) -> i32 {
    %c6_i32 = arith.constant 6 : i32
    %c3_i32 = arith.constant 3 : i32
    %0 = arith.shli %arg0, %c3_i32 : i32
    %1 = arith.muli %arg1, %c6_i32 : i32
    %2 = arith.addi %0, %1 : i32
    return %2 : i32
  }
}
```

乘 8 變成左移 3，乘 6 不動。沒人用的常數 8 也被驅動器順手清掉。

`--pass-pipeline` 的巢狀寫法對應 IR 的巢狀結構：在 `builtin.module` 裡，對每個 `func.func` 跑這個 pass。巢狀不是裝飾。pass 宣告「我處理 `func.func`」，就不能去看或改別的函式，pass manager 因此可以平行處理多個函式。寫成 `builtin.module(mul-to-shift)` 會得到：

```
<unknown>:0: error: Can't add pass 'MulToShift' restricted to 'func.func' on a PassManager intended to run on 'builtin.module', did you intend to nest?
```

### 驅動器會跑到什麼時候？

`applyPatternsGreedily` 反覆套用規則，直到沒有規則能套。它**不檢查**你的規則會不會收斂。把規則改成「`a + b` 換成 `b + a`」並永遠回傳 success：

```cpp
    rw.modifyOpInPlace(op, [&] { op->setOperands({op.getRhs(), op.getLhs()}); });
    return success();
```

載入後執行 `timeout 60 mlir-opt ...`，60 秒後仍未結束，被 `timeout` 以代碼 124 終止。原因是每次改寫都會把該 operation 放回工作佇列。標頭檔 `GreedyPatternRewriteDriver.h` 裡，外層迭代次數預設上限是 10，但單輪內的改寫次數預設沒有上限（`maxNumRewrites = kNoLimit`）。

貪婪改寫要求每條規則都往「更好」的方向走。交換律沒有方向，所以貪婪驅動器用不了它；這正是 [Ch 25](./25-equality-saturation.md) 的 equality saturation 要解決的事。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 直接產生 LLVM IR | 工具成熟、穩定、文件多 | 高階資訊立刻消失 | 語意接近 C 的語言 |
| 自己設計高階 IR | 完全貼合語言 | 解析、驗證、pass 管理全部自己做 | 語言特性很特別、團隊夠大 |
| MLIR | 多層共存，基礎建設現成 | API 變動快、編譯慢、概念多 | 張量、異質硬體、多種前端共用後端 |
| Python 內的計算圖 | 上手快 | 難以表達控制流程與低階細節 | 研究原型 |

不要因為 MLIR 熱門就用它。如果你的語言只有一層有意義的抽象，多一層 dialect 就是多一份維護成本。

## 踩雷集錦

1. **「MLIR 是機器學習專用的 IR」**：ML 不是 Machine Learning，是 Multi-Level。核心裡沒有任何機器學習概念，Flang 就用它編譯 Fortran。
2. **「MLIR 比 LLVM IR 高階，所以會取代它」**：MLIR 沒有固定的高度，它的 `llvm` dialect 和 LLVM IR 幾乎一對一。產生機器碼時仍然交給 LLVM。
3. **「dialect 由高到低排成一條線」**：dialect 是分組，不是階梯。`arith` 同時出現在高層與低層，`scf` 裡面可以包 `linalg`，也可以包 `llvm`。
4. **「網路上的 MLIR 範例可以照抄」**：語法與 pass 名稱常改。先跑 `mlir-opt --help | grep 關鍵字` 確認你的版本有這個 pass。
5. **「規則正確，pass 就正確」**：每條規則都保持語意，合起來仍可能不停止。寫規則時先回答：什麼量在變小？
6. **「自訂 operation 會自動享受所有最佳化」**：沒宣告沒有副作用，CSE 與死碼刪除都會放過它。反過來，亂貼 `Pure` 會讓有副作用的 operation 被刪掉。

## 進階：再往深一層

**看每個 pass 做了什麼。** 加 `--mlir-print-ir-after-all`：

```bash
mlir-opt mul2.mlir --load-pass-plugin=./MulToShift.so \
  --pass-pipeline='builtin.module(func.func(mul-to-shift,cse))' --mlir-print-ir-after-all
```

```
// -----// IR Dump After MulToShift: mul-to-shift //----- //
func.func @g(%arg0: i32, %arg1: i32) -> i32 {
...
// -----// IR Dump After CSEPass: cse //----- //
func.func @g(%arg0: i32, %arg1: i32) -> i32 {
...
```

它的角色和 LLVM 的 `-print-after-all` 相同，找出「哪個 pass 改壞了」時第一個用它。

**改寫規則也可以是 IR。** 我們的規則寫在 C++ 裡，要重編。MLIR 另有 PDL（Pattern Descriptor Language）dialect，把「比對什麼、換成什麼」表示成 operation；前端語言 PDLL 用 `mlir-pdll` 編譯。再往前一步，連「對哪個迴圈做 tiling、大小多少」都可以寫成 IR，那就是下一章的 transform dialect。

**兩種驅動器不要搞混。** 本章用的是貪婪改寫，目標是「變好」。下一章的 lowering 用 dialect conversion，目標是「合法」：指定哪些 dialect 不准留下，驅動器負責把它們全部換掉，中途型別不一致就暫時插入 `unrealized_conversion_cast`。

## 動手練習

1. 對 `first.mlir` 跑 `--convert-scf-to-cf`，指出哪個區塊參數對應原本的 `%acc`，並畫出 CFG。
2. 在 `MulToShift.cpp` 加第二條規則：`x * 6` 換成 `(x << 2) + (x << 1)`。它一定比較快嗎？用 [Ch 2](./02-reading-compiler-output.md) 的方法看 `llc` 對兩種寫法的輸出。
3. 在 `matchAndRewrite` 裡把 `isPowerOf2()` 檢查拿掉，拿 `x * 6` 去跑，看 `logBase2()` 給你什麼。這就是一個 miscompile。
4. 替 `toy.irdl.mlir` 再加一個有兩個運算元的 operation，寫一個少給運算元的檔案，看錯誤訊息。

## 本章重點整理

- 單一低階 IR 會過早丟掉高階資訊，之後的分析是在把它猜回來。
- MLIR 只有一種節點：operation。它可以有 region，region 裡有 block，block 裡又是 operation。
- Dialect 是命名空間；不同 dialect 可以混在同一個函式裡，逐步降低。
- 通用 pass 靠 fold、pattern、trait、interface 認識 operation；沒宣告就保守處理。
- Pattern rewrite 簡潔好寫，但終止性由你負責。

## 自我檢核

- [ ] 不看筆記，畫出 operation、region、block 的包含關係，並說明 `scf.for` 用了哪些部分
- [ ] 用自己的話解釋：為什麼 linalg 層的融合不需要相依性分析？
- [ ] 如果有人問「MLIR 和 LLVM IR 差在哪」，你能不用「比較高階」四個字回答嗎？
- [ ] 說出一條單獨看正確、放進貪婪驅動器卻會無限執行的規則
- [ ] 想一個你用過的語言或工具，它有沒有值得保留一層高階 IR 的資訊？

## 延伸閱讀

### 論文

- **[MLIR: A Compiler Infrastructure for the End of Moore's Law](https://arxiv.org/abs/2002.11054)** — Lattner 等（arXiv，2020）
  - **讀哪裡**：引言與設計原則的章節，再看 IR 設計的部分；應用案例可挑著看
  - **學到什麼**：為什麼核心只留 operation、region 等少數概念，其餘全部開放擴充
  - **前提知識**：SSA，以及本章的四個積木

### 官方文件

- **[MLIR Language Reference](https://mlir.llvm.org/docs/LangRef/)**
  - **讀哪裡**：Operations、Blocks、Regions 三節；型別清單當字典查
  - **學到什麼**：region 的兩種語意（SSACFG 與 Graph）以及值的作用域規則，本章只談了前者
  - **前提知識**：讀完本章即可
- **[MLIR Rationale](https://mlir.llvm.org/docs/Rationale/Rationale/)**
  - **讀哪裡**：「Block Arguments vs PHI nodes」與「Integer signedness semantics」
  - **學到什麼**：設計者自己寫的「為什麼不」
  - **前提知識**：知道 phi 是什麼（Ch 4）
- **[Pattern Rewriting](https://mlir.llvm.org/docs/PatternRewriter/)**
  - **讀哪裡**：從 Defining Patterns 讀到 Greedy Pattern Rewrite Driver
  - **學到什麼**：`matchAndRewrite` 的完整限制、benefit 與除錯方式
  - **前提知識**：會編譯本章的 `MulToShift.cpp`
- **[Toy 教學 Chapter 2](https://mlir.llvm.org/docs/Tutorials/Toy/Ch-2/)**
  - **讀哪裡**：整章，它用 TableGen 與 C++ 定義 dialect
  - **學到什麼**：正式專案怎麼定義 operation，與本章的 IRDL 對照
  - **前提知識**：C++ 類別與樣板的基本讀法

我們看懂了每一層長什麼樣子。下一章讓一個矩陣乘法從 `linalg` 走到機器碼，每降一層就停下來看它少了什麼。

→ [Ch 41 逐層 lowering：從 linalg 到 LLVM](./41-progressive-lowering.md)
