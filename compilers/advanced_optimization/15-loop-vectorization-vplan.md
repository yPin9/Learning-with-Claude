# Ch 15 — 迴圈向量化與 VPlan

> **目標**：拿到一個沒被向量化的迴圈，能從 remark 判斷它卡在「不合法」還是「不划算」，選出正確的修法，並讀懂 LLVM 內部的 VPlan 與成本數字。

> **環境**：LLVM/clang 23.1.8，WSL2 Ubuntu 22.04，Ryzen 7 5700G（Zen 3，AVX2，沒有 AVX-512）。指令都先執行過 `source ~/advopt/env.sh`。VPlan 的印出格式和旗標變動很快，別的版本請以 `opt --help-hidden | grep vplan` 為準。

## 為什麼需要這個？

CPU 的一條 AVX2 指令可以同時加 8 個 `float`。如果迴圈一次只加一個，暫存器裡有 7/8 的空間閒著。

早期的做法是人工重寫：用組語，或用 `_mm256_add_ps` 這類 intrinsic。這樣寫出來的程式綁死在一種指令集上，換到 SSE、NEON 就要再寫一次。另一條路是讓編譯器代勞。1970、80 年代的向量超級電腦已經有自動向量化編譯器，它們建立的相依性理論就是 [Ch 11](./11-dependence-analysis.md) 的內容。

自動向量化的麻煩在於它**安靜地失敗**。程式照樣編得過、跑得對，只是慢了好幾倍。這一章的重點就是讓失敗變得看得見。

## 先建立直覺

把迴圈想成一條輸送帶，每次處理一個箱子。向量化做兩件不同的事：

```
原本            i=0  i=1  i=2  i=3 ...            每圈 1 個

VF = 4         [0 1 2 3] [4 5 6 7] ...           一條指令處理 4 個

VF = 4, IC = 2 [0 1 2 3]
               [4 5 6 7]  然後 [8 9 10 11]       一圈放 2 條獨立的向量指令
                               [12 13 14 15]
```

- **VF（vectorization factor，向量化因子）**：一條向量指令處理幾個迭代。
- **IC（interleave count，交錯數）**：一圈裡並排放幾份向量指令。VPlan 裡叫 **UF（unroll factor）**，指同一件事。

VF 讓一條指令做更多事，IC 讓 CPU 同時有更多條指令可做。所以一圈推進 `VF × IC` 個元素，剩下不足一圈的元素另外處理。

這個輸送帶比喻有個限制：箱子之間不能有關係。如果第 5 個箱子要等第 4 個箱子的結果，就不能一起處理。這正是合法性檢查要問的事。

> 還不熟相依距離的話，先回看 [Ch 11 — 相依性分析](./11-dependence-analysis.md)。別名的問題在 [Ch 7 — 別名分析](./07-alias-analysis.md)。

## 第一次向量化

把下面幾個函式存成 `vec.c`：

```c
#include <stddef.h>

void saxpy(float *y, const float *x, float a, size_t n) {
    for (size_t i = 0; i < n; i++)
        y[i] += a * x[i];
}

float sum_float(const float *a, size_t n) {
    float s = 0;
    for (size_t i = 0; i < n; i++)
        s += a[i];
    return s;
}

void prefix(int *a, size_t n) {
    for (size_t i = 1; i < n; i++)
        a[i] += a[i - 1];
}

void lag4(int *a, size_t n) {
    for (size_t i = 4; i < n; i++)
        a[i] = a[i - 4] + 1;
}

struct S { int *data; int n; };
void field(struct S *s, int k) {
    for (int i = 0; i < s->n; i++)
        s->data[i] += k;
}

extern int opaque(int);
void callout(int *a, size_t n) {
    for (size_t i = 0; i < n; i++)
        a[i] = opaque(a[i]);
}

void scatter(int *a, const int *idx, const int *b, size_t n) {
    for (size_t i = 0; i < n; i++)
        a[idx[i]] += b[i];
}

int find(const int *a, size_t n, int key) {
    for (size_t i = 0; i < n; i++)
        if (a[i] == key)
            return (int)i;
    return -1;
}
```

編譯時打開三種 remark：成功、失敗、失敗的理由。

```bash
clang -O3 -march=znver3 -c vec.c -Rpass=loop-vectorize \
  -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize
```

下面只留訊息本身，並用函式名稱取代行號：

```
saxpy    vectorized loop (vectorization width: 8, interleaved count: 4)
sum      loop not vectorized: cannot prove it is safe to reorder floating-point operations; ...
prefix   loop not vectorized: unsafe dependent memory operations in loop. ...
         Backward loop carried data dependence. ...
lag4     vectorized loop (vectorization width: 4, interleaved count: 1)
field    loop not vectorized: Cannot vectorize uncountable loop
callout  loop not vectorized: call instruction cannot be vectorized
scatter  loop not vectorized: cannot identify array bounds
find     the cost-model indicates that vectorization is not beneficial
```

八個迴圈只成功兩個。`lag4` 值得停一下：它明明有相依，為什麼可以？因為相依距離是 4，一次做 4 個時，讀到的都是前一批已經寫完的值。編譯器因此把 VF 壓在 4，IC 也只給 1。`prefix` 的距離是 1，連 2 個都不能一起做。

拿掉 `-march=znver3` 再編一次，`saxpy` 會變成 `width: 4, interleaved count: 2`。x86-64 的基本指令集只保證有 128 位元的 SSE2。**同一份原始碼的向量寬度由 `-march` 決定**，這是最常被忘記的旗標。

## 底層機制：從迴圈到向量迴圈

LLVM 的 `LoopVectorize` 對每個最內層迴圈走這條路：

```
 迴圈
  │
  ├─ 1. 合法性（legality）：重排迭代會不會改變結果？
  │       不行 → remark「loop not vectorized: 理由」
  │
  ├─ 2. 建立候選計畫：VF=1、VF={2,4,8} 各一份 VPlan
  │
  ├─ 3. 成本（cost model）：每個 VF 平均一個元素多少錢？
  │       不划算 → remark「the cost-model indicates ...」
  │
  ├─ 4. 決定 IC、要不要 runtime check、尾巴怎麼處理
  │
  └─ 5. 執行選中的 VPlan，產生 IR
```

第 1 步的「不」是**不能**，第 3 步的「不」是**不想**。兩種訊息的修法完全不同：前者要改程式或補保證，後者可以用 pragma 強迫，但通常表示強迫了也不會變快。

### Runtime alias check：賭它不重疊

`saxpy` 的 `x` 和 `y` 沒有寫 `restrict`，理論上可能重疊。編譯器沒有放棄，它在執行期先檢查：

```asm
	leaq	(%rsi,%rdx,4), %rcx       # x + n
	leaq	(%rdi,%rdx,4), %rax       # y + n
	cmpq	%rcx, %rdi                # y < x + n ?
	setb	%cl
	cmpq	%rax, %rsi                # x < y + n ?
	setb	%al
	testb	%al, %cl                  # 兩個都成立才是重疊
	je	.LBB0_5                   # 不重疊 → 走向量版本
```

兩段區間重疊的充要條件是「各自的起點都在對方終點之前」。任一條件不成立，就走向量版本；否則走純量版本。所以沒寫 `restrict` 的代價通常是幾條指令和一份多出來的程式碼，而不是完全失去向量化。

檢查有上限。需要比較的指標對越多，成本越高，而且要能算出每個指標的存取範圍才能比。`scatter` 失敗就是後者：`a[idx[i]]` 的範圍由資料決定，迴圈開始前不可能知道，所以訊息是 `cannot identify array bounds`。

### 尾端處理：剩下的元素

`saxpy` 一圈做 `8 × 4 = 32` 個元素。`n = 1031` 時剩下 7 個怎麼辦？LLVM 在 x86 上預設產生三段：

```
   n >= 32 ─→ 主迴圈      VF=8, IC=4     每圈 32 個
   剩 >= 4 ─→ 尾端向量迴圈 VF=4, IC=1     每圈 4 個（epilogue vectorization）
   剩 1~3  ─→ 純量迴圈                     每圈 1 個
```

另一種做法是 **tail folding（尾端摺疊）**：不要尾巴，最後一圈用遮罩（mask）關掉多餘的 lane。這樣只剩一個迴圈，程式碼小很多。ARM SVE、RISC-V V 這類本來就靠遮罩或可變長度運作的指令集很適合它。

AVX2 適不適合？強迫它試試看。`tail.c` 裡的迴圈是 `a[i] = b[i] * 3`，兩個指標都有 `restrict`：

```bash
clang -O3 -march=znver3 tail.c -o t_epi
clang -O3 -march=znver3 tail.c -o t_fold -mllvm -tail-folding-policy=must-fold-tail
```

每次呼叫的時間（ns，9 次取最小；量測時機器上有其他工作，只看相對大小）：

| n | 預設（主迴圈 + 尾巴） | 強迫 tail folding |
|---|---|---|
| 7 | 6.28 | 9.13 |
| 31 | 12.21 | 25.09 |
| 32 | 5.00 | 27.47 |
| 1024 | 58.56 | 936.61 |

摺疊版全輸，而且 `n` 越大越慘。看反組譯就知道原因：AVX2 沒有「產生前 k 個為真的遮罩」這種指令，每圈要用十幾條比較、打包、位移去拼出遮罩，再用 `vpmaskmovd` 讀寫。它的 IC 也只有 1。所以 LLVM 在這個平台預設不這麼做。不過 `-Os` 會選擇摺疊，因為那時候程式碼大小比速度重要。

順帶一提，預設版本的 `n = 31` 比 `n = 32` 慢兩倍多。31 個元素走不進主迴圈，要靠 4 個一組加純量收尾。熱迴圈的長度如果由你決定，取 `VF × IC` 的倍數有好處。

### Interleave：為什麼要並排放好幾份

加總迴圈最能說明 IC 的用處。`kern.c` 用 pragma 指定 VF 和 IC，並允許浮點重排：

```c
float sumf(const float *a, size_t n) {
#pragma clang fp reassociate(on)
    float s = 0;
#pragma clang loop vectorize_width(VW) interleave_count(IC) unroll(disable)
    for (size_t i = 0; i < n; i++)
        s += a[i];
    return s;
}
```

陣列 4096 個 `float`，放得進 L1。用 `perf stat -e cycles:u` 量到的結果：

| VF | IC | cycles / 元素 | cycles / 向量加法 |
|---|---|---|---|
| 1 | 1 | 3.046 | 3.05 |
| 8 | 1 | 0.381 | 3.05 |
| 8 | 2 | 0.191 | 1.53 |
| 8 | 4 | 0.114 | 0.91 |
| 8 | 8 | 0.099 | 0.79 |

VF 從 1 變 8，速度剛好 8 倍，但每次加法仍然要 3 個 cycle。這是因為 `s` 是一條鏈：下一次加法要等上一次的結果，而 Zen 3 的浮點加法延遲就是 3 個 cycle。加法器其實閒著。

IC = 2 時有兩個獨立的部分和，兩條鏈同時跑，吞吐量加倍。IC 再往上加，收益遞減，因為瓶頸換成了讀取頻寬與迴圈本身的開銷。

LLVM 選 IC 的規則在 `selectInterleaveCount`：有 reduction 就多交錯來打斷相依鏈；暫存器不夠用就少交錯，免得溢出到記憶體；最後受平台上限約束。x86 有 AVX 的 CPU，這個上限是 4。所以表中的 IC = 8 要手動指定才有。

## 逐一解除阻礙

### 阻礙一：浮點加法不能重排

`sum_float` 沒有相依問題以外的毛病，但向量化會改變加法的順序，而浮點加法不滿足結合律。差異有多大？

```c
a[0] = 16777216.0f;     /* 2^24：float 有 24 位有效位元，再加 1 會被捨去 */
for (int i = 1; i <= 1000000; i++) a[i] = 1.0f;
```

分別用一般的加總，和加了 `#pragma clang fp reassociate(on)` 的加總：

```
strict  16777216
reassoc 17745968
exact   17777216
```

兩個都不準，但不準得不一樣。嚴格順序下，每個 1 都被捨去。向量版有 32 個部分和，只有含 `2^24` 的那一個會丟掉 1，其餘 31 個都正確。**向量化不一定比較不準，它是「不同」**，而編譯器沒有權力替你決定可不可以不同。

放行的方式從窄到寬：

| 做法 | 影響範圍 |
|---|---|
| `#pragma clang fp reassociate(on)` | 一個區塊 |
| `#pragma clang loop vectorize(enable)` | 一個迴圈 |
| `-fassociative-math` 等旗標 | 整個編譯單元 |
| `-ffast-math` | 整個編譯單元，還附帶「沒有 NaN、沒有無限大」的假設 |

建議用最窄的。`-ffast-math` 會讓 `isnan()` 之類的檢查被刪掉，這種 bug 很難查。

整數加總沒有這個問題：二補數加法可以任意重排，`s += a[i]` 換成 `int` 就會直接向量化。

### 阻礙二：迴圈次數每圈都可能變

`field` 的訊息是 `Cannot vectorize uncountable loop`。上界 `s->n` 每圈重讀，而寫入 `s->data[i]` 可能剛好改到 `s->n`（兩者都是 `int`，型別別名規則幫不上忙）。把上界和指標搬進區域變數：

```c
void field_local(struct S *s, int k) {
    int *d = s->data, n = s->n;
    for (int i = 0; i < n; i++)
        d[i] += k;
}
```

```
vectorized loop (vectorization width: 8, interleaved count: 4)
```

這個改法也是一句承諾：「迴圈執行時 `n` 不會變」。如果原本的程式真的依賴那個變化，改完就錯了。

### 阻礙三：看不見的呼叫

`opaque` 的定義在別的檔案，編譯器不知道它會不會讀寫 `a`，也沒有它的向量版本。把函式移到同一個檔案，讓它先被 inline，迴圈就會向量化成 8 × 4。inlining 為什麼常常是其他最佳化的前提，[Ch 18](./18-inlining-cost-model.md) 會展開。

### 阻礙四：你知道、編譯器不知道的事

`scatter` 能不能向量化取決於 `idx` 裡有沒有重複的值。編譯器無從得知，你可以擔保：

```c
#pragma clang loop vectorize(assume_safety)
    for (size_t i = 0; i < n; i++)
        a[idx[i]] += b[i];
```

它會以 VF = 8、IC = 1 向量化。但擔保錯了會怎樣？讓 `idx` 全部是 0，`b` 全部是 1，做 64 次，正確答案是 `a[0] = 64`：

```
-O0                    a[0] = 64
-O1                    a[0] = 16
-O3 -march=znver3      a[0] = 8
```

向量版一次讀出 8 份相同的舊值，各自加 1，再寫回同一格，8 次更新只剩 1 次。沒有警告，也沒有 crash，結果還會隨旗標改變。`assume_safety` 是把證明責任從編譯器轉到你身上，寫的時候請附上註解說明為什麼成立。

### 真的不行：強迫也沒用

對 `prefix` 加上 `vectorize(enable)`，編譯器仍然拒絕，並多給一個警告：

```
warning: loop not vectorized: the optimizer was unable to perform the requested transformation; ...
```

`vectorize(enable)` 會跳過成本判斷並允許浮點重排，但**不會**跳過相依性檢查。前綴和要向量化得換演算法，不是換旗標。

### 誤導人的訊息：`find`

`find` 的 remark 說「成本不划算」，其實是另一回事。迴圈找到 `key` 就離開，所以向量版會讀到原本不會讀的元素。如果那些元素落在沒有映射的頁上，程式就會 crash。編譯器必須先證明整段記憶體都讀得到。

這種「提早離開的迴圈」在 LLVM 23 已經可以向量化，前提是證明得出來：

```c
int f_static(const int a[static 1024], int key) {   /* static 1024：保證至少有 1024 個元素 */
    for (int i = 0; i < 1024; i++) if (a[i] == key) return i;
    return -1;
}
```

```
vectorized loop (vectorization width: 8, interleaved count: 1)
```

拿掉 `static 1024`，寫成 `const int *a`，就退回 `the cost-model indicates that vectorization is not beneficial`。原始碼 `VPlanTransforms.cpp` 的註解寫得很明白：`TODO: Support first-faulting loads`。換句話說，那個 remark 的真正意思是「沒有任何可用的向量計畫」。**remark 是線索，不是判決書**；文字對不上你的理解時，往下一層看。

## 往下一層：VPlan

舊的 LoopVectorize 邊決定邊改 IR，後面的決定很難推翻前面的。2017 年前後，LLVM 開始引入 **VPlan（Vectorization Plan）**：先把「打算產生的程式碼」建成一個獨立的資料結構，在上面估價、變形，確定要用了才產生 IR。好處是可以同時擺出幾份候選計畫來比較，不選的丟掉，原始 IR 沒有動過。

### 讓 opt 印出 VPlan

負責印 VPlan 的 `-vplan-print-after` 只在開啟除錯輸出的組建裡才有，官方發行版沒有。重編整套 LLVM 很久，不過我們可以只重編 `Vectorize` 這個目錄，其他部分用現成的靜態庫：

```bash
#!/bin/bash
# build-opt-vplan.sh：產生 ~/advopt/opt-vplan/opt-vplan
set -e
source ~/advopt/env.sh
OUT=${1:-$HOME/advopt/opt-vplan}; SRC=$OUT/llvm-project
mkdir -p "$OUT/obj"
[ -d "$SRC" ] || {
  git clone -q --depth 1 --branch llvmorg-23.1.8 --filter=blob:none --sparse \
      https://github.com/llvm/llvm-project.git "$SRC"
  git -C "$SRC" sparse-checkout set llvm/lib/Transforms/Vectorize llvm/tools/opt
}
CXXF="-O1 -w -std=c++17 -fno-exceptions -fno-rtti -I$(llvm-config --includedir)"
# -UNDEBUG：保留 LLVM_DEBUG 與 VPlan 的 print；一次編四個檔
ls "$SRC"/llvm/lib/Transforms/Vectorize/*.cpp |
  xargs -P4 -I{} sh -c "clang++ $CXXF -UNDEBUG -c {} -o $OUT/obj/\$(basename {} .cpp).o"
# 發行版 opt 沒有註冊 -debug-only，改用環境變數 LVDEBUG 設定
cat > "$OUT/debugflag.cpp" <<'X'
#include <cstdlib>
namespace llvm { extern bool DebugFlag; void setCurrentDebugType(const char *); }
static struct Init { Init() {
  if (const char *t = std::getenv("LVDEBUG")) {
    llvm::DebugFlag = true; llvm::setCurrentDebugType(t);
  }
} } init;
X
clang++ $CXXF -c "$OUT/debugflag.cpp" -o "$OUT/obj/debugflag.o"
clang++ $CXXF -DNDEBUG -c "$SRC/llvm/tools/opt/opt.cpp" -o "$OUT/obj/optmain.o"
SYS=/usr/lib/x86_64-linux-gnu
clang++ -fuse-ld=lld -o "$OUT/opt-vplan" "$OUT"/obj/*.o -L"$(llvm-config --libdir)" \
  -lLLVMOptDriver $(llvm-config --link-static --libs all) \
  -lrt -ldl -lm -lpthread $SYS/libz.so.1 $SYS/libzstd.so.1 $SYS/libxml2.so.2
"$OUT/opt-vplan" --version | sed -n 2p
```

在本課的機器上幾分鐘就編完。不想編也沒關係，下面的輸出都是用它印的，照著讀就好。

### 讀一份真實的 VPlan

`s.c` 只放 `saxpy`。先產生未最佳化的 IR，再跑 O3 管線並印出最佳化後的計畫：

```bash
clang -O3 -march=znver3 -Xclang -disable-llvm-passes -emit-llvm -S -o s.ll s.c
~/advopt/opt-vplan/opt-vplan -passes='default<O3>' \
  -vplan-print-after=printOptimizedVPlan -disable-output s.ll
```

它印出兩份計畫，一份給 `VF={1}`，一份給 `VF={2,4,8}`。後者的核心（刪去 metadata）：

```
VPlan 'Initial VPlan for VF={2,4,8},UF>=1' {
...
<x1> vector loop: {
vp<%3> = CANONICAL-IV

  vector.body:
    vp<%4> = SCALAR-STEPS vp<%3>, ir<1>, vp<%0>
    CLONE ir<%5> = getelementptr inbounds nuw ir<%1>, vp<%4>
    vp<%5> = vector-pointer inbounds nuw ir<%5>, ir<1>
    WIDEN ir<%6> = load vp<%5>
    CLONE ir<%7> = getelementptr inbounds nuw ir<%0>, vp<%4>
    vp<%6> = vector-pointer inbounds nuw ir<%7>, ir<1>
    WIDEN ir<%8> = load vp<%6>
    WIDEN-INTRINSIC ir<%9> = call llvm.fmuladd(ir<%2>, ir<%6>, ir<%8>)
    vp<%7> = vector-pointer inbounds nuw ir<%7>, ir<1>
    WIDEN store vp<%7>, ir<%9>
    EMIT vp<%index.next> = add nuw vp<%3>, vp<%1>
    EMIT branch-on-count vp<%index.next>, vp<%2>
  No successors
}
Successor(s): middle.block
```

讀法：

- `ir<...>` 是原本 IR 裡的值，`vp<...>` 是計畫新增的值。
- 每一行叫一個 **recipe（配方）**，描述「這裡要產生什麼」，還不是指令。
- `WIDEN` 表示變成向量指令。`CLONE` 表示只留一份純量，位址只要算第一個 lane 就夠了。
- `<x1> vector loop` 是一個 region，代表整個向量迴圈。
- 一份計畫同時適用 VF 2、4、8。配方相同的 VF 共用一份，選定後才填入數字。

### if-conversion 在 VPlan 裡的樣子

向量指令沒辦法讓 lane 0 走 `then`、lane 1 走 `else`。所以迴圈裡的 `if` 要先變成資料：兩邊都算，用遮罩決定誰生效。這叫 **if-conversion**。

```c
void condstore(int *restrict a, const int *restrict b, size_t n) {
    for (size_t i = 0; i < n; i++)
        if (b[i] > 0)
            a[i] = b[i] * 3;
}
```

```
    WIDEN ir<%5> = load vp<%5>
    WIDEN ir<%6> = icmp sgt ir<%5>, ir<0>
    WIDEN ir<%8> = mul nuw nsw ir<%5>, ir<3>
    ...
    WIDEN store vp<%6>, ir<%8>, ir<%6>
```

`store` 多了第三個運算元 `ir<%6>`，那就是遮罩。分支不見了。注意乘法沒有遮罩：多算幾個乘法沒有副作用，算了再丟掉就好。寫入不能多做，因為 `a[i]` 原本的值要保留，而且別的執行緒可能正在看。

## 成本模型的真實數字

`LVDEBUG=loop-vectorize` 會印出決策過程。`saxpy` 節錄如下：

```
LV: Scalar loop costs: 6.
Cost for VF 2: 6 (Estimated cost per lane: 3)
Cost for VF 4: 6 (Estimated cost per lane: 1.5)
Cost for VF 8: 6 (Estimated cost per lane: 0.75)
LV: Selecting VF: 8.
LV: MaxInterleaveFactor for the target is 4
LV: Interleaving to saturate store or load ports.
Total cost of runtime checks: 4
LV: Minimum required TC for runtime checks to be profitable:8
LEV: Vectorizing epilogue loop with VF = 4
```

「成本」是相對單位，大致對應吞吐量，不是 cycle。純量一圈 6 分，VF 8 一圈也是 6 分但做 8 個元素，平均 0.75 分，所以勝出。runtime check 值 4 分，編譯器因此算出至少要 8 個元素才值得走向量版。

`condstore` 就貴多了：

```
LV: Scalar loop costs: 5.
Cost for VF 2: 15 (Estimated cost per lane: 7.5)
Cost for VF 4: 14 (Estimated cost per lane: 3.5)
Cost for VF 8: 16 (Estimated cost per lane: 2)
```

其中 `WIDEN store`（帶遮罩）在 VF 8 佔了 8 分，乘法佔 4 分。VF 2 比純量還差。這也說明為什麼加寬有時會讓編譯器從「不想」變成「想」。

成本模型看不到的東西不少：資料在不在 cache、分支好不好預測、實際跑幾圈。它估的是「資料都在 L1、迴圈夠長」的情況。要讓它知道迴圈次數和分支機率，得靠 [Ch 20 — PGO](./20-pgo.md)。

## 對比與取捨

| 方式 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 自動向量化 | 可攜，維護成本低 | 會安靜失敗，升級編譯器可能變 | 預設選擇，熱迴圈要用 remark 盯著 |
| `#pragma clang loop` | 改動小，失敗會警告 | 說謊時結果錯 | 你知道編譯器不知道的事 |
| Intrinsics | 控制精確 | 綁定指令集，難讀 | 編譯器做不出的 shuffle 或演算法 |
| 改資料佈局 | 效果常常最大 | 影響整個程式 | 見 [Ch 17](./17-cache-data-layout.md) |

## 踩雷集錦

1. **「開 `-O3` 就會用到 AVX2」**：不會。沒給 `-march` 時，x86-64 只用 128 位元的 SSE2。
2. **「看到 vectorized 就代表變快」**：不一定。加上 `-mllvm -force-ordered-reductions` 後，嚴格順序的浮點加總也會回報 `width: 8, interleaved count: 4`，但組語是 32 條串接的 `vaddss`，一條相依鏈都沒打斷。
3. **「`not beneficial` 就是成本問題」**：`find` 的例子證明不一定。先確認編譯器有沒有產生過向量候選。
4. **「`vectorize(enable)` 能解決一切」**：它跳過成本判斷，不跳過相依性。真正危險的是 `assume_safety`，說錯了會得到錯的答案。
5. **「呼叫 `saxpy(y, y, a, n)` 也會走向量版」**：檢查只看區間有沒有重疊，`x == y` 算重疊，所以走純量版，雖然那樣向量化其實是安全的。

## 進階：再往深一層

**外層迴圈向量化**。LoopVectorize 預設只處理最內層。`-enable-vplan-native-path` 是處理外層迴圈的實驗路徑，在 23.1.8 仍預設關閉。實務上更常見的是先做 interchange，把適合的迴圈換到最內層，做法見 [Ch 12](./12-loop-transformations.md)。

**可變長度向量**。SVE 和 RISC-V V 的向量長度在編譯時未知，VF 會寫成 `vscale x 4` 的形式。VPlan 用 `VF` 當作符號值（上面輸出裡的 `vp<%0>`），正好容納這種情況。

**向量化與資安**。runtime check 會讓一個迴圈變成三、四個，逆向時看起來像不相干的程式碼。辨認它們的方法在 [Ch 39](./39-reversing-optimized-binaries.md)。

## 動手練習

1. 在 `saxpy` 的兩個指標加上 `restrict`，比較組語。哪一段消失了？
2. 把 `lag4` 的 4 改成 3、8、16，先猜 VF 再看 remark。猜錯的話，回頭想距離和 VF 的關係。
3. 寫一個迴圈計算陣列最大值，分別用 `int` 和 `float`。`float` 版為什麼可能失敗？（提示：NaN 和 `-0.0`。）
4. 用 `LVDEBUG=loop-vectorize` 看 `a[i] = b[2*i]` 的成本，和 `a[i] = b[i]` 相比貴在哪裡？

## 本章重點整理

- 向量化要過兩關：合法性問「能不能」，成本模型問「值不值」。remark 的文字告訴你卡在哪一關，但偶爾會誤導。
- VF 增加每條指令的工作量，IC 打斷相依鏈並填滿執行單元。加總迴圈的 IC 效果特別明顯。
- 沒有 `restrict` 時，編譯器會用 runtime check 賭一把；範圍算不出來才會放棄。
- VPlan 是產生 IR 之前的計畫。它讓編譯器可以比較多個候選，再挑便宜的執行。
- 你給的每個保證（`assume_safety`、`reassociate`、`static 1024`）都是契約，說錯了由你負責。

## 自我檢核

- [ ] 不看筆記，說出 `loop not vectorized` 和 `not beneficial` 的差別，以及各自的下一步
- [ ] 解釋為什麼 VF 不變、IC 從 1 變 2，加總迴圈會快一倍
- [ ] 有人說「浮點向量化會損失精度」，你怎麼用本章的例子修正這句話？
- [ ] 為什麼「找到就離開」的迴圈需要證明整段記憶體可讀？
- [ ] 想一個你寫過的熱迴圈，它最可能卡在哪一種阻礙？

## 延伸閱讀

### 官方文件

- **[Auto-Vectorization in LLVM](https://llvm.org/docs/Vectorizers.html)**
  - **讀哪裡**：「Diagnostics」與「Features」兩節，逐項對照你的迴圈屬於哪一種
  - **能學到什麼**：本章沒列出的 pointer induction、混合型別、函式呼叫的支援情況
  - **前提知識**：讀過本章即可
- **[Vectorization Plan](https://llvm.org/docs/VectorizationPlan.html)**
  - **讀哪裡**：「High-level Design」和「Definitions」
  - **能學到什麼**：VPlan 的設計目標，以及 recipe、region 等名詞的正式定義
  - **前提知識**：LLVM IR 與 CFG（[Ch 3](./03-llvm-ir.md)、[Ch 4](./04-cfg-dominance-ssa.md)）

### 演講

- **[VPlan: Status Update and Future Roadmap](https://www.youtube.com/watch?v=SzGP4PgMuLE)** — Ayal Zaks、Florian Hahn，LLVM Developers' Meeting（2023）
  - **讀哪裡**：整場，重點是 VPlan 如何逐步接手原本的決策
  - **能學到什麼**：為什麼一個 pass 的重構要花這麼多年，以及接下來的方向
  - **前提知識**：本章的 VPlan 一節

### 書籍

- **《Optimizing Compilers for Modern Architectures》** — Allen、Kennedy（Morgan Kaufmann，2001）
  - **讀哪裡**：談向量化與 if-conversion 的章節
  - **能學到什麼**：合法性判斷的完整理論。硬體例子已舊，理論仍然適用
  - **前提知識**：[Ch 11](./11-dependence-analysis.md) 的距離與方向向量

迴圈向量化要有迴圈才能動手。如果程式是四行長得很像的直線程式碼呢？下一章換一個方向找平行度。

→ [Ch 16 — SLP 向量化](./16-slp-vectorization.md)
