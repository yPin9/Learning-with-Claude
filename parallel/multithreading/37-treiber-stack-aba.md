# Ch 37 — Treiber stack 與 ABA 問題

> **目標**：寫出 lock-free stack，讓 ABA 每次都必然發生並看懂它怎麼弄壞資料，再用版本號修好；並能說明為什麼修好 ABA 之後，`pop` 仍然不能直接 `delete`。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0、clang 14.0.0，AMD Ryzen 7 5700G。旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`，用到 16-byte atomic 時加 `-latomic`。gcc 13 與 clang 18 在 `mtlab` 容器內執行（[Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

[Ch 36](./36-spsc-ring-buffer.md) 靠「每個變數只有一個寫者」避開了競爭。現在放寬限制：任意多個執行緒都能 push 與 pop。最單純的共享結構是鏈結串列做的 stack，因為所有修改都集中在一個指標 `head` 上，剛好適合一次 CAS。

這個演算法出自 R. Kent Treiber 1986 年的 IBM 技術報告，所以叫 Treiber stack。它小到可以背下來，卻藏著 lock-free 程式設計最有名的兩個陷阱：**ABA** 與**記憶體回收**。許多 allocator 的 free list 就是它的變形，值得把每一步想透。

## 先建立直覺

`head` 指向最上面的節點，push 和 pop 都是「準備好，再用 CAS 換掉 head」：

```text
push(X)：  X.next = head          head ─► A ─► B ─► C
           CAS(head, A, X)        head ─► X ─► A ─► B ─► C

pop()：    old = head (A)         head ─► A ─► B ─► C
           next = A.next (B)
           CAS(head, A, B)        head ─► B ─► C      回傳 A
```

CAS 的意思是「如果 head 還是 A，就換成 B」。寫程式的人心裡想的卻是：「如果**這段時間什麼都沒變**，就換成 B」。這兩句話不一樣，差別就是 ABA。

CAS 的基本用法與 weak/strong 的差別見 [Ch 26 — CAS 一節](./26-atomics-cas.md)。

## 讓 ABA 必然發生

ABA 平常要靠運氣才遇得到。我們在 `pop` 的 CAS 之前開一個暫停點，用 semaphore 排出固定的劇本：

```cpp
// aba.cpp
#include <atomic>
#include <cstdio>
#include <semaphore>
#include <thread>
struct Node { char name; std::atomic<Node*> next{nullptr}; };
std::atomic<Node*> head{nullptr};
std::binary_semaphore t1_paused{0}, t1_resume{0};

void push(Node* n) {
    Node* old = head.load(std::memory_order_relaxed);
    do n->next.store(old, std::memory_order_relaxed);
    while (!head.compare_exchange_weak(old, n, std::memory_order_release, std::memory_order_relaxed));
}
template <class Hook> Node* pop(Hook before_cas) {
    Node* old = head.load(std::memory_order_acquire);
    while (old) {
        Node* next = old->next.load(std::memory_order_relaxed);
        before_cas(old, next);                       // 測試用的暫停點
        if (head.compare_exchange_strong(old, next, std::memory_order_acquire)) return old;
    }
    return nullptr;
}
auto no_hook = [](Node*, Node*) {};

int main() {
    Node a{'A'}, b{'B'}, c{'C'};
    push(&c); push(&b); push(&a);                    // head -> A -> B -> C

    std::thread t1([] {
        Node* got = pop([](Node* old, Node* next) {
            std::printf("T1: 讀到 head=%c, next=%c，準備 CAS(head, %c, %c)，然後被換下 CPU\n", old->name, next->name, old->name, next->name);
            t1_paused.release();
            t1_resume.acquire();
        });
        std::printf("T1: CAS 成功，拿到 %c\n", got->name);
    });
    t1_paused.acquire();
    Node* x = pop(no_hook);
    Node* y = pop(no_hook);
    std::printf("T2: pop 出 %c 與 %c，現在 %c 歸 T2 所有\n", x->name, y->name, y->name);
    push(x);
    std::printf("T2: 把 %c 放回去，stack 應為 A -> C\n", x->name);
    t1_resume.release();
    t1.join();

    std::printf("最後 stack：");
    for (Node* n = head.load(); n; n = n->next.load()) std::printf("%c ", n->name);
    std::printf("\nB 同時在 stack 裡，也在 T2 手上：%s\n", head.load() == y ? "是，壞掉了" : "否");
}
```

```text
T1: 讀到 head=A, next=B，準備 CAS(head, A, B)，然後被換下 CPU
T2: pop 出 A 與 B，現在 B 歸 T2 所有
T2: 把 A 放回去，stack 應為 A -> C
T1: CAS 成功，拿到 A
最後 stack：B C 
B 同時在 stack 裡，也在 T2 手上：是，壞掉了
```

```text
T1 讀 head=A, next=B         A ─► B ─► C
   │
   │        T2 pop A         B ─► C
   │        T2 pop B         C              B 是 T2 的了
   │        T2 push A        A ─► C         head 又是 A
   ▼
T1 CAS(head, A, B) 成功！    B ─► C         B 復活
```

`head` 從 A 變 B、變 C、又變回 A，CAS 只看見「A 等於 A」，看不見中間的歷史。T1 手上的 `next = B` 早已過期，卻被寫進 head。接下來 T2 若把 B 拿去放別的資料，或者釋放它，stack 就跟著壞掉。

三件事值得停下來看：

- **TSan 沒有報任何錯**（我們用 `-fsanitize=thread` 跑過）。所有存取都是 atomic，沒有 data race；這是純粹的邏輯錯誤。
- 每一步單獨看都正確，錯的是 T1 的假設。
- 這支程式沒有釋放記憶體，所以 ABA **不需要** use-after-free 也會發生。

### 「我每次都 new 新節點」救不了你

```cpp
// reuse.cpp
#include <cstdio>
#include <cstdint>
struct Node { int value; Node* next; };
int main() {
    Node* a = new Node{1, nullptr};
    auto addr_a = reinterpret_cast<std::uintptr_t>(a);
    delete a;
    Node* b = new Node{2, nullptr};                  // 完全不同的一個節點
    auto addr_b = reinterpret_cast<std::uintptr_t>(b);
    std::printf("舊節點 %#lx，新節點 %#lx，%s\n", addr_a, addr_b, addr_a == addr_b ? "位址相同" : "位址不同");
    delete b;
}
```

```text
舊節點 0x615d26ddfeb0，新節點 0x615d26ddfeb0，位址相同
```

allocator 喜歡把剛釋放的記憶體優先給下一個同樣大小的請求，因為它還在 cache 裡。所以「全新的節點」經常有一模一樣的位址。有趣的是，加上 `-fsanitize=address` 之後：

```text
舊節點 0x502000000010，新節點 0x502000000030，位址不同
```

ASan 會把釋放的記憶體隔離一陣子才重用，**ABA 因此變得很難重現**。工具改變了程式行為，這就是「測試都過」不足以證明正確的例子。

## 解法：讓每次修改都看得出來

ABA 的根源是「值一樣」不等於「沒變過」。那就在指標旁邊加一個**版本號（tag）**，每次成功修改都加一，然後把兩者**一起** CAS：

```text
head = (A, tag 7)  →  (B, 8)  →  (C, 9)  →  (A, 10)
T1 的 CAS 期望 (A, 7)，現在是 (A, 10) → 失敗，重讀
```

### 做法一：16-byte CAS

x86-64 指標 8 bytes，加上 8 bytes 版本號正好 16 bytes，硬體有對應的 `cmpxchg16b`：

```cpp
// tagged16.hpp
#pragma once
#include <atomic>
#include <cstdint>
// 16-byte CAS 版：指標 + 64-bit 版本號。節點由呼叫者提供，而且在 stack 存活期間不可釋放
struct Node { int value = 0; std::atomic<Node*> next{nullptr}; };

class TaggedStack {
    struct alignas(16) Head { Node* ptr; std::uint64_t tag; };   // 剛好 16 bytes，沒有 padding
    static_assert(sizeof(Head) == 16);
    std::atomic<Head> head{Head{nullptr, 0}};
public:
    void push(Node* n) {
        Head old = head.load(std::memory_order_relaxed);
        do n->next.store(old.ptr, std::memory_order_relaxed);
        while (!head.compare_exchange_weak(old, Head{n, old.tag + 1}, std::memory_order_release, std::memory_order_relaxed));
    }
    Node* pop() { return pop([](Node*, Node*) {}); }
    template <class Hook> Node* pop(Hook before_cas) {
        Head old = head.load(std::memory_order_acquire);
        while (old.ptr) {
            Node* next = old.ptr->next.load(std::memory_order_relaxed);
            before_cas(old.ptr, next);
            if (head.compare_exchange_weak(old, Head{next, old.tag + 1}, std::memory_order_acquire, std::memory_order_acquire))
                return old.ptr;
        }
        return nullptr;
    }
    bool lock_free() const { return head.is_lock_free(); }
};
```

用完全相同的劇本測它：

```cpp
// tagged_aba.cpp
#include <cstdio>
#include <semaphore>
#include <thread>
#include "tagged16.hpp"
int main() {
    Node a{1}, b{2}, c{3};
    TaggedStack s;
    s.push(&c); s.push(&b); s.push(&a);
    std::binary_semaphore paused{0}, resume{0};
    std::thread t1([&] {
        int tries = 0;
        Node* got = s.pop([&](Node*, Node*) { if (tries++ == 0) { paused.release(); resume.acquire(); } });
        std::printf("T1: 試了 %d 次，拿到 %d\n", tries, got->value);
    });
    paused.acquire();
    Node* x = s.pop(); Node* y = s.pop(); s.push(x);          // 與 aba.cpp 相同的劇本
    resume.release();
    t1.join();
    std::printf("T2 手上：%d；stack 剩下：", y->value);
    while (Node* n = s.pop()) std::printf("%d ", n->value);
    std::printf("\nis_lock_free() = %d\n", s.lock_free());
}
```

```text
$ g++ -std=c++20 -O2 -pthread tagged_aba.cpp -latomic -o tagged_aba && ./tagged_aba
T1: 試了 2 次，拿到 1
T2 手上：2；stack 剩下：3 
is_lock_free() = 0
```

T1 第一次 CAS 失敗，重讀後拿到正確結果，B 沒有復活。但最後一行令人在意：為什麼說不是 lock-free？

gcc 7 起，16-byte atomic 一律呼叫 `libatomic`，並回報 `is_lock_free()` 為 false；忘了 `-latomic` 會看到 `undefined reference to '__atomic_compare_exchange_16'`。反組譯本機的 `libatomic.so.1` 可以數到 30 處 `cmpxchg16b`，它在執行時偵測 CPU，支援就用這道指令。所以**實際上**在這台機器沒有鎖，但你不能從標準介面得到這個保證。原因之一是 16-byte 的 load 可能要用 `cmpxchg16b` 模擬，會對記憶體寫入，在唯讀頁面上會當掉。clang 加 `-mcx16` 則直接產生該指令。

### 做法二：用索引代替指標

另一個做法是不用指標。節點放在固定陣列裡，用 32-bit 索引加 32-bit 版本號，塞進普通的 64-bit CAS，到哪個平台都是 lock-free。以下是本章的完整版本，它同時解決了節點從哪裡來：空節點自己也用一個 Treiber stack 管理。

```cpp
// pool_stack.hpp
#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <optional>
#include <utility>
// 完整可用的有界 stack：節點放在固定陣列裡，用 32-bit 索引代替指標，
// 因此「索引 + 版本號」塞得進一般的 64-bit CAS，記憶體也永遠不會被釋放。
template <class T, std::uint32_t Cap> class PoolStack {
    static constexpr std::uint32_t kNil = UINT32_MAX;
    struct Node { std::atomic<std::uint32_t> next{kNil}; T value{}; };
    std::array<Node, Cap> nodes;

    static std::uint64_t pack(std::uint32_t tag, std::uint32_t idx) { return std::uint64_t(tag) << 32 | idx; }
    static std::uint32_t idx_of(std::uint64_t h) { return std::uint32_t(h); }
    static std::uint32_t tag_of(std::uint64_t h) { return std::uint32_t(h >> 32); }

    struct alignas(64) List { std::atomic<std::uint64_t> head{pack(0, kNil)}; } used, free_;

    void push_idx(List& l, std::uint32_t i) {
        auto old = l.head.load(std::memory_order_relaxed);                       // P1
        do nodes[i].next.store(idx_of(old), std::memory_order_relaxed);          // P2
        while (!l.head.compare_exchange_weak(old, pack(tag_of(old) + 1, i),
                   std::memory_order_release, std::memory_order_relaxed));       // P3
    }
    std::uint32_t pop_idx(List& l) {
        auto old = l.head.load(std::memory_order_acquire);                       // C1
        while (idx_of(old) != kNil) {
            auto next = nodes[idx_of(old)].next.load(std::memory_order_relaxed); // C2
            if (l.head.compare_exchange_weak(old, pack(tag_of(old) + 1, next),
                    std::memory_order_acquire, std::memory_order_acquire))       // C3
                return idx_of(old);
        }
        return kNil;
    }
public:
    PoolStack() { for (std::uint32_t i = 0; i < Cap; i++) push_idx(free_, i); }
    bool try_push(T v) {
        auto i = pop_idx(free_);
        if (i == kNil) return false;                 // 節點用完了：滿
        nodes[i].value = std::move(v);               // 這時節點歸我獨有
        push_idx(used, i);
        return true;
    }
    std::optional<T> try_pop() {
        auto i = pop_idx(used);
        if (i == kNil) return std::nullopt;
        std::optional<T> v(std::move(nodes[i].value));
        push_idx(free_, i);
        return v;
    }
};
```

32-bit 版本號會繞回：一個執行緒必須剛好停在 CAS 之前，期間 head 剛好被改了 2³² 的整數倍次，才會再次出錯。以每次修改 10 ns 計，大約要停 43 秒。機率很低但**不是零**；要更保險就用 64-bit 版本號。

## 逐一論證 memory order

| 位置 | order | 為什麼足夠 |
|---|---|---|
| P1 讀 head | relaxed | 只拿來當 CAS 的期望值與 `next` 的內容，不解參考它指的節點 |
| P2 寫 next | relaxed | 由 P3 的 release 一起發布。必須是 **atomic**，見下 |
| P3 CAS 成功 | release | 發布 `value` 與 `next`，配對 C1 |
| P3 CAS 失敗 | relaxed | 理由同 P1 |
| C1 讀 head | acquire | 接下來要讀該節點的 `next` 與 `value` |
| C2 讀 next | relaxed | C1 已保證看得到發布時的值；過期的值會被 C3 擋下 |
| C3 CAS 失敗 | acquire | `old` 被更新成新的 head，下一圈要解參考它，角色等同 C1 |
| C3 CAS 成功 | relaxed 就足夠，程式寫 acquire | 見下方兩段 |

**`next` 為什麼要 atomic？** 執行緒甲讀完 head 後停住，乙把該節點 pop 走、放回池子、再 push 出去，會改寫 `next`；甲醒來讀 `next`，兩者同時發生。甲讀到的值會因 tag 不符而作廢，但若 `next` 是一般變數，這就是 data race，也就是 UB。我們把它改成一般變數實測，TSan 立刻指出 `push_idx` 寫入與 `pop_idx` 讀取互相衝突。

**C3 成功時為什麼 relaxed 就足夠？** `value` 的可見性在讀到 `old` 的那次 acquire 就建立了。那麼 pop 改寫 head 之後，**下一個** pop 讀到的是這次 relaxed CAS 寫的值，它還能和更早的 push 同步嗎？可以，靠的是 release sequence（[Ch 28](./28-memory-orders.md) 有專節）：push 的 release CAS 之後，任何執行緒的 RMW 都會延續這個序列。

```text
push(A) release ──► push(B) release ──► pop B (RMW) ──► 別人 acquire 讀到 A
      └────────────── release sequence 一路延續 ───────────────┘
```

這也代表一條隱藏規則：**發布之後，所有對 head 的修改都必須是 RMW**。如果有人加了 `clear()`，用普通的 `head.store(...)`，序列就斷了。

### 為什麼程式裡還是寫 acquire：工具的極限

把 C3 改成 `(relaxed, acquire)` 後，用 TSan 測同一份測試，每種組合各跑多次：

| 工具 | 結果 |
|---|---|
| gcc 11.4 TSan | 報 data race（某次跑出 12 則） |
| gcc 13 TSan（容器） | 0 則 |
| clang 18 TSan，加 `-mcx16`（容器） | 0 則 |
| clang 18 TSan，不加 `-mcx16`（容器） | 固定 2 則，位於 16-byte 版 |

前三列的差別來自 TSan 執行期的舊限制：它忽略 CAS **失敗**時的 memory order，一律套用成功的那個，於是失敗後的 acquire 不見了。LLVM 在 2021 年 5 月修正（D99434），gcc 11 附的版本還沒有。

第四列是另一種誤報：同步發生在沒有插樁的 `libatomic.so` 裡，TSan 看不見。這兩種都屬於 [Ch 19](./19-thread-sanitizer.md) 說的誤報類型。

我們選擇寫 `(acquire, acquire)`：x86 上機器碼相同，又能讓讀者的 gcc 11 保持乾淨。**但要分清楚「演算法需要」與「工具需要」**，並把理由寫在註解或文件裡。遇到 TSan 報告時，先假設它是對的，能完整論證才可以說是誤報。

### Linearization point

| 操作 | 生效點 |
|---|---|
| push 成功 | P3 對 `used` 成功的 CAS |
| pop 成功 | C3 對 `used` 成功的 CAS |
| pop 回報空 | 讀到 `kNil` 的那次 load（C1，或 C3 失敗時的重讀） |
| push 回報滿 | 讀到 `free_` 為 `kNil` 的那次 load |

最後一項有個細節：pop 先從 `used` 取下節點、搬走資料，才還給 `free_`。在這個空檔，stack 裡的筆數已經少於 `Cap`，push 仍可能回報滿。所以「滿」的意思是「此刻沒有空節點」，不是「剛好有 `Cap` 筆」。要用它當嚴格的有界 stack 時得知道這一點。

進度保證是 lock-free：CAS 失敗（撇開假失敗）代表別人成功了。它不是 wait-free，單一執行緒可能一直輸。

## 測試

池子只有 16 個節點，讓重用極度頻繁，這是最容易觸發 ABA 的條件：

```cpp
// test.cpp
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#include "pool_stack.hpp"
#include "tagged16.hpp"
#define CHECK(c) do { if (!(c)) { std::printf("FAIL 第 %d 行: %s\n", __LINE__, #c); std::exit(1); } } while (0)

// 4 個 producer 各放 n 個不同的值，4 個 consumer 搶著拿；每個值必須恰好出現一次
template <class Push, class Pop> void stress(int n, Push push, Pop pop) {
    constexpr int P = 4, C = 4;
    std::vector<std::atomic<int>> seen(P * n);
    std::atomic<int> got{0};
    std::vector<std::thread> ts;
    for (int p = 0; p < P; p++)
        ts.emplace_back([&, p] { for (int i = 0; i < n; i++) while (!push(p * n + i)) std::this_thread::yield(); });
    for (int c = 0; c < C; c++)
        ts.emplace_back([&] {
            while (got.load(std::memory_order_relaxed) < P * n) {
                if (auto v = pop()) { seen[*v].fetch_add(1, std::memory_order_relaxed); got.fetch_add(1, std::memory_order_relaxed); }
                else std::this_thread::yield();
            }
        });
    for (auto& t : ts) t.join();
    for (auto& s : seen) CHECK(s.load() == 1);
    CHECK(!pop());
}
int main(int argc, char** argv) {
    int n = argc > 1 ? std::atoi(argv[1]) : 50'000;
    auto ps = std::make_unique<PoolStack<std::string, 16>>();   // 池子很小：節點被瘋狂重用，最容易 ABA
    CHECK(!ps->try_pop());
    for (int i = 0; i < 16; i++) CHECK(ps->try_push(std::to_string(i)));
    CHECK(!ps->try_push("x"));
    for (int i = 15; i >= 0; i--) CHECK(*ps->try_pop() == std::to_string(i));
    stress(n, [&](int v) { return ps->try_push(std::to_string(v)); },
           [&]() -> std::optional<int> { auto s = ps->try_pop(); if (!s) return std::nullopt; return std::stoi(*s); });

    std::vector<Node> pool(16);
    TaggedStack used, unused;
    for (auto& nd : pool) unused.push(&nd);
    stress(n, [&](int v) { Node* nd = unused.pop(); if (!nd) return false; nd->value = v; used.push(nd); return true; },
           [&]() -> std::optional<int> { Node* nd = used.pop(); if (!nd) return std::nullopt; int v = nd->value; unused.push(nd); return v; });
    std::puts("全部通過");
}
```

```text
$ g++ -std=c++20 -Wall -Wextra -O2 -g -pthread test.cpp -latomic -o test && ./test 500000
全部通過
$ setarch -R ./test_tsan        # 連跑三次皆乾淨
全部通過
$ ./test_asan                   # -fsanitize=address,undefined
全部通過
```

## 為什麼 pop 不能直接 delete

上面兩種做法都有一個共同前提：**節點的記憶體永遠有效**。如果改用 `new` 配置、pop 後立刻 `delete` 呢？

```cpp
// naive_delete.cpp
#include <atomic>
#include <cstdio>
#include <optional>
#include <thread>
#include <vector>
template <class T> class NaiveStack {                // 錯誤版：pop 後立刻 delete
    struct Node { T value; Node* next; };
    std::atomic<Node*> head{nullptr};
public:
    void push(T v) {
        Node* n = new Node{std::move(v), head.load(std::memory_order_relaxed)};
        while (!head.compare_exchange_weak(n->next, n, std::memory_order_release, std::memory_order_relaxed)) {}
    }
    std::optional<T> pop() {
        Node* old = head.load(std::memory_order_acquire);
        while (old && !head.compare_exchange_weak(old, old->next, std::memory_order_acquire)) {}
        if (!old) return std::nullopt;
        std::optional<T> v(std::move(old->value));
        delete old;                                  // 別的執行緒可能正要讀 old->next
        return v;
    }
};
int main() {
    NaiveStack<int> s;
    std::vector<std::thread> ts;
    for (int t = 0; t < 4; t++)
        ts.emplace_back([&] { for (int i = 0; i < 200'000; i++) { s.push(i); s.pop(); } });
    for (auto& t : ts) t.join();
    std::puts("跑完了，沒有崩潰（這不代表正確）");
}
```

一般編譯跑三次，三次都當掉，訊息每次不同：

```text
free(): unaligned chunk detected in tcache 2
Aborted (core dumped)
```

```text
Segmentation fault (core dumped)
```

ASan 說出原因：

```text
ERROR: AddressSanitizer: heap-use-after-free on address 0x502000207298
READ of size 8 at 0x502000207298 thread T3
    #0 NaiveStack<int>::pop() naive_delete.cpp:16
0x502000207298 is located 8 bytes inside of 16-byte region
freed by thread T1 here:
    #1 NaiveStack<int>::pop() naive_delete.cpp:19
```

```text
T3: old = head (A)
                        T1: old = head (A)
                        T1: CAS 成功
                        T1: delete A
T3: 讀 A->next   ← A 已經還給 allocator
```

**版本號救不了這個問題。** 版本號讓 CAS 失敗，但 `old->next` 在 CAS **之前**就要讀。T3 還沒走到檢查那一步，就已經碰了被釋放的記憶體。

所以 lock-free 的 pop 實際上有兩個獨立的問題：

| 問題 | 症狀 | 版本號能解決？ | 節點永不釋放能解決？ |
|---|---|---|---|
| ABA | CAS 誤判成功，結構壞掉 | 能 | 不能（重用一樣會發生） |
| 回收 | 讀到已釋放的記憶體 | **不能** | 能 |

`PoolStack` 兩個都處理了：陣列不釋放，加上版本號。要真正把記憶體還給系統，得先知道「還有沒有人拿著這個指標」，這是 [Ch 39](./39-memory-reclamation.md) 的主題。

## 變體：一次整串拿走

如果 consumer 不需要一筆一筆拿，有一個乾淨得多的設計：

```cpp
// pop_all.cpp
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <thread>
#include <utility>
#include <vector>
struct Node { int value; Node* next; };
std::atomic<Node*> head{nullptr};
void push(int v) {
    Node* n = new Node{v, head.load(std::memory_order_relaxed)};
    while (!head.compare_exchange_weak(n->next, n, std::memory_order_release, std::memory_order_relaxed)) {}
}
int main() {
    constexpr int P = 4, N = 200'000;
    std::vector<std::thread> ts;
    for (int p = 0; p < P; p++) ts.emplace_back([p] { for (int i = 0; i < N; i++) push(p * N + i); });
    std::vector<int> all;
    long batches = 0;
    while (all.size() < std::size_t(P * N)) {
        Node* n = head.exchange(nullptr, std::memory_order_acquire);   // 一次整串拿走
        if (n) batches++;
        while (n) { all.push_back(n->value); delete std::exchange(n, n->next); }   // 已是我獨有，可以放心 delete
    }
    for (auto& t : ts) t.join();
    std::sort(all.begin(), all.end());
    bool ok = true;
    for (int i = 0; i < P * N; i++) ok &= all[i] == i;
    std::printf("收到 %zu 筆，分 %ld 批，%s\n", all.size(), batches, ok ? "不遺失不重複" : "有錯");
}
```

```text
收到 800000 筆，分 6973 批，不遺失不重複
```

`exchange` 不比較舊值，自然沒有 ABA。整串一次到手後，沒有其他執行緒能再碰到這些節點（push 不會解參考舊的 head），所以可以立刻 `delete`。TSan 與 ASan 都通過。這種 MPSC 形式常用在「很多執行緒丟工作給一個執行緒」。注意拿到的順序是反的，需要 FIFO 就先反轉整串。批數每次執行差很多，要看排程。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| mutex + `std::vector` | 容易正確，記憶體連續 | blocking | 預設選擇 |
| 索引 + tag + 池子 | 到處都是 64-bit CAS，無回收問題 | 容量固定，記憶體不歸還 | free list、固定上限的物件池 |
| 指標 + 16-byte CAS | 64-bit 版本號，實務上不會繞回 | 依賴平台與 libatomic；節點仍不可釋放 | x86-64 專用元件 |
| push + 整串拿走 | 沒有 ABA，可立刻釋放 | 不能逐筆 pop，順序反轉 | MPSC 信箱 |
| hazard pointer / epoch | 可動態配置，也擋住 ABA | 實作複雜，讀取有成本 | [Ch 39](./39-memory-reclamation.md) |

還有一種省空間的做法是把版本號塞進指標高 16 位元。它依賴「使用者空間位址只用 47 位元」，在開啟 5-level paging 或指標標記功能時可能不成立，而且 16 位元版本號 65536 次就繞回，本課不採用。

擴展性方面，所有操作都搶同一個 `head`，加執行緒不會變快。常見的改良是 elimination：同時發生的 push 與 pop 直接互相交換，不經過 `head`。

## 踩雷集錦

1. **「CAS 成功代表沒有人動過」**：它只代表**值相同**。
2. **「加了版本號就能 delete」**：版本號擋不住 CAS 之前的解參考。
3. **「ASan 跑過沒事，所以沒有 ABA」**：ASan 的隔離區讓位址不易重用，反而掩蓋 ABA。兩種設定都要測，還要用很小的池子。
4. **把 `next` 宣告成一般變數**：節點會重用時就是 data race，即使讀到的值最後會被丟掉。
5. **在 push 迴圈裡忘了更新 `n->next`**：CAS 失敗後 `old` 已經改變，必須重新寫入 `next`，否則會把中間插入的節點全部弄丟。

## 進階：再往深一層

- **LL/SC 天生不受 ABA 影響**：ARM 的 `ldxr`/`stxr` 監看的是「這條 line 有沒有被寫過」，不是值。但 C++ 只提供 CAS 介面，用 LL/SC 模擬出來的 CAS 一樣有 ABA。
- **ABA 不是 lock-free 專屬**：「檢查檔案屬性後再開啟」時檔案被換掉，或用 PID 找行程時 PID 被重用，都是同一種錯誤：拿**名字**當成**身分**。
- **ABA 與漏洞**：allocator 的 free list 若發生 ABA，同一塊記憶體會交給兩個使用者，效果等同 double free。相關的資安觀點見 [Ch 43](./43-concurrency-vulnerabilities.md)。

## 動手練習

1. 把 `tagged16.hpp` 中 pop 的 `old.tag + 1` 改成 `old.tag`，只剩 push 會加一。先推理 `tagged_aba.cpp` 的劇本還擋不擋得住，再執行。接著論證：只在 push 加一是否足以擋住所有 ABA？只在 pop 加一呢？（提示：head 要回到 A，中間至少得發生哪些操作？）
2. 把 `PoolStack` 的 `tag` 縮成 1 位元，用 `test.cpp` 壓測。我們試了三次，三次都在幾秒內失敗；你的失敗方式可能不同。
3. 替 `aba.cpp` 加上第四個節點 D，讓 T2 在拿走 B 之後改寫 B 的 `next`，觀察 stack 會不會變成環。
4. 用 [Ch 35](./35-progress-linearizability.md) 的檢查器，換上 stack 規格，檢查 `PoolStack` 的歷史。

## 本章重點整理

- Treiber stack 的所有修改都集中在 head 的一次 CAS；push 用 release 發布，pop 用 acquire 取得。
- ABA 是「值相同卻不是原來的情況」，用版本號一起 CAS 來解決。
- 記憶體回收是另一個獨立問題：`old->next` 的讀取發生在 CAS 檢查之前。
- 工具有版本差異：gcc 11 的 TSan 會誤報「失敗順序比成功強」的 CAS。

## 自我檢核

- [ ] 合上書，能否畫出 ABA 的四步劇本，並指出哪個值過期了？
- [ ] 能否說明 pop 成功的 CAS 為什麼理論上可以 relaxed，以及誰會破壞這個論證？
- [ ] 面試官問「用 double-width CAS 就能安全 delete 嗎？」你怎麼回答？
- [ ] 你的系統裡有沒有「用 ID 判斷是同一個東西」的地方？ID 會重用嗎？

## 延伸閱讀

### 論文

- **[Systems Programming: Coping with Parallelism](https://dominoweb.draco.res.ibm.com/reports/rj5118.pdf)** — R. Kent Treiber，IBM Research Report RJ 5118（1986）
  - **核心貢獻**：Treiber stack 的原始出處，以 IBM 大型主機的組合語言寫成。
  - **讀哪裡**：free list 的討論；掃描品質不佳，當歷史資料看即可。
- **[Hazard Pointers: Safe Memory Reclamation for Lock-Free Objects](https://www.cs.otago.ac.nz/cosc440/readings/hazard-pointers.pdf)** — Maged M. Michael，IEEE TPDS（2004）
  - **讀哪裡**：先讀引言中關於 ABA 與回收的說明，其餘留到 Ch 39。
  - **和本章的關聯**：把本章最後的兩個問題放在同一個框架下解決。

### 問題追蹤與標準

- **[tsan: support compare_exchange failure ordering](https://github.com/google/sanitizers/issues/970)** — google/sanitizers #970
  - **能學到什麼**：gcc 11 誤報的來龍去脈與修正時間。前提是理解 CAS 的兩個 memory order 參數。
- **[GCC interpretation of C11 atomics (DR 459)](https://gcc.gnu.org/legacy-ml/gcc/2018-02/msg00180.html)** — GCC 郵件論壇（2018）
  - **讀哪裡**：這封信本身；它說明 16-byte load 為何得用 read-modify-write，以及與唯讀記憶體的衝突。
- **[C++ 工作草案 [intro.races]](https://eel.is/c++draft/intro.races)**
  - **讀哪裡**：release sequence 的定義與 happens-before 的定義。

stack 只有一個熱點，一次 CAS 就能完成。queue 有頭有尾，一次 CAS 改不了兩個指標，下一章看 Michael 與 Scott 怎麼讓執行緒互相幫忙收尾。

→ [Ch 38 Michael–Scott queue](./38-michael-scott-queue.md)
