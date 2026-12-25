# 練習 B — 把矩陣乘法從 naive 一路優化

> **目標**：把 Ch 10–17 的工具用在同一個問題上。你會寫出五個版本的矩陣乘法，每一步都先預測、再改寫、再驗證結果正確、最後用計數器確認快在哪裡。

> **環境**：LLVM/clang 23.1.8、perf 7.4.0，WSL2 Ubuntu 22.04，Ryzen 7 5700G（AVX2 + FMA，L1d 32 KiB、L2 512 KiB、共用 L3 16 MiB）。解答用到 AVX2 intrinsics，需要支援 AVX2 與 FMA 的 x86-64。文中時間在有其他負載的機器上量測，請看倍數，不要看絕對值。

## 背景與動機

矩陣乘法是科學計算和神經網路的核心，也是最適合練習的題目：三層迴圈、沒有分支、運算量固定，快慢完全取決於你怎麼安排記憶體與暫存器。

[Ch 12](./12-loop-transformations.md) 已經用矩陣轉置和簡單的雙層迴圈示範過 interchange 與 tiling，也看到 LLVM 對 `matmul` 的回覆：`Only inner loops with induction or reduction PHI nodes can be interchanged currently`。編譯器不替你做，這次你自己做，並且走到 Ch 12 沒去的地方：把一小塊結果整段時間留在暫存器裡。

同一個 n = 1000 的乘法，參考解答的第一版要 1.14 秒，最後一版 0.043 秒，都是單執行緒，差約 27 倍。

## 任務規格

| 項目 | 規格 |
|---|---|
| 運算 | `C += A * B`，注意是**累加**，不是覆寫 |
| 資料 | `double`、row-major、方陣 `n × n`，三個陣列互不重疊 |
| 介面 | `void f(int n, const double *A, const double *B, double *C)` |
| 尺寸 | 任何 `n >= 1` 都要對，不能假設是區塊大小的倍數 |
| 驗收：正確 | 小整數輸入時，和 naive 版**逐位元相同**；AddressSanitizer 沒有錯誤 |
| 驗收：效能 | n = 2000 時，tiled 至少比 ikj-vec 快 2 倍；n = 1000 時，最後一版至少比 naive 快 15 倍 |
| 禁止 | BLAS 或其他函式庫、多執行緒、`-ffast-math` |

五個版本：

1. **naive**：`i, j, k` 順序，照定義寫
2. **ikj-scalar**：只換迴圈順序，禁止向量化
3. **ikj-vec**：同樣的迴圈，讓編譯器向量化
4. **tiled**：加上 tiling
5. **blocked**：packing + 暫存器區塊（micro-kernel）

第 1、2 版要用 pragma 關掉向量化。否則「換順序」和「向量化」的效果混在一起，分不出誰的功勞：

```c
#pragma clang loop vectorize(disable) interleave(disable) unroll(disable)
```

## 期望輸出範例

不帶參數時跑正確性測試：

```
$ ./matmul
ikj-scalar  ok
ikj-vec     ok
tiled       ok
blocked     ok
```

帶參數時計時（尺寸、版本、重複次數）：

```
$ ./matmul 512 blocked 3
n=512   blocked         6.13 ms   43.80 GFLOP/s
```

GFLOP/s 是每秒幾十億次浮點運算。`n × n × n` 次乘法加上同樣多的加法，所以總量是 `2n³`。用它可以跨尺寸比較：理想的程式不管 n 多大，數字都差不多。

如果某版有錯，測試要指出最小的失敗尺寸。這是故意讓 tiled 漏掉最後一圈的結果：

```
tiled       FAIL at n=1
```

## 為什麼可以要求逐位元相同

浮點加法換順序，結果可能不同（[Ch 15](./15-loop-vectorization-vplan.md) 有例子）。那重排迴圈之後要怎麼驗證？

用小整數當輸入。`A`、`B` 的元素在 -10 到 10 之間，乘積絕對值不超過 100，n = 300 時總和不超過三萬多。`double` 能精確表示到 `2^53` 的整數，所以每一步都沒有捨入，任何順序都得到同一個答案。只要不同，就是你的 bug，不是浮點誤差。

`C` 的初始值也要隨機、不可以全部是 0，才抓得到「忘記累加」。

## 如果你卡住了

1. **第 2 步怎麼換順序？** 寫出三個陣列在最內層迴圈的 stride。`j` 在最內層時，哪些陣列是連續的？
2. **第 3 步沒有向量化？** 看 `-Rpass-analysis=loop-vectorize`。最內層的 `A[i*n+k]` 是不是每圈都重讀？提到迴圈外面，並加上 `restrict`。
3. **第 4 步該切哪幾層？** 最內兩層一次走過整個 B，它是最大的重用對象。問自己：哪一塊 B 會被下一個 `i` 再用到？那一塊要放得進哪一層 cache？
4. **第 5 步的 kernel 該多大？** AVX2 有 16 個向量暫存器。列出 kernel 同時需要活著的值：C 的累加、B 的幾個向量、A 廣播出來的一個。加起來不能超過 16。
5. **第 5 步的邊緣怎麼辦？** 不要寫一堆特殊尺寸的 kernel。把不足的部分補零，讓同一個 kernel 算進暫存的小塊，再把有效部分加回 C。

## 實作步驟建議

### Step 1：測試框架與 naive

先寫 `check()` 和計時，再寫 naive。之後每一版都靠它們。尺寸要涵蓋 1、奇數、質數、區塊大小的前後一個（63、64、65 這種）。

量計數器，n = 1000，除以內層總次數 `n³`：

```
n=1000        cycles    instr   L1miss   dmdDRAM   (per n^3)
naive         4.4595   6.0075   1.1382   0.0010
```

四欄分別是 cycles、指令數、L1 miss、等 DRAM 的次數。每次內層迭代有 1.14 次 L1 miss。先想想這個 1 從哪來，再看下一步。

### Step 2：換迴圈順序

naive 的內層是 `B[k*n+j]`，每圈跳一整列，也就是 8000 bytes，每次都是新的 cache line。換成 `i, k, j`：

| 順序 | A 的 stride | B 的 stride | C 的 stride |
|---|---|---|---|
| i, j, **k** | 1 | n | 0 |
| i, k, **j** | 0 | 1 | 1 |

預測：B 和 C 都連續，每條 line 有 8 個 `double`，而 C 剛讀完又寫回同一處。B 每圈貢獻 1/8 = 0.125 次 miss，C 的那一列只有 8 KB，會留在 L1。

```
ikj-scalar    2.0375   6.0048   0.1284   0.0001
```

L1 miss 從 1.14 降到 0.128，和預測的 0.125 相符。指令數一模一樣，cycles 卻少了一半以上，**省下的全是等待**。

### Step 3：向量化

拿掉 pragma、加上 `restrict`。remark 應該說：

```
vectorized loop (vectorization width: 4, interleaved count: 4)
```

```
ikj-vec       0.5788   0.9660   0.1275   0.0007
```

指令數降到六分之一，cycles 降到約 1/3.5。miss 沒有變：向量化不減少資料量，它讓你更快抵達「等記憶體」這件事。

n = 1000 時 B 是 8 MB，大部分還留在 L3。換成 n = 2000，B 變成 32 MB，超過整個 L3：

```
n=2000        cycles    instr   L1miss   dmdDRAM   (per n^3)
ikj-scalar    2.9273   6.0024   0.1433   0.0012
ikj-vec       1.9616   0.9450   0.1701   0.0198
```

這次只快 1.5 倍。同一段程式，向量化有多大用處，取決於資料在哪一層。**這是要先修記憶體、再榨計算的理由。**

### Step 4：tiling

對每個 `i` 都要從頭走過一次 B，等 `i + 1` 回來時，前面的早就被擠出 L2 了；n = 2000 時連 L3 也留不住。

把 k 和 j 切塊，讓一塊 B 能放進 L2。解答選 `64 × 512` 個 `double`，剛好 256 KiB，是 L2 的一半：

```c
for (jj) for (kk)                    /* 選定一塊 B */
    for (i = 0; i < n; i++)          /* 每個 i 都重用同一塊 */
        for (k in 塊) for (j in 塊) ...
```

合法嗎？累加的順序變了，但整體仍是同一組乘積加到同一格。`C[i][j]` 的相依在 k 方向上是 `(=, <, =)`，每個分量都不為負，符合 [Ch 12](./12-loop-transformations.md) 的 tiling 條件。而且每一格的 k 仍然由小到大，累加順序和 naive 相同。

```
n=2000        cycles    instr   L1miss   dmdDRAM   (per n^3)
ikj-vec       1.9616   0.9450   0.1701   0.0198
tiled         0.5767   0.9700   0.1414   0.0011
```

L1 miss 只少一點（這塊本來就比 L1 大），等 DRAM 的次數降到約 1/18，cycles 降到約 1/3.4。

n = 1000 時收益小得多，0.58 變成 0.49，因為 L3 本來就接住了大部分。但別太放心：同一份程式在機器很忙、L3 被別人佔用時重測，n = 1000 的 ikj-vec 惡化到 3.82，tiled 只到 0.78。**tiling 讓效能不再依賴搶不搶得到 L3。**

### Step 5：packing 與 micro-kernel

tiled 還有兩個浪費：

- 每做一次乘加，就要讀一次 C、寫一次 C。瓶頸變成 L1 的讀寫，不是乘法器。
- B 的一塊散在 64 列裡，每列相隔 8000 bytes，會佔很多分頁，也容易撞在同一組 cache set。

**Register blocking** 解決第一點：一次算 C 的 `4 × 12` 小塊，累加整整 `KC = 256` 個 k，期間 C 完全住在暫存器裡。

```
                 12 欄（3 個 ymm）
              ┌──────────────┐
        4 列  │ r00 r01 r02  │      12 個暫存器放 C 的累加
              │ r10 r11 r12  │    +  3 個放 B 的一列
              │ r20 r21 r22  │    +  1 個放 A 的廣播值
              │ r30 r31 r32  │    = 16 個，全部用滿
              └──────────────┘
```

**Packing** 解決第二點：先把要用的 A、B 區塊抄到連續的緩衝區，排成 kernel 讀取的順序。抄一次要 `n²` 級的工作，之後被重複使用 `n` 級的次數，所以划算。

為什麼是 4 × 12，不是 8 × 8？FMA 的延遲在 Zen 3 是 4 個 cycle，每個 cycle 可以開始 2 條，所以至少要 8 條獨立的累加鏈才能餵飽它。4 × 12 有 12 條，暫存器剛好用完。8 × 8 需要 16 個累加暫存器，B 和 A 就沒地方放。

```
n=1000        cycles    instr   L1miss   dmdDRAM   (per n^3)
blocked       0.1867   0.4558   0.0226   0.0001
```

每次乘加只要 0.19 個 cycle。理論下限是 0.125（每個 cycle 兩條 FMA，每條做 4 組），已經到了三分之二，而且 n = 2000 時仍有 0.196。

確認 kernel 沒有把暫存器溢出到堆疊：

```bash
objdump -d matmul --no-show-raw-insn | grep -B3 -A8 -m1 'vfmadd231pd.*ymm15'
```

```asm
	vmovapd (%rbx),%ymm0
	vbroadcastsd (%r11),%ymm15
	vmovapd 0x20(%rbx),%ymm13
	vmovapd 0x40(%rbx),%ymm14
	vfmadd231pd %ymm0,%ymm15,%ymm12
	vfmadd231pd %ymm13,%ymm15,%ymm11
	vfmadd231pd %ymm15,%ymm14,%ymm10
	vbroadcastsd 0x8(%r11),%ymm15
	...
```

核心裡只有讀 A、讀 B 和 FMA，沒有對 `(%rsp)` 的存取。

### Step 6：整理數字

取最小值，單執行緒，單位是 ms：

| 版本 | n = 512 | n = 1000 | n = 1024 | n = 2000 | n = 2000 的 GFLOP/s |
|---|---|---|---|---|---|
| naive | 355 | 1140 | **5459** | 未測 | — |
| ikj-scalar | 55.8 | 506 | 503 | 5774 | 2.77 |
| ikj-vec | 14.4 | 148 | 165 | 3807 | 4.20 |
| tiled | 13.1 | 118 | 129 | 989 | 16.18 |
| blocked | 5.9 | 42.6 | 49.1 | 332 | 48.15 |

兩個地方值得解釋：

**naive 在 1024 比 1000 慢將近五倍**，運算量只多 7%。n = 1024 時，B 的一欄每次跳 8192 bytes，剛好是 4096 的倍數，整欄落在 L1 的同一組，只有 8 個位子。這就是 [Ch 17](./17-cache-data-layout.md) 說的 conflict miss，L2 也有同樣的問題。blocked 先抄到連續緩衝區，所以幾乎不受影響。

**n = 512 時 tiled 和 ikj-vec 幾乎一樣。** 資料還不夠大，切塊沒有東西可省。驗收規格用 n = 2000 檢查 tiling，就是這個原因。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作：matmul.c</summary>

```c
/* 練習 B 參考解答：C += A * B，方陣、row-major、double */
#include <immintrin.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef void (*mm_fn)(int n, const double *A, const double *B, double *C);
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define NOINLINE __attribute__((noinline))

/* 對照組：照定義寫，故意禁止向量化與展開 */
NOINLINE void mm_naive(int n, const double *A, const double *B, double *C) {
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            double s = C[i * n + j];
#pragma clang loop vectorize(disable) interleave(disable) unroll(disable)
            for (int k = 0; k < n; k++)
                s += A[i * n + k] * B[k * n + j];
            C[i * n + j] = s;
        }
}

/* Step 2：只換迴圈順序，一樣禁止向量化，才能分開看 cache 的效果 */
NOINLINE void mm_ikj_scalar(int n, const double *A, const double *B, double *C) {
    for (int i = 0; i < n; i++)
        for (int k = 0; k < n; k++) {
            double a = A[i * n + k];
#pragma clang loop vectorize(disable) interleave(disable) unroll(disable)
            for (int j = 0; j < n; j++)
                C[i * n + j] += a * B[k * n + j];
        }
}

/* Step 3：同一份迴圈，restrict + 讓編譯器向量化 */
NOINLINE void mm_ikj_vec(int n, const double *restrict A,
                         const double *restrict B, double *restrict C) {
    for (int i = 0; i < n; i++)
        for (int k = 0; k < n; k++) {
            double a = A[i * n + k];
            for (int j = 0; j < n; j++)
                C[i * n + j] += a * B[k * n + j];
        }
}

/* Step 4：tiling。k、j 方向切塊，讓一塊 B 留在 L2 裡重複使用 */
enum { TK = 64, TJ = 512 };              /* 64*512*8 bytes = 256 KiB */
NOINLINE void mm_tiled(int n, const double *restrict A,
                       const double *restrict B, double *restrict C) {
    for (int jj = 0; jj < n; jj += TJ)
        for (int kk = 0; kk < n; kk += TK) {
            int jmax = MIN(jj + TJ, n), kmax = MIN(kk + TK, n);
            for (int i = 0; i < n; i++)
                for (int k = kk; k < kmax; k++) {
                    double a = A[i * n + k];
                    for (int j = jj; j < jmax; j++)
                        C[i * n + j] += a * B[k * n + j];
                }
        }
}

/* Step 5：register blocking。MR x NR 的 C 小塊整段時間住在暫存器裡 */
enum { MR = 4, NR = 12, KC = 256, MC = 72, NC = 4080 };

/* 把 B 的一個 kc x nc 區塊重排成每片 NR 欄寬、連續的 panel，不足補 0 */
static void pack_B(int kc, int nc, const double *B, int ldb, double *P) {
    for (int j = 0; j < nc; j += NR) {
        int w = MIN(NR, nc - j);
        for (int k = 0; k < kc; k++) {
            for (int x = 0; x < w; x++) *P++ = B[k * ldb + j + x];
            for (int x = w; x < NR; x++) *P++ = 0;
        }
    }
}
static void pack_A(int mc, int kc, const double *A, int lda, double *P) {
    for (int i = 0; i < mc; i += MR) {
        int h = MIN(MR, mc - i);
        for (int k = 0; k < kc; k++) {
            for (int y = 0; y < h; y++) *P++ = A[(i + y) * lda + k];
            for (int y = h; y < MR; y++) *P++ = 0;
        }
    }
}

/* C[0:4, 0:12] += Ap(4 x kc) * Bp(kc x 12)；用掉 12+3+1 = 16 個 ymm */
static inline void kernel_4x12(int kc, const double *restrict a,
                               const double *restrict b,
                               double *restrict c, int ldc) {
    __m256d r[MR][3];
    for (int i = 0; i < MR; i++)
        for (int v = 0; v < 3; v++)
            r[i][v] = _mm256_setzero_pd();
    for (int k = 0; k < kc; k++) {
        __m256d b0 = _mm256_load_pd(b), b1 = _mm256_load_pd(b + 4),
                b2 = _mm256_load_pd(b + 8);
#pragma clang loop unroll(full)
        for (int i = 0; i < MR; i++) {
            __m256d ai = _mm256_broadcast_sd(a + i);
            r[i][0] = _mm256_fmadd_pd(ai, b0, r[i][0]);
            r[i][1] = _mm256_fmadd_pd(ai, b1, r[i][1]);
            r[i][2] = _mm256_fmadd_pd(ai, b2, r[i][2]);
        }
        a += MR; b += NR;
    }
    for (int i = 0; i < MR; i++)
        for (int v = 0; v < 3; v++)
            _mm256_storeu_pd(c + i * ldc + 4 * v,
                _mm256_add_pd(_mm256_loadu_pd(c + i * ldc + 4 * v), r[i][v]));
}

NOINLINE void mm_blocked(int n, const double *A, const double *B, double *C) {
    double *Bp = aligned_alloc(64, sizeof(double) * KC * NC);
    double *Ap = aligned_alloc(64, sizeof(double) * KC * MC);
    if (!Bp || !Ap) abort();
    for (int jc = 0; jc < n; jc += NC)
        for (int pc = 0; pc < n; pc += KC) {
            int nc = MIN(NC, n - jc), kc = MIN(KC, n - pc);
            pack_B(kc, nc, &B[pc * n + jc], n, Bp);
            for (int ic = 0; ic < n; ic += MC) {
                int mc = MIN(MC, n - ic);
                pack_A(mc, kc, &A[ic * n + pc], n, Ap);
                for (int j = 0; j < nc; j += NR)
                    for (int i = 0; i < mc; i += MR) {
                        double *c = &C[(ic + i) * n + jc + j];
                        const double *ap = Ap + i * kc, *bp = Bp + j * kc;
                        int h = MIN(MR, mc - i), w = MIN(NR, nc - j);
                        if (h == MR && w == NR) {
                            kernel_4x12(kc, ap, bp, c, n);
                        } else {                 /* 邊緣：先算到暫存塊再加回去 */
                            double t[MR * NR] = {0};
                            kernel_4x12(kc, ap, bp, t, NR);
                            for (int y = 0; y < h; y++)
                                for (int x = 0; x < w; x++)
                                    c[y * n + x] += t[y * NR + x];
                        }
                    }
            }
        }
    free(Ap); free(Bp);
}

static const struct { const char *name; mm_fn f; } V[] = {
    {"naive", mm_naive}, {"ikj-scalar", mm_ikj_scalar}, {"ikj-vec", mm_ikj_vec},
    {"tiled", mm_tiled}, {"blocked", mm_blocked},
};
enum { NV = sizeof V / sizeof V[0] };

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}
static double *mat(int n) {
    double *p = aligned_alloc(64, ((size_t)n * n * 8 + 63) & ~(size_t)63);
    if (!p) abort();
    memset(p, 0, (size_t)n * n * 8);
    return p;
}

/* 小整數輸入：乘加全程沒有捨入，可以要求逐位元相同 */
static int check(void) {
    static const int sizes[] = {1, 2, 3, 4, 5, 7, 11, 12, 13, 31, 64, 65,
                                71, 72, 73, 100, 255, 256, 257, 300};
    int bad = 0;
    for (int v = 1; v < NV; v++) {
        int ok = 1;
        for (size_t s = 0; s < sizeof sizes / sizeof *sizes; s++) {
            int n = sizes[s];
            double *A = mat(n), *B = mat(n), *C = mat(n), *D = mat(n);
            srand(n);
            for (int i = 0; i < n * n; i++) {
                A[i] = rand() % 21 - 10; B[i] = rand() % 21 - 10;
                C[i] = D[i] = rand() % 21 - 10;      /* C 非零，抓「忘記累加」 */
            }
            mm_naive(n, A, B, C);
            V[v].f(n, A, B, D);
            if (memcmp(C, D, (size_t)n * n * 8)) {
                printf("%-11s FAIL at n=%d\n", V[v].name, n);
                ok = 0; bad = 1;
            }
            free(A); free(B); free(C); free(D);
            if (!ok) break;
        }
        if (ok) printf("%-11s ok\n", V[v].name);
    }
    return bad;
}

int main(int argc, char **argv) {
    if (argc == 1) return check();
    int n = atoi(argv[1]);
    const char *only = argc > 2 ? argv[2] : NULL;
    int reps = argc > 3 ? atoi(argv[3]) : 5;
    double *A = mat(n), *B = mat(n), *C = mat(n);
    srand(1);
    for (int i = 0; i < n * n; i++) {
        A[i] = rand() / (double)RAND_MAX; B[i] = rand() / (double)RAND_MAX;
    }
    for (int v = 0; v < NV; v++) {
        if (only && strcmp(only, V[v].name)) continue;
        double best = 1e30;
        for (int r = 0; r < reps; r++) {
            double t = now();
            V[v].f(n, A, B, C);
            t = now() - t;
            if (t < best) best = t;
        }
        printf("n=%-5d %-11s %8.2f ms %7.2f GFLOP/s\n", n, V[v].name,
               best * 1e3, 2.0 * n * n * n / best * 1e-9);
    }
    return 0;
}
```

編譯與執行：

```bash
clang -O3 -march=znver3 -Wall -o matmul matmul.c -lm      # 其他 CPU 用 -march=native
./matmul && ./matmul 1000
clang -O1 -g -fsanitize=address,undefined -march=znver3 -o matmul_san matmul.c -lm
./matmul_san
```

**解答說明**

- 五層分塊由外到內是 `jc → pc → ic → j → i`。`KC × NR` 的 B 薄片是 24 KiB，留在 L1；`MC × KC` 的 A 區塊是 144 KiB，留在 L2；`KC × NC` 的 B 區塊放 L3。
- `MC = 72` 是 `MR = 4` 的倍數，`NC = 4080` 是 `NR = 12` 的倍數，區塊中間才不會出現邊緣。
- kernel 用 `r[MR][3]` 陣列寫，靠 `unroll(full)` 和 SROA 變成 12 個暫存器。這樣比寫 12 個變數好讀，但要用反組譯確認。
- kernel 的累加從 0 開始，最後才加到 C。所以浮點輸入時，結果的最後幾個位元可能和 naive 不同，誤差仍在正常範圍。整數測試不受影響。

</details>

<details>
<summary>點開量測腳本：perf_mm.sh</summary>

```bash
#!/bin/bash
# 每個版本量 5 次，各事件取最小值，扣掉初始化，再除以內層總次數 n^3
n=${1:-1000}
E=cycles:u,instructions:u,L1-dcache-load-misses:u,ls_dmnd_fills_from_sys.mem_io_local:u
m() { for r in 1 2 3 4 5; do perf stat -x, -e $E ./matmul $n $1 1 2>&1 >/dev/null | cut -d, -f1 | tr '\n' ' '; echo; done |
      awk '{for (k = 1; k <= 4; k++) if (NR == 1 || $k < a[k]) a[k] = $k} END {print a[1], a[2], a[3], a[4]}'; }
base=$(m none)
printf '%-11s %8s %8s %8s %9s   (per n^3)\n' "n=$n" cycles instr L1miss dmdDRAM
for v in naive ikj-scalar ikj-vec tiled blocked; do
  echo "$v $n $base $(m $v)" | awk '{printf "%-11s", $1; for (k = 3; k <= 6; k++) printf " %8.4f", ($(k+4) - $k) / ($2*$2*$2); print ""}'
done
```

`ls_dmnd_fills_from_sys.mem_io_local` 是 AMD Zen 的事件。其他 CPU 可以改用 `cache-misses:u`，注意它的定義因機器而異。沒有硬體計數器的環境就只比較時間。`none` 不符合任何版本名稱，所以只做初始化，當作要扣掉的基準。

</details>

## 測試用例

| 輸入 | 預期輸出 | 說明 |
|---|---|---|
| `n = 1` | 逐位元相同 | 所有區塊都是邊緣 |
| `n = 3, 4, 5` | 逐位元相同 | `MR = 4` 的前後 |
| `n = 11, 12, 13` | 逐位元相同 | `NR = 12` 的前後 |
| `n = 71, 72, 73` | 逐位元相同 | `MC = 72` 的前後 |
| `n = 255, 256, 257` | 逐位元相同 | `KC = 256` 的前後 |
| `C` 初始為隨機值 | 逐位元相同 | 抓「覆寫」取代「累加」 |
| 任一尺寸，加 ASan | 沒有回報 | 抓邊緣越界 |

最後一列不能省。把解答的邊緣判斷 `if (h == MR && w == NR)` 改成 `if (1)`，也就是讓 kernel 一律直接寫進 C，再跑測試：

```
ikj-scalar  ok
ikj-vec     ok
tiled       ok
blocked     ok
```

全部通過，但程式是錯的。補零的部分算出來是 0，加到鄰居身上不會改變數值，所以答案正確；可是它碰到了陣列以外的記憶體。用 ASan 編譯同一份程式：

```
ERROR: AddressSanitizer: heap-buffer-overflow on address ...
    #0 ... in kernel_4x12 m1.c:109:31
    #1 ... in mm_blocked m1.c:129:29
```

**答案正確不代表程式正確。** 在多執行緒版本裡，這種「加 0」還會蓋掉別人剛寫的值。

## 延伸挑戰（加分）

- **找出最佳區塊**：把 `TK`、`TJ` 改成編譯參數，畫出 n = 1000 的熱點圖。最佳點和「L2 的一半」差多少？
- **分離效果**：做一個有 packing、沒有 register blocking 的版本，再做一個反過來的。哪一個貢獻較大？
- **多執行緒**：平行化 `ic` 迴圈。每個執行緒需要自己的 `Ap`，`Bp` 可以共用。注意 [Ch 17](./17-cache-data-layout.md) 的 false sharing 會出現在哪裡。
- **和專業實作比較**：安裝 OpenBLAS 或 BLIS，單執行緒比較 `dgemm`。差距大多來自哪裡？
- **交給編譯器**：對 naive 版試 `-floop-interchange` 或 Polly（[Ch 14](./14-polyhedral-scheduling.md)），看它能走到第幾步。

## 自我檢核

- [ ] 不看表格，說出每一步主要改善的是等待、指令數，還是暫存器使用
- [ ] 能從 stride 預測 naive 與 ikj 的 L1 miss，並解釋和實測的差距
- [ ] 解釋為什麼 n = 2000 時單獨做向量化，收益遠小於四倍
- [ ] 能說明 4 × 12 這個形狀的由來，並替有 32 個 512 位元暫存器的 CPU 提出一個形狀
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

## 延伸閱讀

- **[Anatomy of High-Performance Matrix Multiplication](https://www.cs.utexas.edu/~flame/pubs/GotoTOMS_revision.pdf)** — Goto、van de Geijn，ACM TOMS（2008）
  - **讀哪裡**：第 4 節（GEBP 的模型）和第 6 節（register blocking、`kc` 與 `mc` 怎麼選）
  - **能學到什麼**：解答的分塊結構來自這條路線；論文說明為什麼 A 區塊放 L2，以及 TLB 為何同樣重要
  - **前提知識**：做完本練習
- **[The Cache Performance and Optimizations of Blocked Algorithms](https://web.eecs.umich.edu/~mahlke/courses/583f23/lectures/Nov20/group5_paper.pdf)** — Lam、Rothberg、Wolf，ASPLOS（1991）
  - **讀哪裡**：第 1、2 節看 conflict miss 怎麼讓「放得下」的區塊失效，再跳到第 6 節 Copy Optimization
  - **能學到什麼**：為什麼最佳區塊大小會隨 n 劇烈變動，以及抄到連續緩衝區的理由
  - **前提知識**：[Ch 17](./17-cache-data-layout.md) 的 cache set 一節
- **[Matrix Multiplication — Algorithms for Modern Hardware](https://en.algorithmica.org/hpc/algorithms/matmul/)** — Sergey Slotin
  - **讀哪裡**：整篇，和你的五個版本逐步對照
  - **能學到什麼**：另一種 kernel 形狀與推導，寫法使用編譯器的向量型別，不是 intrinsics
  - **前提知識**：會 C++

Part 2 處理的是一個迴圈巢狀之內的事。接下來把視野拉到整個程式：函式邊界本身就是最佳化的障礙。

→ [Ch 18 — Inlining 的啟發式與 cost model](./18-inlining-cost-model.md)
