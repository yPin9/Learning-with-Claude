# Ch 38 — Michael–Scott queue

> **目標**：看懂並寫出最經典的 lock-free FIFO queue，能逐步說明 dummy node 與「幫忙推進 tail」的作用、每個 memory order 的理由，並知道什麼時候該改用 two-lock queue 或一把 mutex。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。herd7 在 `mtlab` 容器內執行（[Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

[Ch 37](./37-treiber-stack-aba.md) 的 stack 只有一個熱點 `head`，一次 CAS 就能完成整個操作。FIFO queue 沒這麼幸運，加入一個節點要改**兩個**地方：

1. 最後一個節點的 `next` 指向新節點。
2. `tail` 指向新節點。

CAS 一次只能改一個位置。做完第一步、還沒做第二步時，queue 處於半完成的狀態，如果執行緒偏偏停在這裡怎麼辦？用鎖的話，大家等它；想做到 lock-free，就得讓**任何人都看得懂半完成狀態，並能替它收尾**。

Michael 與 Scott 在 1996 年的論文給出至今仍是標準答案的做法。同一篇論文還附贈一個用兩把鎖的版本。Java 的 `ConcurrentLinkedQueue` 就是以這個演算法為基礎。

## 先建立直覺

想像排隊時，新來的人要做兩件事：拍前面那個人的肩膀說「我在你後面」，再把「隊伍尾端」的牌子移到自己腳邊。有人拍完肩膀就恍神，牌子沒移。下一個來的人看到牌子後面其實還有人，**順手把牌子往後移**，再排進去。沒有人需要等那個恍神的人。

```text
正常：     head ─► [dummy] ─► [1] ─► [2] ◄─ tail
落後：     head ─► [dummy] ─► [1] ─► [2] ─► [3]
                                      ▲
                                     tail      ← 任何人看到 tail->next 不是空，都可以推它一步
```

這種「看到別人的操作做一半，先幫他做完」的技巧叫 **helping**，是很多 lock-free 演算法的共同核心。

### 為什麼要有 dummy node？

沒有 dummy 時，空 queue 是 `head = tail = nullptr`。第一次 push 要同時改 head 與 tail，最後一次 pop 也是，於是 push 和 pop 會搶同樣的變數。加上一個永遠存在的假節點之後：

- `head` 與 `tail` 永遠不是 null；
- push 只碰 `tail` 與最後節點的 `next`，pop 主要碰 `head`；
- 真正的第一筆資料在 `head->next`。pop 把 head 往後移一格，**原本裝資料的節點變成新的 dummy**。

## Two-lock queue：先看有鎖的版本

有了 dummy，兩端大致獨立，所以能用兩把鎖，讓一個 push 與一個 pop 同時進行：

```cpp
// two_lock_queue.hpp
#pragma once
#include <atomic>
#include <memory>
#include <mutex>
#include <optional>
#include <utility>
#ifndef NEXT_TYPE
#define NEXT_TYPE std::atomic<Node*>         // 示範 bug 時改成 Node*
#endif
template <class T> class TwoLockQueue {
    struct Node { NEXT_TYPE next{nullptr}; T value{}; };
    alignas(64) std::mutex head_m; Node* head;
    alignas(64) std::mutex tail_m; Node* tail;
public:
    TwoLockQueue() { head = tail = new Node; }
    TwoLockQueue(const TwoLockQueue&) = delete;
    ~TwoLockQueue() { while (head) { Node* n = head->next; delete std::exchange(head, n); } }
    void push(T v) {
        Node* node = new Node;               // 配置放在鎖外
        node->value = std::move(v);
        std::lock_guard g(tail_m);
        tail->next = node;                   // atomic 時為 seq_cst store，release 就足夠
        tail = node;
    }
    std::optional<T> try_pop() {
        std::unique_ptr<Node> old;           // 比 lock_guard 先宣告：解鎖後才 delete
        std::lock_guard g(head_m);
        Node* n = head->next;                // queue 只剩 dummy 時，這與 push 存取同一個 next
        if (!n) return std::nullopt;
        std::optional<T> v(std::move(n->value));
        old.reset(std::exchange(head, n));
        return v;
    }
};
```

兩把鎖的範圍不重疊，只剩一個交會點：queue 是空的時候，head 與 tail 指向同一個 dummy，push 寫它的 `next`，pop 讀它的 `next`，**各自拿著不同的鎖**。因此 `next` 必須是 atomic。把它改回一般指標，TSan 馬上抓到，還標出兩邊拿的鎖不一樣：

```text
$ g++ ... -DNEXT_TYPE='Node*' -DTWO_LOCK_ONLY -fsanitize=thread test.cpp -o bad && setarch -R ./bad
WARNING: ThreadSanitizer: data race
  Read of size 8 at 0x7b0400000010 by thread T2 (mutexes: write M9):
    #0 TwoLockQueue<unsigned long>::try_pop() two_lock_queue.hpp:28
  Previous write of size 8 at 0x7b0400000010 by thread T1 (mutexes: write M10):
```

「每次存取都有鎖」不夠，要**同一把**鎖才算數。教科書上直接寫 `Node* next` 的 two-lock queue，在 C++ 裡是 UB。

## Michael–Scott queue

先解決一個後勤問題：[Ch 37](./37-treiber-stack-aba.md) 證明過 pop 不能立刻 `delete`。這章採用最保守的策略，退役節點先掛到 `graveyard`，等整個 queue 解構時再一起釋放。節點位址在 queue 存活期間不重用，所以**沒有 use-after-free，也沒有 ABA**，可以專心看演算法。代價是記憶體只增不減，不能用在長期執行的服務；[Ch 39](./39-memory-reclamation.md) 會換掉它。

```cpp
// ms_queue.hpp
#pragma once
#include <atomic>
#include <optional>
#include <utility>
// Michael–Scott queue。記憶體策略：退役節點先掛到 graveyard，等整個 queue 解構才釋放。
// 這讓本章能專心看演算法；真正的即時回收在 Ch 39。T 必須能預設建構（dummy 需要）。
struct NoHook { void operator()() const {} };

template <class T> class MSQueue {
    struct Node {
        std::atomic<Node*> next{nullptr};
        T value{};
        Node* grave = nullptr;               // 退役後才使用，與 next 分開
    };
    alignas(64) std::atomic<Node*> head;     // 指向 dummy；真正的第一筆在 head->next
    alignas(64) std::atomic<Node*> tail;     // 指向最後一個或倒數第二個節點
    alignas(64) std::atomic<Node*> graveyard{nullptr};

    void bury(Node* n) {
        n->grave = graveyard.load(std::memory_order_relaxed);
        while (!graveyard.compare_exchange_weak(n->grave, n, std::memory_order_release, std::memory_order_relaxed)) {}
    }
public:
    MSQueue() { Node* dummy = new Node; head.store(dummy, std::memory_order_relaxed); tail.store(dummy, std::memory_order_relaxed); }
    MSQueue(const MSQueue&) = delete;
    ~MSQueue() {                             // 呼叫者保證此時沒有其他執行緒在用
        for (Node* n = head.load(); n;) delete std::exchange(n, n->next.load());
        for (Node* n = graveyard.load(); n;) delete std::exchange(n, n->grave);
    }
    template <class Hook = NoHook> void push(T v, Hook after_link = {}) {
        Node* node = new Node;
        node->value = std::move(v);
        for (;;) {
            Node* t = tail.load(std::memory_order_acquire);                       // E1
            Node* n = t->next.load(std::memory_order_acquire);                    // E2
            if (n) {                         // tail 落後：先幫忙推進，再重試
                tail.compare_exchange_strong(t, n, std::memory_order_release, std::memory_order_relaxed);   // E3
                continue;
            }
            if (t->next.compare_exchange_weak(n, node, std::memory_order_release, std::memory_order_relaxed)) {   // E4
                after_link();                // 測試用的暫停點
                tail.compare_exchange_strong(t, node, std::memory_order_release, std::memory_order_relaxed);      // E5
                return;                      // E5 失敗沒關係：代表別人已經幫忙推進了
            }
        }
    }
    std::optional<T> try_pop() {
        for (;;) {
            Node* h = head.load(std::memory_order_acquire);                       // D1
            Node* t = tail.load(std::memory_order_acquire);                       // D2
            Node* n = h->next.load(std::memory_order_acquire);                    // D3
            if (h == t) {
                if (!n) return std::nullopt;                                      // 真的空
                tail.compare_exchange_strong(t, n, std::memory_order_release, std::memory_order_relaxed);   // D4
                continue;
            }
            if (head.compare_exchange_weak(h, n, std::memory_order_acq_rel, std::memory_order_relaxed)) {  // D5
                std::optional<T> v(std::move(n->value));   // n 成為新 dummy，它的值只有我會讀
                bury(h);                                   // 舊 dummy 退役
                return v;
            }
        }
    }
    // 只給單執行緒觀察用：tail 是否落後
    bool tail_lags() const { return tail.load()->next.load() != nullptr; }
};
```

### 逐步圖解 push

```text
起點          head ─► [D] ─► [1] ◄─ tail

E1/E2         t = [1]，t->next = null            我看到的是真正的尾巴

E4 成功       head ─► [D] ─► [1] ─► [2]          ★ push(2) 在這一刻生效
                              ▲
                             tail（落後一格）

E5 成功       head ─► [D] ─► [1] ─► [2] ◄─ tail  整理完畢
```

E4 是搶位子：多個執行緒同時要接在 [1] 後面，只有一個能把 `next` 從 null 改掉，輸的人重來。E5 的失敗**不用處理**，因為它失敗只有一個原因：別人已經替我推進了 tail。

### 逐步圖解 pop

```text
起點          head ─► [D] ─► [1] ─► [2] ◄─ tail

D1/D2/D3      h = [D]，t = [2]，n = [1]

D5 成功       [D]     head ─► [1] ─► [2] ◄─ tail    ★ pop 在這一刻生效
               │               ↑
               ▼               新的 dummy；值已被我搬走
           graveyard
```

### 停在最糟的地方

讓 T1 在 E4 與 E5 之間停住，看其他人會不會卡住：

```cpp
// helping.cpp
#include <cstdio>
#include <semaphore>
#include <thread>
#include "ms_queue.hpp"
int main() {
    MSQueue<int> q;
    std::binary_semaphore linked{0}, resume{0};
    std::thread t1([&] {
        q.push(1, [&] { linked.release(); resume.acquire(); });   // E4 完成、E5 之前停住
        std::puts("T1: 醒來，E5 的 CAS 失敗也無妨，push(1) 返回");
    });
    linked.acquire();
    std::printf("T1 停在 E4 與 E5 之間。tail 落後？%s\n", q.tail_lags() ? "是" : "否");
    q.push(2);
    std::printf("T2: push(2) 完成，沒有等 T1。tail 落後？%s\n", q.tail_lags() ? "是" : "否");
    int a = *q.try_pop(), b = *q.try_pop();
    std::printf("T2: pop 得到 %d、%d（1 在 T1 的 push 返回之前就拿得到）\n", a, b);
    resume.release();
    t1.join();
    std::printf("最後是空的？%s\n", q.try_pop() ? "否" : "是");
}
```

```text
T1 停在 E4 與 E5 之間。tail 落後？是
T2: push(2) 完成，沒有等 T1。tail 落後？否
T2: pop 得到 1、2（1 在 T1 的 push 返回之前就拿得到）
T1: 醒來，E5 的 CAS 失敗也無妨，push(1) 返回
最後是空的？是
```

T2 先替 T1 做完 E5，再完成自己的 push。第三行同時展示了 linearization point 的意義：T1 的 push 還沒返回，但它在 E4 就已經**生效**，別人可以合法地拿走 1。

## 底層機制：為什麼它是對的

三個不變量（證明技巧見 [Ch 12](./12-invariants.md)）：

1. 從 `head` 沿著 `next` 走，一定走得到 `tail`；也就是 **tail 永遠不會落在 head 後面**。
2. `next` 只會從 null 變成非 null **一次**，之後不再改變。
3. `tail` 指向最後一個或倒數第二個節點。

第 1 點靠的是 `h == t` 的檢查：head 要移動之前，如果 tail 也在同一個節點，必須先把 tail 推走。

### 逐一論證 memory order

| 位置 | order | 為什麼足夠 |
|---|---|---|
| E1 讀 tail | acquire | 配對 E3、E5、D4，保證看得到 `t` 指向的節點內容 |
| E2 讀 next | acquire | 讀到的 `n` 可能被我寫進 tail，要先取得 `n` 的內容，才能轉手發布 |
| E4 成功 | release | 發布新節點的 `value` 與 `next`，配對 D3、E2 |
| E3、E5、D4 成功 | release | 透過 tail 發布節點，配對 E1、D2 |
| 上述 CAS 失敗 | relaxed | 失敗時不使用讀回的值，下一圈從頭重讀 |
| D1 讀 head | acquire | 看得到 dummy 的 `next`；也配對 D5，見下 |
| D2 讀 tail | acquire | `h != t` 時，保證接著看得到 `h->next` 不是 null |
| D3 讀 next | acquire | 配對 E4，保證讀得到 `n->value` |
| D5 成功 | acq_rel | release 的部分是關鍵，見下 |

D5 的 release 很容易被當成多餘。pop 沒有「發布」任何資料，為什麼要 release？

它發布的是**「tail 已經走過這裡」這個事實**。想像甲看到 tail 已經前進，於是把 head 推到節點 1。乙接著讀到新的 head，若之後讀 tail 時卻讀到舊值（還指著更早的節點），乙會看到 `h != t` 而以為有資料，即使 queue 可能是空的，此時 `n` 是 null，CAS 會把 head 設成 null，整個 queue 就毀了。把這個情節寫成 litmus test：

```c
C headtail-relaxed
{ }
P0(atomic_int* tail) { atomic_store_explicit(tail, 1, memory_order_release); }
P1(atomic_int* head, atomic_int* tail) {
  int t = atomic_load_explicit(tail, memory_order_acquire);
  if (t == 1) { atomic_store_explicit(head, 1, memory_order_relaxed); }
}
P2(atomic_int* head, atomic_int* tail) {
  int h = atomic_load_explicit(head, memory_order_acquire);
  int t = atomic_load_explicit(tail, memory_order_acquire);
}
exists (2:h=1 /\ 2:t=0)
```

```text
headtail-relaxed（D5 用 relaxed）： Observation headtail-relaxed Sometimes 1 5
headtail-release（D5 用 release）： Observation headtail-release Never 0 5
```

release 讓「甲看過的 tail」一併傳給乙，乙之後讀 tail 就不會更舊。順序也重要：必須**先讀 head 再讀 tail**，反過來就沒有這個保證。

我們把 D5 與 E4 分別改成 relaxed，用 TSan 跑整套測試：

| 改壞的地方 | TSan 結果 |
|---|---|
| E4 改 relaxed | 報 5 則 data race |
| D5 改 relaxed | **0 則，測試全數通過** |

D5 的錯誤沒有造成 data race，只會讀到合法但過期的值，而 x86 硬體上的 CAS 又剛好比要求的更強。這正是「TSan 乾淨不等於 memory order 正確」的實例。能抓到它的是推理與 herd7（[Ch 30](./30-litmus-herd7.md)）。

### Linearization point

| 操作 | 生效點 |
|---|---|
| push | E4 成功的 CAS（**不是** E5） |
| pop 成功 | D5 成功的 CAS |
| pop 回報空 | D3 讀到 null 的那次 load |

最後一項要論證：D3 讀到 `h->next` 是 null，代表 h 在那一刻是最後一個節點；head 要離開 h，必須先有非 null 的 next，所以那一刻 head 仍是 h。head 同時是最後一個節點，queue 確實是空的。

**進度**：E4 或 D5 失敗，代表別人的操作完成；E3、D4 只做收尾，而每次成功的 push 最多留下一次收尾工作。所以整體一定前進，是 lock-free。前提是 `new` 不會卡住：一般的 `malloc` 內部可能有鎖，嚴格說來**整個 push 並不是 lock-free**。需要嚴格保證時，得預先配置節點。

### 原始論文多了一個檢查

論文的虛擬碼在讀完 `next` 後，會再確認一次 `tail`（或 `head`）沒變。在我們「節點不重用」的前提下可以省略，因為過期的 `t` 一定有非 null 的 `next`，E4 不會誤成功。一旦節點會被回收重用，這個檢查就不能省，Ch 39 會把它加回來。

## 測試

這套壓力測試之後兩個檔案也會用。值裡編碼了「誰放的、第幾個」，於是能一次檢查三件事：

```cpp
// stress.hpp
#pragma once
#include <atomic>
#include <barrier>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); std::exit(1); } } while (0)

// push(執行緒編號, 值) -> bool（false 表示滿了）；pop(執行緒編號) -> optional<uint64_t>
// 值的編碼：高 32 位元是 producer 編號，低 32 位元是該 producer 的流水號
template <bool kFifo = true, class Push, class Pop>
void queue_stress(int P, int C, std::uint32_t n, Push push, Pop pop) {
    std::vector<std::atomic<std::uint8_t>> seen(std::size_t(P) * n);
    std::atomic<std::uint64_t> got{0};
    std::barrier start(P + C);
    std::vector<std::thread> ts;
    for (int p = 0; p < P; p++)
        ts.emplace_back([&, p] {
            start.arrive_and_wait();
            for (std::uint32_t i = 0; i < n; i++)
                while (!push(p, std::uint64_t(p) << 32 | i)) std::this_thread::yield();
        });
    for (int c = 0; c < C; c++)
        ts.emplace_back([&, c] {
            std::vector<std::int64_t> last(P, -1);
            start.arrive_and_wait();
            while (got.load(std::memory_order_relaxed) < std::uint64_t(P) * n) {
                auto v = pop(P + c);
                if (!v) { std::this_thread::yield(); continue; }
                auto p = *v >> 32; auto i = std::uint32_t(*v);
                CHECK(p < std::uint64_t(P) && i < n);                            // 不是憑空出現的值
                CHECK(seen[p * n + i].fetch_add(1, std::memory_order_relaxed) == 0);   // 不重複
                if (kFifo) CHECK(std::int64_t(i) > last[p]);                     // 同一 producer 的順序不倒退
                last[p] = i;
                got.fetch_add(1, std::memory_order_relaxed);
            }
        });
    for (auto& t : ts) t.join();
    for (auto& s : seen) CHECK(s.load() == 1);                                   // 不遺失
    CHECK(!pop(0));                                                              // 最後是空的
}
```

```cpp
// test.cpp
#include <string>
#include "ms_queue.hpp"
#include "stress.hpp"
#include "two_lock_queue.hpp"
template <class Q> void check(const char* name, std::uint32_t n) {
    { Q q; CHECK(!q.try_pop()); q.push(7); q.push(8); CHECK(*q.try_pop() == 7); CHECK(*q.try_pop() == 8); CHECK(!q.try_pop()); q.push(9); }  // 帶著剩餘元素解構
    for (auto [p, c] : {std::pair{1, 1}, {4, 1}, {1, 4}, {4, 4}}) {
        Q q;
        queue_stress(p, c, n, [&](int, std::uint64_t v) { q.push(v); return true; }, [&](int) { return q.try_pop(); });
    }
    std::printf("%s 通過\n", name);
}
int main(int argc, char** argv) {
    std::uint32_t n = argc > 1 ? std::atoi(argv[1]) : 30'000;
    check<TwoLockQueue<std::uint64_t>>("two-lock", n);
#ifndef TWO_LOCK_ONLY
    check<MSQueue<std::uint64_t>>("Michael-Scott", n);
#endif
}
```

```text
$ ./test 3000000
two-lock 通過
Michael-Scott 通過
$ setarch -R ./test_tsan; ./test_asan      # 皆通過，ASan 沒有洩漏
```

「同一 producer 的順序不倒退」是 FIFO 的必要條件，但**不是** linearizability 的充分條件。所以再接上 [Ch 35](./35-progress-linearizability.md) 的檢查器：把 `live.cpp` 的 `GoodQueue` 換成 `MSQueue<int>`，`deq` 改呼叫 `try_pop().value_or(EMPTY)`：

```text
MS queue：50000 輪歷史，不 linearizable 的有 0 輪
```

## 效能：三種 queue 的比較

對照組是用一把 mutex 包住 `std::queue`：

```cpp
// mutex_queue.hpp
#pragma once
#include <mutex>
#include <optional>
#include <queue>
template <class T> class MutexQueue {
    std::mutex m; std::queue<T> q;
public:
    void push(T v) { std::lock_guard g(m); q.push(std::move(v)); }
    std::optional<T> try_pop() {
        std::lock_guard g(m);
        if (q.empty()) return std::nullopt;
        std::optional<T> v(std::move(q.front())); q.pop(); return v;
    }
};
```

每個執行緒重複「push 一次、pop 一次」，queue 預先放 1000 筆，每輪每執行緒 100,000 次，5 輪取中位數：

```text
threads     one mutex     two-lock     MS queue   (ns/op，中位數)
1                 7.2         13.1          8.4
2                32.4         40.0         36.8
4                32.6         51.9         67.9
8                42.3         61.7         74.7
16               49.7         66.4         89.8
```

以上取自負載較低時的一輪。我們前後跑了五輪，機器忙碌程度不同，個別數字會跳動；五輪都成立的是：

- **單執行緒時 two-lock 都比 MS queue 慢**。沒有競爭時，它要付兩把鎖的錢。
- **8 執行緒時，一把 mutex 都是最快的**。

後者違反很多人的期待。以下是推論，沒有逐項量測：MS queue 每筆都要配置節點、追指標，一次成功的 push 至少兩次 CAS；`std::queue` 底層是分塊的 `deque`，記憶體連續，臨界區只有幾奈秒，搶輸的人還會去睡，不干擾贏家。MS 版本這裡甚至還沒付記憶體回收的錢。

所以選 MS queue 的理由是**進度保證**與無界容量，不是「lock-free 一定快」。要快，[練習 E](./practice-e-mpmc-queue.md) 的有界陣列版通常是更好的起點。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 一把 mutex + `std::queue` | 最容易正確，本機高競爭時最快 | 持鎖者停住就全停 | 預設選擇 |
| two-lock queue | push 與 pop 可以同時進行，節點可立刻 `delete` | 每筆配置節點，每端仍是一把鎖 | 臨界區較長、兩端都忙時 |
| Michael–Scott | lock-free、無界 | 回收困難，節點配置與 CAS 成本 | 不能容忍持鎖者被停住 |
| 有界陣列 MPMC | 不配置記憶體，局部性好 | 容量固定，嚴格說不是 lock-free | 高吞吐的任務佇列 |

two-lock 能立刻 `delete` 是因為：只有持有 `head_m` 的人會解參考舊 dummy；而 push 寫完舊尾節點的 `next` 之後就不再碰那個節點，接下來只改 `tail` 這個變數本身。pop 要先看到非空的 `next` 才會摘下 dummy，所以釋放一定發生在 push 最後一次碰它之後。用鎖換來的正是「我確定沒人在看」這個知識。

## 踩雷集錦

1. **「E5 失敗要重試」**：不用，失敗代表別人幫你做完了。重試反而可能寫出把 tail 往回推的 bug。
2. **pop 時忘了處理 `h == t` 但 `next` 非空**：把它當成空的會漏資料；直接推 head 則會讓 head 超越 tail，之後 push 會接到已退役的節點上。
3. **回傳值取自 `h` 而不是 `n`**：`h` 是 dummy，它的值早被上一個 pop 搬走。資料在 `h->next`。
4. **先讀 tail 再讀 head**：兩次讀取之間 head 可能已超過剛讀到的 tail，於是 `h != t` 卻沒有下一個節點。這即使在 sequential consistency 下也會發生，不只是弱記憶體的問題。
5. **two-lock queue 的 `next` 用一般指標**：兩端的鎖不同，空 queue 時就是 data race。
6. **在正式環境使用 graveyard 版**：記憶體會無限成長。它是教學用的中間站。

## 進階：再往深一層

- **LCRQ 與 fetch_add**：Morrison 與 Afek 觀察到 CAS 迴圈在高競爭下會大量失敗，改用必定成功的 `fetch_add` 分配位置，再把許多環形陣列串成無界 queue。現代高效能 queue 多半走這條路。
- **Intrusive queue**：把 `next` 放進使用者的物件裡，省掉每筆一次的配置。代價是物件的生命週期與 queue 綁在一起。
- **MPSC 特化**：只有一個 consumer 時，push 可以用一次 `exchange` 完成，不需要迴圈；但它在 exchange 與接上 `next` 之間會短暫斷鏈，consumer 得等待，因此不是嚴格的 lock-free。這和練習 E 的問題是同一類。

## 動手練習

1. 把 pop 裡 `h == t` 且 `n` 非空時的 D4 拿掉，改成直接往下做 D5。畫出 head 超越 tail 的狀態，再用壓力測試驗證（我們試了三次，三次都是 segmentation fault）。
2. 用 `after_link` 暫停點讓三個執行緒都停在 E4 之後。可能嗎？為什麼最多只會有一個節點還沒被 tail 納入？
3. 寫一個 litmus test，把 D1 與 D2 的順序對調，用 herd7 看結果有沒有變。
4. 把 `new Node` 換成 [Ch 37](./37-treiber-stack-aba.md) 的固定節點池。列出需要加上版本號的所有位置。

## 本章重點整理

- FIFO 加入節點要改兩處，MS queue 讓半完成狀態「看得懂、幫得上」，藉此做到 lock-free。
- push 在接上 `next` 的瞬間生效，tail 只是提示，允許落後一格。
- head 的 CAS 需要 release，因為它傳遞的是「tail 已經走過」的知識；這個錯誤 TSan 抓不到。
- 在這台機器的高競爭測試中，一把 mutex 比它快。選它是為了進度保證。

## 自我檢核

- [ ] 不看圖，能否畫出 push 的三個狀態，並指出生效的那一刻？
- [ ] 能否解釋 dummy node 解決了什麼，以及 pop 之後誰變成 dummy？
- [ ] 如果有人把所有 memory order 都改成 relaxed 而測試仍通過，你會怎麼說服他這是錯的？
- [ ] 你手上的服務若要換 queue，你會先量哪些數字才決定？

## 延伸閱讀

### 論文

- **[Simple, Fast, and Practical Non-Blocking and Blocking Concurrent Queue Algorithms](https://www.cs.rochester.edu/~scott/papers/1996_PODC_queues.pdf)** — Michael、Scott，PODC（1996）
  - **核心貢獻**：同時提出本章的 lock-free queue 與 two-lock queue。
  - **讀哪裡**：第 2 節的兩段虛擬碼，以及第 3 節的安全性、linearizability 與活性論證。
  - **和本章的關聯**：論文用帶版本號的指標處理 ABA，沒有標注 memory order；本章的 memory order 是為 C++ 補上的。
- **[Fast Concurrent Queues for x86 Processors](https://www.cs.tau.ac.il/~mad/publications/ppopp2013-x86queues.pdf)** — Morrison、Afek，PPoPP（2013）
  - **讀哪裡**：引言說明為什麼 CAS 迴圈在競爭下效率差；第 4 節的演算法可等做完練習 E 再讀。

### 官方文件

- **[Fast Concurrent Queue Algorithms 虛擬碼](https://www.cs.rochester.edu/research/synchronization/pseudocode/queues.html)** — University of Rochester
  - **讀哪裡**：整頁，兩個演算法的虛擬碼與逐行註解。對照本章程式，找出哪幾行是我們省略的檢查。

### 書籍

- **《The Art of Multiprocessor Programming》第 2 版** — Herlihy、Shavit、Luchangco、Spear（Morgan Kaufmann，2020）
  - **讀哪幾章**：第 10 章 queue 與 ABA，第 11 章 stack 與 elimination。書中用 Java，回收交給 GC，讀的時候要自己補上這一塊。

graveyard 讓我們躲過了最難的問題。下一章面對它：怎麼確定沒有人還拿著這個指標？

→ [Ch 39 記憶體回收：hazard pointer、epoch 與 RCU](./39-memory-reclamation.md)
