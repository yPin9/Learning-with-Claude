# Ch 36 — SPSC ring buffer

> **目標**：從一個會算錯的版本出發，一步步寫出正確又快的單一生產者、單一消費者佇列，並能說明每一個 memory order 為什麼足夠、每一個操作在哪一行生效。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。herd7 在 `mtlab` 容器內執行（建法見 [Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

[練習 A](./practice-a-bounded-buffer.md) 的 bounded buffer 用 mutex 與 condition variable，任意多個執行緒都能用。但很多實際場合兩端各只有一個執行緒：音訊 callback 把樣本交給錄音執行緒、網卡 driver 把封包交給處理核心、log 執行緒收集某個 worker 的訊息。

這種情況叫 **SPSC**（single-producer single-consumer）。限制變嚴，換來的好處很大：不需要 CAS、不會重試，每個操作都在固定步數內結束，也就是 [Ch 35](./35-progress-linearizability.md) 定義的 wait-free。音訊 callback 絕不能等鎖，這個保證正是它要的。

## 先建立直覺

想像一條環形輸送帶，上面有固定數量的格子。廚師只管「下一個要放的格子」，服務生只管「下一個要拿的格子」：

```text
          head（服務生下一個拿）    tail（廚師下一個放）
             ↓                        ↓
   ┌────┬────┬────┬────┬────┬────┬────┬────┐
   │    │    │ C  │ D  │ E  │ F  │    │    │     容量 8
   └────┴────┴────┴────┴────┴────┴────┴────┘
   空的：head == tail        滿的：tail - head == 容量
```

關鍵觀察：**每個索引只有一個人寫**。`tail` 只有 producer 會改，`head` 只有 consumer 會改，所以不會有兩人搶著更新同一個變數，CAS 也就沒有用武之地。

### 索引只增不減

傳統寫法讓索引在 0 到 7 之間繞圈，但「全空」和「全滿」都會是 `head == tail`，得浪費一格來區分。我們改讓索引一路遞增，存取時才取餘數。這樣 `tail - head` 直接就是目前的筆數。

索引溢位怎麼辦？unsigned 的減法在溢位後仍然正確（模 2⁶⁴），但有個條件：**容量必須是 2 的次方**，否則索引從最大值繞回 0 時，取餘數的結果會跳格。後面的測試會刻意讓索引從 `SIZE_MAX - 5` 開始來驗證。

### 本章檔案怎麼組

v1 到 v3 的 class 都放進同一個 `spsc.hpp`，`bench.cpp` 與 `test.cpp` 會引用它。檔案開頭先放這幾行，再把後面各節的 class 依序貼進去：

```cpp
// spsc.hpp 的開頭
#pragma once
#include <array>
#include <atomic>
#include <bit>
#include <cstddef>
#include <optional>
#include <utility>
constexpr std::size_t kLine = 64;            // x86-64 的 cache line 大小（Ch 24）
```

## v0：用一般變數

```cpp
// v0_plain.cpp
#include <cstdio>
#include <thread>
constexpr unsigned CAP = 8;                 // 容量；為了示範刻意很小
int buf[CAP];
unsigned head = 0, tail = 0;                // 錯：兩個執行緒共用，卻是一般變數
constexpr int N = 1'000'000;

int main() {
    std::thread producer([] {
        for (int i = 0; i < N; i++) {
            while (tail - head == CAP) {}   // 滿了就等
            buf[tail % CAP] = i;
            tail = tail + 1;
        }
    });
    long long sum = 0;
    for (int i = 0; i < N; i++) {
        while (head == tail) {}             // 空的就等
        sum += buf[head % CAP];
        head = head + 1;
    }
    producer.join();
    std::printf("sum = %lld，正確答案 = %lld\n", sum, (long long)N * (N - 1) / 2);
}
```

```text
$ for i in 1 2 3; do ./v0; done
sum = 729259299175，正確答案 = 499999500000
sum = 722034207648，正確答案 = 499999500000
sum = 724884947693，正確答案 = 499999500000
```

不但錯，而且錯得離譜。用 `-O0` 編譯卻三次都對。看一下 `-O2` 的 consumer 迴圈：

```text
    1208:  mov    %eax,%edx
    120a:  add    $0x1,%eax
    120d:  and    $0x7,%edx
    1210:  movslq (%rsi,%rdx,4),%rdx      ← 讀 buf
    1214:  add    %rdx,%r12               ← 加總
    1217:  cmp    %eax,%ecx
    1219:  jne    1208
```

`while (head == tail) {}` **整個消失了**。這段程式有 data race，屬於 undefined behavior；而且 C++ 允許編譯器假設「沒有副作用的這類迴圈終究會結束」（[intro.progress]），於是等待迴圈可以直接刪除。consumer 根本沒有等，一路讀垃圾。producer 那邊也一樣，還把 `tail` 的寫入搬到整個迴圈之後，只寫一次。

很多人以為這種 bug 的症狀是「卡住」，實際上取決於編譯器的心情。別猜 UB 的症狀，把 data race 修掉。

## v1：全部 relaxed 的 atomic

```cpp
template <class T, std::size_t Cap> class SpscRelaxed {          // 錯誤版：全部 relaxed
    std::array<T, Cap> buf{};
    std::atomic<std::size_t> head{0}, tail{0};
public:
    bool try_push(T v) {
        auto t = tail.load(std::memory_order_relaxed);
        if (t - head.load(std::memory_order_relaxed) == Cap) return false;
        buf[t % Cap] = std::move(v);
        tail.store(t + 1, std::memory_order_relaxed);            // 沒有「發布」資料
        return true;
    }
    std::optional<T> try_pop() {
        auto h = head.load(std::memory_order_relaxed);
        if (h == tail.load(std::memory_order_relaxed)) return std::nullopt;
        std::optional<T> v(std::move(buf[h % Cap]));
        head.store(h + 1, std::memory_order_relaxed);
        return v;
    }
};
```

把索引換成 atomic，等待迴圈就不會被刪掉。用一百萬個整數測，結果正確：

```text
sum = 499999500000，正確答案 = 499999500000
```

它仍然是錯的。TSan 直接指出問題：

```text
$ setarch -R ./v1_tsan        （節錄）
WARNING: ThreadSanitizer: data race (pid=961025)
  Read of size 4 at 0x7fffffffe040 by main thread:
    #5 SpscRelaxed<int, 8ul>::try_pop() spsc.hpp:25
  Previous write of size 4 at 0x7fffffffe040 by thread T1:
    #0 SpscRelaxed<int, 8ul>::try_push(int) spsc.hpp:18
```

衝突的不是索引，而是 `buf` 的格子。relaxed 只保證索引本身不可分割，**沒有**在兩個執行緒之間建立 happens-before，所以「看到新的 tail」推不出「看得到格子裡的資料」。x86 的硬體剛好不會重排兩個 store，編譯器這次也沒動手，才會碰巧正確。

在允許重排的模型上會怎樣？用 herd7 窮舉最小版本（[Ch 30](./30-litmus-herd7.md)）：

```c
C spsc-relaxed
{ }
P0(int* buf, atomic_int* tail) {
  *buf = 42;
  atomic_store_explicit(tail, 1, memory_order_relaxed);
}
P1(int* buf, atomic_int* tail) {
  int r0 = atomic_load_explicit(tail, memory_order_relaxed);
  int r1 = 99;
  if (r0 == 1) { r1 = *buf; }
}
exists (1:r0=1 /\ 1:r1=0)
```

```text
Test spsc-relaxed Allowed
1:r0=0; 1:r1=99;
1:r0=1; 1:r1=0;
Flag *undef*
Observation spsc-relaxed Sometimes 1 1
```

`r0=1, r1=0` 就是「看到 tail 前進了，格子卻是舊的」。`Flag *undef*` 表示 C11 模型判定有 data race。把 tail 的 store 改成 release、load 改成 acquire 後再跑：

```text
Test spsc-acqrel Allowed
1:r0=0; 1:r1=99;
1:r0=1; 1:r1=42;
Observation spsc-acqrel Never 0 2
```

## v2 與 v3：acquire/release

```cpp
// Pad = 0：head、tail 擠在同一條 cache line；Pad = 64：各自一條
template <class T, std::size_t Cap, std::size_t Pad> class SpscAcqRel {
    static_assert(std::has_single_bit(Cap), "容量必須是 2 的次方");
    static constexpr std::size_t kAlign = Pad ? Pad : alignof(std::atomic<std::size_t>);
    alignas(kAlign) std::atomic<std::size_t> head{0};            // 只有 consumer 寫
    alignas(kAlign) std::atomic<std::size_t> tail{0};            // 只有 producer 寫
    alignas(kLine) std::array<T, Cap> buf{};
public:
    bool try_push(T v) {
        auto t = tail.load(std::memory_order_relaxed);           // (1) 自己寫的變數
        if (t - head.load(std::memory_order_acquire) == Cap) return false;   // (2)
        buf[t & (Cap - 1)] = std::move(v);
        tail.store(t + 1, std::memory_order_release);            // (3) 發布資料
        return true;
    }
    std::optional<T> try_pop() {
        auto h = head.load(std::memory_order_relaxed);           // (4)
        if (h == tail.load(std::memory_order_acquire)) return std::nullopt;  // (5)
        std::optional<T> v(std::move(buf[h & (Cap - 1)]));
        head.store(h + 1, std::memory_order_release);            // (6) 歸還格子
        return v;
    }
};
```

### 逐一論證每個 memory order

| 位置 | order | 為什麼足夠 |
|---|---|---|
| (1) producer 讀 tail | relaxed | 只有自己會寫 tail，讀到的必定是自己上次寫的值 |
| (2) producer 讀 head | acquire | 配對 (6)。看到 head 已前進，才保證 consumer **讀完**那一格，我才能覆寫 |
| (3) producer 寫 tail | release | 之前寫進 `buf` 的資料，隨這個 store 一起發布 |
| (4) consumer 讀 head | relaxed | 同 (1)，只有自己會寫 |
| (5) consumer 讀 tail | acquire | 配對 (3)。看到新 tail，就看得到資料 |
| (6) consumer 寫 head | release | 之前對 `buf` 的讀取（與 move）不能延後到這個 store 之後 |

最容易漏掉的是 (2) 與 (6) 這一對。大家都記得「資料從 producer 流向 consumer」，卻忘了**空格子也要從 consumer 流回 producer**。如果 (6) 是 relaxed，producer 可能在 consumer 還沒讀完時就覆寫。

```text
producer                              consumer
buf[t] = v
tail.store(t+1, release) ──資料──►  tail.load(acquire)
                                      v = buf[t]
head.load(acquire)       ◄──空格──  head.store(h+1, release)
buf[t+Cap] = v2
```

### Linearization point

| 操作結果 | 生效的那一行 |
|---|---|
| push 成功 | (3) 寫入 tail |
| push 失敗（滿） | (2) 讀 head |
| pop 成功 | (6) 寫入 head |
| pop 失敗（空） | (5) 讀 tail |

讀到舊的 head 會怎樣？head 只增不減，舊值只會讓 producer **高估**使用量，也就是保守地回報「滿」，絕不會覆寫還沒讀的資料。讀到舊 tail 同理。

## 底層機制：索引在核心之間怎麼搬

producer 每次 push 都讀 head，consumer 每次 pop 都寫 head，於是裝著 head 的 cache line 一直在兩個核心之間來回（[Ch 24](./24-cache-coherence.md)）。tail 也一樣。v2（`Pad = 0`）把兩者放在同一條 line，v3（`Pad = 64`）用 `alignas(64)` 分開，避免 false sharing。

但仔細想，v3 只解決了一半：**索引本來就是真的共享**，每次操作都去讀對方的變數，分不分開都得搬 line。真正該做的是少讀。

### v4：快取對方的索引

```text
每次 push 都問「現在 head 是多少？」           → 每次都可能 cache miss
記住上次看到的 head，算起來還有空位就不問    → 看起來滿了才問一次
```

因為 head 只增不減，用舊值判斷「還有空位」永遠安全：真實的空位只會更多。

```cpp
template <class T, std::size_t Cap> class SpscQueue {
    static_assert(std::has_single_bit(Cap), "容量必須是 2 的次方");
    // producer 專用的一條 line
    alignas(kLine) std::atomic<std::size_t> tail;
    std::size_t head_cache;                  // producer 上次看到的 head
    // consumer 專用的一條 line
    alignas(kLine) std::atomic<std::size_t> head;
    std::size_t tail_cache;                  // consumer 上次看到的 tail
    alignas(kLine) std::array<T, Cap> buf{};
public:
    // start 只給測試用：從接近上限的索引開始，驗證 unsigned 繞回
    explicit SpscQueue(std::size_t start = 0)
        : tail(start), head_cache(start), head(start), tail_cache(start) {}

    bool try_push(T v) {                     // 只能由 producer 執行緒呼叫
        auto t = tail.load(std::memory_order_relaxed);
        if (t - head_cache == Cap) {         // 看起來滿了，才去讀對方的 cache line
            head_cache = head.load(std::memory_order_acquire);
            if (t - head_cache == Cap) return false;
        }
        buf[t & (Cap - 1)] = std::move(v);
        tail.store(t + 1, std::memory_order_release);
        return true;
    }
    std::optional<T> try_pop() {             // 只能由 consumer 執行緒呼叫
        auto h = head.load(std::memory_order_relaxed);
        if (h == tail_cache) {
            tail_cache = tail.load(std::memory_order_acquire);
            if (h == tail_cache) return std::nullopt;
        }
        std::optional<T> v(std::move(buf[h & (Cap - 1)]));
        head.store(h + 1, std::memory_order_release);
        return v;
    }
};
```

`head_cache` 是一般變數，只有 producer 碰，放在 producer 自己的 line 上。這裡有一個新的論證責任：快取命中時沒有執行 acquire load，憑什麼可以寫格子？因為**上一次**更新 `head_cache` 的那個 acquire load 已經看到 head ≥ 該值，那些格子的 happens-before 當時就建立了，不會過期。

Linearization point 有一點變化：「滿」與「空」只在**重新讀取之後**才回報，所以仍落在那次 acquire load。

## 實測

producer 釘在 CPU 2、consumer 釘在 CPU 4（不同的實體核心，用 `lscpu -e` 確認），容量 1024，每次傳 5,000,000 個 `long`，重複 7 次。遇到滿或空時有兩種等法：

```cpp
// bench.cpp
#include <pthread.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include "spsc.hpp"
constexpr long N = 5'000'000;
constexpr std::size_t CAP = 1024;

template <class T, std::size_t Cap> class MutexRing {   // 對照組
    std::mutex m; std::array<T, Cap> buf{}; std::size_t head = 0, tail = 0;
public:
    bool try_push(T v) { std::lock_guard g(m); if (tail - head == Cap) return false; buf[tail++ % Cap] = v; return true; }
    std::optional<T> try_pop() { std::lock_guard g(m); if (head == tail) return std::nullopt; return buf[head++ % Cap]; }
};
void pin(int cpu) { cpu_set_t s; CPU_ZERO(&s); CPU_SET(cpu, &s); pthread_setaffinity_np(pthread_self(), sizeof s, &s); }

struct Spin { static void wait() {} };                       // 等待時原地重試
struct Yield { static void wait() { std::this_thread::yield(); } };   // 等待時讓出 CPU，對方得以累積一批

template <class Q, class W> void bench(const char* name) {
    std::vector<double> r;
    for (int k = 0; k < 7; k++) {
        auto q = std::make_unique<Q>();
        auto t0 = std::chrono::steady_clock::now();
        std::thread p([&] { pin(2); for (long i = 0; i < N; i++) while (!q->try_push(i)) W::wait(); });
        std::thread c([&] { pin(4); for (long i = 0; i < N; i++) { std::optional<long> v; while (!(v = q->try_pop())) W::wait(); if (*v != i) std::abort(); } });
        p.join(); c.join();
        r.push_back(std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count() / N);
    }
    std::sort(r.begin(), r.end());
    std::printf("%-32s 中位數 %6.2f ns/筆（最小 %.2f，最大 %.2f）\n", name, r[3], r[0], r[6]);
}
template <class W> void all(const char* title) {
    std::printf("-- %s\n", title);
    bench<MutexRing<long, CAP>, W>("mutex ring");
    bench<SpscAcqRel<long, CAP, 0>, W>("v2 head/tail 同一條 line");
    bench<SpscAcqRel<long, CAP, 64>, W>("v3 head/tail 分開");
    bench<SpscQueue<long, CAP>, W>("v4 分開 + 快取對方索引");
}
int main() {
    all<Spin>("等待時原地重試");
    all<Yield>("等待時 yield");
}
```

```text
-- 等待時原地重試
mutex ring                       中位數 208.30 ns/筆（最小 166.99，最大 284.67）
v2 head/tail 同一條 line      中位數  17.98 ns/筆（最小 13.42，最大 29.69）
v3 head/tail 分開              中位數  26.70 ns/筆（最小 18.02，最大 47.26）
v4 分開 + 快取對方索引   中位數  14.01 ns/筆（最小 10.73，最大 21.55）
-- 等待時 yield
mutex ring                       中位數 226.89 ns/筆（最小 156.54，最大 239.09）
v2 head/tail 同一條 line      中位數  15.41 ns/筆（最小 10.87，最大 19.74）
v3 head/tail 分開              中位數  17.05 ns/筆（最小 11.84，最大 30.99）
v4 分開 + 快取對方索引   中位數   4.90 ns/筆（最小 2.60，最大 8.20）
```

量測時機器上有其他工作，浮動不小；我們總共跑了四輪，以下只講每輪都成立的事：

1. **光是分開 cache line，在這裡看不出穩定的好處**。四輪之中 v2 與 v3 互有勝負。這和「加上 alignas 就會變快」的直覺相反，原因如上：兩邊每次操作都真的需要對方的索引。
2. **v4 每輪都最快**，等待時 yield 的差距特別大。yield 讓對方先累積一批，之後一連串操作都命中快取。
3. 原地重試時 v4 的優勢較小，因為 consumer 緊跟在 producer 後面，queue 幾乎一直是空的，每次都得重讀 tail。**快取只有在兩端之間有存貨時才有用**。

教訓：false sharing 的修法要量過才算數（[Ch 40](./40-false-sharing-contention.md) 會教怎麼用工具確認）。

## 測試

```cpp
// test.cpp
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <thread>
#include "spsc.hpp"
#define CHECK(c) do { if (!(c)) { std::printf("FAIL 第 %d 行: %s\n", __LINE__, #c); std::exit(1); } } while (0)

template <class Q> void transfer(Q& q, int n) {
    std::thread producer([&] {
        for (int i = 0; i < n; i++)
            while (!q.try_push(std::to_string(i))) std::this_thread::yield();
    });
    for (int i = 0; i < n; i++) {
        std::optional<std::string> v;
        while (!(v = q.try_pop())) std::this_thread::yield();
        CHECK(*v == std::to_string(i));      // 不遺失、不重複、順序正確，一次檢查
    }
    producer.join();
    CHECK(!q.try_pop());
}
int main(int argc, char**) {
    SpscQueue<std::string, 4> s;             // 邊界：空、滿、滿了再放
    CHECK(!s.try_pop());
    for (int i = 0; i < 4; i++) CHECK(s.try_push(std::to_string(i)));
    CHECK(!s.try_push("x"));
    CHECK(*s.try_pop() == "0"); CHECK(s.try_push("4")); CHECK(!s.try_push("x"));

    SpscQueue<std::string, 8> wrap(SIZE_MAX - 5);   // 傳 6 個之後索引就繞回 0
    transfer(wrap, 100'000);
    SpscAcqRel<std::string, 8, 64> v3; transfer(v3, 100'000);
    SpscQueue<std::string, 1> one; transfer(one, 20'000);
    SpscQueue<std::string, 1024> big; transfer(big, argc > 1 ? 5'000'000 : 300'000);
    std::puts("全部通過");
}
```

```text
$ ./test x && setarch -R ./test_tsan && ./test_asan
全部通過
全部通過
全部通過
```

測試刻意選了三種麻煩情況：索引繞回、容量 1、以及 `std::string`。用 `std::string` 是因為它會配置記憶體，順序一旦出錯，ASan 或 TSan 比較容易抓到。

## 它在什麼意義下不是 linearizable

[Ch 35](./35-progress-linearizability.md) 說過，release/acquire 的結構只在「用 happens-before 解讀先後」時才是 linearizable。現在把差別跑出來。兩個執行緒、兩條 SPSC queue，各自先 push 到自己的，再 pop 對方的：

```cpp
// not_linearizable.cpp
#include <atomic>
#include <cstdio>
#include <thread>
// 只保留 SPSC queue 中與順序有關的部分：push 寫 tail，pop 讀 tail
struct Q { alignas(64) std::atomic<unsigned> tail{0}; };
Q q1, q2;
alignas(64) std::atomic<int> turn1{0}, turn2{0};
constexpr int ROUNDS = 2'000'000;
bool empty1[ROUNDS], empty2[ROUNDS];

template <std::memory_order St, std::memory_order Ld> int run() {
    q1.tail = q2.tail = 0; turn1 = turn2 = 0;
    auto side = [](Q& mine, Q& other, std::atomic<int>& me, std::atomic<int>& you, bool* saw_empty) {
        for (int r = 0; r < ROUNDS; r++) {
            me.store(r + 1); while (you.load() < r + 1) {}       // 兩邊對齊起跑
            mine.tail.store(r + 1, St);                          // push 到自己的 queue
            saw_empty[r] = other.tail.load(Ld) != unsigned(r + 1);  // pop 對方的 queue：看到空的？
        }
    };
    std::thread a(side, std::ref(q1), std::ref(q2), std::ref(turn1), std::ref(turn2), empty1);
    std::thread b(side, std::ref(q2), std::ref(q1), std::ref(turn2), std::ref(turn1), empty2);
    a.join(); b.join();
    int both = 0;
    for (int r = 0; r < ROUNDS; r++) both += empty1[r] && empty2[r];
    return both;
}
int main() {
    std::printf("release/acquire：兩邊都說「空的」 %d 次 / %d 輪\n", run<std::memory_order_release, std::memory_order_acquire>(), ROUNDS);
    std::printf("seq_cst        ：兩邊都說「空的」 %d 次 / %d 輪\n", run<std::memory_order_seq_cst, std::memory_order_seq_cst>(), ROUNDS);
}
```

```text
release/acquire：兩邊都說「空的」 116474 次 / 2000000 輪
seq_cst        ：兩邊都說「空的」 0 次 / 2000000 輪
```

如果兩條 queue 在真實時間下都 linearizable，由可組合性，後 push 的那一方 pop 時對方必定已經完成，不可能兩邊都空。但它發生了十一萬次：push 已經返回，資料卻還在 store buffer，這就是 [Ch 25](./25-store-buffer-reordering.md) 的 SB。

這要緊嗎？多半不要緊，因為對方遲早會看到。但如果你寫的是「我放好工作後，看一眼對方是否要睡了；對方睡前看一眼有沒有工作」，兩邊都看到舊值就會**睡死**。那種協定要用 seq_cst（或 [Ch 29](./29-fences-x86-arm.md) 的 fence），不能只靠這個 queue。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| mutex + condvar | 任意執行緒數，會睡覺等待 | 有鎖，可能被持鎖者拖住 | 一般用途 |
| SPSC ring | wait-free、不配置記憶體 | 限一對一、容量固定 | 音訊、網路、每執行緒一條的 log |
| 每對執行緒一條 SPSC | 保留 SPSC 的優點 | N×M 條 queue，consumer 要輪詢 | thread-per-core 架構 |
| 有界 MPMC | 任意執行緒數 | 每次操作要 CAS | [練習 E](./practice-e-mpmc-queue.md) |

為什麼不用鏈結串列做無界版本？每筆都要配置節點，還要處理回收；有界也不是缺點，它會產生 backpressure，避免 producer 太快時吃光記憶體。

## 踩雷集錦

1. **「我只有兩個執行緒，用 SPSC 沒問題」**：之後有人多開一個 producer，兩人就會寫進同一格。型別系統不會阻止，請在 debug 版記錄第一個呼叫者的 thread id 並檢查。
2. **「x86 不會重排 store，所以 relaxed 就好」**：編譯器會重排，而且 data race 是 UB。v0 的等待迴圈消失就是證明。
3. **用共享的 `count` 變數判斷滿或空**：兩邊都要寫它，等於把 wait-free 的單一寫者設計改回互搶的 RMW。
4. **容量不是 2 的次方卻讓索引自由遞增**：索引繞回時會跳格。64-bit 索引在實務上幾乎不會繞回，但 32-bit 每秒一億筆只要約 43 秒。
5. **pop 之後物件資源沒釋放**：格子裡留著被 move 過的物件，直到下次覆寫。若 `T` 的 move 不會清空來源，大量記憶體可能被多留一輪。

## 進階：再往深一層

- **批次操作**：一次 push 多筆只發布一次 tail，能進一步減少 line 轉移。介面可以是「借一段連續空間、寫完再 commit」，順便省掉複製。
- **64 還是 128？** 有些 CPU 的 prefetcher 會成對抓相鄰的 line，因此有些函式庫採用 128。C++17 的 `std::hardware_destructive_interference_size` 給出建議值；本機實測 gcc 11.4 的標準函式庫沒有提供，gcc 12 才有，值為 64。
- **忙等還是睡覺？** 本章的介面不阻塞。要睡覺可以用 C++20 的 `atomic::wait` 等 tail 改變，但這樣每次 push 都得 `notify`，成本要重新量。
- **Linux kernel 的 kfifo** 用同樣的「索引自由遞增、容量為 2 的次方」設計；對應的 barrier 是 `smp_store_release` 與 `smp_load_acquire`。

## 動手練習

1. 把 (6) 改成 relaxed，用 TSan 跑容量 8 的測試。先預測報告會指向哪兩行。
2. 在 v4 加兩個計數器，記錄 push 與 pop 各重讀了幾次對方索引，比較兩種等待方式的命中率。
3. 寫 `try_push_n(span)`，只發布一次 tail，量看看每次 16 筆的效果。
4. 畫出容量 3、索引型別 `uint8_t` 的情況，找出從 255 到 0 時跳了哪一格。

## 本章重點整理

- 每個索引只有一個寫者，所以不需要 CAS，每個操作都是 wait-free。
- 兩對 release/acquire：一對送資料過去，一對把空格送回來。
- 效能關鍵是**少讀對方的索引**；單純分開 cache line 在本例看不出穩定效果。
- release/acquire 版在真實時間下不是 linearizable；需要「放好再看對方」的協定要另外加 seq_cst。

## 自我檢核

- [ ] 不看表格，能否說出六個 atomic 操作各自的 order 與配對對象？
- [ ] 為什麼用過期的 `head_cache` 判斷「有空位」是安全的？如果 head 會減少呢？
- [ ] 有人說加上 `alignas(64)` 就能讓 ring buffer 變快，你會怎麼回應？
- [ ] 能否想到一個會因為「兩邊都看到空的」而睡死的設計？

## 延伸閱讀

### 部落格 / 技術文章

- **[Optimizing a Ring Buffer for Throughput](https://rigtorp.se/ringbuffer/)** — Erik Rigtorp（2021）
  - **這篇說什麼**：同樣的索引快取最佳化，並用 cache miss 計數說明原因。
  - **讀哪裡**：整篇很短。他的測試中效果比我們大得多，可以對照測試條件想想為什麼。
  - **前提**：讀過本章的 v4。

### 官方文件

- **[Circular Buffers](https://www.kernel.org/doc/html/latest/core-api/circular-buffers.html)** — Linux kernel 文件
  - **讀哪裡**：「Using memory barriers with circular buffers」的 producer 與 consumer 兩段。
  - **和本章的關聯**：同一套論證的 kernel 版本。注意它的 head 與 tail 命名和本章**相反**。
- **[C++ 工作草案 [intro.progress]](https://eel.is/c++draft/intro.progress)**
  - **讀哪裡**：第 1 段與 Note 1，也就是 v0 的等待迴圈能被刪除的依據。

### 書籍

- **《C++ Concurrency in Action》第 2 版** — Anthony Williams（Manning，2019）
  - **讀哪幾章**：第 7 章 lock-free 資料結構；前提是 Part 4 的 memory order。

SPSC 不需要 CAS，因為每個變數只有一個寫者。一旦有多人搶同一個指標，CAS 就登場了，跟著來的是 lock-free 最有名的 bug。

→ [Ch 37 Treiber stack 與 ABA 問題](./37-treiber-stack-aba.md)
