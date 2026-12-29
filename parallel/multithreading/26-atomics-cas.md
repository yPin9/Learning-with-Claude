# Ch 26 — Atomic 操作與 CAS

> **目標**：知道 atomic 操作在硬體上怎麼做到不可分割，能用 CAS 迴圈組出標準沒提供的操作，並能判斷何時該用 atomic、何時該用 mutex。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0、clang 14.0.0，AMD Ryzen 7 5700G。AArch64 組語由 `aarch64-linux-gnu-gcc` 11.4.0 交叉編譯，只看組語，沒有在 ARM 上執行。

## 為什麼需要這個？

[Ch 4](./04-race-condition.md) 看過 `counter++` 會掉更新，因為它是讀、改、寫三步。[Ch 6](./06-mutex.md) 用 mutex 把三步包起來。這很正確，但為了加一而動用一把鎖，總讓人想問：CPU 能不能直接提供「一步做完的加一」？

可以。早期的多處理器用一條匯流排連接所有 CPU，CPU 會拉起 `LOCK#` 訊號鎖住整條匯流排，別人全部暫停。現代 CPU 改用 cache coherence：把那條 cache line 抓在手上，做完再放。這就是 atomic read-modify-write（RMW）指令，也是所有鎖的地基：mutex 自己就是用它做出來的（[Ch 34](./34-glibc-mutex-condvar.md)）。

## 先建立直覺

把 cache line 想成一張只有一份的登記表。普通的 `counter++` 是「看一眼表、回座位算、再走回去寫」，中間別人可能改過。atomic 加法是「把表拿在手上，看、算、寫，一氣呵成，再交出去」。

```text
普通 ++ （會掉更新）                 atomic fetch_add
T0: 讀 5                             T0: 拿住 line ┐
T1:        讀 5                                    │ 讀 5 → 寫 6
T0: 寫 6                                           ┘ 放手
T1:        寫 6   ← T0 的更新消失    T1:             拿住 line，讀 6 → 寫 7
```

> 「拿住 line」指的是 cache line 處於 M 或 E 狀態。不熟的話先看 [Ch 24 — Cache 與 MESI](./24-cache-coherence.md) 的狀態轉換。

## 基礎：stdatomic.h

C11 的 `<stdatomic.h>` 提供 `atomic_int`、`atomic_long` 等型別；C++11 對應的是 `<atomic>` 的 `std::atomic<int>`。atomic 型別有三項保證：

1. **不可分割**：不會讀到寫了一半的值（俗稱 tearing）。
2. **不構成 data race**：多個 thread 同時存取是合法的。
3. **順序**：預設是最強的 `memory_order_seq_cst`。帶 `_explicit` 的版本可以指定較弱的順序，留到 [Ch 28](./28-memory-orders.md)。

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

#define N 1000000L

static volatile long plain;       /* volatile 只是逼編譯器逐次讀寫；仍是 data race */
static atomic_long fixed;
static atomic_long split;

static void *worker(void *p) {
    (void)p;
    for (long i = 0; i < N; i++) {
        plain = plain + 1;
        atomic_fetch_add(&fixed, 1);
        atomic_store(&split, atomic_load(&split) + 1);   /* 兩個 atomic 操作，不是一個 */
    }
    return NULL;
}

int main(void) {
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    printf("預期               %ld\n", 4 * N);
    printf("plain + 1          %ld\n", plain);
    printf("atomic_fetch_add   %ld\n", atomic_load(&fixed));
    printf("load 再 store      %ld\n", atomic_load(&split));
    return 0;
}
```

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread counters.c -o counters && ./counters
```

```text
預期               4000000
plain + 1          3295071
atomic_fetch_add   4000000
load 再 store      3449919
```

你的錯誤數字會不同；我們另外兩次的第二行是 2882450 與 3900059。重點在最後一行：**每個操作都是 atomic，合起來仍然是錯的**。`atomic_load` 與 `atomic_store` 之間有縫，別人可以插進來。atomic 保護的是一次操作，不是一段程式。

`plain` 加了 `volatile` 只是為了逼編譯器每圈都存取記憶體，讓錯誤穩定出現。它仍是 data race，不要在真實程式這樣寫。

### 常用操作

| C11 | C++ | 作用 | 回傳 |
|---|---|---|---|
| `atomic_load(p)` | `a.load()` | 讀 | 目前值 |
| `atomic_store(p, v)` | `a.store(v)` | 寫 | 無 |
| `atomic_exchange(p, v)` | `a.exchange(v)` | 換掉 | **舊值** |
| `atomic_fetch_add(p, n)` | `a.fetch_add(n)` | 加 | **舊值** |
| `atomic_fetch_or/and/xor/sub` | 同名 | 位元運算、減 | **舊值** |
| `atomic_compare_exchange_strong(p, &e, d)` | `a.compare_exchange_strong(e, d)` | 等於 `e` 才換成 `d` | 是否成功 |

對 atomic 變數寫 `x++` 或 `x += 1` 也是 atomic RMW；寫 `x = x + 1` 則是一次 load 加一次 store，會掉更新。

## 底層機制：它是怎麼運作的？

### x86：`lock` 前綴

```c
#include <stdatomic.h>
#include <stdbool.h>

void add_discard(atomic_long *p)  { atomic_fetch_add(p, 1); }
long add_return(atomic_long *p)   { return atomic_fetch_add(p, 1); }
long swap_it(atomic_long *p)      { return atomic_exchange(p, 7); }
long load_it(atomic_long *p)      { return atomic_load(p); }
void store_it(atomic_long *p)     { atomic_store(p, 7); }
bool cas_it(atomic_long *p, long *expected, long desired) {
    return atomic_compare_exchange_strong(p, expected, desired);
}
long or_return(atomic_long *p)    { return atomic_fetch_or(p, 8); }
```

`gcc -std=c11 -O2 -S -masm=intel -fcf-protection=none asm.c -o -` 的結果（省略 assembler 指示行）：

```text
add_discard:
	lock add	QWORD PTR [rdi], 1
	ret
add_return:
	mov	eax, 1
	lock xadd	QWORD PTR [rdi], rax
	ret
swap_it:
	mov	eax, 7
	xchg	rax, QWORD PTR [rdi]
	ret
load_it:
	mov	rax, QWORD PTR [rdi]
	ret
store_it:
	mov	eax, 7
	xchg	rax, QWORD PTR [rdi]
	ret
cas_it:
	mov	rax, QWORD PTR [rsi]
	lock cmpxchg	QWORD PTR [rdi], rdx
	sete	r8b
	je	.L7
	mov	QWORD PTR [rsi], rax
.L7:
	mov	eax, r8d
	ret
or_return:
	mov	rax, QWORD PTR [rdi]
.L10:
	mov	rdx, rax
	mov	r8, rax
	or	rdx, 8
	lock cmpxchg	QWORD PTR [rdi], rdx
	jne	.L10
	mov	rax, r8
	ret
```

逐一來看：

- **回傳值沒人用**時，gcc 選 `lock add`；要舊值才用 `lock xadd`。
- **`xchg` 沒有 `lock` 也是 atomic**：x86 規定 `xchg` 碰記憶體時自動帶 lock 語意。
- **`atomic_load` 是普通 `mov`**：對齊的 8-byte 讀取在 x86-64 本來就不可分割。atomic 型別的價值在於約束編譯器。
- **`atomic_store` 預設用 `xchg`**：因為 seq_cst 需要排空 store buffer（[Ch 25](./25-store-buffer-reordering.md)）。
- **`fetch_or` 要舊值時變成 CAS 迴圈**：x86 沒有「OR 並回傳舊值」的指令。

`lock` 指令執行時，核心先取得該 line 的獨佔權，完成讀改寫之前不回應別人的 probe：

```text
核心 A：lock xadd [x], 1
  1. 等自己的 store buffer 排空
  2. 發出 RFO（request for ownership），其他核心的副本變成 I
  3. line 進入 M/E ─┐
  4. 讀舊值、算、寫 │ 這段期間延後處理別人的 probe
  5. 完成 ──────────┘ 之後別人才能搶走這條 line
```

如果運算元**跨越兩條 cache line**，就無法靠單一 line 的獨佔權完成，CPU 得退回鎖整個系統的 bus lock，也叫 **split lock**，會拖慢所有核心。正常對齊的 atomic 型別不會遇到；用 `#pragma pack` 硬塞才會。Linux 有偵測機制，見延伸閱讀。

### ARM：LL/SC 與 LSE

ARMv8.0 走另一條路，叫 **load-linked / store-conditional（LL/SC）**：`ldaxr` 讀值並請硬體監看這個位址，`stlxr` 只有在這段期間沒人碰過時才寫入，並回報成敗。ARMv8.1 的 LSE 擴充另外加入 `ldadd`、`cas` 這類單指令 atomic。細節可看本 repo 的 [ARM 原子操作](../../architecture/arm/20-atomics.md)。

LL/SC 帶來一個 x86 沒有的現象：**就算值相等，store 也可能失敗**，例如中斷打斷了監看。這正是 weak CAS 存在的理由。

## CAS：compare-and-swap

`atomic_compare_exchange_strong(p, &expected, desired)` 等於不可分割地執行：

```text
if (*p == expected) { *p = desired; return true;  }
else                { expected = *p; return false; }   ← 失敗時會改寫 expected
```

有了 CAS，任何「讀舊值、算新值、寫回去」的函式都能做成 atomic。固定的寫法是 **CAS 迴圈**：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

static atomic_int max_seen;
static atomic_long retries;

/* 標準沒有 fetch_max（C++26 才有），用 CAS 迴圈自己做 */
static void update_max(int v) {
    int cur = atomic_load(&max_seen);
    while (cur < v) {
        if (atomic_compare_exchange_weak(&max_seen, &cur, v))
            return;                         /* 成功：cur 仍等於舊值時才寫入 */
        atomic_fetch_add(&retries, 1);      /* 失敗：cur 已被改成最新值，重新判斷 */
    }
}

static void *worker(void *p) {
    unsigned seed = (unsigned)(long)p;
    for (int i = 0; i < 1000000; i++) update_max(i * 4 + (int)(rand_r(&seed) % 4));
    return NULL;
}

int main(void) {
    pthread_t t[4];
    for (long i = 0; i < 4; i++) pthread_create(&t[i], NULL, worker, (void *)(i + 1));
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    printf("max = %d（預期介於 3999996 與 3999999）, CAS 失敗 %ld 次\n",
           atomic_load(&max_seen), atomic_load(&retries));
    return 0;
}
```

```text
max = 3999998（預期介於 3999996 與 3999999）, CAS 失敗 27181 次
max = 3999998（預期介於 3999996 與 3999999）, CAS 失敗 207844 次
```

失敗次數隨時序變動，結果永遠正確。交錯圖說明為什麼：

```text
max = 10
T0（v=30）                       T1（v=20）
cur = 10
                                 cur = 10
CAS(10→30) 成功，max=30
                                 CAS(10→20)：現值 30 ≠ 10，失敗，cur 更新為 30
                                 while (30 < 20) 不成立 → 離開，不寫入
```

CAS 把「我當初讀到的前提還成立嗎」與「寫入」綁成一步。前提不成立，就拿最新值重新判斷。

### weak 與 strong

用 AArch64（`-mno-outline-atomics`，基本 ARMv8.0）編譯兩種版本，差別一目了然：

```text
weak:                               strong:
	ldr	w3, [x1]                	ldr	w3, [x1]
	ldaxr	w4, [x0]            .L7:
	cmp	w4, w3                  	ldaxr	w4, [x0]
	bne	.L4                     	cmp	w4, w3
	stlxr	w5, w2, [x0]        	bne	.L8
	cmp	w5, 0                   	stlxr	w5, w2, [x0]
.L4:                            	cbnz	w5, .L7      ← 假失敗就重試
	cset	w0, eq              .L8:
	...                         	cset	w0, eq
```

- **weak** 在 store 失敗時直接回報失敗，稱為 **spurious failure（假失敗）**。
- **strong** 自己內建一個迴圈，只有值真的不同才回報失敗。

判斷準則：**外面本來就有迴圈，用 weak**，免得迴圈套迴圈；**只試一次、失敗就走別條路，用 strong**。在 x86 上兩者編出來相同；加上 `-march=armv8.1-a` 後也相同，都是一條 `casal`。

## Lock-free 與否：is_lock_free 與 16-byte

`std::atomic<T>` 可以套在任何 trivially copyable 的 struct 上。硬體做不到時，函式庫會**偷偷用鎖**。

```cpp
#include <atomic>
#include <cstdint>
#include <cstdio>

struct Pair  { void* ptr; std::uint64_t tag; };           // 16 bytes
struct Big   { long a, b, c; };                           // 24 bytes

template <class T> void show(const char* name) {
    std::atomic<T> a{};
    std::printf("%-6s size=%2zu align=%2zu is_lock_free=%d always=%d\n", name,
                sizeof(a), alignof(std::atomic<T>), (int)a.is_lock_free(),
                (int)std::atomic<T>::is_always_lock_free);
}

int main() {
    show<int>("int");
    show<long>("long");
    show<void*>("void*");
    show<Pair>("Pair");
    show<Big>("Big");
}
```

不連結 libatomic 會先在連結階段失敗：

```text
/usr/include/c++/11/atomic:251: undefined reference to `__atomic_is_lock_free'
```

加上 `-latomic`（要放在原始檔後面）：

```bash
g++ -std=c++20 -Wall -Wextra -O2 -g -pthread lockfree.cpp -o lockfree -latomic && ./lockfree
```

```text
int    size= 4 align= 4 is_lock_free=1 always=1
long   size= 8 align= 8 is_lock_free=1 always=1
void*  size= 8 align= 8 is_lock_free=1 always=1
Pair   size=16 align=16 is_lock_free=0 always=0
Big    size=24 align= 8 is_lock_free=0 always=0
```

`Pair` 是 16 bytes，而這顆 CPU 明明有 `cmpxchg16b`（`/proc/cpuinfo` 的 `cx16`）。為什麼說不是 lock-free？因為早期 x86 沒有承諾 16-byte 的普通讀取是 atomic，連「讀」都得用 `cmpxchg16b` 來做，而它會要求寫入權：唯讀頁面會當掉，多個讀者也會互相搶 line。GCC 開發者認為這不符合使用者對 lock-free 的期待，所以選擇回報 false。後來 Intel 與 AMD 都承諾支援 AVX 的處理器上，對齊的 16-byte 讀寫是 atomic，新版 libatomic 已利用這點。

更麻煩的是工具鏈之間不一致。同一份程式改用 `clang++ -mcx16`，我們得到：

```text
Pair   size=16 align=16 is_lock_free=0 always=1
```

「永遠 lock-free」但「現在不是 lock-free」，自相矛盾。原因是前者由 clang 在編譯期決定，後者呼叫 GCC 的 libatomic。結論：**16-byte atomic 的行為要在你的工具鏈上實測**，不要從 CPU 規格推論。

真的需要 16-byte CAS 時（[Ch 37](./37-treiber-stack-aba.md) 用「指標加版本號」解決 ABA 就需要），GCC 的舊式 `__sync` 內建函式配 `-mcx16` 會直接展開：

```c
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>

typedef unsigned __int128 u128;
static _Alignas(16) u128 cell;            /* cmpxchg16b 要求 16-byte 對齊 */

static void *worker(void *p) {
    (void)p;
    for (int i = 0; i < 1000000; i++) {
        u128 old = cell;                  /* 可能讀到半新半舊；CAS 會把它擋下來 */
        for (;;) {
            uint64_t lo = (uint64_t)old + 1, hi = (uint64_t)(old >> 64) + 2;
            u128 want = ((u128)hi << 64) | lo;
            u128 seen = __sync_val_compare_and_swap(&cell, old, want);
            if (seen == old) break;
            old = seen;
        }
    }
    return NULL;
}

int main(void) {
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    printf("lo=%lu hi=%lu\n", (unsigned long)(uint64_t)cell, (unsigned long)(uint64_t)(cell >> 64));
    return 0;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -mcx16 cas16.c -o cas16 && ./cas16
lo=4000000 hi=8000000
```

兩半永遠一起更新。這支程式有一處不符合標準：`u128 old = cell` 是普通讀取，與別人的 CAS 構成 data race。它在這個編譯器與平台上可行，因為讀到撕裂的值時 CAS 會失敗並給回正確值。這是平台專屬寫法，不是可攜的 C。

## 成本：與 mutex 比較

每個 thread 做 500 萬次「加一」，比較四種做法：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define ITERS 5000000L

static _Alignas(64) atomic_long ctr;
static _Alignas(64) long guarded;
static _Alignas(64) pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static int mode;
static const char *name[] = {"relaxed load+store", "fetch_add", "CAS 迴圈", "mutex"};

static void *worker(void *p) {
    cpu_set_t s;
    CPU_ZERO(&s); CPU_SET(2 * (long)p, &s);
    pthread_setaffinity_np(pthread_self(), sizeof s, &s);
    for (long i = 0; i < ITERS; i++) {
        if (mode == 0) {
            atomic_store_explicit(&ctr, atomic_load_explicit(&ctr, memory_order_relaxed) + 1,
                                  memory_order_relaxed);
        } else if (mode == 1) {
            atomic_fetch_add(&ctr, 1);
        } else if (mode == 2) {
            long c = atomic_load_explicit(&ctr, memory_order_relaxed);
            while (!atomic_compare_exchange_weak(&ctr, &c, c + 1))
                ;
        } else {
            pthread_mutex_lock(&mu);
            guarded++;
            pthread_mutex_unlock(&mu);
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 1;       /* 執行緒數，最多 8 */
    for (mode = 0; mode < 4; mode++) {
        pthread_t t[8];
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (long i = 0; i < n; i++) pthread_create(&t[i], NULL, worker, (void *)i);
        for (int i = 0; i < n; i++) pthread_join(t[i], NULL);
        clock_gettime(CLOCK_MONOTONIC, &b);
        double ns = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec);
        printf("n=%d %-20s %7.2f ns/op\n", n, name[mode], ns / ITERS);
    }
    return 0;
}
```

每格是 5 次的中位數，單位 ns/op（從單一 thread 的角度）。thread 綁在不同實體核。測量時機器上還有其他工作，load average 約 14 到 21，**只看量級，不要看個位數**：

| 做法 | 1 thread | 4 threads | 8 threads | 結果正確？ |
|---|---|---|---|---|
| relaxed load + store | 2.6 | 6.8 | 28 | 否，會掉更新 |
| `fetch_add` | 6.4 | 19 | 67 | 是 |
| CAS 迴圈 | 7.7 | 29 | 143 | 是 |
| mutex | 32 | 99 | 220 | 是 |

三個觀察：

1. **沒人競爭時 mutex 也不慢**：約 32 ns，其中就包含 lock 與 unlock 的 atomic 指令，不需要進 kernel。
2. **有人競爭時，atomic 也會變慢**：從 6 ns 到 67 ns。瓶頸是 cache line 來回搬，不是指令本身。atomic 不等於可擴展。
3. **CAS 迴圈比 `fetch_add` 差**：`fetch_add` 拿到 line 就一定成功；CAS 拿到 line 後可能發現值已變，白跑一趟。能用 `fetch_add` 就不要用 CAS。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| `fetch_add` 等單一 RMW | 一次成功、程式短 | 只有固定幾種運算 | 計數器、旗標、發號碼 |
| CAS 迴圈 | 可表達任意單變數更新 | 高競爭時重試；邏輯複雜 | max、狀態機、lock-free 結構 |
| mutex | 可保護多個變數與長操作 | 有排隊與睡眠成本 | **不變量牽涉兩個以上變數時** |
| 每個 thread 一份再合併 | 幾乎沒有競爭 | 讀總和較慢 | 高頻統計（[Ch 41](./41-scalable-design.md)） |

選擇的關鍵不是「哪個比較快」，而是「不變量涵蓋幾個變數」。兩個 atomic 變數加起來，不會變成一個 atomic 的 pair。

## 踩雷集錦

1. **「每個變數都改成 atomic 就執行緒安全了」**：不會。`counters.c` 最後一行就是反例。不變量橫跨多個操作時仍需要鎖或 CAS。
2. **忘記 CAS 失敗會改寫 `expected`**：在迴圈裡這很方便；若你之後還要用原本的期望值，要先另存一份。
3. **在 CAS 迴圈內做有副作用的事**：迴圈可能重跑很多次。`malloc`、I/O、`push_back` 都要放在外面。
4. **對含 padding 的 struct 做 CAS**：C 的比較是逐 byte（如同 `memcmp`），padding 內容不同就會失敗。C++20 起改為比較 value representation，會排除 padding。穩妥的做法是設計沒有 padding 的 struct。
5. **「CAS 成功代表中間沒人動過」**：只代表現在的值等於舊值。值可能從 A 變 B 又變回 A，這就是 ABA 問題（[Ch 37](./37-treiber-stack-aba.md)）。
6. **以為 `std::atomic<T>` 一定 lock-free**：在 signal handler 或跨 process 共享記憶體使用前，要用 `static_assert(std::atomic<T>::is_always_lock_free)` 檢查。

## 進階：再往深一層

**標準正在補齊缺口。** C++26 加入 `fetch_max` 與 `fetch_min`（提案 P0493R5），`casmax.c` 的迴圈未來可以由標準函式庫提供。有趣的細節是：我們的版本在值不需要更新時不寫入，標準版則定義成總是執行 RMW，因此記憶體順序的效果不同。

**CAS 為什麼這麼特別？** Herlihy 證明了各種原語有能力高低：只有讀寫，無法讓兩個 thread 以 wait-free 的方式達成共識；`fetch_add`、`exchange` 可以處理兩個；CAS 可以處理任意多個。這是 lock-free 演算法幾乎都建立在 CAS（或 LL/SC）上的理論原因。wait-free 的定義見 [Ch 35](./35-progress-linearizability.md)。

**面試常見題：「mutex 和 atomic 差在哪？」** 可以這樣組織：保護範圍（多變數或單變數）、等待方式（可睡眠或重試）、競爭下的行為（兩者都受限於 cache line），最後補一句 mutex 本身由 atomic 組成。

## 動手練習

1. 用 CAS 迴圈寫 `bool try_acquire(atomic_int *permits)`：大於 0 才減 1 並回傳 true。說明為什麼直接 `fetch_sub` 再檢查是錯的。
2. 把 `casmax.c` 的 `while (cur < v)` 改成 `if (cur < v)` 且只試一次，觀察最大值是否仍正確，並解釋。
3. 把 `cost.c` 的 `ctr` 換成每個 thread 各自一條 cache line 的計數器，看 `fetch_add` 在 8 個 thread 時變成多少。

## 本章重點整理

- Atomic RMW 靠「抓住 cache line 的獨佔權直到寫完」達成不可分割。
- CAS 把「前提仍成立」與「寫入」合成一步；失敗就拿新值重來。
- 迴圈裡用 weak，單次嘗試用 strong；差別來自 LL/SC 架構的假失敗。
- Atomic 只保護單一變數的單一操作，而且在高競爭下一樣會慢。

## 自我檢核

- [ ] 能否解釋為什麼 `atomic_store(&x, atomic_load(&x) + 1)` 會掉更新？
- [ ] 不看筆記，能否寫出 CAS 迴圈的骨架，並指出 `expected` 在哪裡被更新？
- [ ] 如果面試官問「`compare_exchange_weak` 為什麼會無故失敗」，你會怎麼回答？
- [ ] 舉一個你該用 mutex 而不是 atomic 的例子，並說出它的不變量。

## 延伸閱讀

### 論文

- **[Wait-Free Synchronization](https://cs.brown.edu/~mph/Herlihy91/p124-herlihy.pdf)** — Maurice Herlihy，ACM TOPLAS（1991）
  - **核心貢獻**：用 consensus number 為同步原語排出能力階層。
  - **讀哪裡**：引言與 consensus hierarchy 的表格；證明可以先跳過。
  - **和本章的關聯**：解釋 CAS 為何是通用原語。前提是知道 CAS 的語意。

### 文章

- **[You Can Do Any Kind of Atomic Read-Modify-Write Operation](https://preshing.com/20150402/you-can-do-any-kind-of-atomic-read-modify-write-operation/)** — Jeff Preshing（2015）
  - **這篇說什麼**：用 CAS 迴圈組合任意 RMW，並談 `std::atomic` 套在較大型別上的情況。
  - **讀哪裡**：整篇；和本章的 `casmax.c` 對照。
- **[A Concurrency Cost Hierarchy](https://travisdowns.github.io/blog/2020/07/06/concurrency-costs.html)** — Travis Downs（2020）
  - **能學到什麼**：把並行操作的成本分成幾個層級，從無競爭 atomic 到 context switch，每級約差一個數量級。
  - **為什麼值得讀**：有完整的量測方法，可以拿來檢討本章較粗糙的 benchmark。

### 官方文件

- **[Bus lock detection and handling](https://docs.kernel.org/arch/x86/buslock.html)** — Linux kernel 文件
  - **讀哪裡**：整頁很短；看 split lock 的定義與 `split_lock_detect` 開機參數。
- **[GCC Bug 104688](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=104688)** 與 **[-mcx16 的設計討論](https://gcc.gnu.org/legacy-ml/gcc/2017-01/msg00167.html)**
  - **能學到什麼**：16-byte atomic 為何這麼曲折；前者的 Comment 10 有 AMD 對 AVX 對齊讀寫的說明。

我們有了不可分割的操作，但還沒說清楚「另一個 thread 看到這個 atomic 之後，還能相信哪些普通資料」。下一章建立這套推理規則。

→ [Ch 27 C11/C++11 memory model](./27-memory-model.md)
