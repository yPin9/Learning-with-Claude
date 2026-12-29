# Ch 2 — 讀懂編譯器輸出：組語與 optimization remarks

> **目標**：拿到一個迴圈，能從組語看出編譯器做了什麼，從 remarks 查出它為什麼沒做別的，再用不會騙人的方式量出差別。

> **環境**：LLVM/Clang 23.1.8、perf 7.4.0，x86-64 Linux（WSL2）、Ryzen 7 5700G。先執行 `source ~/advopt/env.sh`（見 [Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

[Ch 1](./01-optimization-overview.md) 說過，編譯器可以刪掉、改寫、重排你的程式。這表示**原始碼不能告訴你 CPU 實際做了什麼**。

早年要知道答案，只有兩條路：讀組語，或讀編譯器原始碼。前者看得到結果，看不到理由。你會看到迴圈沒有向量化，卻不知道該改哪裡。後者對大多數人不實際。所以現代編譯器多了第三條路：讓最佳化器在編譯時說明自己做了什麼、放棄了什麼、為什麼放棄。

## 先建立直覺

把編譯器想成一間修車廠。你有四種方式了解它做了什麼：

```
              你想知道的事                  去看什麼

  結果    「車子現在長什麼樣？」       組語        clang -S
  理由    「為什麼沒換輪胎？」         remarks     -Rpass 系列
  預測    「理論上能跑多快？」         llvm-mca    靜態估計
  事實    「實際跑多快？」             量測        計時、perf
```

四個答案可能互相矛盾，矛盾的地方通常就是重點。這一章用同一個加總迴圈，把四種都走一遍。

## 讀組語的最低限度

你不用會寫組語，只要能認出「迴圈在哪、每圈做什麼、有沒有碰記憶體」。本書用 Intel 語法（`-masm=intel`），目的地寫在左邊：`add eax, 5` 是 `eax += 5`。

**暫存器**。x86-64 Linux 的呼叫慣例：

| 用途 | 暫存器 |
|---|---|
| 整數與指標參數 1–6 | `rdi`、`rsi`、`rdx`、`rcx`、`r8`、`r9` |
| 整數回傳值 | `rax` |
| 浮點參數與回傳值 | `xmm0` 起 |
| 堆疊頂端 / 可能當框架指標 | `rsp` / `rbp` |

`eax` 是 `rax` 的低 32 位元，`edi` 是 `rdi` 的低 32 位元，依此類推。C 的 `int` 用 32 位元名稱，指標用 64 位元名稱。

**指令**。先認得這些就夠讀本章：

| 指令 | 意思 |
|---|---|
| `mov a, b` | `a = b` |
| `add` / `sub` / `inc` | 加、減、加 1 |
| `xor eax, eax` | 把 `eax` 清成 0 的慣用寫法 |
| `lea a, [x + 4*y]` | 只算位址不讀記憶體，常被借來做算術 |
| `cmp a, b` 加 `jl` / `jne` / `jge` | 比較後，小於／不等於／大於等於就跳 |
| `movdqu`、`paddd` | 一次搬／加 4 個 32 位元整數 |

**記憶體**。中括號就是讀寫記憶體：`dword ptr [rdi + 4*rdx]` 是位址 `rdi + 4*rdx` 的 4 bytes。`rdi` 是陣列 `a`、`rdx` 是 `i`，那它就是 `a[i]`；4 是 `sizeof(int)`。

**找迴圈**：找一個往回跳的跳躍，它的目標標籤就是迴圈開頭。clang 還會在標籤旁邊註明 `Inner Loop Header`。

## 同一個迴圈的三種樣子

```c
/* sum.c */
int sum(const int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += a[i];
    return s;
}
```

### -O0：照字面翻譯

```console
$ clang -O0 -S -masm=intel -fno-asynchronous-unwind-tables -o - sum.c
```

```asm
	...
.LBB0_1:                                # =>This Inner Loop Header: Depth=1
	mov	eax, dword ptr [rbp - 20]       ; 讀 i
	cmp	eax, dword ptr [rbp - 12]       ; 和 n 比
	jge	.LBB0_4
	mov	rax, qword ptr [rbp - 8]        ; 讀指標 a
	movsxd	rcx, dword ptr [rbp - 20]   ; 再讀一次 i
	mov	eax, dword ptr [rax + 4*rcx]    ; a[i]
	add	eax, dword ptr [rbp - 16]       ; 加上 s
	mov	dword ptr [rbp - 16], eax       ; 寫回 s
	mov	eax, dword ptr [rbp - 20]
	add	eax, 1
	mov	dword ptr [rbp - 20], eax       ; 寫回 i
	jmp	.LBB0_1
```

（中文註解是我們加的，也刪掉了幾行區塊註解。）每個變數都住在堆疊上，`[rbp - 20]` 就是 `i`。每次使用都重讀，每次修改都寫回。這對除錯器很友善：任何時刻停下來，記憶體裡都是最新的值。

### -O2 但關掉向量化與展開

```console
$ clang -O2 -fno-vectorize -fno-unroll-loops -S -masm=intel -o - sum.c
```

```asm
sum:
	test	esi, esi
	jle	.LBB0_1                         ; n <= 0，直接回傳 0
	mov	ecx, esi
	xor	eax, eax                        ; s = 0
	xor	edx, edx                        ; i = 0
.LBB0_4:                                # =>This Inner Loop Header: Depth=1
	add	eax, dword ptr [rdi + 4*rdx]    ; s += a[i]
	inc	rdx
	cmp	rcx, rdx
	jne	.LBB0_4
	ret
```

每圈從 12 條指令變成 4 條。變數搬進暫存器，唯一碰記憶體的是真正要讀的 `a[i]`。判斷也從迴圈開頭移到結尾，每圈少一次跳躍。

### 一般的 -O2：向量化

```asm
.LBB0_5:                                # =>This Inner Loop Header: Depth=1
	movdqu	xmm2, xmmword ptr [rdi + rsi]
	paddd	xmm1, xmm2                  ; 4 個一起加
	movdqu	xmm2, xmmword ptr [rdi + rsi + 16]
	paddd	xmm0, xmm2                  ; 另外 4 個
	add	rsi, 32
	cmp	rax, rsi
	jne	.LBB0_5
```

`xmm` 是 128 位元，裝得下 4 個 `int`。每圈處理 8 個元素，所以指標前進 32 bytes。它用 `xmm0`、`xmm1` 兩個累加器，迴圈結束後再合併成一個數字。完整輸出還包含一個處理剩餘元素的普通迴圈，負責 `n` 不是 8 的倍數的情況。

## Remarks：請編譯器說明理由

Clang 有三個旗標，參數都是**正規表示式**，用來比對 pass 名稱：

| 旗標 | 回答的問題 |
|---|---|
| `-Rpass=<regex>` | 哪些最佳化**成功**了？ |
| `-Rpass-missed=<regex>` | 哪些**沒做**？ |
| `-Rpass-analysis=<regex>` | 分析過程中發現了什麼？通常是失敗原因 |

用三個迴圈試試，每個有不同的命運。存成 `scale.c`：

```c
extern int step(int);

void scale(float *dst, const float *src, const float *k, int n) {
    for (int i = 0; i < n; i++)
        dst[i] = src[i] * *k;
}

float total(const float *a, int n) {
    float s = 0;
    for (int i = 0; i < n; i++)
        s += a[i];
    return s;
}

int walk(const int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += step(a[i]);
    return s;
}
```

```console
$ clang -O2 -Rpass=loop-vectorize -c scale.c -o /dev/null
scale.c:4:5: remark: vectorized loop (vectorization width: 4, interleaved count: 2) [-Rpass=loop-vectorize]
    4 |     for (int i = 0; i < n; i++)
      |     ^
$ clang -O2 -Rpass-analysis=loop-vectorize -c scale.c -o /dev/null
scale.c:11:11: remark: loop not vectorized: cannot prove it is safe to reorder floating-point operations; allow reordering by specifying '#pragma clang loop vectorize(enable)' before the loop or by providing the compiler option '-ffast-math' [-Rpass-analysis=loop-vectorize]
   11 |         s += a[i];
      |           ^
scale.c:18:14: remark: loop not vectorized: call instruction cannot be vectorized [-Rpass-analysis=loop-vectorize]
   18 |         s += step(a[i]);
      |              ^
...
```

`vectorization width: 4` 是一個向量裝 4 個元素，`interleaved count: 2` 是一圈做兩組，和剛才在 `sum` 看到的結構相同。

兩個失敗的原因完全不同，處理方式也不同：

- `total`：浮點加法換順序，捨入結果可能改變。編譯器**有能力**做，但不被允許。你能接受誤差，就照它的建議允許重排。
- `walk`：迴圈裡呼叫外部函式。要讓編譯器看到 `step` 的定義，或把呼叫移出迴圈。

### 從 missed 找到能修的東西

`scale` 雖然向量化了，仍有東西沒做到：

```console
$ clang -O2 -Rpass-missed=licm -c scale.c -o /dev/null
scale.c:5:27: remark: failed to move load with loop-invariant address because the loop may invalidate its value [-Rpass-missed=licm]
    5 |         dst[i] = src[i] * *k;
      |                           ^
...
```

LICM（loop-invariant code motion，迴圈不變量外提）想把 `*k` 移到迴圈外，只讀一次。它放棄的理由是「迴圈可能改掉這個值」：`dst[i]` 和 `*k` 都是 `float`，寫入 `dst` 可能剛好寫到 `k`。

把參數改成 `float *restrict dst`，承諾 `dst` 不和別人重疊，另存成 `scale_r.c`：

重跑 `-Rpass='licm|loop-vectorize'`，這次出現 `remark: hoisting load [-Rpass=licm]`，迴圈也仍然向量化。

`scale` 從 77 條指令縮到 38 條。原本編譯器必須在迴圈前檢查陣列有沒有重疊，並另外保留一份沒有向量化的迴圈，以防真的重疊。有了承諾，這些都不用了。別名（aliasing）是 [Ch 7](./07-alias-analysis.md) 的主題。

## 底層機制：remarks 從哪裡來

```
 LLVM IR
   |
   v
 +-----------+   成功 / 放棄時   +-----------------------+
 |  某個 pass |  -------------->  | OptimizationRemark    |
 | (如 LICM)  |   附上原因與行號  | Passed/Missed/Analysis|
 +-----------+                   +-----------+-----------+
   |                                         |
   v                         +---------------+----------------+
 改寫後的 IR                 v                                v
                     終端機（-Rpass 過濾）       .opt.yaml（-fsave-optimization-record）
```

每個 pass 的程式碼在決定做或不做的那一刻，自己發出一筆紀錄。這解釋了 remarks 的三個性質：

- **沒有訊息不代表沒問題**。pass 作者沒寫，就不會有。它不是完整的紀錄。
- **同一行會重複出現**。LICM 在 `-O2` 裡跑好幾次，每次失敗都會說一次。上面 `scale` 的那句實際印了 8 次。
- **行號來自除錯資訊**。經過內聯之後，一行原始碼可能對應到多個地方。

### 專案變大時：存成檔案再看

終端機適合看一個函式。整個專案要存檔：

```console
$ clang -O2 -fsave-optimization-record -c scale.c -o scale.o    # 產生 scale.opt.yaml
```

檔案是 YAML 格式，每筆記錄有 pass 名稱、原始碼位置與說明文字。LLVM 附了一個把它轉成網頁的工具 opt-viewer，會把 remarks 標在原始碼旁邊。它需要 Ch 0 沒裝的 PyYAML：

```bash
~/advopt/venv/bin/pip install pyyaml pygments
V=~/advopt/llvm/share/opt-viewer
~/advopt/venv/bin/python $V/opt-stats.py scale.opt.yaml          # 統計各 pass 的筆數
~/advopt/venv/bin/python $V/opt-viewer.py -o html scale.opt.yaml # 產生 html/index.html
```

它把整份 YAML 讀進記憶體，專案很大時會慢。只想在命令列統計，可以用 `llvm-remarkutil count`。

### Compiler Explorer

[Compiler Explorer](https://godbolt.org/)（網址是 godbolt.org，由 Matt Godbolt 建立）是網頁版的即時對照工具：左邊打 C，右邊看組語，對應的行用同一種顏色標示。它適合快速比較不同編譯器、不同版本，以及把例子用連結分享給別人。編譯器視窗的選單還能打開 LLVM IR、optimization remarks 與控制流圖，選單名稱會隨改版變動。

它不適合量效能，因為你控制不了那台伺服器的狀況。另外，貼上去的程式碼會送到外部伺服器，公司的機密程式碼不要貼。

## 量測：先防止編譯器刪掉你的 benchmark

這是一個看起來合理、結果卻荒謬的 benchmark：

```c
/* bad.c：量不到東西的 benchmark */
/* 標頭檔與 now() 和下面的 good.c 相同 */
static unsigned work(unsigned n) {
    unsigned s = 0;
    for (unsigned i = 0; i < n; i++)
        s += i ^ (s >> 3);
    return s;
}

int main(void) {
    double t0 = now();
    work(100000000);
    double t1 = now();
    printf("%.0f ns\n", t1 - t0);
}
```

`-O0` 三次量到 0.28、0.32、0.47 秒；`-O2` 是 90、110、130 **奈秒**。

一億圈花 100 ns，等於一奈秒跑一百萬圈，不可能。`work` 的回傳值沒人用，整個呼叫被刪了，你量到的是計時器自己。

防止的方法是製造編譯器無法否認的「使用者」。空的 inline assembly 可以做到，而且不產生任何指令：

```c
/* good.c */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e9 + t.tv_nsec;
}

/* 告訴編譯器：p 指向的內容可能被讀走，也可能被改掉 */
static inline void escape(void *p) { __asm__ volatile("" : : "g"(p) : "memory"); }

/* 告訴編譯器：這個值有人用；而且它可能變了 */
#define KEEP(x) __asm__ volatile("" : "+r"(x))

__attribute__((noinline)) int sum(const int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += a[i];
    return s;
}

int main(void) {
    enum { N = 4096, INNER = 20000, REPEAT = 11 };   /* 16 KiB，放得進 32 KiB 的 L1d */
    int *a = malloc(N * sizeof *a);
    for (int i = 0; i < N; i++) a[i] = rand() % 100;

    double best = 1e30;
    int last = 0;
    for (int r = 0; r < REPEAT; r++) {
        double t0 = now();
        for (int k = 0; k < INNER; k++) {
            escape(a);
            int s = sum(a, N);
            KEEP(s);
            last = s;
        }
        double t = (now() - t0) / INNER;
        if (t < best) best = t;
    }
    printf("sum=%d  best=%.1f ns/call  %.3f ns/element\n", last, best, best / N);
    free(a);
}
```

每個設計各擋一種作弊：

| 寫法 | 擋掉什麼 |
|---|---|
| `KEEP(s)` | 結果沒人用，所以整段刪除 |
| `escape(a)` | 陣列沒變，所以 20,000 次呼叫只算一次 |
| `noinline` | `sum` 被內聯後，和外層迴圈混在一起最佳化 |
| `rand()` | 內容在編譯時已知，直接算出答案 |
| 取 11 次最小值 | 其他程式造成的干擾 |

用 `perf stat -e cycles:u,instructions:u` 同時收集計數器。總共處理了 4096 × 20000 × 11，約 9.01 億個元素，除下來得到：

| 編譯選項 | 每元素指令數 | 每元素週期數 | 每元素時間（最佳） |
|---|---|---|---|
| `-O0` | 12.0 | 7.8 | 2.34 ns |
| `-O2 -fno-vectorize -fno-unroll-loops` | 4.0 | 2.1 | 0.59 ns |
| `-O2`（SSE2，每圈 8 個元素） | 0.88 | 0.28 | 0.068 ns |
| `-O2 -march=native`（AVX2） | 0.23 | 0.094 | 0.020 ns |

指令數的 12 和 4，正好等於我們在組語裡數到的條數。**組語和計數器對得上，才能相信自己在量對的東西。**

## llvm-mca：不執行就估計速度

`llvm-mca`（Machine Code Analyzer）讀一段組語，假設它無限重複，依 CPU 模型模擬每條指令何時能執行。把剛才的純量迴圈存成 `loop.s`：

```asm
    .intel_syntax noprefix
.L:
    add eax, dword ptr [rdi + 4*rdx]
    inc rdx
    cmp rcx, rdx
    jne .L
```

```console
$ llvm-mca -mcpu=znver3 loop.s
Iterations:        100
Instructions:      400
Total Cycles:      107
Total uOps:        400

Dispatch Width:    6
uOps Per Cycle:    3.74
IPC:               3.74
Block RThroughput: 0.8
...
[1]    [2]    [3]    [4]    [5]    [6]    Instructions:
 1      5     0.33    *                   add	eax, dword ptr [rdi + 4*rdx]
 1      1     0.25                        inc	rdx
 1      1     0.25                        cmp	rcx, rdx
 1      1     0.50                        jne	.L
```

先看三個數字：

- **Total Cycles / Iterations**：107 / 100，約 1.07 週期一圈。這是最直接的答案。
- **IPC**（instructions per cycle）：每週期完成幾條指令。
- 表格的 `[2]` 是**延遲**（latency，結果多久後可用），`[3]` 是**倒數吞吐量**（reciprocal throughput，連續執行同一種指令時，平均幾個週期能開始一條）。`znver3` 是這顆 CPU 的架構 Zen 3。

`add` 含記憶體讀取的延遲是 5，為什麼一圈只要約 1 個週期？因為下一圈的**讀取**不必等上一圈的結果，它們可以重疊進行。真正必須排隊的，只有對 `eax` 的加法和 `rdx` 的遞增，各 1 週期。

### 預測和事實不符時

| 迴圈 | llvm-mca 預測 | 實測 |
|---|---|---|
| 純量，每元素一圈 | 1.07 週期 | 2.1 週期 |
| SSE2，8 個元素一圈 | 1.28 週期 | 2.2 週期 |

兩個都慢了約一倍。先別急著怪雜訊。[Ch 0](./00-environment-setup.md) 的校準顯示計數器是準的，而最短的 `dec`/`jne` 迴圈在這台機器上每圈也要約 2.1 週期。於是有個假說：**瓶頸是每圈一次的往回跳躍**，和加法無關。

好的假說可以被推翻。如果它成立，把純量迴圈展開 8 倍、讓 8 個元素分攤一次跳躍，每元素就該接近 1 週期，也就是加法相依鏈的下限。只關掉向量化、保留展開來驗證（`clang -O2 -fno-vectorize`）：

| 純量版本 | 每元素指令數 | 每元素週期數 |
|---|---|---|
| 不展開 | 4.0 | 2.2 |
| 展開 8 倍 | 1.38 | 1.03 |

假說成立。llvm-mca 沒有錯，它的文件說明自己不模擬指令擷取這類前端行為，跳躍的成本不在模型裡。**預測和事實不符的地方，就是你學到東西的地方。**

llvm-mca 還假設所有記憶體存取都命中 L1 cache、分支都預測正確。迴圈會大量 cache miss 時，它的數字沒有參考價值。更深入的用法見 [perf_bench 的 llvm-mca 章](../../systems/perf_bench/08-llvm-mca.md)。

## 對比與取捨

| 工具 | 優點 | 缺點 | 什麼時候用 |
|---|---|---|---|
| 組語 | 唯一的真相 | 沒有理由，量大難讀 | 確認熱迴圈的最終樣子 |
| remarks | 有理由、有行號 | 不完整，重複訊息多 | 「為什麼沒向量化？」 |
| Compiler Explorer | 即時、好分享 | 不能量測、不能放機密 | 比較小片段與版本 |
| llvm-mca | 不用跑，指出瓶頸 | 不知道 cache 與分支預測 | 比較同一個迴圈的兩種寫法 |
| 實際量測 | 反映真實情況 | 雜訊、容易量錯 | 最終決定 |

建議順序：量測找到熱點，看組語，用 remarks 查原因，修改，再量一次。不要從 remarks 開始，大部分 missed 出現在不重要的程式碼上。

## 踩雷集錦

1. **「指令少就比較快」**：上面 `-O2` 的 `sum` 全函式指令數比純量版多，卻快了 8 倍。要看迴圈每圈處理多少資料，不是看程式碼長度。
2. **「向量化成功就沒事了」**：`scale` 向量化成功，但有多餘的重疊檢查和備用迴圈。成功的 remark 不代表最好的結果。
3. **「用 `volatile` 防止刪除就好」**：把累加變數宣告成 `volatile`，每次加法都會真的寫記憶體，也阻止向量化。你量到的是另一支程式。用 `KEEP` 這種只在邊界生效的寫法。
4. **「missed 都要修」**：很多 missed 是正確的決定，例如成本模型判斷不划算。先確認那行在熱點上。
5. **只比較 `-O0` 的速度**：`-O0` 的瓶頸是反覆讀寫堆疊，和真正出貨的程式不同。在 `-O0` 比出來的寫法優劣，到 `-O2` 常常消失或反轉。

## 進階：再往深一層

**延遲鏈（dependency chain）決定下限。** 把 `s += a[i]` 換成 `s = s * a[i] + 1`，每圈只多一條指令：`add` 變成 `imul eax, dword ptr [rdi + 4*rdx]` 加 `inc eax`。

`llvm-mca -mcpu=znver3 -bottleneck-analysis` 給出 100 圈 706 週期，每圈約 7 週期，IPC 從 3.74 掉到 0.71。報告把 `eax` 標成迴圈之間相依的關鍵路徑：每圈的乘法都要等上一圈的結果，CPU 有再多執行單元也用不上。

這是「看指令數」和「看相依性」的差別，也是 Part 2 的伏筆：很多迴圈轉換的目的，就是打斷或縮短這種鏈。

## 動手練習

1. 在 `total` 的迴圈前加上 `#pragma clang loop vectorize(enable)`，用 `-Rpass=loop-vectorize` 確認它向量化了。想一想：你承諾了什麼？
2. 從 `good.c` 拿掉 `escape(a)`，再拿掉 `noinline`，用 `-O2` 編譯執行，每次都觀察時間變化。只有 `noinline` 為什麼不夠？

<details>
<summary>參考答案</summary>

練習 1：你承諾可以接受加法順序改變，也就是最後幾位的捨入可能不同。編譯器照樣會產生正確的加總，只是不保證和逐個相加完全相同。

練習 2：書中環境只拿掉 `escape(a)`，就變成 0.6 ns 一次呼叫。`noinline` 擋不住：LLVM 仍會分析 `sum` 的本體，發現它只讀記憶體、沒有副作用，於是兩次呼叫之間記憶體沒變時，結果可以重用。`noinline` 只禁止把內容搬進來，不禁止編譯器了解它。

</details>

## 本章重點整理

- 組語告訴你結果，remarks 告訴你理由，llvm-mca 給預測，量測給事實。四者互相核對。
- Remark 是 pass 自己發出的紀錄，會重複，也不完整。
- Benchmark 要讓輸入不可預測、結果有人使用，並用已知答案的程式校準。

## 自我檢核

- [ ] 給你一段沒看過的 `-O2` 組語，你會怎麼找到主要迴圈，並判斷每圈處理幾個元素？
- [ ] 同事說「我這個迴圈跑一億圈只要 100 ns」，你會怎麼回應？
- [ ] 不看筆記，說明 `KEEP` 和 `escape` 各防止哪一種刪除
- [ ] llvm-mca 預測 1 週期，實測 10 週期。列出至少三個可能原因

## 延伸閱讀

### 官方文件

- **[Clang User's Manual](https://clang.llvm.org/docs/UsersManual.html)**
  - **讀哪裡**：「Options to Emit Optimization Reports」
  - **學到什麼**：三個 `-Rpass` 旗標的正式說明與限制
  - **前提知識**：本章的 remarks 一節
- **[llvm-mca](https://llvm.org/docs/CommandGuide/llvm-mca.html)**
  - **讀哪裡**：「HOW LLVM-MCA WORKS」與「Timeline View」
  - **學到什麼**：每個欄位的意義，以及它**沒有**模擬什麼
  - **前提知識**：延遲與吞吐量的差別

### 工具與資料

- **[uops.info](https://uops.info/table.html)**
  - **讀哪裡**：搜尋 `IMUL`，比較不同架構的延遲與吞吐量
  - **學到什麼**：用實測資料檢查 llvm-mca 的模型。對應論文是 Abel 與 Reineke 的 ASPLOS 2019 論文
  - **前提知識**：本章的 llvm-mca 一節
- **[Google Benchmark User Guide](https://github.com/google/benchmark/blob/main/docs/user_guide.md)**
  - **讀哪裡**：「Preventing Optimization」
  - **學到什麼**：`DoNotOptimize` 與 `ClobberMemory`，就是本章 `KEEP` 與 `escape` 的成熟版本
  - **前提知識**：看得懂一點 C++

讀組語能看到結果，但最佳化真正發生在更早的地方：LLVM IR。下一章學會讀它。

→ [Ch 3 LLVM IR 讀寫](./03-llvm-ir.md)
