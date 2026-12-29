# Ch 24 — Cache 與 MESI

> **目標**：理解資料在核心之間以 cache line 為單位移動，能逐步推導 MESI 狀態轉換，並親手量出一條 line 在兩個核心間往返的成本。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G（8 核 16 緒，每核 L1d 32 KiB、L2 512 KiB，共用 L3 16 MiB）。WSL 跑在虛擬機裡，量測時機器上還有其他工作，**請看倍數，不要看小數點**。

## 為什麼需要這個？

[Ch 6](./06-mutex.md) 加了 mutex 之後，程式對了，卻可能比單一 thread 還慢。[Ch 1](./01-why-concurrency.md) 說過，多一倍核心不等於快一倍。要解釋這些現象，光看 C 程式碼不夠，得知道資料在哪裡、怎麼移動。

早期的 CPU 與記憶體速度相近，沒有這個問題。後來 CPU 快了非常多，DRAM 卻跟不上，於是每個核心旁邊放了小而快的 **cache**，保留最近用過的資料。單核時代這是純粹的好處。多核時代卻冒出新問題：同一份資料在好幾個 cache 裡各有一份副本，一個核心改了，其他副本怎麼辦？

答案是 **cache coherence（快取一致性）協定**。它讓程式設計者不必手動同步副本，代價是寫入時核心之間要互相通訊。這一章就是在算這筆帳。

## 先建立直覺

想像一間辦公室共用一本規章，每個人可以影印一頁放在自己桌上：

- 大家都只是**看**：人手一份影本，互不干擾。
- 有人要**改**：必須先請所有人把影本丟掉，自己拿著唯一的一份改。
- 之後別人要看：得來找他要最新版。

```text
只讀：   [影本] [影本] [影本]        各看各的，快
要寫：   [丟掉] [唯一] [丟掉]        先通知、等回應，才能改
輪流寫： 唯一的那份在大家桌上跑來跑去  ← 這就是慢的原因
```

這個比喻有兩個限制：硬體搬的不是「一頁規章」而是固定 64 bytes 的區塊；而且「丟掉影本」由硬體自動完成，程式看不到。

## 核心概念：記憶體階層與 cache line

### Cache line：搬運的最小單位

CPU 不會只搬 4 bytes 的 `int`。cache 與記憶體之間以 **cache line** 為單位搬運，x86 是 64 bytes，並從 64 的倍數位址開始。查詢本機：

```bash
getconf -a | grep -E 'L1_DCACHE|DCACHE_LINESIZE|LEVEL[23]_CACHE_SIZE'
```

```text
LEVEL1_DCACHE_SIZE                 32768
LEVEL1_DCACHE_ASSOC                8
LEVEL1_DCACHE_LINESIZE             64
LEVEL2_CACHE_SIZE                  524288
LEVEL3_CACHE_SIZE                  16777216
```

```text
位址  0x1000                              0x1040
      ├──────────── 一條 line ────────────┤├─── 下一條 ───
      │ a │ b │ c │ ... 可放 16 個 int     │
      讀 a 時，b、c 也一起進了 cache
```

為什麼不是一個 byte 一個 byte 搬？程式通常會接著用鄰近的資料（空間區域性），一次搬 64 bytes 比較划算；每條 line 也只需要一份狀態紀錄。

### 每一層差多少？

下面的程式把節點隨機串成一圈，沿著指標走。每個 load 都要等前一個完成，隨機順序則讓硬體預先抓取（prefetch）猜不到：

```c
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define LINE 64                       /* 本機 cache line 大小，見 getconf */

struct node { struct node *next; char pad[LINE - sizeof(struct node *)]; };

static double now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e9 + t.tv_nsec;
}

int main(void) {
    size_t kib[] = {16, 256, 4096, 131072};   /* 分別落在 L1、L2、L3、DRAM */
    for (int k = 0; k < 4; k++) {
        size_t n = kib[k] * 1024 / LINE;
        struct node *a = aligned_alloc(LINE, n * LINE);
        size_t *idx = malloc(n * sizeof *idx);
        for (size_t i = 0; i < n; i++) idx[i] = i;
        srand(1);
        for (size_t i = n - 1; i > 0; i--) {          /* 洗牌，讓 prefetcher 猜不到 */
            size_t j = (((size_t)rand() << 16) ^ (size_t)rand()) % (i + 1);
            size_t t = idx[i]; idx[i] = idx[j]; idx[j] = t;
        }
        for (size_t i = 0; i < n; i++) a[idx[i]].next = &a[idx[(i + 1) % n]];
        struct node *p = &a[idx[0]];
        for (size_t i = 0; i < n; i++) p = p->next;   /* 先走一圈暖機 */
        long steps = 20000000;
        double t0 = now_ns();
        for (long i = 0; i < steps; i++) p = p->next;
        double t1 = now_ns();
        printf("%7zu KiB: %6.2f ns/load (p=%d)\n", kib[k], (t1 - t0) / steps, p != NULL);
        free(idx); free(a);
    }
    return 0;
}
```

5 次的中位數：

| 資料大小 | 落在 | ns/load |
|---|---|---|
| 16 KiB | L1（32 KiB） | 0.97 |
| 256 KiB | L2（512 KiB） | 3.6 |
| 4 MiB | L3（共用 16 MiB） | 45（30–111） |
| 128 MiB | 多半在 DRAM | 242（224–300） |

每往外一層就貴上好幾倍。4 MiB 那列的範圍特別寬（括號是最小到最大），原因是 L3 由**所有核心共用**，別的程式會把我們的資料擠出去。我們在機器忙碌時（load average 超過 15）量過同一支程式，這一列高達 284 ns，L1 那列卻只從 0.97 變成 1.2。這順便示範了一件事：**L1、L2 是私有的，L3 是公共資源**，鄰居會影響你。

## 底層機制：MESI 怎麼運作？

### 不變量

coherence 協定維持兩件事，對每一條 line 都成立：

1. **單一寫者或多個讀者**：任何時刻，要嘛恰好一個核心能寫（而且沒有別人能讀），要嘛任意多個核心只能讀。
2. **資料值**：讀到的是最近一次寫入的值。

第一條看起來就像 [Ch 9](./09-rwlock.md) 的讀寫鎖。可以把 coherence 想成硬體替每條 line 自動管理的讀寫鎖，只是它只涵蓋一次存取，不涵蓋你的 `counter++` 三步驟。

### 四個狀態

每個核心的 cache 對每條 line 記錄一個狀態：

| 狀態 | 名稱 | 別人有副本嗎 | 記憶體是最新的嗎 | 可直接讀 | 可直接寫 |
|---|---|---|---|---|---|
| **M** | Modified | 沒有 | 否（dirty） | 是 | 是 |
| **E** | Exclusive | 沒有 | 是 | 是 | 是（悄悄變 M） |
| **S** | Shared | 可能有 | 是 | 是 | **否**，要先取得獨佔 |
| **I** | Invalid | 不知道 | 不知道 | 否 | 否 |

### 狀態轉換

```text
              自己讀 miss，沒有別人有
        ┌──────────────────────────────►  E ──┐
        │                                 │   │ 自己寫（不需通訊）
        │     自己讀 miss，別人有         │   ▼
        I ──────────────────────► S       │   M
        ▲                         │ ▲     │   │
        │                         │ └─────┴───┘ 別人讀（M 要先交出資料）
        │   別人寫（收到失效通知） │
        └──────── S、E、M 都會 ───┘

        S ──自己寫：先通知別人失效，等回應──► M
        I ──自己寫：取得資料並要求獨佔────► M
```

最後兩種轉換都需要要求獨佔權，常稱為 **RFO（request for ownership）**。寫入之所以貴，不在於寫那幾個 byte，而在於等待獨佔權。

為什麼要有 E？沒有 E 的話，「先讀再寫」私有資料，每次都要從 S 發一次通知，即使根本沒有別人。E 記住「只有我有」，讓單一 thread 的程式不付多核的錢。

### 用程式追一遍

這支小模擬器追蹤三個核心對同一條 line 的狀態。它是單執行緒的，輸出固定不變：

```c
#include <stdio.h>

#ifndef MOESI
#define MOESI 0                       /* 0：MESI  1：加入 Owned 狀態 */
#endif
#define CORES 3

static char st[CORES] = {'I', 'I', 'I'};   /* 三個核心對「同一條 line」的狀態 */
static int writebacks;                     /* 寫回記憶體的次數 */

static void core_read(int c) {
    if (st[c] != 'I') return;                      /* 命中：狀態不變 */
    int others = 0;
    for (int i = 0; i < CORES; i++) {
        if (i == c || st[i] == 'I') continue;
        others = 1;
        if (st[i] == 'M') {
            if (MOESI) {
                st[i] = 'O';                       /* 留著 dirty 資料，直接供應對方 */
            } else {
                writebacks++;                      /* 髒資料寫回，記憶體變成最新 */
                st[i] = 'S';
            }
        } else if (st[i] == 'E') {
            st[i] = 'S';
        }
    }
    st[c] = others ? 'S' : 'E';
}

static void core_write(int c) {
    for (int i = 0; i < CORES; i++)
        if (i != c) st[i] = 'I';                   /* 失效其他所有副本 */
    st[c] = 'M';
}

int main(void) {
    struct { int core; char op; } seq[] = {
        {0, 'R'}, {0, 'W'}, {1, 'R'}, {2, 'R'}, {1, 'W'}, {0, 'R'}, {1, 'W'},
    };
    printf("%-10s C0 C1 C2  寫回\n", "操作");
    for (size_t i = 0; i < sizeof seq / sizeof seq[0]; i++) {
        if (seq[i].op == 'R') core_read(seq[i].core);
        else core_write(seq[i].core);
        printf("C%d %-5s   %c  %c  %c   %d\n", seq[i].core,
               seq[i].op == 'R' ? "read" : "write", st[0], st[1], st[2], writebacks);
    }
    return 0;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread mesi.c -o mesi && ./mesi
操作     C0 C1 C2  寫回
C0 read    E  I  I   0
C0 write   M  I  I   0
C1 read    S  S  I   1
C2 read    S  S  S   1
C1 write   I  M  I   1
C0 read    S  S  I   2
C1 write   I  M  I   2
```

畫成跨核心的時序圖，看第 2 到第 5 步：

```text
   C0                      C1                      C2
   │ write → M             │                       │
   │                       │ read miss             │
   │ ◄──── 讀探詢 ──────── │                       │
   │ ───── 給資料 ───────► │                       │
   │ M→S                   │ I→S                   │
   │                       │                       │ read miss → S
   │                       │ write（目前是 S）     │
   │ ◄──── 失效 ────────── │ ────── 失效 ────────► │
   │ S→I，回應             │                       │ S→I，回應
   │ ────────────────────► │ ◄──────────────────── │
   │                       │ S→M，現在才能寫       │
```

模擬器是簡化模型：真實硬體還有請求進行中的過渡狀態、目錄或探詢過濾器，以及同時競爭的仲裁。

### AMD 用的是 MOESI

這台機器是 AMD。AMD64 架構手冊第 2 冊 7.3 節載明其協定是 **MOESI**，多了一個 **O（Owned）**：資料已被改過、記憶體是舊的，但允許別人同時持有 S 副本。整個系統只有一個核心能處於 O，由它負責供應資料與日後寫回。

用 `-DMOESI=1` 編譯同一支模擬器：

```text
操作     C0 C1 C2  寫回
C0 read    E  I  I   0
C0 write   M  I  I   0
C1 read    O  S  I   0
C2 read    O  S  S   0
C1 write   I  M  I   0
C0 read    S  O  I   0
C1 write   I  M  I   0
```

差別在「別人來讀我的 dirty 資料」：MESI 要讓記憶體也變成最新才能一起進 S，MOESI 直接轉成 O，省掉寫回。上例的寫回次數從 2 降到 0。

有 O 狀態時，S 的定義也要修正：若有人處於 O，S 持有的資料是最新的，但**記憶體不是**。Intel 的公開資料則描述另一種變體 MESIF。寫程式時的推理不受影響，差異主要是效能。

## 量測：一條 line 的乒乓

最糟的情況是兩個核心輪流寫同一條 line。用一個計數器當球：偶數輪到 A，奇數輪到 B。

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define ROUNDS 2000000L

static _Alignas(64) atomic_long ball;     /* 獨占一條 cache line */

static void pin(int cpu) {
    cpu_set_t s;
    CPU_ZERO(&s);
    CPU_SET(cpu, &s);
    if (pthread_setaffinity_np(pthread_self(), sizeof s, &s) != 0) {
        fprintf(stderr, "無法綁到 CPU %d\n", cpu);
        exit(1);
    }
}

struct arg { int cpu; long parity; };

static void *player(void *p) {
    struct arg *a = p;
    pin(a->cpu);
    for (long i = a->parity; i < 2 * ROUNDS; i += 2) {
        while (atomic_load_explicit(&ball, memory_order_acquire) != i)
            ;                                             /* 等對方把球打過來 */
        atomic_store_explicit(&ball, i + 1, memory_order_release);
    }
    return NULL;
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "用法: %s cpuA cpuB\n", argv[0]); return 1; }
    struct arg a = {atoi(argv[1]), 0}, b = {atoi(argv[2]), 1};
    pthread_t ta, tb;
    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    pthread_create(&ta, NULL, player, &a);
    pthread_create(&tb, NULL, player, &b);
    pthread_join(ta, NULL);
    pthread_join(tb, NULL);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double ns = (t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec);
    printf("CPU %d <-> %d: 單程 %.1f ns\n", a.cpu, b.cpu, ns / (2 * ROUNDS));
    return 0;
}
```

`acquire`/`release` 先當作「正確的跨 thread 傳球」，[Ch 28](./28-memory-orders.md) 會解釋。每一次傳球牽涉兩件事：等待者重新讀取（line 從對方搬過來），然後寫入（要求獨佔）。

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread pingpong.c -o pingpong
lscpu -e          # 查哪些 CPU 編號屬於同一實體核
./pingpong 0 2
```

7 次的中位數：

| CPU 組合 | 關係 | 單程 |
|---|---|---|
| 0 與 1 | 同實體核的 SMT 手足 | 41 ns |
| 0 與 2 | 不同實體核 | 40 ns |
| 0 與 8 | 不同實體核 | 40 ns |
| 0 與 14 | 不同實體核 | 40 ns |

和 L1 命中的 1 ns 左右相比，大約是 40 倍。三組不同實體核的結果差不多，符合這顆 CPU 八核共用同一個 L3 的結構。在多插槽伺服器上，跨 socket 通常會再貴一截。

SMT 手足共用 L1，照理說不必搬 line，結果卻沒有比較快。可能的原因是兩個忙等迴圈在搶同一顆核心的執行資源，我們沒有用效能計數器確認，所以只當成推測。機器忙碌時波動也很大：同一組曾經量到 190 ns。

## 進一步：讀共享很便宜，寫共享很貴

四個 thread、四種存取方式：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define NTHREADS 4
#define ITERS 20000000L

struct slot { _Alignas(64) atomic_long v; };  /* 每個 slot 佔滿一條 line */
static struct slot shared_one, priv[NTHREADS];
static atomic_long packed[NTHREADS];          /* 四個計數器擠在一起 */
static int mode;                              /* 0 唯讀共享 1 各寫各的 2 擠在一起寫 3 寫同一個 */
static atomic_long sink;

static void *worker(void *p) {
    long id = (long)p, sum = 0;
    cpu_set_t s;
    CPU_ZERO(&s); CPU_SET(2 * id, &s);        /* 本機偶數編號各屬不同實體核 */
    pthread_setaffinity_np(pthread_self(), sizeof s, &s);
    for (long i = 0; i < ITERS; i++) {
        switch (mode) {
        case 0: sum += atomic_load_explicit(&shared_one.v, memory_order_relaxed); break;
        case 1: atomic_fetch_add_explicit(&priv[id].v, 1, memory_order_relaxed); break;
        case 2: atomic_fetch_add_explicit(&packed[id], 1, memory_order_relaxed); break;
        case 3: atomic_fetch_add_explicit(&shared_one.v, 1, memory_order_relaxed); break;
        }
    }
    atomic_fetch_add(&sink, sum);
    return NULL;
}

int main(void) {
    const char *name[] = {"唯讀共享同一條", "各寫各的 line", "寫同 line 不同變數", "寫同一個變數"};
    for (mode = 0; mode < 4; mode++) {
        pthread_t t[NTHREADS];
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (long i = 0; i < NTHREADS; i++) pthread_create(&t[i], NULL, worker, (void *)i);
        for (int i = 0; i < NTHREADS; i++) pthread_join(t[i], NULL);
        clock_gettime(CLOCK_MONOTONIC, &b);
        double ns = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec);
        printf("mode %d %s: %.2f ns/op（每個 thread）\n", mode, name[mode], ns / ITERS);
    }
    return 0;
}
```

5 次的中位數（每個 thread 每次操作）：

| 模式 | ns/op | line 的狀態 |
|---|---|---|
| 唯讀，大家讀同一條 | 0.52 | 全部停在 S，互不打擾 |
| 寫，各有自己的 line | 1.8 | 各自停在 M |
| 寫，**不同變數但同一條 line** | 39 | M 在四個核心間搬來搬去 |
| 寫，同一個變數 | 40 | 同上 |

第三列最值得注意。四個 thread 寫的是四個**不同的**計數器，邏輯上毫無共享，卻和搶同一個變數一樣慢：

```text
packed[0] packed[1] packed[2] packed[3]
┌────────┬────────┬────────┬────────┬──────────────┐
│ T0 寫  │ T1 寫  │ T2 寫  │ T3 寫  │  （未使用）  │  一條 64-byte line
└────────┴────────┴────────┴────────┴──────────────┘
  協定只認得 line：T0 要寫，T1/T2/T3 的副本全部失效
```

這叫 **false sharing（偽共享）**。結果是對的，只是慢，因此沒有任何正確性工具會警告你。如何用 `perf` 找出它、完整量測與修法，留到 [Ch 40](./40-false-sharing-contention.md)。現在先記住：**coherence 的單位是 line，不是變數。**

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 硬體 coherence，失效式（MESI/MOESI） | 軟體透明；連續寫只通知一次 | 共享寫入會乒乓 | 主流多核 CPU |
| 硬體 coherence，更新式 | 讀者不會 miss | 每次寫都要廣播新值 | 少見 |
| 軟體管理 cache | 硬體成本低 | 要手動 flush/invalidate，容易出錯 | 部分嵌入式、DMA |
| 不共享（message passing） | 沒有共享寫入 | 要複製與排隊 | 分散式、部分高效能設計 |

為什麼多數硬體選失效而不是更新？因為程式常對同一條 line 連續寫很多次。失效一次之後，後續寫入都是本地的 M；更新式則每次都要廣播，而對方可能根本不再讀。

## 踩雷集錦

1. **「每個核心的 cache 不同步，所以要自己 flush」**：在 x86 與一般 ARM 應用程式上，硬體保證資料 cache 之間 coherent。你需要處理的是**順序**問題，見 [Ch 25](./25-store-buffer-reordering.md)。
2. **「有 coherence，所以 `counter++` 是安全的」**：協定保護每一次讀與每一次寫，不保護中間的空檔。兩個核心可以先後讀到同一個舊值。
3. **「不同變數就不會互相影響」**：同一條 line 就會。
4. **「共享資料一定慢」**：唯讀共享很便宜。貴的是**有人寫**的共享。
5. **「寫入會直接寫到 DRAM」**：一般記憶體是 write-back，資料停在 M 狀態的 cache，被擠出去時才寫回。
6. **「`volatile` 可以繞過 cache」**：不能。它約束編譯器產生 load/store，那些指令照樣走 cache。

## 進階：再往深一層

**鎖為什麼有成本？** 一把 mutex 的狀態字就是一個被大家寫的變數。每次換人持有，狀態字與受保護資料的 line 都要搬過去。所以即使臨界區只有兩行，換手也要付幾次乒乓的錢。[Ch 32](./32-ticket-mcs-lock.md) 的 MCS lock 讓每個等待者在**自己的** line 上等，正是針對這點設計。

**探詢還是目錄？** 小系統可以把請求廣播給所有核心（snooping）。核心數一多，廣播吃不消，改用 directory 記錄「誰持有這條 line」，只通知相關的核心。兩者對軟體的保證相同。

**設計原則。** 從本章可以直接推出三條，後面會反覆用到：

```text
1. 讓資料只被一個 thread 寫（thread-local、分片）
2. 一定要共享寫入時，降低頻率（批次合併）
3. 不相干又常寫的資料，分到不同 line
```

**資安延伸。** 一條 line 在不在 cache 裡，讀取時間差很多，這個時間差本身就是資訊。Flush+Reload、Prime+Probe 等 cache side channel 都建立在此。

## 動手練習

1. 手動推導：三個核心都是 I，依序執行「C0 讀、C1 讀、C0 寫、C2 讀」。先寫出每一步的狀態，再改 `mesi.c` 的 `seq` 驗證 MESI 與 MOESI 兩種結果。
2. 把 `shared_vs_private.c` 的 `NTHREADS` 改成 2 與 8，觀察哪些模式的每次成本隨 thread 數上升。
3. 把 `pingpong.c` 的 `_Alignas(64)` 拿掉，再於 `ball` 旁邊放一個由第三個 thread 不停寫入的變數。先預測單程時間的變化。

練習 1 的參考（MESI）：`E I I` → `S S I` → `M I I` → `S I S`；MOESI 的最後一步是 `O I S`。

## 本章重點整理

- 資料以 64-byte 的 cache line 為單位移動，coherence 也以 line 為單位。
- MESI 維持「一個寫者或多個讀者」；寫入前必須讓別人的副本失效。
- 一條 line 在核心間換手，本機約 40 ns，是 L1 命中的約 40 倍。
- Coherence 不提供多步驟的原子性，也不規定不同位址之間的順序。

## 自我檢核

- [ ] 不看筆記，能否說出 M、E、S、I 各自「能不能直接寫」以及理由？
- [ ] 如果面試官問「為什麼加了 thread 反而變慢」，你能否從 cache line 的角度回答？
- [ ] 能否解釋為什麼需要 E 狀態，以及 O 狀態省了什麼？
- [ ] 你手上的程式裡，有哪些不同 thread 常寫的變數可能落在同一條 line？

## 延伸閱讀

### 書籍

- **[A Primer on Memory Consistency and Cache Coherence，第 2 版](https://pages.cs.wisc.edu/~markhill/papers/primer2020_2nd_edition.pdf)** — Nagarajan、Sorin、Hill、Wood（Morgan & Claypool，2020）
  - **這本書的定位**：這個主題的標準教科書，篇幅不長，可自作者網站取得。
  - **讀哪幾章**：第 2 章的 coherence 基礎與兩個不變量；第 6 到 8 章的 snooping 與 directory 協定屬進階。
  - **和本章的關聯**：本章的不變量出自這裡的框架。前提是知道 cache 的基本概念。

### 論文

- **[Memory Barriers: a Hardware View for Software Hackers](http://www.rdrop.com/~paulmck/scalability/paper/whymb.2010.07.23a.pdf)** — Paul E. McKenney（2010）
  - **讀哪裡**：cache 結構與 cache-coherence protocols 兩節，有完整的 MESI 訊息與轉換；之後的 store buffer 部分留到下一章。
  - **能學到什麼**：每個轉換背後實際送出的訊息種類。

### 文章

- **[A Concurrency Cost Hierarchy](https://travisdowns.github.io/blog/2020/07/06/concurrency-costs.html)** — Travis Downs（2020）
  - **能學到什麼**：把本章的「換手成本」放進更完整的階層，並提供嚴謹的量測方法。

### 官方文件

- **[AMD64 Architecture Programmer's Manual, Volume 2](https://www.scs.stanford.edu/~zyedidia/docs/x86/amd-manual.pdf)**
  - **讀哪裡**：7.3 節「Memory Coherency and Protocol」（以 3.38 版的節號為準），五個狀態的定義與轉換圖只有兩頁。

Coherence 保證單一位址不會亂。但兩個位址之間呢？下一章我們會看到 x86 給出一個任何交錯都解釋不了的答案。

→ [Ch 25 Store buffer 與重排](./25-store-buffer-reordering.md)
