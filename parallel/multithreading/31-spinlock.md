# Ch 31 — Spinlock

> **目標**：親手做出 TAS、TTAS、pause、指數退避四種 spinlock，能從 cache coherence 解釋它們的差別，並說清楚為什麼 user space 多半不該用它。

> **環境**：WSL2 Ubuntu 22.04、gcc/g++ 11.4、AMD Ryzen 7 5700G（8 核 16 緒）。`_mm_pause` 是 x86 專用；ARM 上對應的是 `yield` 指令。

## 為什麼需要這個？

從 [Ch 6](./06-mutex.md) 起你一直把 `pthread_mutex_lock` 當黑盒子用。Part 5 要把它拆開，而最小的鎖只需一個 atomic 變數和一個迴圈，就是 spinlock（自旋鎖）：拿不到鎖就一直重試，直到拿到為止。

它有正當用途。kernel 的中斷處理程式不能睡覺，只能原地等；如果臨界區只有幾十奈秒，讓 thread 睡去再醒來（數微秒）也比等待本身更貴。問題是這兩個理由很容易被誤用到一般程式上，本章後半會用數據說明代價。

即使你永遠不寫 spinlock，也值得學：mutex 的快速路徑、下一章的排隊鎖、lock-free 的 CAS 迴圈，全都有同樣的「很多核心搶一條 cache line」問題。

## 先建立直覺

想像一間廁所，外面站著一群人：

- **TAS**：每個人不停轉門把。每轉一次，全部的人都得讓開讓他轉。
- **TTAS**：大家先看門上的指示燈，燈變綠才去轉門把。
- **退避**：轉輸的人先走開一會兒再回來，走開的時間越來越長。
- **mutex**：登記之後回座位睡覺，有人出來時叫你。

```text
TAS       寫 寫 寫 寫 寫 寫 寫        每次都搶走 cache line
TTAS      讀讀讀讀讀讀讀 寫            多數時間讀自己 cache 裡的副本
退避       寫 ···· 寫 ········ 寫     輸了就閃遠一點
```

> cache line 在核心之間搬移的規則，見 [Ch 24 — Cache 與 MESI](./24-cache-coherence.md)。`exchange` 與 CAS 見 [Ch 26](./26-atomics-cas.md)。

## 最小的 spinlock

TAS 是 test-and-set：用一個不可分割的動作「寫入 true，並告訴我原本是什麼」。原本是 false，代表鎖是我拿到的。C11 的 `atomic_flag` 正好提供這個操作：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

typedef struct { atomic_flag held; } spinlock_t;

static void spin_lock(spinlock_t *l) {
    while (atomic_flag_test_and_set_explicit(&l->held, memory_order_acquire))
        ;                                   // 有人持有：再試一次
}
static void spin_unlock(spinlock_t *l) {
    atomic_flag_clear_explicit(&l->held, memory_order_release);
}

static spinlock_t lk = { ATOMIC_FLAG_INIT };
static long counter;                        // 由 lk 保護，本身不是 atomic

static void *work(void *arg) {
    (void)arg;
    for (int i = 0; i < 1000000; i++) {
        spin_lock(&lk);
        counter++;
        spin_unlock(&lk);
    }
    return NULL;
}

int main(void) {
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, work, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    printf("counter = %ld（預期 4000000）\n", counter);
}
```

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread spin1.c -o spin1 && ./spin1
gcc -std=c11 -Wall -Wextra -O1 -g -fsanitize=thread -pthread spin1.c -o spin1t && setarch -R ./spin1t
```

```text
counter = 4000000（預期 4000000）
counter = 4000000（預期 4000000）
```

第二行是 TSan 版（`setarch -R` 的原因見 [Ch 0](./00-environment-setup.md)），沒有任何報告。

**為什麼是 acquire / release？** `counter` 是普通變數，全靠鎖建立 happens-before。解鎖的 release 把臨界區內的寫入「發布」出去，下一個人用 acquire 讀到解鎖的值，就看得到那些寫入（[Ch 28](./28-memory-orders.md)）。改成 relaxed，互斥仍在，但資料的可見性沒有保證，TSan 會回報 data race。

## 底層機制：為什麼 TAS 在競爭下很慢？

atomic 的「寫入並取回舊值」需要 cache line 的獨占權（MESI 的 M 狀態），**就算寫進去的值和原來一樣也要**。

```text
TAS：核心 0 持鎖，1、2、3 在等
  核心 1 exchange → 把 line 搶到自己這裡（M），其他核心的副本失效
  核心 2 exchange → 再搶過去
  核心 3 exchange → 再搶過去            ← 三個人搶來搶去，全部是白工
  核心 0 要解鎖   → 寫入同一條 line，也得排隊搶！
```

最糟的是最後一行：等待者不只互相干擾，還拖慢了持鎖者解鎖。

TTAS（test-and-test-and-set）在 `exchange` 之前先用普通讀取等待：

```text
TTAS：
  核心 1、2、3 各有一份 Shared 副本，一直讀自己的 L1，不產生任何 coherence 流量
  核心 0 解鎖 → 副本失效一次 → 三人重新讀到 false → 三人同時 exchange，一人成功
```

等待期間安靜了，但**解鎖瞬間仍有一次搶奪潮**：N 個等待者同時衝上去，N−1 個失敗。指數退避（exponential backoff）處理這個問題，輸了就先等一段隨機時間，上限每次加倍，讓大家錯開。Ethernet 處理碰撞也用同一招。

### pause 是做什麼的？

x86 的 `pause` 是給自旋迴圈的提示，效果有三：

1. 讓 CPU 不要在迴圈裡預先發出一大串讀取。否則值改變時，CPU 會誤判發生記憶體順序違規，清空 pipeline 重來。
2. 讓出執行資源給同一顆實體核心上的另一個 SMT thread，那個人可能就是持鎖者。
3. 降低耗電。

它**不是** `sched_yield()`，不會讓出 CPU 給作業系統。

`pause` 停多久由處理器型號決定，差異很大（Intel 從 Skylake 起就大幅拉長）。在本課環境中量它：

- 機器閒置時：中位數 25 ns，6 次量測介於 22 到 47 ns。
- 其他程式占滿 CPU 時：同一支程式量到 86 到 241 ns。

負載一變，差了好幾倍。可能的原因包括和 SMT 鄰居共用核心，以及虛擬化：AMD 與 Intel 都能讓 hypervisor 攔截密集的 `pause`，用來偵測 guest 正在自旋。我沒有進一步分離這些因素。實務上的教訓很清楚：**不要把 `pause` 的次數當成時間單位**，換一台機器、甚至換一個時段，意義就變了。

## 四種寫法

```cpp
// locks.hpp — Ch 31、32 共用的鎖
#pragma once
#include <atomic>
#include <cstdint>
#include <immintrin.h>   // _mm_pause（x86 專用）

struct TasLock {                         // 每圈都做一次 atomic 寫入
    std::atomic<bool> locked{false};
    void lock()   { while (locked.exchange(true, std::memory_order_acquire)) { } }
    void unlock() { locked.store(false, std::memory_order_release); }
};

struct TtasLock {                        // 先用讀的等，看起來有空才搶
    std::atomic<bool> locked{false};
    void lock() {
        for (;;) {
            if (!locked.exchange(true, std::memory_order_acquire)) return;
            while (locked.load(std::memory_order_relaxed)) { }
        }
    }
    void unlock() { locked.store(false, std::memory_order_release); }
};

struct TtasPauseLock {                   // 等待迴圈裡加 pause
    std::atomic<bool> locked{false};
    void lock() {
        for (;;) {
            if (!locked.exchange(true, std::memory_order_acquire)) return;
            while (locked.load(std::memory_order_relaxed)) _mm_pause();
        }
    }
    void unlock() { locked.store(false, std::memory_order_release); }
};

struct BackoffLock {                     // 搶輸就退開，每輸一次等更久
    static constexpr unsigned kMin = 4, kMax = 1024;   // 單位：pause 次數
    std::atomic<bool> locked{false};
    void lock() {
        unsigned limit = kMin;
        thread_local uint32_t rng =
            static_cast<uint32_t>(reinterpret_cast<uintptr_t>(&rng)) | 1u;
        while (locked.exchange(true, std::memory_order_acquire)) {
            rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;   // xorshift32
            for (unsigned n = rng % limit + 1; n > 0; --n) _mm_pause();
            if (limit < kMax) limit *= 2;
            while (locked.load(std::memory_order_relaxed)) _mm_pause();
        }
    }
    void unlock() { locked.store(false, std::memory_order_release); }
};
```

`BackoffLock` 的幾個決定：

- **等待長度取隨機數**：如果每個人都等同樣久，下一輪又會撞在一起。
- **上下限 4 與 1024**：沒有普遍正確的值，它們取決於臨界區長度、核心數和 `pause` 的長度。這正是退避的缺點：參數要調，換機器就要重調。
- **退避後先讀再搶**：把 TTAS 的好處也留著。

## 實測：競爭下的曲線

每個 thread 重複「上鎖、計數器加一、解鎖、在鎖外空轉 200 圈」，臨界區極短，競爭最激烈。

<details>
<summary>點開 lockbench.cpp（Ch 32、34 也會用；locks2.hpp 在下一章）</summary>

```cpp
// lockbench.cpp — ./lockbench <鎖> <執行緒數> [毫秒] [重複次數]
#include <pthread.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>
#include "locks2.hpp"

struct PthreadMutex {
    pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
    void lock()   { pthread_mutex_lock(&m); }
    void unlock() { pthread_mutex_unlock(&m); }
};

struct AdaptiveMutex {                   // Ch 34 會用到
    pthread_mutex_t m = PTHREAD_ADAPTIVE_MUTEX_INITIALIZER_NP;
    void lock()   { pthread_mutex_lock(&m); }
    void unlock() { pthread_mutex_unlock(&m); }
};

template <class L>
struct Shared {
    alignas(64) L lock;
    alignas(64) long counter = 0;        // 被鎖保護的資料，放在另一條 cache line
};
struct alignas(64) PerThread { long ops = 0; };

template <class L>
void run(const char* name, int n, int ms, int reps) {
    std::vector<double> mops, ratio;
    for (int r = 0; r < reps; ++r) {
        Shared<L> s;
        std::vector<PerThread> per(n);
        std::atomic<bool> go{false}, stop{false};
        std::vector<std::thread> ts;
        for (int i = 0; i < n; ++i)
            ts.emplace_back([&, i] {
                while (!go.load(std::memory_order_acquire)) std::this_thread::yield();
                long ops = 0;
                while (!stop.load(std::memory_order_relaxed)) {
                    s.lock.lock();
                    s.counter = s.counter + 1;
                    s.lock.unlock();
                    for (int k = 0; k < 200; ++k) asm volatile("");   // 鎖外的工作：空轉 200 圈
                    ++ops;
                }
                per[i].ops = ops;
            });
        auto t0 = std::chrono::steady_clock::now();
        go.store(true, std::memory_order_release);
        std::this_thread::sleep_for(std::chrono::milliseconds(ms));
        stop.store(true, std::memory_order_relaxed);
        for (auto& t : ts) t.join();
        double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        long sum = 0, lo = per[0].ops, hi = per[0].ops;
        for (auto& p : per) { sum += p.ops; lo = std::min(lo, p.ops); hi = std::max(hi, p.ops); }
        if (sum != s.counter) { std::printf("互斥失敗：%ld != %ld\n", sum, s.counter); std::exit(1); }
        mops.push_back(sum / sec / 1e6);
        ratio.push_back(lo ? double(hi) / lo : 1e9);
    }
    std::sort(mops.begin(), mops.end());
    std::sort(ratio.begin(), ratio.end());
    std::printf("%-8s n=%-3d %8.2f Mops/s   最多/最少=%.2f\n", name, n, mops[reps / 2], ratio[reps / 2]);
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    int n = std::atoi(argv[2]), ms = argc > 3 ? std::atoi(argv[3]) : 200, r = argc > 4 ? std::atoi(argv[4]) : 5;
    auto is = [&](const char* s) { return std::strcmp(argv[1], s) == 0; };
    if      (is("tas"))     run<TasLock>("tas", n, ms, r);
    else if (is("ttas"))    run<TtasLock>("ttas", n, ms, r);
    else if (is("pause"))   run<TtasPauseLock>("pause", n, ms, r);
    else if (is("backoff")) run<BackoffLock>("backoff", n, ms, r);
    else if (is("ticket"))  run<TicketLock>("ticket", n, ms, r);
    else if (is("mcs"))     run<McsAdapter>("mcs", n, ms, r);
    else if (is("mutex"))   run<PthreadMutex>("mutex", n, ms, r);
    else if (is("adaptive")) run<AdaptiveMutex>("adaptive", n, ms, r);
}
```

</details>

條件：每個 thread 綁在不同的實體核心，每次量 50 ms，至少 6 次取中位數。單位是百萬次上鎖／秒，越大越好：

| 執行緒數 | TAS | TTAS | TTAS+pause | 退避 | `pthread_mutex` |
|---|---|---|---|---|---|
| 1 | 14.4 | 14.5 | 17.3 | 8.7 | 12.6 |
| 2 | 15.8 | 14.4 | 17.9 | 11.0 | 16.1 |
| 4 | 13.9 | 11.9 | 12.8 | **15.8** | 13.2 |
| 8 | 7.4 | 6.0 | 6.9 | **12.1** | 9.8 |

```text
8 個 thread（百萬次／秒）
TAS         ███████▍           7.4
TTAS        ██████             6.0
TTAS+pause  ██████▉            6.9
退避        ████████████       12.1
mutex       █████████▊         9.8
```

你的數字會不同；同一格的多次量測本身就可能差兩成以上，1 個 thread 的那一列波動更大。能確定的是這幾件事：

- **執行緒變多，總吞吐量下降**。鎖保護的工作本來就只能一個一個做，多出來的 thread 只帶來 cache line 搬移。
- **TAS 和 TTAS 看不出差別**，和教科書說的不一樣。因為這裡的臨界區只有一次加法，鎖幾乎一直在換手，TTAS 沒有「安靜讀取」的時間，每次都落在解鎖瞬間的搶奪潮。
- **退避在 4 個以上明顯勝出**，但沒有競爭時最慢。
- **8 個 thread 時 mutex 贏過前三種 spinlock**，因為搶不到的人去睡了，不再干擾持鎖者。

### 把「拖慢持鎖者」單獨量出來

前面說等待者會拖慢持鎖者，要用長一點的臨界區才看得到。這支程式把鎖和資料放在同一條 cache line，持鎖者在臨界區內寫它 100 次：

<details>
<summary>點開 sameline.cpp</summary>

```cpp
// sameline.cpp — 等待者會不會拖慢持鎖者？  ./sameline <鎖> <執行緒數> [毫秒]
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>
#include "locks.hpp"

template <class L>
struct alignas(64) Line {                // 鎖和被保護的資料刻意放在同一條 cache line
    L lock;
    volatile long data[4] = {};
};
template <class L> void run(const char* name, int n, int ms) {
    Line<L> s;
    std::atomic<bool> stop{false};
    std::vector<std::thread> ts;
    for (int i = 0; i < n; ++i)
        ts.emplace_back([&] {
            while (!stop.load(std::memory_order_relaxed)) {
                s.lock.lock();
                for (int k = 0; k < 100; ++k) s.data[k % 4] = s.data[k % 4] + 1;   // 持鎖者反覆寫這條 line
                s.lock.unlock();
            }
        });
    std::this_thread::sleep_for(std::chrono::milliseconds(ms));
    stop.store(true);
    for (auto& t : ts) t.join();
    long ops = (s.data[0] + s.data[1] + s.data[2] + s.data[3]) / 100;
    std::printf("%-8s n=%d  每次臨界區 %.0f ns\n", name, n, ms * 1e6 / static_cast<double>(ops));
}
int main(int argc, char** argv) {
    if (argc < 3) return 1;
    int n = std::atoi(argv[2]), ms = argc > 3 ? std::atoi(argv[3]) : 100;
    auto is = [&](const char* s) { return std::strcmp(argv[1], s) == 0; };
    if      (is("tas"))     run<TasLock>("tas", n, ms);
    else if (is("ttas"))    run<TtasLock>("ttas", n, ms);
    else if (is("pause"))   run<TtasPauseLock>("pause", n, ms);
    else if (is("backoff")) run<BackoffLock>("backoff", n, ms);
}
```

</details>

每次臨界區花費的時間（ns，7 次的中位數，越小越好）：

| 執行緒數 | TAS | TTAS | TTAS+pause | 退避 |
|---|---|---|---|---|
| 1 | 54 | 56 | 56 | 56 |
| 2 | 281 | 424 | 299 | 181 |
| 4 | 726 | 730 | 610 | 227 |
| 6 | 1020 | 992 | 922 | 295 |

臨界區裡的程式碼完全一樣，只因為旁邊有 5 個人在等，就從 54 ns 變成約 1000 ns，**慢了將近 19 倍**。

TTAS 在這裡也沒有比較好：資料和鎖在同一條 line 上，持鎖者每寫一次，等待者的副本就失效，立刻又來讀，把 line 從持鎖者手上搶走。**「只讀不寫」只在那條 line 沒人寫的時候才是安靜的**，所以高競爭的鎖要和資料分開放。

## 為什麼 user space 多半不該用 spinlock

前面的 benchmark 對 spinlock 很友善：每個 thread 都有自己的 CPU。真實系統上，**你的 thread 隨時會被搶占**（[Ch 5](./05-scheduling-context-switch.md)），包括正拿著鎖的時候：

```text
CPU 0：  T0 拿到鎖 ─┤被搶占├──────────── 別的 thread 執行 ────────────├ T0 回來解鎖
CPU 0 上的 T1：                 spin spin spin spin（把整個時間片燒光）
```

等待者不知道持鎖者已經不在 CPU 上，繼續空轉。如果它就在**同一顆** CPU 上空轉，還會直接擋住持鎖者回來。kernel 的 spinlock 沒有這個問題，因為 kernel 在持有 spinlock 時會關閉搶占；user space 沒有這個能力。

用較長的臨界區（約數微秒）來看。4 個 thread，一次給 4 顆 CPU，一次只給 1 顆：

<details>
<summary>點開 preempt.cpp</summary>

```cpp
// preempt.cpp — 持鎖者被搶占時，等待者在做什麼？  ./preempt spin|mutex
#include <pthread.h>
#include <sys/resource.h>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>
#include "locks.hpp"

struct Mutex {
    pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
    void lock() { pthread_mutex_lock(&m); }
    void unlock() { pthread_mutex_unlock(&m); }
};

template <class L> void run(const char* name) {
    L lk; long counter = 0;
    auto t0 = std::chrono::steady_clock::now();
    std::vector<std::thread> ts;
    for (int i = 0; i < 4; ++i)
        ts.emplace_back([&] {
            for (int k = 0; k < 2000; ++k) {
                lk.lock();
                for (int j = 0; j < 20000; ++j) asm volatile("" ::: "memory");  // 臨界區約數微秒
                ++counter;
                lk.unlock();
            }
        });
    for (auto& t : ts) t.join();
    double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    rusage u; getrusage(RUSAGE_SELF, &u);
    double cpu = u.ru_utime.tv_sec + u.ru_utime.tv_usec / 1e6 + u.ru_stime.tv_sec + u.ru_stime.tv_usec / 1e6;
    std::printf("%-6s wall=%.3fs cpu=%.3fs counter=%ld\n", name, wall, cpu, counter);
}
int main(int, char** argv) {
    if (!std::strcmp(argv[1], "spin")) run<TtasPauseLock>("spin"); else run<Mutex>("mutex");
}
```

</details>

6 次的中位數：

| 條件 | 鎖 | 花費時間 | 消耗的 CPU 時間 |
|---|---|---|---|
| 4 顆 CPU | spin | 0.060 s | 0.16 s |
| 4 顆 CPU | mutex | 0.104 s | 0.16 s |
| 1 顆 CPU | spin | **0.123 s** | 0.12 s |
| 1 顆 CPU | mutex | 0.064 s | 0.06 s |

CPU 夠用時 spinlock 確實比較快，這就是它吸引人的地方。只剩 1 顆 CPU 時情況反轉：spinlock 多花一倍的 CPU，全部用在等一個不可能前進的人。你在開發機上量到第一列，上線遇到的可能是第三列。

還有更糟的情況。如果等待者是 real-time 優先權、持鎖者是普通優先權，而且兩者在同一顆 CPU 上，排程器永遠選擇等待者，持鎖者**永遠**沒機會解鎖。這是 [Ch 11](./11-deadlock-liveness.md) 的 priority inversion 變成死局。（本段未實測，為理論預期；設定 real-time 優先權需要額外權限。Linux 預設的 RT throttling 會保留一小部分時間給普通 thread，症狀可能是極慢而不是完全卡死。）

### 什麼時候可以用？

以下條件**同時**成立才考慮：

1. 臨界區極短，裡面沒有 syscall、記憶體配置、I/O 或可能的 page fault。
2. 執行緒數不超過可用的 CPU 數，最好綁定在專屬核心上。
3. 你已經量過，確認 mutex 真的是瓶頸。

符合的例子有 kernel、DPDK 之類獨占核心的封包處理、部分低延遲交易系統。一般服務跑在容器裡、CPU 配額隨時可能用完，通常不符合第二點。

## 對比與取捨

| 方案 | 等待時的行為 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|---|
| TAS | 不停寫 | 最短 | coherence 流量最大，拖慢持鎖者 | 幾乎沒有競爭 |
| TTAS + pause | 不停讀自己的 cache | 仍然很短，等待時安靜 | 解鎖瞬間一次搶奪潮，不公平 | 短臨界區、少量核心 |
| 退避 | 越等越久 | 高競爭時吞吐量好 | 參數難調，非常不公平 | 高競爭、不在意公平 |
| ticket / MCS（[Ch 32](./32-ticket-mcs-lock.md)） | 排隊 | 公平 | 怕搶占 | kernel |
| mutex（futex） | 睡覺 | 不燒 CPU，不怕搶占 | 競爭時有 syscall 成本 | **user space 的預設選擇** |

為什麼不用 `sched_yield()` 折衷？它只說「我願意讓」，沒說要讓給誰。排程器可能立刻又選回你，或選到另一個等待者。它沒有告訴 kernel「我在等這把鎖」，而 futex 正是補上這個資訊。

## 踩雷集錦

1. **「spinlock 不進 kernel，所以比較快」**：mutex 在沒有競爭時也不進 kernel（[Ch 33](./33-futex.md) 會用 `strace` 證明），兩者都是一兩個 atomic 指令。差別只在競爭時。
2. **「用 `volatile bool` 就能做鎖」**：`volatile` 不提供原子性，也不提供跨執行緒的順序。兩個 thread 可以同時讀到 false 並都以為拿到鎖。
3. **「解鎖用普通寫入，在 x86 上可以」**：硬體上碰巧可行，但編譯器可以把臨界區內的寫入移到解鎖之後，而且這是 data race。用 `store(release)`，x86 上產生的同樣是一個普通 `mov`，沒有額外成本。
4. **「在臨界區裡呼叫 `printf` 或 `malloc` 沒關係」**：它們內部可能上鎖、進 kernel 甚至睡著。所有等待者會陪著燒 CPU。
5. **「自己在筆電上測很快就好」**：開發機的 CPU 通常很閒。上線後 thread 數超過 CPU 配額，才會看到延遲突然暴增。

## 進階：再往深一層

- **鎖和資料要不要放在同一條 cache line？** benchmark 刻意用 `alignas(64)` 分開。低競爭時放在一起較好，拿到鎖也順便拿到資料；高競爭時等待者會不斷搶走持鎖者正在寫的 line。這和 [Ch 40](./40-false-sharing-contention.md) 的 false sharing 是同一類問題。
- **`pthread_spin_lock`**：glibc 有現成的，x86-64 版只有幾行組語：`lock decl` 搶鎖，失敗就 `rep; nop`（即 `pause`）加讀取等待，是 TTAS。它的 man page 也提醒，不搭配 real-time 排程使用很可能是設計錯誤。
- **自適應自旋**：先轉一小段時間，等不到再睡，兼顧兩者。glibc 的 `PTHREAD_MUTEX_ADAPTIVE_NP` 就是這樣，見 [Ch 34](./34-glibc-mutex-condvar.md)。
- **Rust 的 `spin` crate、各語言的 SpinLock 類別**：看到它們出現在一般服務的程式碼裡，值得在 review 時問一句「為什麼不是 mutex」。

## 動手練習

1. 把 `spin1.c` 的 acquire 和 release 都改成 `memory_order_relaxed`，先跑一般版，再跑 TSan 版。為什麼一個看起來正常、另一個不正常？
2. 把 `TtasPauseLock` 的 `_mm_pause()` 換成 `std::this_thread::yield()`，分別在 `taskset -c 0-3` 和 `taskset -c 0` 下跑 `preempt`，比較 wall time 和 CPU time。
3. 調整 `BackoffLock::kMax` 為 64 和 16384，各跑一次 8 個 thread 的 benchmark，觀察吞吐量與「最多/最少」的比值如何互換。

## 本章重點整理

- spinlock 用一個 atomic RMW 搶鎖，acquire/release 負責把資料交給下一位。
- TAS 每次重試都要獨占 cache line，連持鎖者解鎖都被拖慢；TTAS 改讀自己的副本；退避讓搶奪潮錯開，但犧牲公平。
- `pause` 是給 CPU 的提示，不會讓出 CPU 給作業系統，長度也因機器而異。
- user space 無法阻止持鎖者被搶占，等待者會白白燒掉時間片。預設用 mutex。
- 理論曲線要自己量：本機上 TAS 與 TTAS 在極短臨界區沒有明顯差別，退避與「鎖和資料分開放」才有。

## 自我檢核

- [ ] 不看圖，能說明 TAS 的等待者為什麼會拖慢**持鎖者**
- [ ] 能解釋 TTAS 在等待期間與解鎖瞬間各產生什麼 coherence 流量
- [ ] 同事想把 mutex 換成 spinlock「提升效能」，你會先問哪三個問題？
- [ ] 能說明 kernel 可以用 spinlock 而 user space 不適合的根本差別

## 延伸閱讀

### 論文

- **[Algorithms for Scalable Synchronization on Shared-Memory Multiprocessors](https://www.cs.rochester.edu/u/scott/papers/1991_TOCS_synch.pdf)** — Mellor-Crummey、Scott，ACM TOCS 1991
  - **核心貢獻**：系統性比較 test-and-set、退避、ticket 與佇列鎖，並提出 MCS lock
  - **讀哪裡**：第 2 節前半關於 test-and-set 與退避的部分；MCS 留到下一章再讀
  - **和本章的關聯**：本章曲線的形狀，三十多年前已經有同樣的觀察

### 部落格 / 技術文章

- **[Mutexes Are Faster Than Spinlocks](https://matklad.github.io/2020/01/04/mutexes-are-faster-than-spinlocks.html)** — Alex Kladov（rust-analyzer 作者，2020）
  - **這篇說什麼**：用 Rust 量測各種競爭程度下的 mutex 與 spinlock，結論和標題一樣
  - **讀哪裡**：整篇，注意他怎麼設計不同競爭程度的測試
- **[No nuances, just buggy code](https://www.realworldtech.com/forum/?threadid=189711&curpostid=189723)** — Linus Torvalds（Real World Technologies 論壇，2020）
  - **這篇說什麼**：從排程器的角度說明 user space spinlock 為什麼幾乎一定是錯的
  - **為什麼值得讀**：Linux 作者親自解釋「持鎖者不在 CPU 上」的後果；語氣直接，看論點就好
- **[Measuring Mutexes, Spinlocks and how Bad the Linux Scheduler Really is](https://probablydance.com/2019/12/30/measuring-mutexes-spinlocks-and-how-bad-the-linux-scheduler-really-is/)** — Malte Skarupke（2019）
  - **讀哪裡**：各種鎖的延遲量測；和上一篇一起看，上一篇正是對它的回應

### 書籍

- **《Operating Systems: Three Easy Pieces》** — Remzi 與 Andrea Arpaci-Dusseau（[Locks 一章免費線上版](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-locks.pdf)）
  - **讀哪裡**：第 28 章 Locks，從 test-and-set 一路講到 futex；適合本章與 Ch 33 之間複習，不需額外前提

TTAS 和退避都有一個共同缺點：誰拿到鎖全憑運氣。下一章讓大家排隊，然後看看排隊的代價。

→ [Ch 32 Ticket lock 與 MCS lock](./32-ticket-mcs-lock.md)
