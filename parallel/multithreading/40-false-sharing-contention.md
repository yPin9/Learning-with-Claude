# Ch 40 — False sharing 與鎖競爭的量測

> **目標**：能用實驗分辨「程式變慢是因為 false sharing」還是「因為鎖競爭」，知道兩者在硬體與 kernel 裡各發生了什麼，並且量出可信的 before/after。

> **環境**：WSL2 Ubuntu 22.04（kernel 6.18）、gcc 11.4、AMD Ryzen 7 5700G（8 核 16 緒）。perf 6.8.12 在 [Ch 0](./00-environment-setup.md) 建的 `mtperf` 容器裡執行。`hardware_destructive_interference_size` 一節另外用 g++-12 與 gcc 14 測試。

## 為什麼需要這個？

你把工作平均分給 8 個 thread，每個 thread 寫自己的變數，沒有鎖、沒有 data race，TSan 也一片安靜。結果卻比 1 個 thread 還慢。

這種 bug 不會讓答案出錯，所以前面學的除錯工具都抓不到。早期的做法是看程式碼猜：「大概是鎖太多吧」，然後把鎖拆細，結果沒有變快，因為問題根本不在鎖。

多執行緒程式變慢，最常見的兩個原因是：

- **False sharing（偽共享）**：thread 們寫的是**不同的變數**，但變數住在**同一條 cache line**，硬體只好把整條 line 在核心之間搬來搬去。
- **鎖競爭（lock contention）**：thread 們搶同一把鎖，搶不到的只能等。

兩者的解法完全不同。前者改記憶體排版，後者改臨界區的設計（[Ch 41](./41-scalable-design.md)）。所以第一步是量測，不是動手改。

## 先建立直覺

想像兩個人在同一張 A4 紙上各填各的欄位。兩人的內容互不相干，但紙只有一張：甲要寫，得先把紙拿過來；乙要寫，又得拿回去。時間都花在傳紙上。解法是一人一張紙，雖然紙的空白變多了。

鎖競爭是另一種情況：兩個人要填**同一個欄位**。給再多紙也沒用，總得有人排隊。

```text
False sharing：                          鎖競爭：
┌──────── 一條 cache line（64 B）─────┐    T1 ──[持鎖]──────────▶
│ n0 (T0 寫) │ n1 (T1 寫) │ ...        │    T2 ────等────[持鎖]──▶
└─────────────────────────────────────┘    T3 ────等──────────等──[持鎖]▶
  資料不同，搬運單位相同                       資料相同，必須排隊
```

這個比喻的限制：紙一次只能在一個人手上，而 cache line 可以有**多份唯讀副本**同時存在。只有讀，不會互相妨礙；要有人寫才會出事。

> 如果你對 cache line、MESI 狀態還不熟，先回看 [Ch 24 — Cache 與 MESI](./24-cache-coherence.md)。

## 範例一：量出 false sharing

每個 thread 對自己的計數器加一億次。`-DPAD=1` 時每格對齊到 64 bytes，也就是一條 cache line 的大小（用 `getconf LEVEL1_DCACHE_LINESIZE` 查，本機印出 64）。

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#ifndef PAD
#define PAD 0
#endif
#define ITERS 100000000L
#define MAXT 8

struct slot {
#if PAD
    _Alignas(64)
#endif
    long n;
};
static _Alignas(64) struct slot slots[MAXT];
static pthread_barrier_t start;

static void *work(void *arg) {
    long id = (long)arg;
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(id * 2, &set);  /* 0,2,4,... 是不同的實體核 */
    pthread_setaffinity_np(pthread_self(), sizeof set, &set);
    pthread_barrier_wait(&start);
    volatile long *p = &slots[id].n;   /* volatile：逼編譯器每圈都真的讀寫記憶體 */
    for (long i = 0; i < ITERS; i++)
        *p = *p + 1;
    return NULL;
}

int main(int argc, char **argv) {
    int nt = argc > 1 ? atoi(argv[1]) : 4;
    if (nt < 1 || nt > MAXT) return 1;
    pthread_t t[MAXT];
    struct timespec a, b;
    pthread_barrier_init(&start, NULL, nt + 1);
    for (long i = 0; i < nt; i++)
        pthread_create(&t[i], NULL, work, (void *)i);
    pthread_barrier_wait(&start);
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; i < nt; i++) pthread_join(t[i], NULL);
    clock_gettime(CLOCK_MONOTONIC, &b);
    double ms = (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6;
    printf("pad=%d threads=%d sizeof(slot)=%zu  %.0f ms\n",
           PAD, nt, sizeof(struct slot), ms);
    for (int i = 0; i < nt; i++)
        if (slots[i].n != ITERS) { puts("WRONG"); return 1; }
    return 0;
}
```

三個和量測有關的設計：

- **`volatile`** 只是為了防止編譯器把迴圈合併成一次加法。它**不是**同步工具（見 [Ch 26](./26-atomics-cas.md)）；這裡每格只有一個 thread 寫，`main` 在 join 之後才讀，所以沒有 data race。
- **綁定 CPU**：本機的 CPU 0、1 是同一顆實體核的兩個硬體執行緒，它們共用 L1，彼此之間沒有 line 要搬。編號乘 2 才能保證用到不同的實體核。你的機器編號可能不同，用 `lscpu -e` 看 `CORE` 欄。
- **barrier**：所有 thread 就位才開始計時，不把建立 thread 的成本算進去。

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread fs.c -o fs_bad
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DPAD=1 fs.c -o fs_good
for r in 1 2 3 4 5; do ./fs_bad 4; ./fs_good 4; done
```

兩個版本交錯執行，各 5 次取中位數（毫秒）。每個 thread 的工作量固定，所以**理想情況是時間不隨 thread 數增加**：

| thread 數 | 擠在一起（`fs_bad`） | 各占一條（`fs_good`） | 倍率 |
|---|---|---|---|
| 1 | 25（24–31） | 28（25–28） | 約 1 |
| 2 | 1040（808–1101） | 32（26–44） | 33 |
| 4 | 3414（3353–3445） | 43（40–53） | 79 |
| 8 | 7265（7185–7380） | 52（45–60） | 140 |

括號是最小到最大值，在機器大致空閒時量得。機器忙碌時（load average 超過 15）跑同一支程式，8 個 thread 的倍率只有約 29 倍：干擾讓好版本變慢，壞版本的 thread 又常被切走而少搶幾次。你的倍率會不同，但方向不會變。

8 個 thread 做了 8 倍的工作，壞版本卻花了近 300 倍的時間：總吞吐量遠低於單一 thread。

## 底層機制：那條 line 在忙什麼

看 T0 與 T1 各做一次 `n++`。硬體要寫入一條 line，必須先取得獨占權，讓其他核的副本失效：

```text
        核 0 的 L1          核 1 的 L1        互連（L3／目錄）
初始       —                   —
T0 寫 n0   M (n0=1,n1=0)       —             核 0 取得獨占
T1 寫 n1   I  ◀── 失效 ───   M (n0=1,n1=1)   line 從核 0 傳到核 1
T0 寫 n0   M (n0=2,n1=1)  ──▶ I              再傳回來
```

M 是 Modified（只有我有，而且改過），I 是 Invalid（作廢）。協定追蹤的單位是**整條 line**，它不知道 T0 只關心 `n0`。所以 n0 與 n1 在語意上獨立，在硬體上卻是同一個東西。

一次搬運要幾十到上百個 cycle，而 L1 命中只要幾個 cycle。thread 越多，排隊等同一條 line 的核心越多，因此不是變慢一點，而是隨 thread 數惡化。

為什麼硬體不追蹤每個 byte？因為每條 line 都要附帶狀態與 tag，追蹤單位越小，這些附帶成本占的面積越大，也失去「一次把鄰近資料抓進來」的好處。64 bytes 是折衷，代價由寫多執行緒程式的人承擔。

### 用計數器確認，而不是只看時間

時間變長只能說明「慢」，不能說明「為什麼」。`perf stat` 讀 CPU 內建的計數器：

```bash
docker run --rm --privileged -v "$PWD":/w -w /w mtperf \
  perf stat -r 5 -e cycles,instructions,cache-misses,cpu/event=0x43,umask=0x02,name=fills_from_ccx/,L1-dcache-loads,L1-dcache-load-misses \
  ./fs_bad 4
```

`fills_from_ccx` 是我們自己取的名字，對應 AMD Zen 3 的原始事件 `0x43/0x02`：L1 沒命中時，資料由同一個 CCX（共用 L3 的一組核心）內的 L3 或別顆核的 cache 補上的次數。這個編號**只適用於這一代 AMD**，Intel 要換成別的事件。實測（`-r 5` 是跑五次取平均，節錄）：

| 4 個 thread | `fs_bad` | `fs_good` |
|---|---|---|
| instructions | 20.27 億 | 20.01 億 |
| cycles | 577.7 億 | 4.7 億 |
| insn per cycle | 0.04 | 4.23 |
| L1-dcache-load-misses | 2.2 億 | 5.5 萬 |
| fills_from_ccx | 2.0 億 | 1.2 萬 |

這張表就是 false sharing 的指紋：**指令數幾乎相同，cycle 多了約 120 倍，而且多出來的 miss 是由別的 cache 補上的，不是記憶體**。如果 miss 是因為資料量太大，資料應該主要來自 L3 或 DRAM，而且加 padding 只會更糟。

`perf record -e cache-misses:u` 能再指出位置：

```text
    99.74%  fs_bad   fs_bad                [.] work
```

### `perf c2c` 在這裡不能用

專門找 false sharing 的工具是 `perf c2c`（cache-to-cache），它會列出哪條 line 被哪些 thread、哪個 offset 碰過。我們實測：

```text
$ perf c2c record -- ./fs_bad 4
failed: memory events not supported
```

它需要 CPU 對記憶體存取做取樣的硬體功能（Intel 的 PEBS、AMD 的 IBS），WSL2 的虛擬機沒有把這個功能提供給 Linux。`perf mem` 也因同樣理由失敗。所以在本課環境裡，我們用替代流程：

1. `perf stat` 比較「多 thread」與「單 thread」的 IPC（每 cycle 指令數）與 L1 miss。
2. `perf record -e cache-misses:u` 找出是哪個函式。
3. 用 `offsetof` 或 gdb 的 `ptype /o struct foo` 檢查欄位排版，找出落在同一個 64 bytes 內、由不同 thread 寫的欄位。
4. 把它們分開，再量一次。**假設被證實的依據是第 4 步，不是第 3 步。**

有實體 Linux 機器時，直接用 `perf c2c`，延伸閱讀有教學。（這部分未在實體機實測。）

## 範例二：修對齊的正確寫法

### C：`_Alignas`，以及 `malloc` 的陷阱

`_Alignas(64)` 加在 struct 的成員上，會讓整個 struct 的對齊與大小都變成 64 的倍數，陣列元素因此各占一條 line。但 `malloc` 不知道你的型別需要 64：

```c
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
struct slot { _Alignas(64) long n; };
int main(void) {
    struct slot *a = malloc(4 * sizeof *a);
    struct slot *b = aligned_alloc(64, 4 * sizeof *b);   /* 大小必須是對齊值的倍數 */
    printf("malloc        %% 64 = %zu\n", (size_t)((uintptr_t)a % 64));
    printf("aligned_alloc %% 64 = %zu\n", (size_t)((uintptr_t)b % 64));
    free(a); free(b);
}
```

```text
malloc        % 64 = 32
aligned_alloc % 64 = 0
```

`malloc` 只保證滿足一般基本型別的對齊（x86-64 glibc 是 16）。拿它裝對齊需求更高的型別，除了 padding 失效，依標準也是 undefined behavior，編譯器有權產生假設已對齊的指令。C++ 的 `new` 從 C++17 起會自動處理這類型別。

### C++：`hardware_destructive_interference_size`

C++17 在 `<new>` 定義了兩個常數，名字很長但意思直接：

- `std::hardware_destructive_interference_size`：兩個東西要隔多遠，才不會互相干擾（避免 false sharing）。
- `std::hardware_constructive_interference_size`：多小的東西可以一起被抓進來（刻意放在同一條 line）。

```cpp
#include <iostream>
#include <new>
struct A { alignas(std::hardware_destructive_interference_size) long n; };
int main() {
#ifdef __cpp_lib_hardware_interference_size
    std::cout << "macro=" << __cpp_lib_hardware_interference_size << '\n';
#endif
    std::cout << std::hardware_destructive_interference_size << ' '
              << std::hardware_constructive_interference_size << ' ' << sizeof(A) << '\n';
}
```

各編譯器實測：

| 編譯器 | 結果 |
|---|---|
| g++ 11.4 | 編譯失敗：`'hardware_destructive_interference_size' is not a member of 'std'` |
| clang++ 14（搭配本機的 libstdc++） | 編譯失敗，同樣找不到 |
| g++-12 | `64 64 64`，macro 值 201703 |
| gcc 14（容器） | `64 64 64` |

GCC 從 12 版開始支援，所以本課的主編譯器**不能用**。即使能用，把它寫進標頭檔時 GCC 12 會警告：

```text
hd.h:3:25: warning: use of 'std::hardware_destructive_interference_size' [-Winterference-size]
note: its value can vary between compiler versions or with different '-mtune' or '-mcpu' flags
note: if this use is part of a public ABI, change it to instead use a constant variable you define
```

這個警告有道理。假設函式庫用 64 編譯，你的程式用另一組 `-mtune` 得到不同的值，兩邊對同一個 struct 的大小認知不同，資料就會讀錯位置。這叫 ABI（二進位介面）不相容。

我們的建議是**自己定義常數**，並在註解寫明理由。本課之後都這樣寫：

```cpp
constexpr std::size_t kCacheLine = 64;   // x86-64；移植到別的平台時要檢查
struct alignas(kCacheLine) Slot { std::atomic<long> n{0}; };
static_assert(sizeof(Slot) == kCacheLine);
```

## 範例三：量出鎖競爭

False sharing 要看硬體計數器，鎖競爭則要回答三個問題：**多常搶不到、等多久、持有多久**。下面的鎖會自己記帳。方法是先 `trylock`，失敗才代表有競爭，這時才開始計時：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

/* 一把會自己記帳的鎖。統計欄位只在持鎖時更新，因此不需要 atomic。 */
struct pmutex {
    pthread_mutex_t m;
    uint64_t acquired, contended, wait_ns, hold_ns, since;
};
static struct pmutex L = { .m = PTHREAD_MUTEX_INITIALIZER };
static long shared;
static int inside, outside;       /* 臨界區內、外各做多少工 */

static uint64_t now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000000000ull + t.tv_nsec;
}
static void pm_lock(struct pmutex *p) {
    if (pthread_mutex_trylock(&p->m) == 0) {
        p->acquired++;
    } else {                      /* 搶不到：量等了多久 */
        uint64_t t0 = now();
        pthread_mutex_lock(&p->m);
        p->wait_ns += now() - t0;
        p->acquired++; p->contended++;
    }
    p->since = now();
}
static void pm_unlock(struct pmutex *p) {
    p->hold_ns += now() - p->since;
    pthread_mutex_unlock(&p->m);
}
static void spin_work(int n) {
    for (volatile int i = 0; i < n; i++) { }
}
static void *work(void *arg) {
    long n = (long)arg;
    for (long i = 0; i < n; i++) {
        pm_lock(&L);
        shared++;
        spin_work(inside);
        pm_unlock(&L);
        spin_work(outside);
    }
    return NULL;
}
int main(int argc, char **argv) {
    if (argc != 4) return 1;
    int nt = atoi(argv[1]); inside = atoi(argv[2]); outside = atoi(argv[3]);
    const long total = 200000;    /* 總工作量固定，由 nt 個 thread 分攤 */
    pthread_t t[16];
    if (nt < 1 || nt > 16) return 1;
    uint64_t t0 = now();
    for (int i = 0; i < nt; i++)
        pthread_create(&t[i], NULL, work, (void *)(total / nt));
    for (int i = 0; i < nt; i++) pthread_join(t[i], NULL);
    double ms = (now() - t0) / 1e6;
    printf("threads=%d in=%d out=%d  %.0f ms  contended=%.1f%%  "
           "avg_wait=%.0f ns  avg_hold=%.0f ns  utilization=%.0f%%\n",
           nt, inside, outside, ms, 100.0 * L.contended / L.acquired,
           L.contended ? (double)L.wait_ns / L.contended : 0.0,
           (double)L.hold_ns / L.acquired, L.hold_ns / 1e4 / ms);
    return shared != total / nt * nt;
}
```

總工作量固定，由各 thread 分攤。參數依序是 thread 數、臨界區內的工作量、臨界區外的工作量。各跑 3 次，取時間居中的那次：

```text
threads=1 in=200 out=2000  222 ms  contended=0.0%  avg_wait=0 ns  avg_hold=80 ns  utilization=7%
threads=2 in=200 out=2000  123 ms  contended=2.3%  avg_wait=718 ns  avg_hold=81 ns  utilization=13%
threads=4 in=200 out=2000  75 ms  contended=9.4%  avg_wait=1329 ns  avg_hold=85 ns  utilization=22%
threads=8 in=200 out=2000  104 ms  contended=33.1%  avg_wait=3793 ns  avg_hold=117 ns  utilization=23%
threads=8 in=20 out=2000  67 ms  contended=25.8%  avg_wait=1592 ns  avg_hold=34 ns  utilization=10%
```

這些數字怎麼讀：

- **utilization** 是「鎖被持有的時間 ÷ 總時間」。它接近 100% 時，再加 thread 也不會變快。這裡 8 個 thread 才 23%，鎖離飽和還很遠。
- **可是 8 個 thread 比 4 個還慢**（104 ms 對 75 ms）。鎖沒飽和，加 thread 卻是減產，所以瓶頸不在「輪流持有」本身，而在下一點的等待成本。[Ch 41](./41-scalable-design.md) 會用一個模型描述這種曲線。
- **avg_wait 遠大於 avg_hold**：每次持有約 0.1 微秒，搶不到時卻平均等 0.7–3.8 微秒。多出來的不是在等別人做事，而是睡下去再被叫醒的成本。glibc 的 mutex 搶不到就呼叫 futex 請 kernel 讓它睡（[Ch 33](./33-futex.md)、[Ch 34](./34-glibc-mutex-condvar.md)），醒來還要等排程器分配 CPU。
- 把臨界區內的工作從 200 縮到 20，競爭比例與等待都下降。這就是 Ch 41「縮小臨界區」的依據。

記帳本身有成本：`now()` 在臨界區內被呼叫，會讓持有時間變長。這種做法適合找問題，不適合一直開著。

### 不改程式碼：從外面看

不能改原始碼時，數 futex 系統呼叫。沒有競爭的 mutex 完全在使用者空間完成，不會進 kernel，所以 **futex 次數就是競爭的代理指標**：

```bash
docker run --rm --privileged -v "$PWD":/w -w /w mtperf sh -c \
  'mount -t tracefs t /sys/kernel/tracing; perf stat -e context-switches,syscalls:sys_enter_futex ./cont 8 200 2000'
```

| | 1 個 thread | 8 個 thread（5 次平均） |
|---|---|---|
| futex 呼叫 | 1 | 157038 |
| context switch | 2 | 7284 |

`mount` 那一步是必要的：這個事件是 kernel 的 tracepoint，perf 要透過 tracefs 才找得到它。

### `perf lock` 能用，但它看的是 kernel 的鎖

`perf lock record` 與 `perf lock contention` 在本環境可以執行，輸出節錄如下：

```text
 contended   total wait     max wait     avg wait         type   caller

      2459     63.93 ms     16.47 ms     26.00 us     spinlock   __x64_sys_futex+0x111
       719     57.66 ms     16.42 ms     80.20 us     spinlock   __futex_wait+0x8e
```

請注意它報告的是 `spinlock`，呼叫者是 futex 的 kernel 程式碼。它**不是**在說你的 `pthread_mutex_t`，而是你的 mutex 競爭太兇，害 kernel 裡保護 futex 等待佇列的鎖也跟著競爭。它能當旁證，不能直接告訴你是哪一把使用者空間的鎖。另外，這份 perf 不支援 `-b`（BPF 模式），會印 `no BUILD_BPF_SKEL=1`。

## 對比與取捨

| 症狀 | False sharing | 鎖競爭 | 單純 CPU 不夠 |
|---|---|---|---|
| CPU 使用率 | 高，全部核心滿載 | 常常偏低，thread 在睡 | 高 |
| IPC | 很低（本例 0.04） | 執行時正常 | 正常 |
| futex／context switch | 少 | 多 | 少到中等 |
| L1 miss，來自別的 cache | 多 | 中等（鎖本身那條 line） | 少 |
| 解法 | 改排版、每個 thread 一份 | 縮小臨界區、分片 | 演算法、更多核 |

spinlock 的競爭是例外：等待者在忙碌打轉，所以 CPU 滿載、futex 為零，看起來像 false sharing（見 [Ch 31](./31-spinlock.md)）。

padding 也有代價。一個 8 bytes 的計數器變成 64 bytes，八倍記憶體；資料變稀疏後，走訪它的程式反而會多出 cache miss。只對**被不同 thread 頻繁寫入**的欄位加 padding，不要全面套用。

### 量測方法論

本章的數字都照這份清單產生，你也應該這樣做：

1. **先寫下預測**，再跑。沒有預測就不會發現結果不合理。
2. **只改一個變因**。`fs_bad` 與 `fs_good` 的原始碼相同，差別只有一個 `_Alignas`。
3. **重複至少 5 次，報中位數與範圍**。單次結果沒有意義，平均值容易被一次干擾拉走。
4. **交錯執行 A 與 B**（A B A B…），而不是先跑完 A 再跑 B。CPU 降頻與背景工作才會平均影響兩邊。
5. **寫明條件**：CPU、thread 數、有沒有綁核、編譯旗標。
6. **驗證答案正確**。`fs.c` 最後會檢查計數；跑得快但算錯的程式不值得量。
7. **差距小於抖動就說「量不出差別」**。

## 踩雷集錦

1. **「沒有共享變數，就不會互相影響」**：語言層級沒有共享，硬體層級仍可能共享 cache line。TSan 不會報告 false sharing，因為它不是 data race。
2. **「加了 `alignas(64)` 就一定對齊」**：在 C 裡用 `malloc` 配置就失效，本章量到餘數 32。用 `aligned_alloc`。
3. **「`perf lock` 沒列出我的 mutex，所以沒有競爭」**：它看的是 kernel 的鎖。使用者空間的 mutex 要看 futex 次數或自己插樁。
4. **只 padding 後面不管前面**：把 `struct { long a; char pad[56]; }` 放在沒有對齊的位址上，它會跨在兩條 line 上，仍可能和鄰居共用。要用對齊，不是只湊大小。
5. **在 SMT 的同一顆核上測 false sharing**：兩個硬體執行緒共用 L1，你會得到「沒有問題」的錯誤結論。先看 `lscpu -e`。
6. **用 `-O0` 量效能**：編譯器沒做最佳化，迴圈自己的成本會蓋過你想量的東西。

## 進階：再往深一層

**有時要隔 128 bytes。** 有些 Intel CPU 的 L2 會把相鄰的兩條 line 成對預取，所以隔 64 bytes 仍可能互相干擾；一些高效能函式庫因此用 128。我們沒有 Intel 機器可以驗證，請在你的目標機器上量。

**True sharing 沒辦法靠 padding 解決。** 如果 8 個 thread 都對同一個 `atomic<long>` 做 `fetch_add`，那條 line 一樣會來回搬，而且是真的在共享。解法是別共享，也就是 Ch 41 的分片計數器。

**常見的 false sharing 地點**：ring buffer 的 `head` 與 `tail`（[Ch 36](./36-spsc-ring-buffer.md)）、以 thread id 為索引的結果陣列、「幾乎只讀的設定」旁邊放著「一直在加的統計值」、鎖和它保護的資料以外的熱門欄位。

**Off-CPU 分析**：一般的 profiler 只取樣正在執行的 thread，睡著等鎖的時間完全看不到。要看「thread 為什麼沒在跑」，得追蹤排程事件。延伸閱讀有 Brendan Gregg 的說明。

## 動手練習

1. 把 `fs.c` 的 `CPU_SET(id * 2, …)` 改成 `CPU_SET(id, …)`，跑 2 個 thread。先預測，再解釋結果。
2. 把 `_Alignas(64)` 改成 `_Alignas(32)`，用 4 個 thread 跑。一條 line 裡現在有幾格？時間落在哪裡？
3. 用 `./cont 8 2000 200` 讓臨界區比外面還長。utilization 會是多少？再加 thread 有用嗎？
4. 寫一個 struct，放一個幾乎只讀的旗標和一個一直被寫的計數器，量「擠在一起」與「分開」時讀者的速度。我們量了兩回：機器忙碌時兩邊是 134–224 ms 與 201–425 ms，**看不出 padding 有幫助**；空閒時是 97–116 ms 與 25–35 ms，差了三倍多。你的結果呢？用「量測方法論」那一節說明，第一回的實驗缺了什麼。

## 本章重點整理

- False sharing 是「變數不同、cache line 相同」；它不影響正確性，只影響速度，本機 8 個 thread 時差了約 140 倍。
- 指紋是指令數不變、IPC 崩落、miss 由別的核補上。
- 鎖競爭看三件事：搶不到的比例、等待時間、持有時間。等待常常比持有長一個數量級以上，因為包含了睡眠與喚醒。
- WSL2 上 `perf stat` 與 `perf record` 可用，`perf c2c` 不可用，`perf lock` 只看得到 kernel 的鎖。
- `hardware_destructive_interference_size` 要 GCC 12 以上，而且不適合出現在公開介面，自己定義常數比較穩。

## 自我檢核

- [ ] 不看筆記，畫出兩個核輪流寫同一條 line 時的狀態變化
- [ ] 同事說「多執行緒版本比較慢，一定是鎖的問題」，你會請他先看哪三個數字？
- [ ] 解釋為什麼 false sharing 的程式 CPU 使用率是滿的，鎖競爭的卻可能很低
- [ ] 說出兩種「加了 padding 卻沒有效果」的情況
- [ ] 你手邊的專案裡，哪個 struct 最可能有 false sharing？為什麼？

## 延伸閱讀

### 論文

- **[An Analysis of Linux Scalability to Many Cores](https://www.usenix.org/conference/osdi10/analysis-linux-scalability-many-cores)** — Boyd-Wickizer 等人，OSDI 2010
  - **核心貢獻**：在 48 核機器上跑七個真實應用，逐一找出 kernel 裡的擴展瓶頸，其中包含 false sharing 與共享計數器
  - **讀哪裡**：先看各應用的瓶頸列表，再挑一個看它怎麼從量測推到原因
  - **和本章的關聯**：示範「先量測、再歸因、再修改」的完整流程；讀完本章即可閱讀

### 官方文件

- **[False Sharing](https://www.kernel.org/doc/html/latest/kernel-hacking/false-sharing.html)** — Linux kernel 文件
  - **讀哪裡**：整篇不長，重點是如何偵測，以及可行的緩解方式
  - **學到什麼**：kernel 開發者如何判斷「值不值得修」，以及 padding 以外的手段。需要會看 C struct
- **[GCC 12 Release Notes](https://gcc.gnu.org/gcc-12/changes.html)** 與 **[-Winterference-size 說明](https://gcc.gnu.org/onlinedocs/gcc-12.1.0/gcc/Warning-Options.html)**
  - **讀哪裡**：在頁面內搜尋 `interference`
  - **學到什麼**：為什麼 GCC 認為這個標準常數不該出現在公開標頭檔

### 技術文章

- **[C2C - False Sharing Detection in Linux Perf](https://joemario.github.io/blog/2016/09/01/c2c-blog/)** — Joe Mario（2016）
  - **這篇說什麼**：逐欄解釋 `perf c2c report` 的輸出，補上本章在 WSL2 上無法示範的部分
  - **前提**：要有支援記憶體取樣的實體機才能跟著做
- **[Off-CPU Analysis](https://www.brendangregg.com/offcpuanalysis.html)** — Brendan Gregg
  - **讀哪裡**：開頭的概念圖與「為什麼 CPU profiler 看不到」的說明
  - **和本章的關聯**：把「thread 在等鎖」變成看得見的資料

量出瓶頸之後，下一步是改設計，讓 thread 之間需要共享的東西變少。

→ [Ch 41 可擴展設計](./41-scalable-design.md)
