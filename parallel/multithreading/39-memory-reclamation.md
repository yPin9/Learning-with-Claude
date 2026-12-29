# Ch 39 — 記憶體回收：hazard pointer、epoch 與 RCU

> **目標**：能說明 lock-free 結構為什麼不能直接 `delete`，自己寫出最小可用的 hazard pointer 與 epoch-based reclamation，接回前兩章的 stack 與 queue，並用 ASan、TSan 驗證；同時看懂 RCU 在 kernel 與 C++26 的樣子。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。herd7 在 `mtlab` 容器內執行（[Ch 0](./00-environment-setup.md)）。C++26 現況查證於 2026 年 12 月。

## 為什麼需要這個？

[Ch 37](./37-treiber-stack-aba.md) 讓 `pop` 後立刻 `delete` 的程式當場崩潰；[Ch 38](./38-michael-scott-queue.md) 用 graveyard 繞過，代價是記憶體只增不減。問題的核心是這個空檔：

```text
讀者： p = head.load()      ...被換下 CPU...      讀 p->next   ← 還在嗎？
寫者：                 把 p 從結構摘下、delete p
```

把節點從結構**摘下**之後，新來的人看不到它，但**先前已經拿到指標**的人還看得到。所以回收要分兩步：

1. **退役（retire）**：節點已摘下，交給回收系統保管。
2. **釋放（free）**：確定沒有任何人還拿著它，才真正 `delete`。

有 GC 的語言由執行環境代勞。用鎖的程式也不會遇到，因為「我拿著鎖」就等於「沒有別人在看」。C++ 的 lock-free 程式得自己回答「還有誰在看」，而三大門派的差別就在**讀者用什麼方式留下痕跡**。

## 先建立直覺

把節點想成圖書館的書，館員想銷毀下架的書：

```text
hazard pointer   每位讀者在桌牌寫「我正在看《某某》」
                 → 館員銷毀前看一遍所有桌牌，沒被寫到的書就能銷毀

epoch            讀者進門時登記「我是第 7 期進來的」，不寫看哪本
                 → 等第 7 期以前進來的人都離開，那時下架的書全部能銷毀

reference count  每本書自己記「有幾個人在看」
                 → 歸零就銷毀，但每翻一本書都要改它的計數
```

桌牌精確但每換一本就要寫；登記進門很省事，但只要有一個人在館內睡著，所有書都不能銷毀。這個取捨貫穿整章。

## Hazard pointer

由 Maged Michael 在 2004 年發表。每個執行緒有少量「hazard slot」，只有自己能寫、所有人能讀。

```text
讀者                                      回收者
H1  hp = p        （公告）                 U   把 p 從結構摘下
H2  再讀一次 src，還是 p 嗎？              R   放進 retired 清單
    不是 → 重來                            H4  讀所有人的 hp
    是   → 可以安全解參考                      沒人公告 p → delete
```

最關鍵的是 **H2 再確認**。在「讀到 p」與「公告 p」之間，p 可能已經被摘下並釋放，那公告就太晚了。公告之後再看一眼，若 p 還掛在結構上，代表它當時尚未退役，之後任何回收者都會看到我的公告。

```cpp
// hazard.hpp
#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cstddef>
#include <stdexcept>
#include <vector>
struct Retired { void* ptr; void (*del)(void*); };

class HazardDomain {
public:
    static constexpr int kMaxThreads = 32;   // 同時註冊的執行緒上限
    static constexpr int kSlots = 2;         // 每個執行緒能同時保護幾個指標（MS queue 需要 2 個）
    static constexpr std::size_t kThreshold = 2 * kMaxThreads * kSlots;   // 累積多少才掃描
private:
    struct alignas(64) Record {
        std::array<std::atomic<void*>, kSlots> hp{};
        std::atomic<bool> used{false};
        std::vector<Retired> retired;        // 只有目前持有這個 record 的執行緒會碰
    };
    std::array<Record, kMaxThreads> records;
public:
    ~HazardDomain() { for (auto& r : records) for (auto& x : r.retired) x.del(x.ptr); }

    class Thread {                           // 每個執行緒開頭建立一個，RAII 註冊
        HazardDomain& d; Record* r = nullptr;
    public:
        explicit Thread(HazardDomain& dom) : d(dom) {
            for (auto& rec : d.records)
                if (!rec.used.exchange(true, std::memory_order_acquire)) { r = &rec; return; }
            throw std::runtime_error("HazardDomain: 執行緒太多");
        }
        // 沒釋放完的 retired 留在 record 裡，由下一個註冊者（或 domain 解構）接手
        ~Thread() { collect(); r->used.store(false, std::memory_order_release); }
        Thread(const Thread&) = delete;

        template <class T> T* protect(int slot, const std::atomic<T*>& src) {
            T* p = src.load(std::memory_order_relaxed);
            for (;;) {
                r->hp[slot].store(p, std::memory_order_seq_cst);        // H1 公告
                T* again = src.load(std::memory_order_seq_cst);         // H2 再確認
                if (again == p) return p;
                p = again;
            }
        }
        void clear() { for (auto& h : r->hp) h.store(nullptr, std::memory_order_release); }   // H3

        template <class T> void retire(T* p) {   // 呼叫前 p 必須已用 seq_cst 操作從結構摘下
            r->retired.push_back({p, [](void* q) { delete static_cast<T*>(q); }});
            if (r->retired.size() >= kThreshold) collect();
        }
        std::size_t pending() const { return r->retired.size(); }

        void collect() {                     // 掃描所有 hazard slot，釋放沒人保護的
            std::vector<void*> live;
            for (auto& rec : d.records)
                for (auto& h : rec.hp)
                    if (void* p = h.load(std::memory_order_seq_cst)) live.push_back(p);   // H4
            std::sort(live.begin(), live.end());
            std::erase_if(r->retired, [&](const Retired& x) {
                if (std::binary_search(live.begin(), live.end(), x.ptr)) return false;
                x.del(x.ptr);
                return true;
            });
        }
        // 讓資料結構用同一種寫法支援兩種回收法
        struct Guard { Thread& t; ~Guard() { t.clear(); } };
        Guard guard() { return Guard{*this}; }
    };
};
```

幾個設計決定：

- **`Thread` 物件要明確建立並傳入**，不用 `thread_local`，讓生命週期一目了然。
- **`retire` 累積到 128 個才掃描**。slot 總數 H = 32 × 2 = 64，一次掃描最多留下 64 個，因此每次至少釋放 64 個，掃描成本攤平到每個節點是常數等級。
- 每個執行緒未回收的節點有**固定上限**，不管別人停在哪裡。

### 為什麼非 seq_cst 不可

讀者是「寫自己的 hp，再讀 src」；回收者是「改 src，再讀別人的 hp」。這正是 [Ch 25](./25-store-buffer-reordering.md) 的 store buffering 形狀，acquire/release 擋不住。不能發生的結局是：**讀者確認 p 還在，回收者卻沒看到公告**。

用總順序 S 論證（[Ch 28](./28-memory-orders.md)）：如果 H4 沒看到公告，則 H4 在 S 中早於 H1；而摘下 U 早於 H4，H1 早於 H2，所以 U 早於 H2，H2 就必定看得到摘下後的值，不會通過確認。矛盾。

這條論證鏈用到了**四個**操作，所以四個都要 seq_cst，包括最容易漏掉的 U，也就是資料結構裡的那次 CAS。用 herd7 驗證：

```c
C hp-release
{ src=1; hp=0; }
P0(atomic_int* src, atomic_int* hp) {
  atomic_store_explicit(hp, 1, memory_order_seq_cst);
  int again = atomic_load_explicit(src, memory_order_seq_cst);
}
P1(atomic_int* src, atomic_int* hp) {
  int old = atomic_exchange_explicit(src, 2, memory_order_release);
  int seen = atomic_load_explicit(hp, memory_order_seq_cst);
}
exists (0:again=1 /\ 1:seen=0)
```

```text
摘下用 release： Observation hp-release Sometimes 1 3     ← 壞結局可能發生
摘下用 seq_cst： Observation hp-seqcst Never 0 3
```

所以接下來的容器，凡是會讓節點退役的 CAS 都改用 seq_cst。在 x86 上 `lock cmpxchg` 本來就一樣，不多花錢；真正的成本是 H1，它會編成 `xchg`。

許多正式函式庫用 `atomic_thread_fence(seq_cst)` 來做，允許資料結構用較弱的 CAS。我們刻意不用，因為 **TSan 不支援 standalone fence**（[Ch 19](./19-thread-sanitizer.md)），用了就無法靠它驗證。

其餘的 order：H3 清除公告用 release，配對 H4，保證「讀者最後一次使用」發生在 `delete` 之前。`used` 旗標的 release/acquire 則讓下一位持有者安全接手 `retired` 清單。

## Epoch-based reclamation

來自 Keir Fraser 的論文。讀者不說自己看哪個節點，只說「我從第幾期開始待在臨界區」。

```text
global epoch:      5          6          7
讀者甲  ├── 在 5 進入 ───┤
讀者乙              ├── 在 6 進入 ──┤
節點 X 在 epoch 5 退役 ──────────► epoch 到 7 時可以釋放
```

推進規則：所有在臨界區的人都登記為目前的 epoch，才能加一。釋放規則：在 epoch `e` 退役的節點，等 global 到達 `e + 2`。

```cpp
// epoch.hpp
#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <thread>
#include <vector>

class EpochDomain {
public:
    static constexpr int kMaxThreads = 32;
    static constexpr std::size_t kThreshold = 128;   // 與 HazardDomain 相同，方便比較
private:
    struct Retired { void* ptr; void (*del)(void*); std::uint64_t epoch; };
    struct alignas(64) Record {
        std::atomic<std::uint64_t> state{0};   // 0 = 不在臨界區；否則是 (epoch << 1) | 1
        std::atomic<bool> used{false};
        std::vector<Retired> retired;
    };
    alignas(64) std::atomic<std::uint64_t> global{0};
    std::array<Record, kMaxThreads> records;

    void try_advance() {
        auto g = global.load(std::memory_order_seq_cst);                         // A1
        for (auto& rec : records) {
            auto s = rec.state.load(std::memory_order_seq_cst);                  // A2
            if ((s & 1) && (s >> 1) != g) return;   // 有人還停在舊 epoch
        }
        global.compare_exchange_strong(g, g + 1, std::memory_order_seq_cst);     // A3
    }
public:
    ~EpochDomain() { for (auto& r : records) for (auto& x : r.retired) x.del(x.ptr); }

    // 等到所有「現在已經在臨界區裡」的讀者都離開。不可在 guard 內呼叫
    void synchronize() {
        auto target = global.load(std::memory_order_seq_cst) + 2;
        while (global.load(std::memory_order_seq_cst) < target) { try_advance(); std::this_thread::yield(); }
    }
    class Thread {
        EpochDomain& d; Record* r = nullptr;
    public:
        explicit Thread(EpochDomain& dom) : d(dom) {
            for (auto& rec : d.records)
                if (!rec.used.exchange(true, std::memory_order_acquire)) { r = &rec; return; }
            throw std::runtime_error("EpochDomain: 執行緒太多");
        }
        ~Thread() { collect(); r->used.store(false, std::memory_order_release); }
        Thread(const Thread&) = delete;

        struct Guard { Record* r; ~Guard() { r->state.store(0, std::memory_order_release); } };   // G2
        Guard guard() {                        // 進入臨界區；不可巢狀
            auto e = d.global.load(std::memory_order_seq_cst);
            r->state.store(e << 1 | 1, std::memory_order_seq_cst);               // G1
            return Guard{r};
        }
        // 在 guard 內讀指標不需要公告個別位址；slot 只是為了與 HazardDomain 同介面
        template <class T> T* protect(int, const std::atomic<T*>& src) { return src.load(std::memory_order_seq_cst); }

        template <class T> void retire(T* p) {   // 呼叫前 p 必須已用 seq_cst 操作從結構摘下
            r->retired.push_back({p, [](void* q) { delete static_cast<T*>(q); }, d.global.load(std::memory_order_seq_cst)});
            if (r->retired.size() % kThreshold == 0) collect();
        }
        void collect() {
            d.try_advance();
            auto g = d.global.load(std::memory_order_seq_cst);
            std::erase_if(r->retired, [&](const Retired& x) {
                if (x.epoch + 2 > g) return false;
                x.del(x.ptr);
                return true;
            });
        }
        std::size_t pending() const { return r->retired.size(); }
    };
};
```

### 為什麼是加二？

假設讀者 R 在公告（G1）時，global 是 g。

- R 登記的值 ≤ g（可能讀到稍舊的）。global 從 g 推進到 g+1 可能成功，因為那次檢查也許在 R 公告之前就掃過了。
- 但要從 g+1 推進到 g+2，檢查者必定在 R 公告**之後**才掃描，會看到 R 停在 ≤ g，於是放棄。所以 R 在臨界區內時，**global 最多到 g+1**。
- R 拿得到的節點 X，是在 R 讀到它之後才退役的，所以 X 的退役 epoch e ≥ g。釋放要等 e+2 ≥ g+2，此時 R 必定已經離開。

只等加一就不夠：X 在 g 退役，global 到 g+1 就釋放，而 R 可能還在。

「檢查者必定在 R 公告之後才掃描」「退役 epoch ≥ g」都依賴單一總順序，所以 G1、A1、A2、A3、讀取 src、摘下節點，以及 retire 時讀 global，全部使用 seq_cst。離開臨界區的 G2 用 release，配對 A2，再經由 A3 傳給釋放者，因此「讀者的最後一次使用」happens-before `delete`。

## 接回 stack 與 queue

兩種 domain 提供相同的四個操作：`guard()`、`protect(slot, src)`、`retire(p)`、`collect()`。所以資料結構只寫一次：

```cpp
// containers.hpp
#pragma once
#include <atomic>
#include <optional>
#include <utility>
constexpr auto SC = std::memory_order_seq_cst;
constexpr auto RLX = std::memory_order_relaxed;

// Domain 是 HazardDomain 或 EpochDomain；每個操作都要傳入呼叫者自己的 Thread 物件
template <class T, class Domain> class Stack {
    using Thread = typename Domain::Thread;
    struct Node { Node* next; T value; };            // next 在發布後就不再改變，不必是 atomic
    std::atomic<Node*> head{nullptr};
public:
    ~Stack() { for (Node* n = head.load(); n;) delete std::exchange(n, n->next); }
    void push(Thread&, T v) {
        Node* n = new Node{head.load(RLX), std::move(v)};
        while (!head.compare_exchange_weak(n->next, n, SC, RLX)) {}      // 不解參考別人的節點，不用保護
    }
    std::optional<T> try_pop(Thread& th) {
        auto g = th.guard();
        for (;;) {
            Node* old = th.protect(0, head);
            if (!old) return std::nullopt;
            Node* expected = old;
            if (head.compare_exchange_strong(expected, old->next, SC, RLX)) {   // 受保護，讀 next 安全
                std::optional<T> v(std::move(old->value));
                th.retire(old);
                return v;
            }
        }
    }
};

template <class T, class Domain> class Queue {       // Ch 38 的 MS queue，換掉 graveyard
    using Thread = typename Domain::Thread;
    struct Node { std::atomic<Node*> next{nullptr}; T value{}; };
    alignas(64) std::atomic<Node*> head;
    alignas(64) std::atomic<Node*> tail;
public:
    Queue() { Node* d = new Node; head.store(d); tail.store(d); }
    ~Queue() { for (Node* n = head.load(); n;) delete std::exchange(n, n->next.load()); }
    void push(Thread& th, T v) {
        Node* node = new Node;
        node->value = std::move(v);
        auto g = th.guard();
        for (;;) {
            Node* t = th.protect(0, tail);
            Node* n = t->next.load(SC);
            if (n) { tail.compare_exchange_strong(t, n, SC, RLX); continue; }
            if (t->next.compare_exchange_weak(n, node, SC, RLX)) {
                tail.compare_exchange_strong(t, node, SC, RLX);
                return;
            }
        }
    }
    std::optional<T> try_pop(Thread& th) {
        auto g = th.guard();
        for (;;) {
            Node* h = th.protect(0, head);
            Node* t = tail.load(SC);
            Node* n = th.protect(1, h->next);
            if (head.load(SC) != h) continue;        // 關鍵：證明公告 n 的時候 n 還沒退役
            if (h == t) {
                if (!n) return std::nullopt;
                tail.compare_exchange_strong(t, n, SC, RLX);
                continue;
            }
            Node* expected = h;
            if (head.compare_exchange_strong(expected, n, SC, RLX)) {
                std::optional<T> v(std::move(n->value));     // n 仍受 slot 1 保護
                th.retire(h);
                return v;
            }
        }
    }
};
```

和前兩章相比，注意這幾件事：

- **stack 的 `next` 變回一般指標**。節點不重用，發布後 `next` 不再改變，所以沒有 data race。
- **ABA 順便解決了**。只要 `old` 受保護，它就不會被釋放，位址就不會重用，head 也不可能「變走又變回同一個位址」。這對 epoch 同樣成立。
- **queue 的 pop 需要兩個 slot**：`h` 與 `n`。搬走 `n->value` 時，別的執行緒可能已把 `n` 也 pop 掉並退役。

### 「關鍵」那一行在擋什麼

`protect(1, h->next)` 確認的是「`h->next` 還是 n」，但 `h->next` 一旦設定就永不改變，**即使 n 早已退役也會通過**。所以必須再確認 `head == h`：h 仍是 head，代表 n 還沒被 pop 過，公告才來得及。這是把 hazard pointer 套到鏈結結構時最常見的錯誤：**確認的必須是「節點仍可到達」，不是「指標值沒變」**。

我們拿掉這一行，用 ASan 連跑三次，**三次都通過**。要觸發它，執行緒得剛好停在兩步之間，等別人推進超過一個節點，再累積到一次掃描。這種錯誤測試很難幫你，只能靠論證。

push 那邊只保護 `t`，理由是：節點退役前，tail 一定已經離開它（pop 遇到 `h == t` 會先推走 tail），所以 `tail == t` 就足以證明 t 尚未退役。

### Linearization point 與 memory order

生效點與前兩章相同：stack 是 head 的 CAS；queue 的 push 是接上 `next` 的 CAS，pop 是 head 的 CAS，回報空則是讀到 null 的那次 load。seq_cst 包含 acquire 與 release 的效果，所以前兩章每一條「為什麼足夠」的論證依然有效；加強的部分是給**回收**用的，不是給資料傳遞用的。

## 驗證

```cpp
// test.cpp
#include <atomic>
#include <memory>
#include <optional>
#include "../38/stress.hpp"
#include "containers.hpp"
#include "epoch.hpp"
#include "hazard.hpp"

struct Tracked {                                     // 數活著的物件，抓洩漏與重複釋放
    static inline std::atomic<long> alive{0};
    std::uint64_t v = 0;
    Tracked(std::uint64_t x = 0) : v(x) { alive++; }
    Tracked(const Tracked& o) : v(o.v) { alive++; }
    Tracked& operator=(const Tracked&) = default;
    ~Tracked() { alive--; }
};
template <template <class, class> class DS, class Domain, bool kFifo>
void check(const char* name, std::uint32_t n) {
    for (auto [P, C] : {std::pair{1, 1}, {4, 4}, {7, 1}, {1, 7}}) {
        Domain dom;                                  // 宣告在前、解構在後：節點最晚在這裡釋放
        DS<Tracked, Domain> ds;
        std::vector<std::unique_ptr<typename Domain::Thread>> th;
        for (int i = 0; i < P + C; i++) th.push_back(std::make_unique<typename Domain::Thread>(dom));
        auto push = [&](int id, std::uint64_t v) { ds.push(*th[id], v); return true; };
        auto pop = [&](int id) -> std::optional<std::uint64_t> {
            auto t = ds.try_pop(*th[id]);
            if (!t) return std::nullopt;
            return t->v;
        };
        queue_stress<kFifo>(P, C, n, push, pop);     // stack 沒有 FIFO 順序，只檢查不遺失不重複
    }
    CHECK(Tracked::alive == 0);
    std::printf("%-14s 通過，沒有洩漏\n", name);
}
int main(int argc, char** argv) {
    std::uint32_t n = argc > 1 ? std::atoi(argv[1]) : 20'000;
    check<Stack, HazardDomain, false>("stack + HP", n);
    check<Stack, EpochDomain, false>("stack + epoch", n);
    check<Queue, HazardDomain, true>("queue + HP", n);
    check<Queue, EpochDomain, true>("queue + epoch", n);
}
```

`queue_stress` 來自 [Ch 38](./38-michael-scott-queue.md)，樣板參數 `kFifo` 設成 `false` 時會跳過順序檢查，給 stack 使用。檔案放在 `38/` 與 `39/` 兩個相鄰目錄。

```text
$ ./test 2000000 && setarch -R ./test_tsan 200000 && ./test_asan 50000
stack + HP     通過，沒有洩漏
stack + epoch  通過，沒有洩漏
queue + HP     通過，沒有洩漏
queue + epoch  通過，沒有洩漏
```

三種建置的輸出相同，TSan 與 ASan 都沒有報告。

測試要證明自己抓得到錯，所以把 H2 改成 `T* again = p;`，也就是公告後不再確認：

```text
$ ./broken_asan 100000          （節錄，連跑三次都抓到）
ERROR: AddressSanitizer: heap-use-after-free on address 0x502000666d50
    #0 Stack<Tracked, HazardDomain>::try_pop(HazardDomain::Thread&) containers.hpp:25
```

## 讀者睡著了會怎樣

兩種方法最重要的差別，用一個拿著保護就停住的讀者來看：

```cpp
// 節錄：Config 是 struct { int version; }，cfg 是 std::atomic<Config*>，in/out 是 binary_semaphore
std::thread reader([&] {
    typename Domain::Thread th(dom);
    auto g = th.guard();
    Config* c = th.protect(0, cfg);
    in.release(); out.acquire();                 // 拿著保護睡著
    std::printf("%-8s 讀者醒來仍能安全讀到 version=%d\n", name, c->version);
});
in.acquire();
typename Domain::Thread th(dom);
std::size_t worst = 0;
for (int i = 1; i <= updates; i++) {
    th.retire(cfg.exchange(new Config{i}, SC));  // 寫者不斷換新版
    worst = std::max(worst, th.pending());
}
out.release(); reader.join();
for (int i = 0; i < 3; i++) th.collect();        // epoch 要推進兩次，多呼叫幾次
```

把它放進 `template <class Domain> void run(const char* name)`，分別用兩種 domain 執行：

```text
hazard   更新 100000 次，尚未回收的節點最多 127 個
hazard   讀者醒來仍能安全讀到 version=0
hazard   讀者離開後，剩 0 個
epoch    更新 100000 次，尚未回收的節點最多 100000 個
epoch    讀者醒來仍能安全讀到 version=0
epoch    讀者離開後，剩 0 個
```

兩者都安全，但 epoch 一個節點都收不回來。一個被換下 CPU、停在除錯器，或在臨界區裡做 I/O 的讀者，就能讓整個程式的記憶體一直漲。這也表示：**以 epoch 回收的 lock-free 結構，操作本身不會卡住，記憶體卻可能無上限成長**；記憶體耗盡時照樣停擺。

## 讀取成本

共享一個設定指標，每個執行緒讀 500,000 次，7 輪取中位數，每次讀取都重新進出保護：

```text
threads    shared_mutex     hazard      epoch 無保護 acquire   (每次讀取 ns，中位數)
1                   9.5        2.7        2.3            0.7
4                 182.5        2.7        2.6            0.8
8                 439.6        4.0        2.8            1.1
```

- `shared_mutex` 的讀者彼此不互斥，但每個人都要改同一個計數器，cache line 來回搬，**加讀者反而更慢**（[Ch 9](./09-rwlock.md)）。
- hazard 與 epoch 只寫**自己的** cache line，所以幾乎不隨執行緒數成長。多出的約 2 ns 主要來自那個 seq_cst store。

這個測試每次只保護一個節點，兩者看起來差不多。走訪長串列時差距會拉開：hazard pointer 每經過一個節點都要公告一次，epoch 整趟只要一次。

queue 整體的成本則是：

```text
threads     one mutex MS+不回收    MS+hazard     MS+epoch   (ns/op，中位數)
1                 6.1          7.5         15.1         12.7
2                22.6         41.7         38.6         41.4
4                26.5         72.4         63.7         65.9
8                34.0         85.7         98.2         91.5
```

單執行緒時回收大約讓成本加倍；競爭激烈時，瓶頸是搶 head 與 tail，回收的差異被淹沒，各輪排名也會變動。一把 mutex 在多執行緒時依然最快。再次強調，選 lock-free 要有進度保證上的理由。

## RCU：把 epoch 的想法推到極致

**RCU（Read-Copy Update）** 是 Linux kernel 大量使用的同步機制，適合讀多寫少的資料。名稱就是寫者的步驟：讀取舊版、複製並修改、發布新版。之後等一段 **grace period**，也就是「所有**在此之前就已開始**的讀者都結束」，再釋放舊版。

我們的 `EpochDomain` 加上 `synchronize()`，就是一個迷你 RCU：

```cpp
// rcu_config.cpp
#include <cstdio>
#include <string>
#include <thread>
#include <vector>
#include "containers.hpp"
#include "epoch.hpp"
struct Config { int a, b; std::string note; };       // 不變量：b == 2 * a
int main() {
    EpochDomain dom;
    std::atomic<Config*> current{new Config{1, 2, "v1"}};
    std::atomic<bool> stop{false};
    std::atomic<long> reads{0}, torn{0};
    std::vector<std::thread> readers;
    for (int i = 0; i < 4; i++)
        readers.emplace_back([&] {
            EpochDomain::Thread th(dom);
            long n = 0, bad = 0;
            while (!stop.load(std::memory_order_relaxed)) {
                auto g = th.guard();                 // kernel: rcu_read_lock()
                Config* c = th.protect(0, current);  // kernel: rcu_dereference(current)
                if (c->b != 2 * c->a || c->note != "v" + std::to_string(c->a)) bad++;
                n++;
            }                                        // kernel: rcu_read_unlock()
            reads += n; torn += bad;
        });
    for (int v = 2; v <= 2000; v++) {
        Config* fresh = new Config{v, 2 * v, "v" + std::to_string(v)};   // 1. 複製並修改
        Config* old = current.exchange(fresh, SC);                       // 2. 發布；kernel: rcu_assign_pointer()
        dom.synchronize();                                               // 3. 等 grace period；kernel: synchronize_rcu()
        delete old;                                                      // 4. 沒有人看得到了
    }
    stop = true;
    for (auto& t : readers) t.join();
    std::printf("更新 1999 次，不一致的讀取 %ld 次，讀取次數%s\n", torn.load(), reads > 0 ? " > 0" : " = 0");
    delete current.load();
}
```

```text
更新 1999 次，不一致的讀取 0 次，讀取次數 > 0
```

讀者永遠看到**某個完整版本**，可能是舊的，但不會是半新半舊。TSan 與 ASan 都通過。

### 和 kernel 對照

| 本章 | Linux kernel | 說明 |
|---|---|---|
| `th.guard()` | `rcu_read_lock()` / `rcu_read_unlock()` | 標記讀者臨界區 |
| `th.protect(0, src)` | `rcu_dereference(src)` | 讀取受保護指標 |
| `src.exchange(p)` | `rcu_assign_pointer(src, p)` | 發布，kernel 版是 release 語意 |
| `dom.synchronize()` | `synchronize_rcu()` | 等 grace period |
| `th.retire(p)` | `call_rcu()` / `kfree_rcu()` | 不等待，之後再釋放 |

kernel 的讀者為什麼能比我們更便宜？因為 kernel 控制排程器。在不可搶佔的組態下，`rcu_read_lock()` 幾乎不產生指令：規定讀者臨界區內不能睡覺，那麼某顆 CPU **只要發生過一次 context switch**，就證明它上面的舊讀者都結束了。這種「一定不在臨界區」的時刻叫 quiescent state。User space 無法控制排程，只能自己公告，或由程式定期宣告「我現在沒拿任何指標」（QSBR，liburcu 有提供）。

RCU 只解決**讀者與寫者**之間的問題。多個寫者之間仍要自己用鎖協調，而且讀者可能看到舊資料，需要「讀到的一定是最新」的場合不適用。

## C++26 的現況

兩套機制都已納入 C++26：hazard pointer 是 P2530R3，標頭 `<hazard_pointer>`；RCU 是 P2545R4，標頭 `<rcu>`。寫法如下（**未實測，依提案文件整理**，手邊的標準函式庫都還沒有）：

```cpp
#include <atomic>
#include <hazard_pointer>
struct Config : std::hazard_pointer_obj_base<Config> { int version; };
std::atomic<Config*> current;

int read_version() {
    std::hazard_pointer h = std::make_hazard_pointer();
    Config* p = h.protect(current);          // 內含公告與再確認
    return p->version;
}                                            // 解構時解除保護
void update(Config* fresh) { current.exchange(fresh)->retire(); }
```

```cpp
#include <atomic>
#include <mutex>
#include <rcu>
struct Config { int version; };
std::atomic<Config*> current;

int read_version() {
    std::scoped_lock l(std::rcu_default_domain());   // 相當於 rcu_read_lock()
    return current.load()->version;
}
void update(Config* fresh) { std::rcu_retire(current.exchange(fresh)); }
```

截至 2026 年 12 月，我們查到與實測的狀況：

| 項目 | 狀態 |
|---|---|
| 標準本身 | 委員會 2026 年 3 月完成技術工作；第一輪 DIS 投票未通過，11 月會議後準備送第二輪，尚未查到 ISO 正式出版 |
| libstdc++ | `gcc:15` 映像（15.3.0）實測沒有這兩個標頭，也沒有功能測試巨集；hazard pointer 的 v2 修補於 2026 年 8 月送審 |
| libc++ | 狀態頁列出 RCU 自 24 版起為實驗性，需 `-fexperimental-library`；hazard pointer 尚未標示支援 |
| MSVC STL | 沒有查到可靠資訊 |

現在要用，請以 `__cpp_lib_hazard_pointer` 與 `__cpp_lib_rcu` 判斷，或採用成熟函式庫：Folly（兩者都有）、liburcu（RCU）。**不要把本章的教學版放進產品**：它沒有處理巢狀 guard、動態執行緒數，也沒有處理 `retire` 時記憶體配置失敗。

## 對比與取捨

| 方案 | 讀者成本 | 未回收量 | 讀者停住時 | 適用情境 |
|---|---|---|---|---|
| 不釋放 / 物件池 | 無（重用時需防 ABA） | 固定池 | 不受影響 | 固定上限的 free list |
| reference count | 每個節點一次共享 RMW | 立即釋放 | 只留住那幾個物件 | 生命週期長、存取不頻繁 |
| hazard pointer | 每個節點一次 seq_cst store | **有上限** | 只留住被公告的節點 | 只抓少數指標、不能容忍記憶體失控 |
| epoch | 每次進出臨界區一次 | 無上限 | **全部收不回** | 走訪很多節點、臨界區短 |
| RCU（kernel） | 接近零 | 無上限 | 同 epoch（臨界區內禁止睡覺） | 讀多寫少的 kernel 結構 |

為什麼不直接用 `std::atomic<std::shared_ptr<T>>`？它最容易用對，但每次讀取都要改共享計數，常見實作內部還帶鎖。讀取不是熱點時，**先用它**。而且普通的 `shared_ptr` 解決不了問題：「讀到指標」與「計數加一」之間仍有同樣的空檔。

## 踩雷集錦

1. **「公告了 hazard pointer 就安全」**：沒有再確認就等於沒公告。
2. **「確認指標值沒變就好」**：要確認節點**仍可到達**。queue 的 `n` 就是例子。
3. **先 retire 再摘下**：新讀者還能從結構拿到它，任何回收法都會失效。順序永遠是摘下 → retire。
4. **在 epoch 臨界區內做 I/O、等鎖或 `synchronize()`**：前兩者讓記憶體堆積，最後一個會讓自己等自己，形成 deadlock。
5. **guard 結束後繼續使用指標**：`auto* p = [&]{ auto g = th.guard(); return th.protect(0, src); }();` 回傳的 p 已不受保護。要帶出去就複製內容。
6. **「TSan 乾淨所以 order 夠強」**：摘下改用 release 在 x86 上不會出事，TSan 也未必會報；是 herd7 和論證告訴我們它錯了。

## 進階：再往深一層

- **不對稱 fence**：讀者很頻繁、回收很少時，可以讓讀者只做編譯器屏障，回收者用 Linux 的 `membarrier()` 強迫所有核心執行一次完整 barrier。成本整個移到罕見的一邊。Folly 與 liburcu 都有這類做法。
- **混合方案**：hazard eras、interval-based reclamation 等研究，嘗試同時取得 epoch 的低讀取成本與 hazard pointer 的有限記憶體。
- **`delete` 的時間點**：`collect()` 可能在某個倒楣的 `pop` 裡一次釋放上百個物件，造成延遲尖峰。在意延遲就交給背景執行緒。
- **資安**：沒處理好回收就是 use-after-free，而且是攻擊者可以影響時序的那種。kernel 有不少漏洞來自「少了 grace period」，[Ch 43](./43-concurrency-vulnerabilities.md) 會談這一類。

## 動手練習

1. 把 epoch 的釋放條件從 `x.epoch + 2 > g` 改成 `+ 1`，先用上面的論證構造一個出錯的交錯，再用 ASan 壓測。測不出來也要寫下你的交錯。
2. 替 `EpochDomain` 加入巢狀 guard：同一執行緒重複進入時只增加深度。`protect` 需要改嗎？
3. 用 `HazardDomain` 寫一個可安全讀取的共享設定，並比較和 `rcu_config.cpp` 的寫者成本。
4. 故意在 `synchronize()` 外層加 guard，用 `timeout` 包住執行，再用 gdb（[Ch 21](./21-gdb-multithread.md)）找出它卡在哪個條件。

## 本章重點整理

- 回收的難題是：摘下只擋得住新讀者，擋不住已經拿到指標的人。
- Hazard pointer 公告「我在看哪個」，未回收量有上限；epoch 公告「我何時進來」，讀取便宜但怕讀者停住。
- 兩者都是「寫自己、讀別人」，必須用 seq_cst（或 seq_cst fence），連摘下節點的 CAS 也包括在內。
- RCU 是同樣的想法，kernel 靠排程器把讀者成本壓到接近零。
- C++26 已納入兩者，但在 2026 年底，主流標準函式庫大多還沒有完整提供。

## 自我檢核

- [ ] 不看程式，能否寫出 `protect` 的迴圈，並說明少了再確認會怎麼出事？
- [ ] 能否用自己的話證明「加二」足夠、「加一」不夠？
- [ ] 你的服務有一個執行緒偶爾會卡在 NFS 讀取，你會選 hazard pointer 還是 epoch？
- [ ] 有人說「RCU 讀者不用鎖，所以完全沒有同步」，你會怎麼糾正？

## 延伸閱讀

### 論文

- **[Hazard Pointers: Safe Memory Reclamation for Lock-Free Objects](https://www.cs.otago.ac.nz/cosc440/readings/hazard-pointers.pdf)** — Maged M. Michael，IEEE TPDS（2004）
  - **核心貢獻**：hazard pointer 的原始論文，給出未回收節點的上限。
  - **讀哪裡**：演算法描述，以及套用到 queue 與 stack 的範例；對照本章的 `Queue::try_pop`。
- **[Practical lock-freedom](https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-579.pdf)** — Keir Fraser，劍橋大學技術報告 UCAM-CL-TR-579（2004）
  - **讀哪裡**：談記憶體回收與 epoch 的段落。全文超過百頁，其餘的 lock-free 搜尋結構可當進階讀物。

### 部落格 / 技術文章

- **[Lock-freedom without garbage collection](https://aturon.github.io/blog/2015/08/27/epoch/)** — Aaron Turon（2015）
  - **讀哪裡**：「The problem」與「Epoch-based reclamation」兩節。
  - **為什麼值得讀**：Rust crossbeam 的設計說明，展示怎麼用型別系統擋住「guard 結束後還用指標」。不會 Rust 也看得懂前半。
- **[Stupid RCU Tricks: RCU API in C++26](https://people.kernel.org/paulmck/stupid-rcu-tricks-rcu-api-in-cpp26)** — Paul E. McKenney（2026）
  - **讀哪裡**：C++26 與 kernel API 的對照表。作者是 RCU 的主要開發者。

### 官方文件 / 提案

- **[What is RCU?](https://www.kernel.org/doc/html/latest/RCU/whatisRCU.html)** — Linux kernel 文件
  - **讀哪裡**：第 1、2 節與第 5 節的 toy implementation；第 6 節比較 RCU 與讀寫鎖。
- **[P2530R3：Hazard Pointers for C++26](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2023/p2530r3.pdf)** 與 **[P2545R4：Read-Copy Update](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2023/p2545r4.pdf)**
  - **讀哪裡**：P2530 第 2、3 節的概觀與範例；P2545 第 1.3 節與讀寫鎖並排的對照表。

Part 6 的零件都齊了。練習 E 要你從頭做一個業界最常見的有界佇列，並找出它藏起來的那個「不是 lock-free」的角落。

→ [練習 E MPMC queue](./practice-e-mpmc-queue.md)
