# Ch 17 — Cache、資料佈局與 prefetch

> **目標**：能從存取模式估計每筆資料要搬幾條 cache line，用硬體計數器驗證，並決定該改佈局、改順序，還是加 prefetch。

> **環境**：LLVM/clang 23.1.8、perf 7.4.0，WSL2 Ubuntu 22.04，Ryzen 7 5700G（每核 L1d 32 KiB、L2 512 KiB，共用 L3 16 MiB）。這台的 WSL2 讀得到硬體計數器，別的機器不一定；`perf stat` 顯示 `<not supported>` 時就只看時間。量測時機器上還有其他工作，**時間只看趨勢**，miss 次數穩定得多。

## 為什麼需要這個？

[Ch 15](./15-loop-vectorization-vplan.md) 和 [Ch 16](./16-slp-vectorization.md) 都假設資料已經在 CPU 手邊。這個假設常常不成立。Zen 3 做一次浮點加法要 3 個 cycle，從主記憶體拿一個數要幾百個 cycle。

早期的電腦沒有這個問題，處理器和記憶體的速度差不多。1980 年代之後處理器一路加速，記憶體的延遲卻降得很慢。硬體的對策是在中間塞進幾層小而快的 cache，賭你「剛用過的還會再用，附近的馬上會用」。

這個賭注押的是你的程式怎麼擺資料。編譯器很會改計算，但**幾乎不能改資料擺放的方式**，所以這一章大多是你的工作。

## 先建立直覺

想像你在圖書館查資料。書桌（L1）很小，伸手就到；旁邊的推車（L2）、樓層書架（L3）越來越遠；地下書庫（DRAM）要填單子等人送。

關鍵規則是：**書庫一次只送整箱，不送單本**。一箱固定 64 bytes，叫一條 **cache line**。你只要箱子裡的一個數，也得搬整箱，書桌也被整箱佔走。

```
struct P { x y z vx vy vz mass charge | 其他 32 bytes }     一個粒子剛好 64 bytes

只要 x：   [x·······················] [x·······················]  每箱用 1/16
改成陣列： [x x x x x x x x x x x x x x x x]                       整箱都有用
```

這個比喻有個限制：真正的 CPU 不會呆等。它可以同時發出好幾張單子（亂序執行），也會猜你接下來要哪一箱先叫來（硬體 prefetch）。後面會看到，這兩件事讓「miss 次數」和「花的時間」不成正比。

## 量測工具

後面的程式共用這個標頭 `bench.h`：

```c
#pragma once
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
static inline double now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e9 + t.tv_nsec;
}
/* 編譯器不能把記憶體讀寫搬過這一行；少了它，noinline 的純函式會被搬出計時區 */
#define BARRIER() __asm__ volatile("" : : : "memory")
/* 重複 rep 次 stmt，把最短時間（ns）放進 best */
#define MIN_NS(best, rep, stmt) do {                      \
    best = 1e30;                                          \
    for (int r_ = 0; r_ < (rep); r_++) {                  \
        BARRIER(); double t_ = now_ns(); BARRIER();       \
        stmt; BARRIER(); t_ = now_ns() - t_;              \
        if (t_ < best) best = t_;                         \
    } } while (0)
/* 告訴編譯器「這塊記憶體被外界看過」，避免整段被刪掉 */
#define CLOBBER(p) __asm__ volatile("" : : "r"(p) : "memory")
static inline void *xalloc(size_t n) {
    void *p = aligned_alloc(64, (n + 63) & ~(size_t)63);
    if (!p) { perror("aligned_alloc"); exit(1); }
    memset(p, 0, n);
    CLOBBER(p);      /* 讓指標「逃逸」：之後的 BARRIER 才管得到這塊記憶體 */
    return p;
}
```

`BARRIER` 和 `CLOBBER` 不是裝飾。第一版沒有讓指標逃逸，編譯器證明陣列從未被外界改過，就把整個讀取函式搬出計時區，程式回報每次讀取 **0.00 ns**。看到太漂亮的數字，先懷疑量測。

## 每一層有多遠

要量延遲，得阻止 CPU 同時發出多個讀取。做法是**指標追逐（pointer chasing）**：下一個位址存在這次讀到的資料裡，不拿到手就不知道下一步去哪。

```c
struct node { struct node *next; char pad[56]; };   /* 64 bytes = 一條 line */
/* 把 n 個 node 照 perm[] 的順序串成一個環，然後： */
for (int i = 0; i < STEPS; i++) p = p->next;
```

完整的 `latency.c` 在文末附錄。跑三次、每格取最小值，單位是 ns：

| working set | 依序 | 亂序（4 KiB 分頁） | 亂序（2 MiB 分頁） |
|---|---|---|---|
| 16 KB | 0.92 | 0.92 | 0.92 |
| 64 KB | 1.00 | 2.77 | 2.85 |
| 256 KB | 0.96 | 2.93 | 2.85 |
| 512 KB | 1.00 | 5.60 | 5.26 |
| 1 MB | 1.00 | 10.41 | 10.31 |
| 2 MB | 0.97 | 11.85 | 11.10 |
| 4 MB | 0.97 | 13.67 | 12.20 |
| 8 MB | 1.33 | 117.00 | 100.78 |
| 64 MB | 5.15 | 179.86 | 122.91 |

**Working set** 指一段時間內反覆使用的資料量。它一超過某層的容量，延遲就跳一階：L1 約 1 ns，L2 約 3 ns，L3 約 10 到 14 ns，DRAM 超過 100 ns。

有一格不照規格走：L3 有 16 MB，8 MB 卻已經是 DRAM 的速度。L3 由全部核心共用，量測時還有別的行程在跑，最可能的解釋是它們佔走了一部分。更早一次量測時機器非常忙碌，連 2 MB 都要 130 ns 以上，L3 平台整個消失。**L3 的有效容量取決於你的鄰居**，這在伺服器上是日常。

再看「依序」那一欄。同樣是追指標，同樣超出 L2，4 MB 仍然只要約 1 ns。走法有規律，硬體 prefetcher 提前把下一條 line 叫來了。

> 亂序的兩欄差在 TLB，也就是虛擬位址轉換的快取。4 KiB 分頁在 64 MB 時需要一萬多筆轉換，放不下。這部分在 [Ch 12](./12-loop-transformations.md) 的 dTLB 數字也看得到。

## Stride：每箱用了多少

固定讀 4M 次 `uint32_t`，改變每次前進的距離：

```c
for (size_t k = 0; k < reads; k++) {
    s += a[i];
    i += stride;
    if (i >= n) i -= n;
}
```

外面用 `MIN_NS` 包起來計時，和附錄的程式相同。

| stride（bytes） | 16 KB | 256 KB | 8 MB | 128 MB |
|---|---|---|---|---|
| 4 | 0.50 | 0.49 | 0.51 | 0.52 |
| 8 | 0.50 | 0.50 | 0.53 | 0.64 |
| 16 | 0.50 | 0.50 | 0.53 | 1.06 |
| 32 | 0.50 | 0.50 | 0.61 | 2.00 |
| 68 | 0.51 | 0.53 | 0.91 | 4.29 |
| 1028 | 0.51 | 0.58 | 2.01 | 2.41 |
| 4100 | 0.50 | 1.37 | 4.15 | 6.39 |

（ns / 次，三次取最小。大於 32 的 stride 多加 4 bytes，讓繞回開頭時落在不同元素。）

- 資料放得進 L1 時，stride 完全沒有影響。**佈局問題只在 working set 大於 cache 時才存在。**
- 看 128 MB 那一欄：stride 從 8 到 68，每加倍一次，時間也大約加倍。原因是每條 line 可用的次數從 8 降到 1。stride 4 和 8 差不多，因為硬體 prefetch 還跟得上。
- stride 1028 反而比 68 快，看起來違反直覺。繞陣列一圈只會碰到約 13 萬條 line，合計約 8 MB，推測有一部分留在 L3。**決定 working set 的是碰過幾條 line，不是陣列多大。**
- stride 4100 每次都換一個分頁，多了位址轉換的費用。

## 資料佈局：AoS、SoA、AoSoA

同一組粒子有三種擺法：

```
AoS   (array of structs)            xyzvvv..  xyzvvv..  xyzvvv..
SoA   (struct of arrays)            xxxxxxxx…  yyyyyyyy…  zzzzzzzz…  vvvv…
AoSoA (array of struct of arrays)   xxxxxxxx yyyyyyyy zzzzzzzz vv…  xxxxxxxx yyyyyyyy …
                                    └──── 一塊放 8 個粒子 ─────────┘
```

```c
struct P   { float x, y, z, vx, vy, vz, mass, charge; float extra[8]; };  /* 64 bytes */
struct SoA { float *x, *y, *z, *vx, *vy, *vz; };
struct Blk { float x[8], y[8], z[8], vx[8], vy[8], vz[8]; };              /* 192 bytes */
```

三種工作各跑一次，粒子數 `2^20`：

- **move**：依序更新所有粒子的位置，用 6 個欄位。
- **sum x**：依序只加總 `x`。
- **pick**：照亂數順序挑粒子，每次用 6 個欄位。

用計數器量。這裡選的事件是 AMD 專用的，別的廠牌請用 `perf list` 找對應項：

```bash
perf stat -e cycles:u,L1-dcache-load-misses:u,\
ls_dmnd_fills_from_sys.mem_io_local:u,ls_hw_pf_dc_fills.mem_io_local:u ./layout 0
```

扣掉只做初始化的計數，再除以粒子總數，得到**每個粒子**的平均：

| 工作 | 佈局 | cycles | L1 miss | DRAM（程式等的） | DRAM（硬體 prefetch） |
|---|---|---|---|---|---|
| move | AoS | 36.9 | 1.001 | 0.126 | 0.710 |
| | SoA | 6.2 | 0.377 | 0.026 | 0.068 |
| | AoSoA | 8.4 | 0.375 | 0.137 | 0.147 |
| sum x | AoS | 28.9 | 1.003 | 0.892 | 0.032 |
| | SoA | 0.9 | 0.063 | 0.002 | 0.010 |
| | AoSoA | 4.0 | 0.127 | 0.029 | 0.012 |
| pick | AoS | 84.5 | 1.085 | 0.954 | 0.045 |
| | SoA | 132.2 | 6.111 | 3.894 | 0.008 |
| | AoSoA | 75.2 | 3.311 | 1.240 | 0.929 |

**L1 miss 這一欄可以用紙筆算出來**，這是本章最值得練的能力：

- sum x、AoS：每個粒子一條 line → 1。SoA：一條 line 有 16 個 `x` → 1/16 = 0.0625。AoSoA：每 8 個粒子的 `x` 佔半條 line，也只碰一條 → 1/8 = 0.125。
- move、SoA：6 個欄位各 4 bytes → 24/64 = 0.375。
- pick、AoS：一個粒子剛好一條 → 1。SoA：6 個欄位在 6 個地方 → 6。AoSoA：一塊 192 bytes 佔 3 條 → 3。

依序的六格，實測和預測只差約百分之二以內；隨機的三格最多差約一成。

結論不是「SoA 比較好」。依序掃少數欄位，SoA 大勝；隨機挑一整筆，SoA 墊底。**佈局要配合存取模式，不是配合資料的概念**。AoSoA 折衷：一塊內可以向量化，一個粒子的欄位又不會散太遠。它在 pick 要搬三條 line，cycles 卻和 AoS 差不多（機器忙碌的另一輪則是 AoS 較快）。三條 line 彼此相鄰，從最後一欄看得出硬體 prefetch 代勞了一部分。塊的大小 8 來自 AVX2 一次處理 8 個 `float`。

向量化也受佈局影響。`-Rpass=loop-vectorize` 顯示 `move` 的 SoA 版以 8 × 1 向量化，AoS 版則是 `the cost-model indicates that vectorization is not beneficial`：要把散在各處的 `x` 收集成向量，費用超過收益。

### 結構裡的空洞

```c
struct sloppy { char tag; double w; char flag; int id; char ok; };
struct tidy   { double w; int id; char tag, flag, ok; };
```

```
sloppy 32 (w@8 flag@16 id@20 ok@24)
tidy   16
```

欄位一樣，大小差一倍。`double` 要對齊到 8 的倍數，前面的 `char` 後面就空了 7 bytes。照對齊需求由大到小排列，空洞最少。陣列裡放一千萬筆時，這就是一倍的記憶體流量。

## 編譯器為什麼不能替你改佈局

編譯器連迴圈都敢拆，為什麼不敢把 `sloppy` 變成 `tidy`？

1. **C 標準規定了順序**。結構成員的位址必須照宣告順序遞增，`offsetof` 的結果也看得到。
2. **佈局是介面**。同一個結構可能被另一個 `.o`、共享函式庫、檔案或網路對方使用。只改這一邊，另一邊就讀錯。
3. **指標會洩漏位址**。只要有人拿 `&p->x` 做指標運算、`memcpy` 或轉型，編譯器就要證明全程式都沒有這種用法。

GCC 試過。`-fipa-struct-reorg` 曾經能在看到整個程式時重排結構，但 GCC 4.8 的發行說明宣布移除它，理由是不總是正確，也無法搭配 LTO。

編譯器能做的是把**沒有逃逸**的結構拆成獨立變數（SROA，見 [Ch 6](./06-scalar-optimizations.md)），那時候佈局已經不存在了。

另外，成本模型對 cache 所知不多。它不曉得陣列多大，所以 `-O3` 不會提醒你「這個結構該拆」。Rust 是有趣的對照：它預設不保證欄位順序，編譯器因此可以重排來減少空洞，要固定順序得寫 `#[repr(C)]`。

## False sharing：兩個執行緒搶同一箱

多核心下，一條 line 同一時間只能有一顆核心可以寫。兩個執行緒寫**不同**變數，只要落在同一條 line，硬體就得把那條 line 搬來搬去。邏輯上沒有共用，實體上共用了，所以叫 **false sharing（偽共享）**。

```c
#include "bench.h"
#include <pthread.h>
#include <stdatomic.h>
#define ITERS 50000000L
struct packed { _Atomic long v; };
struct padded { _Alignas(64) _Atomic long v; };
static struct packed pk[8] __attribute__((aligned(64)));
static struct padded pd[8];
static void *work(void *arg) {
    _Atomic long *p = arg;
    for (long i = 0; i < ITERS; i++) {
        long v = atomic_load_explicit(p, memory_order_relaxed);
        atomic_store_explicit(p, v + 1, memory_order_relaxed);
    }
    return NULL;
}
static double run(int nt, int pad) {
    pthread_t th[8];
    double t = now_ns();
    for (int i = 0; i < nt; i++)
        pthread_create(&th[i], NULL, work, pad ? (void *)&pd[i].v : (void *)&pk[i].v);
    for (int i = 0; i < nt; i++) pthread_join(th[i], NULL);
    return (now_ns() - t) / ITERS;
}
int main(int argc, char **argv) {
    if (argc == 3) { run(atoi(argv[1]), atoi(argv[2])); return 0; }   /* 給 perf 用 */
    printf("sizeof(packed)=%zu sizeof(padded)=%zu\n", sizeof(struct packed), sizeof(struct padded));
    printf("%8s %14s %14s  (ns per iteration, wall)\n", "threads", "same line", "own line");
    for (int nt = 1; nt <= 4; nt *= 2) {
        double a = 1e30, b = 1e30, x;
        for (int r = 0; r < 5; r++) {
            if ((x = run(nt, 0)) < a) a = x;
            if ((x = run(nt, 1)) < b) b = x;
        }
        printf("%8d %14.2f %14.2f\n", nt, a, b);
    }
}
```

每個執行緒只更新自己的計數器，沒有鎖，也不看別人的值：

| 執行緒數 | 同一條 line | 各自一條 |
|---|---|---|
| 1 | 0.24 | 0.24 |
| 2 | 6.05 | 0.24 |
| 4 | 24.10 | 0.25 |

（ns / 迭代，五輪取最小。）各用一條時，加執行緒不影響單一執行緒的速度。共用時，4 個執行緒讓每次迭代慢了一百倍。

用計數器看 2 個執行緒的情況，共 1 億次迭代：

| | cycles | L1 miss | 從別的核心或 L3 補進來 |
|---|---|---|---|
| 同一條 line | 32.1 億 | 2340 萬 | 2171 萬 |
| 各自一條 | 1.06 億 | 3652 | 768 |

指令數完全相同，都是 1.10 億。反組譯看不出任何問題，**只有計數器會告訴你**。

修法是 `_Alignas(64)`，代價是每個計數器從 8 bytes 變成 64 bytes。只對頻繁寫入、而且不同執行緒各寫各的資料這樣做；唯讀資料共用一條 line 完全沒有問題。

## Prefetch：先叫貨

**硬體 prefetcher** 觀察你的位址序列，看到規律就提前載入。它不需要你做事，但只懂簡單的規律，而且多半不會跨越分頁邊界。

**軟體 prefetch** 是你明確告訴 CPU「我等一下要這個位址」。最適合的情況是：位址對硬體來說像亂數，程式卻早就知道。例如 `a[idx[i]]`，`idx` 整個陣列都在手上。

```c
for (size_t i = 0; i < n; i++) {
    if (i + d < n) __builtin_prefetch(&a[ix[i + d]], 0, 3);  /* 0 = 讀；3 = 盡量留著 */
    s += mix(a[ix[i]].v);
}
```

`d` 是 **prefetch distance**，提前幾個迭代。`mix` 是每筆資料的額外計算。量兩種計算量：0 輪和 30 輪。資料 256 MiB，用 2 MiB 分頁避免 TLB 干擾。每次存取的 cycles（四輪取最小）：

| 距離 d | 亂序，0 輪 | 亂序，30 輪 | 依序，30 輪 |
|---|---|---|---|
| 不 prefetch | 40.3 | 764 | 80 |
| 1 | 42.9 | 332 | 77 |
| 4 | 39.6 | 143 | 79 |
| 16 | 31.6 | 86 | 78 |
| 64 | 33.7 | 159 | 78 |
| 256 | 33.7 | 175 | 79 |

三欄是三個不同的故事。

**亂序、30 輪**：快了將近九倍。計數器很直接：不 prefetch 時，每次存取有 1.00 次「程式等 DRAM」；`d = 16` 時降到 0.001，同時出現 0.98 次「軟體 prefetch 從 DRAM 載入」。搬的箱數一樣，差別在有沒有站在門口等。

**亂序、0 輪**：最多只省兩成，`d = 1` 沒有好處，各輪之間的波動也比這個差距大。沒有額外計算時，亂序執行的視窗裝得下很多個迭代，CPU 自己就同時發出一批讀取。30 輪的計算把視窗塞滿，CPU 看不到下一筆，這時軟體 prefetch 才有用武之地。

**依序**：沒有差別。硬體已經做好了，你只是多付指令。

距離太短，資料還沒到就要用；太長，資料可能在用到之前就被擠掉。合理的起點是「記憶體延遲 ÷ 每個迭代的時間」，再用量測微調。

編譯器會自動加嗎？LLVM 有 `LoopDataPrefetch` pass，23.1.8 只有部分平台的後端會把它排進管線（例如 PowerPC 與 AArch64），x86 沒有。而且它處理的是規律的步長，`a[idx[i]]` 還是得自己來。

## 底層機制：一次讀取發生什麼事

```
 load addr
   │
   ├─ TLB 有轉換嗎？ ── 沒有 → 走頁表（也要讀記憶體）
   ▼
  L1  用位址中間幾位選出一組（set），比對組內 8 條的標籤
   │ miss
   ▼
  登記一筆「等貨中」的紀錄；同一條 line 的其他請求併在一起等
   ▼
  L2 → L3 →（別的核心）→ DRAM，整條 64 bytes 帶回來
   ▼
  放進 L1，擠掉同一組裡較久沒用的一條
```

L1 是 32 KiB、8 路、每條 64 bytes，所以有 `32768 / 64 / 8 = 64` 組。選哪一組由位址的第 6 到 11 位決定，因此**位址相差 4096 的倍數，一定落在同一組**。一組只有 8 個位子，你如果反覆存取 9 個相隔 4 KiB 的位址，L1 明明很空，卻一直 miss。這叫 conflict miss。

它解釋了為什麼陣列寬度取 2 的次方有時特別慢。[練習 B](./practice-b-matmul.md) 會親眼看到這件事。

「等貨中」的紀錄數量有限，決定了一顆核心能同時等幾條 line。指標追逐只用到一筆，這就是它慢的原因：不是每次比較貴，是沒辦法重疊。

## 對比與取捨

| 手段 | 解決什麼 | 代價 | 先決條件 |
|---|---|---|---|
| 改迴圈順序、tiling | 時間上太晚重用 | 程式變複雜 | 相依性允許（[Ch 12](./12-loop-transformations.md)） |
| AoS → SoA | 依序掃描時搬了沒用的欄位 | 影響所有使用者，隨機存取變差 | 能改資料結構 |
| 冷熱欄位分離 | 常用欄位被罕用欄位稀釋 | 多一次間接存取 | 知道哪些欄位是熱的 |
| 補齊到 64 bytes | false sharing | 浪費記憶體 | 多執行緒頻繁寫入 |
| 軟體 prefetch | 亂序但可預知的位址 | 要調距離，換機器會變 | 每筆的計算量夠大 |

建議的順序是由上往下。prefetch 放最後，因為它只隱藏延遲，沒有減少搬運量，也最依賴特定機器。

## 踩雷集錦

1. **「SoA 比較快」**：隨機挑整筆時，本章的 SoA 比 AoS 多用五成以上的 cycles。先問「一次用哪些欄位、照什麼順序」。
2. **「cache miss 多就是慢」**：硬體 prefetch 帶進來的 line 不用你等。依序更新 AoS 的 L1 miss 是 1.0，和隨機挑選差不多，cycles 卻不到一半。
3. **「`perf` 的 `cache-misses` 就是 L3 miss」**：它是通用名稱，對應到什麼由核心決定。Linux 6.18 在 Zen 2 之後的 AMD 上，它對應的是 L2 miss。要看 DRAM 就用明確的事件。
4. **「一次量十個事件比較省事」**：計數器數量有限，超過就輪流量再放大，變成估計值。一次量五、六個就好。
5. **「加 prefetch 不會有壞處」**：輕計算、`d = 1` 時沒有任何好處，還略慢一點。它佔執行單元，也可能擠掉有用的資料。

## 進階：再往深一層

**冷熱分離**。如果結構有 200 bytes，熱路徑只用其中 16 bytes，可以把其餘的搬到另一個陣列，用索引對應。Linux 核心的結構常照這個原則排欄位，並用 `____cacheline_aligned` 之類的標記隔開不同寫入者。

**Cache 與資安**。存取時間會洩漏「哪條 line 剛被用過」。Flush+Reload 這類旁通道量的就是本章第一張表裡 cache 命中和上百 ns 之間的差距。查表式的加密實作因此不安全，[Ch 38](./38-optimization-vs-security.md) 會談編譯器在這裡扮演的角色。

**自動佈局**。Halide、Taichi 這類領域語言把佈局和演算法分開描述，編譯器就有權力改它。[Ch 42](./42-halide-scheduling.md) 會看到這種設計。

## 動手練習

1. 粒子只有 `x, y, z, mass` 四個 `float`，工作是依序計算 `x*x + y*y + z*z`。先算三種佈局每粒子的 L1 miss，再量。
2. 把 `false_sharing.c` 的 `_Alignas(64)` 改成 32，猜結果再跑。
3. 把 `latency.c` 的 `node` 改成 128 bytes，依序那一欄會怎麼變？
4. 用 `clang -Xclang -fdump-record-layouts -c` 看你手上專案的一個結構，找出空洞。

## 附錄：完整程式

<details>
<summary>latency.c、layout.c、prefetch.c</summary>

編譯：`clang -O3 -march=znver3 -o latency latency.c`，其他相同；`prefetch.c` 另加 `-DWORK=30`。

```c
/* latency.c */
/* 指標追逐：每次載入的位址來自上一次載入的結果，CPU 無法提前發出 */
#define _GNU_SOURCE
#include "bench.h"
#include <sys/mman.h>
struct node { struct node *next; char pad[56]; };   /* 64 bytes = 一條 line */
static struct node *pool(size_t bytes, int huge) {
    struct node *p = aligned_alloc(2u << 20, (bytes + (2u << 20) - 1) & ~(size_t)((2u << 20) - 1));
    if (!p) exit(1);
    madvise(p, bytes, huge ? MADV_HUGEPAGE : MADV_NOHUGEPAGE);  /* 2 MiB 頁或 4 KiB 頁 */
    memset(p, 0, bytes);
    return p;
}
static double chase(size_t n, int random, int huge) {
    struct node *a = pool(n * sizeof *a, huge);
    uint32_t *perm = xalloc(n * sizeof *perm);
    uint64_t x = 88172645463325252ull;                  /* xorshift 種子 */
    for (size_t i = 0; i < n; i++) perm[i] = i;
    if (random) for (size_t i = n - 1; i > 0; i--) {
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        size_t j = x % (i + 1);
        uint32_t t = perm[i]; perm[i] = perm[j]; perm[j] = t;
    }
    for (size_t i = 0; i < n; i++) a[perm[i]].next = &a[perm[(i + 1) % n]];
    struct node *p = &a[perm[0]];
    for (size_t i = 0; i < n; i++) p = p->next;          /* 暖機一圈 */
    enum { STEPS = 1 << 20 };
    double best;
    MIN_NS(best, 11, { for (int i = 0; i < STEPS; i++) p = p->next; CLOBBER(p); });
    free(a); free(perm);
    return best / STEPS;
}
int main(void) {
    printf("%8s %10s %12s %12s   (ns/load)\n", "size", "sequential", "random 4K", "random 2M");
    for (size_t kb = 16; kb <= 65536; kb *= 2) {
        size_t n = kb * 1024 / sizeof(struct node);
        printf("%6zuKB %10.2f %12.2f %12.2f\n", kb,
               chase(n, 0, 0), chase(n, 1, 0), chase(n, 1, 1));
    }
}
```

```c
/* layout.c */
/* 同一組粒子的三種佈局 */
#include "bench.h"
enum { N = 1 << 20, B = 8 };
struct P { float x, y, z, vx, vy, vz, mass, charge; float extra[8]; };  /* 64 bytes */
struct SoA { float *x, *y, *z, *vx, *vy, *vz; };
struct Blk { float x[B], y[B], z[B], vx[B], vy[B], vz[B]; };

__attribute__((noinline)) void move_aos(struct P *p, size_t n, float dt) {
    for (size_t i = 0; i < n; i++) {
        p[i].x += p[i].vx * dt; p[i].y += p[i].vy * dt; p[i].z += p[i].vz * dt;
    }
}
__attribute__((noinline)) void move_soa(struct SoA s, size_t n, float dt) {
    float *restrict x = s.x, *restrict y = s.y, *restrict z = s.z;
    const float *restrict vx = s.vx, *restrict vy = s.vy, *restrict vz = s.vz;
    for (size_t i = 0; i < n; i++) {
        x[i] += vx[i] * dt; y[i] += vy[i] * dt; z[i] += vz[i] * dt;
    }
}
__attribute__((noinline)) void move_aosoa(struct Blk *b, size_t nb, float dt) {
    for (size_t k = 0; k < nb; k++)
        for (int j = 0; j < B; j++) {
            b[k].x[j] += b[k].vx[j] * dt;
            b[k].y[j] += b[k].vy[j] * dt;
            b[k].z[j] += b[k].vz[j] * dt;
        }
}
__attribute__((noinline)) float sumx_aos(const struct P *p, size_t n) {
#pragma clang fp reassociate(on)
    float s = 0;
    for (size_t i = 0; i < n; i++) s += p[i].x;
    return s;
}
__attribute__((noinline)) float sumx_soa(const float *x, size_t n) {
#pragma clang fp reassociate(on)
    float s = 0;
    for (size_t i = 0; i < n; i++) s += x[i];
    return s;
}
__attribute__((noinline)) float sumx_aosoa(const struct Blk *b, size_t nb) {
#pragma clang fp reassociate(on)
    float s = 0;
    for (size_t k = 0; k < nb; k++) for (int j = 0; j < B; j++) s += b[k].x[j];
    return s;
}
/* 隨機挑粒子，每次用到六個欄位 */
__attribute__((noinline)) float pick_aos(const struct P *p, const uint32_t *ix, size_t n) {
    float s = 0;
    for (size_t k = 0; k < n; k++) {
        const struct P *q = &p[ix[k]];
        s += q->x * q->vx + q->y * q->vy + q->z * q->vz;
    }
    return s;
}
__attribute__((noinline)) float pick_soa(struct SoA q, const uint32_t *ix, size_t n) {
    float s = 0;
    for (size_t k = 0; k < n; k++) {
        size_t i = ix[k];
        s += q.x[i] * q.vx[i] + q.y[i] * q.vy[i] + q.z[i] * q.vz[i];
    }
    return s;
}
__attribute__((noinline)) float pick_aosoa(const struct Blk *b, const uint32_t *ix, size_t n) {
    float s = 0;
    for (size_t k = 0; k < n; k++) {
        const struct Blk *q = &b[ix[k] / B]; size_t j = ix[k] % B;
        s += q->x[j] * q->vx[j] + q->y[j] * q->vy[j] + q->z[j] * q->vz[j];
    }
    return s;
}
int main(int argc, char **argv) {
    int only = argc > 1 ? atoi(argv[1]) : -1;      /* perf 用：只跑一項 20 次；99 = 只做初始化 */
    int rep = only < 0 ? 15 : 20;
    struct P *p = xalloc(N * sizeof *p);
    struct Blk *b = xalloc(N / B * sizeof *b);
    struct SoA s; float **f = (float **)&s;
    for (int i = 0; i < 6; i++) f[i] = xalloc(N * sizeof(float));
    uint32_t *ix = xalloc(N * sizeof *ix);
    uint64_t r = 88172645463325252ull;
    for (size_t i = 0; i < N; i++) {
        r ^= r << 13; r ^= r >> 7; r ^= r << 17;
        ix[i] = r % N;
        p[i].vx = p[i].vy = p[i].vz = 1; s.vx[i] = s.vy[i] = s.vz[i] = 1;
        b[i / B].vx[i % B] = b[i / B].vy[i % B] = b[i / B].vz[i % B] = 1;
    }
    volatile float sink = 0; (void)sink; double t[9] = {0};
#define RUN(k, e) if (only < 0 || only == k) MIN_NS(t[k], rep, e)
    RUN(0, move_aos(p, N, .5f)); RUN(1, move_soa(s, N, .5f)); RUN(2, move_aosoa(b, N / B, .5f));
    RUN(3, sink = sumx_aos(p, N)); RUN(4, sink = sumx_soa(s.x, N)); RUN(5, sink = sumx_aosoa(b, N / B));
    RUN(6, sink = pick_aos(p, ix, N)); RUN(7, sink = pick_soa(s, ix, N)); RUN(8, sink = pick_aosoa(b, ix, N));
    if (only >= 0) return 0;
    printf("%-22s %8s %8s %8s  (ns/particle)\n", "", "AoS", "SoA", "AoSoA");
    const char *nm[] = {"move xyz (sequential)", "sum x (sequential)", "pick 6 fields (random)"};
    for (int i = 0; i < 3; i++)
        printf("%-22s %8.2f %8.2f %8.2f\n", nm[i], t[3*i]/N, t[3*i+1]/N, t[3*i+2]/N);
}
```

```c
/* prefetch.c */
/* 用法：./prefetch 距離 [seq]；距離 0 = 不 prefetch，-1 = 只初始化 */
#include "bench.h"
#include <sys/mman.h>
#define N (1u << 22)                 /* 4M 筆 x 64 bytes = 256 MiB，遠大於 L3 */
#define M (1u << 20)                 /* 每輪存取 1M 筆 */
struct rec { uint64_t v; char pad[56]; };
/* 固定成純量迴圈，兩個版本才只差 prefetch */
#define NOVEC _Pragma("clang loop vectorize(disable) interleave(disable) unroll(disable)")
static inline uint64_t mix(uint64_t x) {        /* 每筆的額外計算量由 WORK 決定 */
    for (int i = 0; i < WORK; i++) x = (x ^ (x >> 31)) * 0x9E3779B97F4A7C15ull;
    return x;
}
__attribute__((noinline))
uint64_t plain(const struct rec *a, const uint32_t *ix, size_t n) {
    uint64_t s = 0;
    NOVEC for (size_t i = 0; i < n; i++) s += mix(a[ix[i]].v);
    return s;
}
__attribute__((noinline))
uint64_t pf(const struct rec *a, const uint32_t *ix, size_t n, size_t d) {
    uint64_t s = 0;
    NOVEC for (size_t i = 0; i < n; i++) {
        if (i + d < n) __builtin_prefetch(&a[ix[i + d]], 0, 3);  /* 讀取、希望留在各層 */
        s += mix(a[ix[i]].v);
    }
    return s;
}
int main(int argc, char **argv) {
    int d = atoi(argv[1]), seq = argc > 2;
    struct rec *a = aligned_alloc(2u << 20, (size_t)N * sizeof *a);
    if (!a) return 1;
    madvise(a, (size_t)N * sizeof *a, MADV_HUGEPAGE);   /* 排除 TLB miss 的干擾 */
    CLOBBER(a);
    uint32_t *ix = xalloc(N * sizeof *ix);
    uint64_t r = 88172645463325252ull, s = 0;
    for (size_t i = 0; i < N; i++) {
        r ^= r << 13; r ^= r >> 7; r ^= r << 17;
        ix[i] = seq ? i : r % N; a[i].v = i;
    }
    double t;
    if (d >= 0) {
        MIN_NS(t, 20, s += d ? pf(a, ix, M, d) : plain(a, ix, M));
        printf("%.2f\n", t / M);
    }
    CLOBBER(s);
}
```

</details>

## 本章重點整理

- 記憶體以 64 bytes 為單位搬運。先算「每筆工作碰幾條 line」，再談最佳化。
- Working set 放得進 cache 時，佈局無關緊要；放不下時，佈局決定一切。
- AoS 適合一次用整筆，SoA 適合一次掃少數欄位，AoSoA 折衷。
- 編譯器受語言標準與 ABI 限制，不能替你改結構佈局。
- Prefetch 隱藏延遲，不減少流量。硬體處理規律的，軟體處理「亂但可預知」的。

## 自我檢核

- [ ] 不查表，算出 24 bytes 的結構依序掃描時，每筆平均幾次 L1 miss
- [ ] 加了執行緒卻變慢，你會先看哪個計數器？看到什麼會讓你懷疑 false sharing？
- [ ] 用自己的話說明：為什麼輕量迴圈加軟體 prefetch 常常沒用？
- [ ] 面試官問「編譯器為什麼不把結構欄位重排」，給出兩個理由
- [ ] 你手上的程式裡，哪個結構有明顯的熱欄位與冷欄位？

## 延伸閱讀

### 論文

- **[What Every Programmer Should Know About Memory](https://www.akkadia.org/drepper/cpumemory.pdf)** — Ulrich Drepper（2007）
  - **核心貢獻**：從 DRAM 電路到程式寫法，完整說明記憶體階層
  - **讀哪裡**：3.3 節（cache 實作細節與量測）和 6.2、6.3 節（存取最佳化與 prefetch）
  - **注意**：硬體數字是 2007 年的，量測方法與原理仍適用；第 2 節的 DRAM 電路可先跳過
  - **前提知識**：會 C，知道虛擬記憶體
- **[Design and Evaluation of a Compiler Algorithm for Prefetching](https://courses.grainger.illinois.edu/CS533/sp2023/reading_list/3a.pdf)** — Mowry、Lam、Gupta，ASPLOS（1992）
  - **核心貢獻**：讓編譯器判斷哪些存取真的會 miss，只對那些加 prefetch
  - **讀哪裡**：第 2 節（局部性分析、迴圈拆分、prefetch 排程）
  - **和本章的關聯**：本章手動選的距離 d，這篇用公式算出來
  - **前提知識**：[Ch 11](./11-dependence-analysis.md) 的重用概念

### 官方文件

- **[False Sharing（Linux Kernel Documentation）](https://docs.kernel.org/kernel-hacking/false-sharing.html)**
  - **讀哪裡**：整篇不長；重點是「How to detect and analyze False Sharing」和「Possible Mitigations」
  - **能學到什麼**：用 `perf c2c` 定位到結構欄位，以及核心裡的真實案例
  - **前提知識**：本章的 false sharing 一節

### 技術文章

- **[Algorithms for Modern Hardware — RAM & CPU Caches](https://en.algorithmica.org/hpc/cpu-cache/)** — Sergey Slotin
  - **讀哪裡**：該章底下的各小節，特別是談 associativity、prefetching、AoS 與 SoA 的部分
  - **能學到什麼**：每個現象都有對應的小實驗與圖，測試平台也是 AMD Zen 系列
  - **前提知識**：會 C++，讀過本章

迴圈順序、向量化、tiling、cache、佈局都到齊了。接下來把它們用在同一個問題上。

→ [練習 B — 把矩陣乘法從 naive 一路優化](./practice-b-matmul.md)
