# Ch 41 — 逐層 lowering：從 linalg 到 LLVM

> **目標**：親手把一個 `linalg.matmul` 逐層降到機器碼並執行；每一層都能指出「少了什麼資訊、多了什麼細節」；會用 transform dialect 寫排程腳本，並解釋為什麼 tiling 與向量化要做在 bufferization 之前。

> **環境**：LLVM/MLIR 23.1.8，WSL2 Ubuntu 22.04、Ryzen 7 5700G（AVX2 + FMA）。先執行 `source ~/advopt/env.sh`。本章的 pass 名稱、選項與輸出都以 23.1.8 實跑為準；這些名稱改動頻繁，舊教學的命令多半不能直接用。

## 為什麼需要這個？

[Ch 40](./40-mlir-dialects.md) 說資訊只會越降越少，所以每種最佳化要在資訊還在的時候做。這句話留下一個實務問題：**到底哪一層做什麼、按什麼順序降？**

傳統做法是「一次降到底」：前端看到矩陣乘法，直接吐出迴圈。之後要快，就得靠迴圈分析把結構還原。另一個極端是「一次換成函式庫呼叫」：看到矩陣乘法就呼叫 BLAS。這很快，但只要運算不在函式庫清單上，或想把前後運算融合進來，就沒轍了。

**Progressive lowering（逐層降低）** 走中間：每次只降一小步，每一步之後 IR 都合法、都能印出來檢查，也都可以停下來做最佳化。

## 先建立直覺

```
          linalg.matmul on tensor          「值」的世界：沒有位址，沒有別名
                 |
   (排程) tiling -> vectorize -> hoist      趁還是「值」的時候重排
                 |
           bufferization                    分水嶺：值變成記憶體
                 |
      scf.for + vector.* on memref          「記憶體」的世界：有位址、有讀寫順序
                 |
        cf + llvm dialect                   結構化迴圈消失，剩跳躍
                 |
   mlir-translate -> LLVM IR -> 機器碼
```

整條路最重要的一條線是 **bufferization**。線以上，資料是 tensor，也就是像整數一樣的不可變值：你不能「改」一個 tensor，只能算出新的。線以下，資料是 memref，也就是有位址的緩衝區。線以上不會有別名問題，因為根本沒有位址。

> 如果你對 tiling、暫存器分塊或別名還不熟，先回看 [Ch 12 Interchange、tiling、fusion](./12-loop-transformations.md)、[Ch 15 迴圈向量化與 VPlan](./15-loop-vectorization-vplan.md) 與 [Ch 7 別名分析](./07-alias-analysis.md)。

## 起點：tensor 上的矩陣乘法

存成 `matmul.mlir`：

```mlir
func.func @matmul(%A: tensor<256x256xf32> {bufferization.writable = false},
                  %B: tensor<256x256xf32> {bufferization.writable = false},
                  %C: tensor<256x256xf32> {bufferization.writable = true})
    -> tensor<256x256xf32> attributes {llvm.emit_c_interface} {
  %r = linalg.matmul ins(%A, %B : tensor<256x256xf32>, tensor<256x256xf32>)
                     outs(%C : tensor<256x256xf32>) -> tensor<256x256xf32>
  return %r : tensor<256x256xf32>
}
```

`linalg.matmul` 的語意是 `r = C + A × B`。`outs(%C)` 是「初始值」，不是「輸出位址」，因為 tensor 沒有位址。`bufferization.writable` 是我們給下一步的提示：A、B 不能覆寫，C 可以。

我們先走最短的路到底，得到一個會動的基準；再回頭走快的路。

## 路線一：最短路徑

### 第 1 步：bufferization，值變成記憶體

```bash
mlir-opt matmul.mlir \
  --one-shot-bufferize='bufferize-function-boundaries function-boundary-type-conversion=identity-layout-map' \
  --canonicalize --drop-equivalent-buffer-results=modify-public-functions -o s1.mlir
```

```mlir
module {
  func.func @matmul(%arg0: memref<256x256xf32>, %arg1: memref<256x256xf32>, %arg2: memref<256x256xf32>) attributes {llvm.emit_c_interface} {
    linalg.matmul ins(%arg0, %arg1 : memref<256x256xf32>, memref<256x256xf32>) outs(%arg2 : memref<256x256xf32>)
    return
  }
}
```

`outs(%arg2)` 現在真的是輸出位址，結果直接寫進 C。這個「就地更新」不是理所當然的。把 `%C` 的提示改成 `bufferization.writable = false` 再跑一次：

```mlir
    %alloc = memref.alloc() {alignment = 64 : i64} : memref<256x256xf32>
    memref.copy %arg2, %alloc : memref<256x256xf32> to memref<256x256xf32>
    linalg.matmul ins(%arg0, %arg1 : memref<256x256xf32>, memref<256x256xf32>) outs(%alloc : memref<256x256xf32>)
    return %alloc : memref<256x256xf32>
```

多了一次配置和一次複製。Bufferization 的核心就是這個判斷：**這個值之後還有人要讀舊內容嗎？** 有，就得複製；沒有，就能就地寫。One-Shot Bufferize 沿著 SSA 的 use-def 鏈做這個分析，所以它需要還是 tensor 的 IR。

### 第 2 步：具名運算變成迴圈

```bash
mlir-opt s1.mlir --convert-linalg-to-loops -o s2.mlir
```

```mlir
    scf.for %arg3 = %c0 to %c256 step %c1 {
      scf.for %arg4 = %c0 to %c256 step %c1 {
        scf.for %arg5 = %c0 to %c256 step %c1 {
          %0 = memref.load %arg0[%arg3, %arg5] : memref<256x256xf32>
          %1 = memref.load %arg1[%arg5, %arg4] : memref<256x256xf32>
          %2 = memref.load %arg2[%arg3, %arg4] : memref<256x256xf32>
          %3 = arith.mulf %0, %1 : f32
          %4 = arith.addf %2, %3 : f32
          memref.store %4, %arg2[%arg3, %arg4] : memref<256x256xf32>
        }
      }
    }
```

失去的資訊：「這是矩陣乘法」。留下的：迴圈仍是結構化的 `scf.for`，陣列仍有二維形狀與索引。

### 第 3 步：迴圈變成跳躍，memref 變成指標

`scf.for` 先降到 `cf`（區塊與跳躍），其餘 dialect 再各自降到 `llvm` dialect。一個 dialect 一個 pass，順序有講究：

```bash
mlir-opt s2.mlir --convert-scf-to-cf --expand-strided-metadata --lower-affine \
  --finalize-memref-to-llvm --convert-arith-to-llvm --convert-cf-to-llvm \
  --convert-func-to-llvm --reconcile-unrealized-casts -o s3.mlir
mlir-translate --mlir-to-llvmir s3.mlir -o naive.ll
```

最內層變成真正的 LLVM IR：

```llvm
define void @matmul(ptr %0, ptr %1, i64 %2, i64 %3, i64 %4, i64 %5, i64 %6, ptr %7, ...) {
...
54:                                               ; preds = %51
  %55 = extractvalue { ptr, ptr, i64, [2 x i64], [2 x i64] } %42, 1
  %56 = mul nuw nsw i64 %44, 256
  %57 = add nuw nsw i64 %56, %52
  %58 = getelementptr inbounds nuw float, ptr %55, i64 %57
  %59 = load float, ptr %58, align 4
...
```

二維索引沒了，換成 `i * 256 + k` 的算術。一行 `linalg.matmul` 變成 118 行 LLVM IR。

## 底層機制：memref 在記憶體裡長什麼樣？

`memref<256x256xf32>` 到了 LLVM 層是一個結構，稱為 **memref descriptor**：

```
{ ptr, ptr, i64, [2 x i64], [2 x i64] }
   |    |    |       |          └ strides：每一維走一步要跳幾個元素   {256, 1}
   |    |    |       └ sizes：每一維的長度                            {256, 256}
   |    |    └ offset：第一個元素離 aligned 多遠                       0
   |    └ aligned：實際用來存取的指標
   └ allocated：malloc 回傳的原始指標，只有 free 時用得到

元素 (i, j) 的位址 = aligned + offset + i * strides[0] + j * strides[1]
```

有兩個指標，是因為對齊配置時 `aligned` 可能往後挪，但 `free` 必須拿到原始指標。有 stride，才能把「大矩陣裡的一小塊」表示成另一個 memref，不必複製資料；tiling 靠的就是它。

所以 `@matmul` 有 21 個參數：三個 descriptor，每個攤平成 7 個欄位。從 C 呼叫太痛苦，我們在函式上標了 `llvm.emit_c_interface`，MLIR 會多產生一個 `_mlir_ciface_matmul`，直接收 descriptor 指標。`main.c`：

```c
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#define N 256
typedef struct { float *allocated, *aligned; int64_t offset, sizes[2], strides[2]; } MemRef2D;
void _mlir_ciface_matmul(MemRef2D *A, MemRef2D *B, MemRef2D *C);
static float a[N][N], b[N][N], c[N][N], ref[N][N];
#define DESC(x) { &x[0][0], &x[0][0], 0, {N, N}, {N, 1} }
int main(void) {
  for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) { a[i][j] = (i * 3 + j) % 7; b[i][j] = (i + j * 5) % 11; }
  for (int i = 0; i < N; i++) for (int k = 0; k < N; k++) for (int j = 0; j < N; j++) ref[i][j] += a[i][k] * b[k][j];
  MemRef2D A = DESC(a), B = DESC(b), C = DESC(c);
  double best = 1e9;
  for (int r = 0; r < 50; r++) {
    memset(c, 0, sizeof c);
    struct timespec s, e; clock_gettime(CLOCK_MONOTONIC, &s);
    _mlir_ciface_matmul(&A, &B, &C);
    clock_gettime(CLOCK_MONOTONIC, &e);
    double ms = (e.tv_sec - s.tv_sec) * 1e3 + (e.tv_nsec - s.tv_nsec) / 1e6;
    if (ms < best) best = ms;
  }
  printf("%s  best of 50: %.3f ms\n", memcmp(c, ref, sizeof c) ? "WRONG" : "OK", best);
}
```

輸入都是小整數，乘加的中間值遠小於 2^24，`float` 能精確表示，所以可以用 `memcmp` 要求逐位元相同。

## 路線二：趁還是 tensor 時先排程

### 用 transform dialect 描述「怎麼做」

一般的 pass 只有幾個旗標可調。**Transform dialect** 的想法是：把「要對程式做的轉換」也寫成 IR。被轉換的程式叫 payload IR，轉換腳本叫 transform IR。先只做 tiling，存成 `tile.mlir`：

```mlir
module attributes {transform.with_named_sequence} {
  transform.named_sequence @__transform_main(%m: !transform.any_op) {
    %mm = transform.structured.match ops{["linalg.matmul"]} in %m
        : (!transform.any_op) -> !transform.any_op
    %inner, %loops:3 = transform.structured.tile_using_for %mm tile_sizes [4, 16, 1]
        : (!transform.any_op) -> (!transform.any_op, !transform.any_op, !transform.any_op, !transform.any_op)
    transform.yield
  }
}
```

`%mm` 是 **handle（把手）**，指向 payload 裡的一組 operation。`tile_sizes [4, 16, 1]` 依序對應 i、j、k：每次算 C 的一塊 4×16，k 每次走一步。為什麼是 4 和 16？AVX2 的 `ymm` 暫存器裝 8 個 `float`，16 個剛好 2 個暫存器；4 列 × 2 = 8 個暫存器放 C 的那一塊，再留幾個放 B 的一列與 A 的廣播值，16 個 `ymm` 夠用。這就是 [Ch 12](./12-loop-transformations.md) 談的暫存器分塊。

```bash
mlir-opt matmul.mlir --transform-preload-library='transform-library-paths=tile.mlir' \
  --transform-interpreter --canonicalize --cse
```

```mlir
    %0 = scf.for %arg3 = %c0 to %c256 step %c4 iter_args(%arg4 = %arg2) -> (tensor<256x256xf32>) {
      %1 = scf.for %arg5 = %c0 to %c256 step %c16 iter_args(%arg6 = %arg4) -> (tensor<256x256xf32>) {
        %2 = scf.for %arg7 = %c0 to %c256 step %c1 iter_args(%arg8 = %arg6) -> (tensor<256x256xf32>) {
          %extracted_slice = tensor.extract_slice %arg0[%arg3, %arg7] [4, 1] [1, 1] : tensor<256x256xf32> to tensor<4x1xf32>
          %extracted_slice_0 = tensor.extract_slice %arg1[%arg7, %arg5] [1, 16] [1, 1] : tensor<256x256xf32> to tensor<1x16xf32>
          %extracted_slice_1 = tensor.extract_slice %arg8[%arg3, %arg5] [4, 16] [1, 1] : tensor<256x256xf32> to tensor<4x16xf32>
          %3 = linalg.matmul ins(%extracted_slice, %extracted_slice_0 : tensor<4x1xf32>, tensor<1x16xf32>) outs(%extracted_slice_1 : tensor<4x16xf32>) -> tensor<4x16xf32>
          %inserted_slice = tensor.insert_slice %3 into %arg8[%arg3, %arg5] [4, 16] [1, 1] : tensor<4x16xf32> into tensor<256x256xf32>
          scf.yield %inserted_slice : tensor<256x256xf32>
        }
        ...
```

最裡面**還是** `linalg.matmul`，只是變小了。這是 linalg 的關鍵設計：tiling 的結果是同一種運算的小號版本，所以可以再 tile 一次，或改做向量化。資訊沒有遺失。

另外注意每圈都把整個 tensor 用 `iter_args` 傳下去。看起來每圈複製 256 KB，其實不會：這是值語意的寫法，bufferization 會證明可以就地更新。

### 向量化與外提

把腳本擴充成 `tilevec.mlir`，加上向量化與「迴圈不變子集外提」：

```mlir
module attributes {transform.with_named_sequence} {
  transform.named_sequence @__transform_main(%m: !transform.any_op) {
    %mm = transform.structured.match ops{["linalg.matmul"]} in %m
        : (!transform.any_op) -> !transform.any_op
    %inner, %loops:3 = transform.structured.tile_using_for %mm tile_sizes [4, 16, 1]
        : (!transform.any_op) -> (!transform.any_op, !transform.any_op, !transform.any_op, !transform.any_op)
    %f = transform.structured.match ops{["func.func"]} in %m
        : (!transform.any_op) -> !transform.any_op
    %v = transform.structured.vectorize_children_and_apply_patterns %f
        : (!transform.any_op) -> !transform.any_op
    %all = transform.structured.match ops{["scf.for"]} in %v
        : (!transform.any_op) -> !transform.any_op
    transform.loop.hoist_loop_invariant_subsets %all : !transform.any_op
    transform.yield
  }
}
```

結果 `v1.mlir` 的核心：

```mlir
        %3 = vector.transfer_read %arg6[%arg3, %arg5], %0 {in_bounds = [true, true]} : tensor<256x256xf32>, vector<4x16xf32>
        %4 = scf.for %arg7 = %c0 to %c256 step %c1 iter_args(%arg8 = %3) -> (vector<4x16xf32>) {
          %6 = vector.transfer_read %arg0[%arg3, %arg7], %0 {in_bounds = [true, true]} : tensor<256x256xf32>, vector<4x1xf32>
          %7 = vector.transfer_read %arg1[%arg7, %arg5], %0 {in_bounds = [true, true]} : tensor<256x256xf32>, vector<1x16xf32>
          %8 = vector.contract {indexing_maps = [#map, #map1, #map2], iterator_types = ["parallel", "parallel", "reduction"], kind = #vector.kind<add>} %6, %7, %arg8 : vector<4x1xf32>, vector<1x16xf32> into vector<4x16xf32>
          scf.yield %8 : vector<4x16xf32>
        }
        %5 = vector.transfer_write %4, %arg6[%arg3, %arg5] {in_bounds = [true, true]} : vector<4x16xf32>, tensor<256x256xf32>
```

兩個重點：

- `vector<4x16xf32>` 是**虛擬**的二維向量。這一層不關心硬體有沒有 512 位元暫存器，之後再拆。
- C 的那一塊在 k 迴圈**之前**讀一次、**之後**寫一次，迴圈中以 `%arg8` 留在暫存器。這是整段程式快起來的主因之一。

為什麼這個外提要在 tensor 上做？在 memref 上，編譯器得證明「寫 C 不會改到 A 或 B」，而函式參數的三個緩衝區可能重疊（[Ch 7](./07-alias-analysis.md) 的老問題）。在 tensor 上，A、B、C 是三個不同的值，寫入產生的是**新值**，這個問題不存在。

### 降低向量運算

Bufferize 之後得到 `v2.mlir`（同樣結構，`tensor` 換成 `memref`），再用第二份腳本 `lowervec.mlir` 把高階向量運算拆開：

```mlir
module attributes {transform.with_named_sequence} {
  transform.named_sequence @__transform_main(%m: !transform.any_op) {
    %f = transform.structured.match ops{["func.func"]} in %m
        : (!transform.any_op) -> !transform.any_op
    transform.apply_patterns to %f {
      transform.apply_patterns.vector.lower_contraction lowering_strategy = "outerproduct"
      transform.apply_patterns.vector.transfer_permutation_patterns
      transform.apply_patterns.vector.lower_outerproduct
      transform.apply_patterns.vector.transfer_to_scf full_unroll = true
      transform.apply_patterns.vector.lower_transfer max_transfer_rank = 1
    } : !transform.any_op
    transform.yield
  }
}
```

`vector.contract` 變成四個 `vector.fma`，每列一個：

```mlir
          %21 = vector.load %arg1[%arg5, %arg4] : memref<256x256xf32>, vector<16xf32>
          %22 = vector.extract %17[0] : f32 from vector<1xf32>
          %23 = vector.broadcast %22 : f32 to vector<16xf32>
          %24 = vector.extract %arg6[0] : vector<16xf32> from vector<4x16xf32>
          %25 = vector.fma %23, %21, %24 : vector<16xf32>
          ...
```

這裡有一個語意決定：原本是「先乘再加、捨入兩次」，`vector.fma` 是「捨入一次」，浮點結果可能不同。我們的測試資料全是小整數，看不出差別；真實資料要自己決定能不能接受。

## 整條管線一次跑完

存成 `run.sh`，和前面的檔案放在同一個目錄：

```bash
set -e
BUF='--one-shot-bufferize=bufferize-function-boundaries function-boundary-type-conversion=identity-layout-map'
DROP='--drop-equivalent-buffer-results=modify-public-functions'
LOW="--convert-vector-to-scf --convert-scf-to-cf --convert-vector-to-llvm --expand-strided-metadata
     --lower-affine --finalize-memref-to-llvm --convert-arith-to-llvm --convert-ub-to-llvm
     --convert-cf-to-llvm --convert-func-to-llvm --reconcile-unrealized-casts"
script() { echo "--transform-preload-library=transform-library-paths=$1 --transform-interpreter"; }

# 路線一：直接變成純量迴圈
mlir-opt matmul.mlir "$BUF" --canonicalize "$DROP" -o s1.mlir
mlir-opt s1.mlir --convert-linalg-to-loops -o s2.mlir
mlir-opt s2.mlir $LOW -o s3.mlir
mlir-translate --mlir-to-llvmir s3.mlir -o naive.ll

# 路線二：在 tensor 上做 tiling、向量化、外提，之後才降
mlir-opt matmul.mlir $(script tilevec.mlir) --canonicalize --cse -o v1.mlir
mlir-opt v1.mlir "$BUF" --canonicalize --cse "$DROP" -o v2.mlir
mlir-opt v2.mlir $(script lowervec.mlir) --canonicalize --cse -o v3.mlir
mlir-opt v3.mlir $LOW -o v4.mlir
mlir-translate --mlir-to-llvmir v4.mlir -o vec.ll

for k in naive vec; do
  clang -O3 -march=x86-64-v3 -Wno-override-module main.c $k.ll -o $k && echo "$k: $(./$k)"
done
```

```
naive: OK  best of 50: 31.273 ms
vec: OK  best of 50: 0.577 ms
```

每次呼叫是一個 256×256 的 `float` 矩陣乘法，單執行緒，取 50 次最小值。量測時機器上還有其他工作，naive 在幾次執行間落在 23–31 ms，vec 落在 0.48–0.58 ms，差距約 50 倍。用 `perf stat` 看整個行程的計數（50 次乘法加上初始化，`:u` 只算使用者態）：

| 版本 | cycles | instructions | L1-dcache-load-misses |
|---|---|---|---|
| naive | 4,952,163,119 | 4,227,535,583 | 897,160,658 |
| vec | 141,681,362 | 230,935,143 | 30,086,013 |

（量測條件：WSL2、`-O3 -march=x86-64-v3`。別的機器或虛擬環境不一定有硬體計數器。）

naive 的 L1 miss 幾乎是「每次內層迭代一次」：256³ × 50 ≈ 8.4 億。因為 k 是最內層，`B[k][j]` 每步跳一整列（1024 bytes）。兩份 LLVM IR 都經過同樣的 `clang -O3`，差別全部來自在 MLIR 層做的決定。

用 `llvm-objdump -d` 看 vec 的最內層，正是手寫 micro-kernel 的樣子：

```
    1b70:      	vmovups	(%rbx), %ymm8
    1b74:      	vmovups	0x20(%rbx), %ymm9
    1b79:      	vbroadcastss	-0x800(%rsi,%r11), %ymm10
    1b83:      	vfmadd231ps	%ymm9, %ymm10, %ymm4 # ymm4 = (ymm10 * ymm9) + ymm4
    1b88:      	vfmadd231ps	%ymm10, %ymm8, %ymm3 # ymm3 = (ymm8 * ymm10) + ymm3
    1b8d:      	vbroadcastss	-0x400(%rsi,%r11), %ymm10
    1b97:      	vfmadd231ps	%ymm9, %ymm10, %ymm7 # ymm7 = (ymm10 * ymm9) + ymm7
    1b9c:      	vfmadd231ps	%ymm10, %ymm8, %ymm2 # ymm2 = (ymm8 * ymm10) + ymm2
    ...
```

`vector<16xf32>` 在這裡才被 LLVM 拆成兩個 `ymm`。整個迴圈沒有讀寫 C，它一直在 `ymm0`–`ymm7`。

## 每一層丟了什麼

| 從 → 到 | 丟掉的資訊 | 新增的細節 | 所以在這之前要做完 |
|---|---|---|---|
| `linalg` → `scf` | 運算的名稱與迭代器種類 | 迴圈順序 | tiling、fusion、換演算法 |
| `tensor` → `memref` | 「值不會變」的保證 | 位址、配置、複製 | 需要無別名前提的外提 |
| `vector` → `llvm` | 多維向量、contract 語意 | 具體 shuffle、FMA | 向量層的重排與外提 |
| `scf` → `cf` | 迴圈邊界與步長是現成的 | 區塊、跳躍 | 所有迴圈轉換 |
| MLIR → LLVM IR | region、二維索引 | 線性位址算術 | 全部高階最佳化 |

## 失敗的樣子

### 漏了一個 dialect

拿掉 `--convert-ub-to-llvm`，`mlir-opt` **不會**報錯，要到 `mlir-translate` 才失敗：

```
<stdin>:54:11: error: Dialect `ub' not found for custom op 'ub.poison'
    %51 = ub.poison : vector<16x1xf32>
          ^
```

`mlir-opt` 認為混合 dialect 完全合法，只有翻譯器要求全部是 `llvm`。看到這種錯誤，就是找「誰負責把這個 dialect 降下去」。

拿掉 `--finalize-memref-to-llvm` 的話，中間會出現銜接用的假轉型：

```mlir
    %8 = builtin.unrealized_conversion_cast %7 : !llvm.struct<(ptr, ptr, i64, array<2 x i64>, array<2 x i64>)> to memref<256x256xf32>
```

它的意思是「這邊給 LLVM 結構、那邊要 memref，先欠著」。兩邊都降完後，`--reconcile-unrealized-casts` 會把成對的消掉。最後若還有剩，表示有一方沒降。

### 用了失效的 handle

在腳本裡對同一個 `%mm` 做兩次 tiling：

```
twice.mlir:7:17: error: op uses a handle invalidated by a previously executed transform op
twice.mlir:3:11: note: handle to invalidated ops
twice.mlir:5:17: note: invalidated by this transform op that consumes its operand #0 and invalidates all handles to payload IR entities associated with this operand and entities nested in them
```

第一次 tiling 已經把原本的 `linalg.matmul` 換掉，`%mm` 指向不存在的東西。要用它回傳的 `%inner`。對寫過 C 的人來說，這就是一個在編排層被抓到的 use-after-free。

### 介面悄悄改變

這是寫這章時真的踩到的。`--drop-equivalent-buffer-results` 會把「回傳值其實就是參數」的回傳值拿掉。若把它放在 `--canonicalize` **前面**，路線一沒事，路線二卻沒有生效：當時回傳的是 `scf.for` 的結果，還看不出等於 `%arg2`。函式因此保留回傳值，`_mlir_ciface_matmul` 多出一個「放回傳值」的首參數，而 C 端照舊傳三個指標。沒有任何工具報錯，執行時直接 segmentation fault。跨語言邊界的簽名沒有人幫你檢查。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 交給 LLVM 自動處理 | 不用寫任何排程 | 高階結構已消失，常常放棄 | 一般程式碼 |
| 呼叫 BLAS | 極度調校過 | 無法跨運算融合，只限現成運算 | 大型標準線性代數 |
| MLIR 固定 pass 管線 | 可重現、部署單純 | 每個運算的最佳參數不同，旗標不夠用 | 產品化的編譯器 |
| MLIR transform 腳本 | 可精確指定對象與參數，不用重編編譯器 | 腳本和 payload 結構綁在一起 | 效能工程、自動搜尋參數 |

Transform 腳本也不是萬能。它只決定「套什麼轉換」，不決定「該不該」：合法性由各轉換自己檢查，好壞由你負責。

## 踩雷集錦

1. **「lowering 是一個 pass」**：它是一串各自負責一個 dialect 的 pass，漏一個就到最後才爆。
2. **「先 bufferize 再慢慢最佳化」**：可以，但別名問題立刻回來。能在 tensor 上做的，就在 tensor 上做完。
3. **「tensor 版每圈都複製，一定很慢」**：值語意只是描述方式。要看 bufferize 之後有沒有 `memref.alloc` 與 `memref.copy`，那才是真的複製。
4. **「tile 大小除不盡會出錯」**：把 4 改成 6，MLIR 產生 `affine.min #map(%arg3)` 處理尾巴，正確但形狀變成動態的 `tensor<?x16xf32>`，向量化就困難許多。
5. **「成功產生 LLVM IR 就代表正確」**：型別合法不等於語意正確，也不等於 ABI 對得上。一定要執行並和參考答案比對。
6. **「fmuladd 就是 fma」**：LLVM 的 `llvm.fmuladd` 只是**允許**融合，實際是否用 FMA 指令由目標決定。所以浮點結果可能隨 `-march` 改變。

## 進階：再往深一層

**加 cache 分塊。** 目前只做暫存器分塊。256×256 的 B 是 256 KB，小於這顆 CPU 每核 512 KB 的 L2，所以還不痛。矩陣變大後，在 `[4, 16, 1]` 外面先做一次 `[64, 64, 64]`，並對回傳的 `%inner` 做第二次。這就是[練習 B](./practice-b-matmul.md) 的手工版本改用腳本表達。

**搜尋排程。** 腳本本身是 IR，程式可以自動產生它。Transform dialect 有參數（`!transform.param`）與 `transform.foreach`、`transform.alternatives` 等控制結構，能接上自動調參工具。這和 [Ch 27 MLGO](./27-mlgo.md) 用學習取代啟發式，是同一個問題的不同切面。

**和 polyhedral 的關係。** [Ch 14](./14-polyhedral-scheduling.md) 的排程器自動求出仿射排程；linalg 加 transform 則假設人（或搜尋器）指定排程，換來的是不需要重建依賴關係，因為每個具名運算的迭代空間本來就寫明了。

## 動手練習

1. 把 `tilevec.mlir` 裡的 `hoist_loop_invariant_subsets` 拿掉，重跑 `run.sh`。先預測時間會怎麼變，再看 `vec` 內層多了哪些指令。
2. 把 tile 大小改成 `[8, 16, 1]`。8 列 × 2 = 16 個暫存器放 C，剩下幾個？觀察組語中有沒有 `(%rsp)` 的溢出存取。
3. 逐一刪掉 `LOW` 裡的 pass，記下每次的錯誤訊息，做一張「錯誤 → 缺哪個 pass」對照表。
4. 對 `v2.mlir` 加 `--mlir-print-ir-after-all` 走完 `LOW`，找出 `scf.for` 從哪個 pass 開始消失。

## 本章重點整理

- 逐層降低讓每一步都能檢查、都能最佳化，代價是管線長、順序敏感。
- Bufferization 是分水嶺：之前是值、沒有別名；之後是記憶體。
- 具名運算 tile 之後仍是具名運算，所以轉換可以接著疊。
- Transform dialect 把「怎麼轉換」也變成 IR，用 handle 指定對象。
- 混合 dialect 對 `mlir-opt` 合法，對 `mlir-translate` 不合法。

## 自我檢核

- [ ] 不看圖，說出從 `linalg` 到 LLVM IR 的層次，以及每一層丟掉什麼
- [ ] 如果有人問「為什麼不先轉成迴圈再向量化」，你會怎麼回答？
- [ ] 解釋 memref descriptor 為什麼要有兩個指標和 strides
- [ ] 看到 `Dialect 'xxx' not found`，你的除錯步驟是什麼？
- [ ] 你最近寫的程式裡，哪一段在「一次降到底」時丟掉了編譯器用得到的資訊？

## 延伸閱讀

### 論文

- **[Composable and Modular Code Generation in MLIR](https://arxiv.org/abs/2202.03293)** — Vasilache 等（arXiv，2022）
  - **讀哪裡**：引言，以及描述 tensor、linalg、bufferization、vector 如何分工的章節
  - **學到什麼**：本章管線背後的設計理由，以及卷積等更複雜運算的做法
  - **前提知識**：讀完本章，知道 tiling 與向量化
- **[The MLIR Transform Dialect. Your compiler is more powerful than you think](https://arxiv.org/abs/2409.03864)** — Lücke、Zinenko、Moses、Steuwer、Cohen（arXiv，2024）
  - **讀哪裡**：引言與案例研究
  - **學到什麼**：為什麼需要細粒度控制、handle 失效的規則、編譯時間成本
  - **前提知識**：本章的 transform 腳本

### 官方文件

- **[Transform dialect 教學 Chapter 1](https://mlir.llvm.org/docs/Tutorials/transform/Ch1/)**
  - **讀哪裡**：整章，特別是 handle 失效的段落
  - **學到什麼**：從匹配、tiling 到融合的完整腳本寫法
  - **前提知識**：Ch 40 的 operation 與 region
- **[Bufferization](https://mlir.llvm.org/docs/Bufferization/)**
  - **讀哪裡**：One-Shot Bufferize 與 destination-passing style 的說明
  - **學到什麼**：何時會插入複製、怎麼寫 IR 才能就地更新
  - **前提知識**：本章的 `writable` 實驗
- **[LLVM IR Target](https://mlir.llvm.org/docs/TargetLLVMIR/)**
  - **讀哪裡**：memref 的轉換與 C 相容包裝函式
  - **學到什麼**：descriptor 欄位、bare pointer 呼叫慣例、`llvm.emit_c_interface`
  - **前提知識**：C 的 struct 佈局

我們用腳本把「算什麼」和「怎麼算」分開了。這個想法更早、更純粹的版本來自影像處理。

→ [Ch 42 演算法與排程分離：Halide](./42-halide-scheduling.md)
