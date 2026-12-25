# Ch 35 — Lock-free、wait-free 與 linearizability

> **目標**：能精確說出 blocking、obstruction-free、lock-free、wait-free 各保證了什麼，能用 linearizability 定義「並行資料結構是正確的」，並寫出一個會自動判斷歷史合不合法的檢查器。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G（8 核 16 緒）。編譯旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。TSan 的執行方式見 [Ch 0](./00-environment-setup.md)。

## 為什麼需要這個？

Part 5 的鎖都有同一個弱點：拿著鎖的執行緒如果被 OS 換下 CPU，其他人只能等。在一般程式裡這只是慢一點；在 signal handler、即時系統，或「執行緒可能永遠不再執行」的場合，就會變成 deadlock 或錯過期限。

於是有人問：能不能設計一種資料結構，不管誰停在哪裡，其他人都能繼續？答案是可以，但馬上冒出兩個更麻煩的問題：

1. 「都能繼續」到底是多強的保證？每一個人都能，還是至少一個人能？
2. 沒有鎖把操作排成一列，兩個 `push` 真的同時發生時，「正確」是什麼意思？

第一個問題的答案是**進度保證（progress guarantee）**，第二個是 **linearizability（可線性化）**。它們互相獨立：一個結構可以永不卡住卻給錯答案，也可以永遠答對但會卡住。這一章把兩件事定義清楚，後面四章每寫一個結構都會用這兩把尺去量。

## 先建立直覺

想像一間共用廚房，幾位廚師要在同一本帳本上記錄：

```text
blocking          拿著帳本的人睡著了，全部人等他
obstruction-free  單獨使用時一定寫得完；兩人同時來可能一直互相撕掉對方那頁
lock-free         總有某個人寫得完；但運氣差的那位可能一直被搶先
wait-free         每個人都在有限步內寫完，不管別人在做什麼
```

往下一層就更強。這個比喻只談「會不會完成」，**不談**「多快完成」，這正是最常見的誤解來源。

## 進度保證的精確定義

以下的「步」指執行緒自己執行的指令。定義的關鍵是：**排程器可以任意惡意**，隨時把任何執行緒停住任意久。

| 等級 | 定義 | 誰可能餓死 |
|---|---|---|
| **blocking** | 某個執行緒停在特定位置，會讓其他執行緒無法完成操作 | 所有人 |
| **obstruction-free** | 任何執行緒從任何狀態開始，只要接下來**獨自執行**夠多步，就能完成 | 所有人（互相干擾時） |
| **lock-free** | 只要有執行緒持續在執行步驟，系統整體就會在有限步內完成**某一個**操作 | 個別執行緒 |
| **wait-free** | **每個**執行緒都在自己的有限步內完成操作 | 沒有人 |

wait-free ⊂ lock-free ⊂ obstruction-free，三者合稱 non-blocking。C++ 標準在 [intro.progress] 用文字描述了 lock-free 執行的要求，但 `is_lock_free()` 回報的只是**單一 atomic 操作**有沒有用鎖實作（見 [Ch 26](./26-atomics-cas.md)）。用 lock-free 的零件組出來的演算法**不一定**是 lock-free：spinlock 就是用 lock-free 的 `exchange` 做的，它卻是 blocking。

判斷時別看程式碼裡有沒有 `mutex` 這個字，改問這句話：

> **把任一執行緒永遠停在任一行，其他人還做得完嗎？**

### 實驗一：把一個執行緒停在最糟的位置

```cpp
// stall.cpp
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;

std::mutex m;
long locked_value = 0;
std::atomic<long> cas_value{0};

// 回呼 pause() 模擬「執行緒在最糟的位置被 OS 換下 CPU」
template <class Pause> void add_blocking(Pause pause) {
    std::lock_guard g(m);
    long v = locked_value;
    pause();                       // 拿著鎖睡著
    locked_value = v + 1;
}
template <class Pause> void add_lockfree(Pause pause) {
    long v = cas_value.load(std::memory_order_relaxed);
    pause();                       // 讀完舊值、CAS 之前睡著
    while (!cas_value.compare_exchange_weak(v, v + 1, std::memory_order_relaxed)) {}
}

template <class Add> void run(const char* name, Add add) {
    std::atomic<bool> stop{false};
    std::vector<long> ops(3), worst_us(3);
    std::vector<std::thread> workers;
    for (int i = 0; i < 3; i++)
        workers.emplace_back([&, i] {
            while (!stop.load(std::memory_order_relaxed)) {
                auto t0 = Clock::now();
                add([] {});
                long us = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - t0).count();
                worst_us[i] = std::max(worst_us[i], us);
                ops[i]++;
            }
        });
    std::this_thread::sleep_for(50ms);
    add([] { std::this_thread::sleep_for(300ms); });   // 倒楣的那個執行緒
    stop = true;
    for (auto& t : workers) t.join();
    std::printf("%-10s 3 個 worker 完成 %ld 次，單次最久等了 %ld us\n", name,
                ops[0] + ops[1] + ops[2], *std::max_element(worst_us.begin(), worst_us.end()));
}

int main() {
    run("mutex", [](auto p) { add_blocking(p); });
    run("CAS loop", [](auto p) { add_lockfree(p); });
}
```

```text
mutex      3 個 worker 完成 1030261 次，單次最久等了 300307 us
CAS loop   3 個 worker 完成 8438136 次，單次最久等了 4876 us
```

mutex 版的三個 worker 陪著睡了整整 300 ms。CAS 版沒有人陪睡；那個倒楣的執行緒醒來後，CAS 發現舊值過期而失敗，重試一次就好。CAS 版仍有 4.9 ms 的最長等待，那是當時機器很忙，worker 自己被 OS 換下 CPU：lock-free 不能阻止你自己被換下，只保證**別人被換下不會拖累你**。你的數字會不同。

### 實驗二：obstruction-free 但不是 lock-free

這一級少見，但看過才會明白 lock-free 多給了什麼。下面模擬兩筆交易，各自要同時占有 A 與 B；遇到對手占著，就把對手 abort。為了讓結果必現，用單執行緒模擬，由我們扮演惡意排程器：

```cpp
// obstruction.cpp
#include <cstdio>
#include <string>
// 單執行緒模擬：由我們決定下一步輪到誰，所以結果完全可重現。
// 每筆交易要同時擁有 A、B 兩個物件才能 commit；遇到別人占著，就把對方 abort 掉。
enum Status { ACTIVE, ABORTED, COMMITTED };
struct Tx { Status status = ACTIVE; int pc = 0; int restarts = 0; int first, second; };

Tx tx[2] = {{ACTIVE, 0, 0, 0, 1}, {ACTIVE, 0, 0, 1, 0}};   // T0: A 再 B；T1: B 再 A
int owner[2] = {-1, -1};

void open_object(int me, int obj) {
    int o = owner[obj];
    if (o != -1 && o != me && tx[o].status == ACTIVE) tx[o].status = ABORTED;  // 踢掉對手
    owner[obj] = me;
}
void step(int me) {                 // 執行一步；真實系統中每一步都是一個 atomic 操作
    Tx& t = tx[me];
    if (t.status == COMMITTED) return;
    if (t.pc == 0) { t.status = ACTIVE; open_object(me, t.first); t.pc = 1; }
    else if (t.pc == 1) { open_object(me, t.second); t.pc = 2; }
    else if (t.status == ACTIVE) t.status = COMMITTED;       // 對應 CAS(status, ACTIVE, COMMITTED)
    else { t.pc = 0; t.restarts++; }                          // CAS 失敗：被踢了，重來
}
void reset() {
    tx[0] = {ACTIVE, 0, 0, 0, 1}; tx[1] = {ACTIVE, 0, 0, 1, 0};
    owner[0] = owner[1] = -1;
}
int main() {
    reset();
    for (int i = 0; i < 3; i++) step(0);
    std::printf("T0 獨自執行 3 步：%s\n", tx[0].status == COMMITTED ? "committed" : "未完成");

    reset();
    step(0); step(0);               // T0 走到 commit 前一步
    long steps = 2;
    int who = 1;
    while (steps < 1'000'000 && tx[0].status != COMMITTED && tx[1].status != COMMITTED) {
        // 惡意排程：讓一方剛好走到 commit 前一步，再換另一方
        do { step(who); steps++; } while (tx[who].pc != 2);
        who ^= 1;
    }
    std::printf("惡意交錯 %ld 步：commit 數 = %d，重來次數 T0=%d T1=%d\n", steps,
                (tx[0].status == COMMITTED) + (tx[1].status == COMMITTED), tx[0].restarts, tx[1].restarts);
}
```

```text
T0 獨自執行 3 步：committed
惡意交錯 1000000 步：commit 數 = 0，重來次數 T0=166666 T1=166666
```

獨自執行時 3 步就做完，符合 obstruction-free。但排程器只要每次都在 commit 前一步換人，兩邊就永遠互踢：這是 [Ch 11](./11-deadlock-liveness.md) 的 livelock。CAS 迴圈不會這樣，因為**一個 CAS 失敗，表示別人的 CAS 成功了**，失敗本身就是有人前進的證據。這句話是證明 lock-free 時最常用的論證。（`compare_exchange_weak` 的假失敗是例外；實務上假設硬體不會無限次假失敗。）

實務上 obstruction-free 會搭配 contention manager（例如隨機退避），讓惡意交錯難以持續。

## Lock-free 不等於比較快

```cpp
// counter_ops.cpp
std::mutex m;
alignas(64) long plain = 0;
alignas(64) std::atomic<long> a{0};

void by_mutex() { std::lock_guard g(m); ++plain; }
void by_cas() {
    long v = a.load(std::memory_order_relaxed);
    while (!a.compare_exchange_weak(v, v + 1, std::memory_order_relaxed)) {}
}
void by_faa() { a.fetch_add(1, std::memory_order_relaxed); }
```

測試架構是：N 個執行緒用 `std::barrier` 同時起跑，各做 400,000 次，重複 7 次取中位數，時間除以總次數：

```text
threads       mutex   CAS loop  fetch_add   (ns/op，全體合計)
1              12.5        3.1        2.4
2              23.8        6.5        5.7
4              19.6       11.7        9.2
8              25.6       10.2        7.0
16             27.0       19.2        9.5
```

這裡 lock-free 比較快，但看清楚快的原因與界線：

- **沒有一欄隨執行緒數變快**。所有人搶同一條 cache line，瓶頸是 [Ch 24](./24-cache-coherence.md) 的 line 轉移，拿掉鎖並不會讓它消失。
- 臨界區只有一個加法。工作越多，一次 CAS 失敗要丟掉的白工越多；mutex 則會讓輸家去睡，不燒 CPU。
- [Ch 38](./38-michael-scott-queue.md) 會看到反例：同一台機器上，lock-free queue 在多執行緒時輸給一把 mutex。

（量測時機器上還有其他工作在跑，數字會浮動，請看趨勢，不要看小數點。）

選 lock-free 的正當理由是**進度保證**：不怕持鎖者被停住、可以在 signal handler 使用、沒有 priority inversion。效能要另外量。

順帶用這三個函式練習分類：`by_mutex` 是 blocking；`by_cas` 是 lock-free 但不是 wait-free，因為單一執行緒可能一直輸；`by_faa` 在 x86 是一道 `lock` 指令，通常視為 wait-free。但 `fetch_add` 在只有 LL/SC 的 ARM 上會編成重試迴圈，**同一行 C++ 的進度保證可能因硬體而不同**。

## Linearizability：什麼叫做正確

循序程式的 queue 有明確規格：先進先出。並行時，兩個操作的執行區間可以重疊，誰先誰後不再有唯一答案。Herlihy 與 Wing 在 1990 年提出的定義是：

> 每個操作看起來都在「呼叫」與「返回」之間的某個**瞬間**生效；依這些瞬間排出來的循序執行，符合循序規格。

那個瞬間叫 **linearization point（線性化點）**。後面每一章都會替每個操作指出它是哪一行。

```text
時間 ───────────────────────────────────────►
T0   ├──── enq(1) ────●┤     ├● deq()=2 ┤
T1      ├●─ enq(2) ─┤              ├● deq()=1 ┤
         ↑            ↑
         2 先生效     1 後生效   → 排成 enq(2), enq(1), deq=2, deq=1，符合 FIFO
```

兩條規則決定可以怎麼排：

1. A 在 B 被呼叫**之前**就返回了，A 必須排在 B 前面（real-time order）。
2. 區間重疊的操作可以任選順序，只要最後符合規格。

### 和 sequential consistency 差在哪？

Sequential consistency（SC）也要求存在一個符合規格的全體排列，但只要求維持**每個執行緒自己的**順序，不管跨執行緒的真實時間。

| | 維持同一執行緒的順序 | 維持跨執行緒的真實時間 | 可組合 |
|---|---|---|---|
| SC | 是 | **否** | **否** |
| linearizable | 是 | 是 | 是 |

「可組合」（論文稱 locality）的意思是：每個物件各自 linearizable，則整個系統也 linearizable。SC 沒有這個性質，待會就用檢查器抓出反例。這是資料結構界選 linearizability 當標準的主要理由：你可以分開驗證 queue 和 stack，再放心地一起用。

## 底層機制：寫一個歷史檢查器

「有沒有合法的排列」可以直接搜尋。做法是 Wing 與 Gong 的回溯法，加上 Lowe 建議的記憶化：

```text
已選集合 = {}，狀態 = 空 queue
重複：
  挑一個還沒選的 op，條件是「沒有其他未選的 op 必須排在它前面」
  套用到循序規格；回傳值不符 → 換一個
  全部選完 → 找到合法排列；無路可走 → 回溯
  (已選集合, 狀態) 走過且失敗 → 直接跳過
```

```cpp
// lincheck.hpp
#pragma once
#include <cstdint>
#include <cstdio>
#include <deque>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

constexpr int EMPTY = -1;                    // deq 回傳「空的」
struct Op {
    int thread;
    int obj;                                 // 哪一個 queue
    enum Kind { Enq, Deq } kind;
    int value;                               // Enq 的參數，或 Deq 的回傳值
    std::uint64_t inv, res;                  // 呼叫與返回的時間戳
};

// 循序規格：一般的 FIFO queue。套用 op，若回傳值不符規格就回 false
using State = std::map<int, std::deque<int>>;
inline bool apply(State& s, const Op& op) {
    auto& q = s[op.obj];
    if (op.kind == Op::Enq) { q.push_back(op.value); return true; }
    if (q.empty()) return op.value == EMPTY;
    if (q.front() != op.value) return false;
    q.pop_front();
    return true;
}

enum class Mode { Linearizable, SequentiallyConsistent };

class Checker {
    const std::vector<Op>& ops;
    Mode mode;
    std::set<std::pair<std::uint64_t, State>> visited;   // 走過且失敗的 (已選集合, 狀態)
    std::vector<int> order;

    bool must_precede(const Op& a, const Op& b) const {
        if (mode == Mode::SequentiallyConsistent && a.thread != b.thread) return false;
        return a.res < b.inv;                // a 返回之後 b 才被呼叫
    }
    bool dfs(std::uint64_t done, const State& s) {
        if (order.size() == ops.size()) return true;
        if (!visited.emplace(done, s).second) return false;
        for (std::size_t i = 0; i < ops.size(); i++) {
            if (done >> i & 1) continue;
            bool minimal = true;             // 沒有任何「還沒排」的 op 必須在它之前
            for (std::size_t j = 0; j < ops.size() && minimal; j++)
                if (j != i && !(done >> j & 1) && must_precede(ops[j], ops[i])) minimal = false;
            if (!minimal) continue;
            State next = s;
            if (!apply(next, ops[i])) continue;
            order.push_back(int(i));
            if (dfs(done | 1ull << i, next)) return true;
            order.pop_back();
        }
        return false;
    }
public:
    Checker(const std::vector<Op>& o, Mode m) : ops(o), mode(m) {}   // 最多 64 個 op（bitmask）
    std::optional<std::vector<int>> run() {
        if (dfs(0, {})) return order;
        return std::nullopt;
    }
};

inline std::string show(const Op& o) {
    std::string s = "T" + std::to_string(o.thread) + (o.obj ? " q" : " p");
    if (o.kind == Op::Enq) return s + ".enq(" + std::to_string(o.value) + ")";
    return s + ".deq()=" + (o.value == EMPTY ? "EMPTY" : std::to_string(o.value));
}
inline void report(const char* name, const std::vector<Op>& h) {
    std::printf("%s\n", name);
    for (Mode m : {Mode::SequentiallyConsistent, Mode::Linearizable}) {
        auto r = Checker(h, m).run();
        std::printf("  %-24s %s", m == Mode::Linearizable ? "linearizable?" : "sequentially consistent?", r ? "是：" : "否");
        if (r) for (int i : *r) std::printf(" [%s]", show(h[i]).c_str());
        std::printf("\n");
    }
}
```

兩種模式的差別只有 `must_precede` 的一行：SC 模式忽略不同執行緒之間的先後。這正是定義上的差別。判斷單一歷史是 NP-complete，所以歷史要短；這裡用 64-bit 遮罩記錄已選集合，上限是 64 個操作。

### 餵它三段手寫歷史

```cpp
// known.cpp
#include "lincheck.hpp"
int main() {
    using enum Op::Kind;
    // 欄位：thread, queue(0=p, 1=q), 操作, 值, 呼叫時間, 返回時間
    report("H1：兩個 enq 重疊，順序可以互換",
           {{0, 0, Enq, 1, 1, 4}, {1, 0, Enq, 2, 2, 3}, {0, 0, Deq, 2, 5, 6}, {1, 0, Deq, 1, 7, 8}});
    report("H2：enq 早就返回了，後來的 deq 卻說是空的",
           {{0, 0, Enq, 1, 1, 2}, {1, 0, Deq, EMPTY, 3, 4}});
    std::vector<Op> h3 = {
        {0, 0, Enq, 1, 1, 2},  {1, 1, Enq, 2, 3, 4},      // T0: p.enq(1)   T1: q.enq(2)
        {0, 1, Enq, 1, 5, 6},  {1, 0, Enq, 2, 7, 8},      // T0: q.enq(1)   T1: p.enq(2)
        {0, 0, Deq, 2, 9, 10}, {1, 1, Deq, 1, 11, 12}};   // T0: p.deq()=2  T1: q.deq()=1
    std::vector<Op> only_p, only_q;
    for (auto& o : h3) (o.obj ? only_q : only_p).push_back(o);
    report("H3 只看 p", only_p);
    report("H3 只看 q", only_q);
    report("H3 兩個 queue 一起看", h3);
}
```

```text
H1：兩個 enq 重疊，順序可以互換
  sequentially consistent? 是： [T0 p.enq(1)] [T1 p.enq(2)] [T1 p.deq()=1] [T0 p.deq()=2]
  linearizable?            是： [T1 p.enq(2)] [T0 p.enq(1)] [T0 p.deq()=2] [T1 p.deq()=1]
H2：enq 早就返回了，後來的 deq 卻說是空的
  sequentially consistent? 是： [T1 p.deq()=EMPTY] [T0 p.enq(1)]
  linearizable?            否
H3 只看 p
  sequentially consistent? 是： [T1 p.enq(2)] [T0 p.enq(1)] [T0 p.deq()=2]
  linearizable?            否
H3 只看 q
  sequentially consistent? 是： [T0 q.enq(1)] [T1 q.enq(2)] [T1 q.deq()=1]
  linearizable?            否
H3 兩個 queue 一起看
  sequentially consistent? 否
  linearizable?            否
```

- **H2** 是兩者差異的最小例子。SC 允許把 `deq` 搬到 `enq` 前面，即使牆上時鐘說 `enq` 早就結束了。
- **H3** 是 SC 不可組合的證據：單看 p、單看 q 都是 SC，合起來卻找不到任何排列。

### 接上真的程式

手寫歷史只能驗證檢查器。接下來讓三個執行緒真的操作 queue，每個操作前後各蓋一個時間戳，每輪結束就檢查：

```cpp
// live.cpp
#include <atomic>
#include <barrier>
#include <mutex>
#include <thread>
#include "lincheck.hpp"

struct GoodQueue {
    std::mutex m; std::deque<int> q;
    void enq(int v) { std::lock_guard g(m); q.push_back(v); }
    int deq() {
        std::lock_guard g(m);
        if (q.empty()) return EMPTY;
        int v = q.front(); q.pop_front(); return v;
    }
};
struct SplitQueue : GoodQueue {              // 每次存取都有鎖，但 front 與 pop 分成兩段
    int deq() {
        int v;
        { std::lock_guard g(m); if (q.empty()) return EMPTY; v = q.front(); }
        { std::lock_guard g(m); if (!q.empty()) q.pop_front(); }
        return v;
    }
};

template <class Q> void hunt(const char* name, int rounds) {
    constexpr int T = 3, N = 4;              // 3 個執行緒各 4 個 op：歷史夠短，搜尋才快
    std::vector<Op> h(T * N);
    std::atomic<std::uint64_t> clock{0};
    std::optional<Q> q;
    std::atomic<bool> stop{false};
    int bad_round = -1, round = 0;
    auto finish = [&]() noexcept {           // 每輪結束，由 barrier 保證只有一個執行緒執行
        if (round > 0 && !Checker(h, Mode::Linearizable).run()) { bad_round = round; stop = true; return; }
        if (round++ == rounds) { stop = true; return; }
        q.emplace(); clock = 0;
    };
    std::barrier sync(T, finish);
    std::vector<std::thread> ts;
    for (int t = 0; t < T; t++)
        ts.emplace_back([&, t] {
            for (;;) {
                sync.arrive_and_wait();
                if (stop) return;
                for (int k = 0; k < N; k++) {
                    Op& o = h[t * N + k];
                    o = {t, 0, k % 2 ? Op::Deq : Op::Enq, t * 10 + k, 0, 0};
                    o.inv = clock.fetch_add(1);              // 呼叫前蓋章
                    if (o.kind == Op::Enq) q->enq(o.value); else o.value = q->deq();
                    o.res = clock.fetch_add(1);              // 返回後蓋章
                }
            }
        });
    for (auto& t : ts) t.join();
    if (bad_round < 0) { std::printf("%s：%d 輪都找得到合法排列\n", name, rounds); return; }
    std::printf("%s：第 %d 輪的歷史不是 linearizable\n", name, bad_round);
    for (auto& o : h) std::printf("  [%2llu,%2llu] %s\n", (unsigned long long)o.inv, (unsigned long long)o.res, show(o).c_str());
}
int main() {
    hunt<GoodQueue>("GoodQueue", 100'000);
    hunt<SplitQueue>("SplitQueue", 100'000);
}
```

```text
GoodQueue：100000 輪都找得到合法排列
SplitQueue：第 3459 輪的歷史不是 linearizable
  [ 2, 4] T0 p.enq(0)
  [ 5,11] T0 p.deq()=20
  [12,13] T0 p.enq(2)
  [14,15] T0 p.deq()=2
  [16,17] T1 p.enq(10)
  [18,19] T1 p.deq()=10
  [20,21] T1 p.enq(12)
  [22,23] T1 p.deq()=12
  [ 0, 1] T2 p.enq(20)
  [ 3, 6] T2 p.deq()=20
  [ 7, 8] T2 p.enq(22)
  [ 9,10] T2 p.deq()=22
```

值 20 被 T0 與 T2 各拿走一次，而 0 憑空消失。`SplitQueue` 的每次存取都有上鎖，所以**沒有 data race，TSan 對它無話可說**（用 `-fsanitize=thread` 編譯後以 `setarch -R` 執行，沒有任何警告）。這是 [Ch 12](./12-invariants.md) 講過的「每一步都有鎖，整體仍然錯」，現在有工具能自動抓了。你跑出來的輪次會不同。

## 檢查器與 memory model 的界線

這裡有個誠實的漏洞必須說清楚。Linearizability 談「真實時間」，C++ 標準的 memory model 卻沒有這個概念，它只有 happens-before（[Ch 27](./27-memory-model.md)）。

後果是：用 release store 發布資料的 `push` 在 x86 上返回時，寫入可能還躺在 store buffer（[Ch 25](./25-store-buffer-reordering.md)）。照牆上時鐘，別的核心此刻來 `pop` 會看到空的，也就是 H2。[Ch 36](./36-spsc-ring-buffer.md) 會真的把它跑出來。所以說「release/acquire 的結構是 linearizable」時，精確的意思通常是：**把「返回早於呼叫」解讀成 happens-before 時成立**。後面各章標的 linearization point 都採這個解讀，需要更強保證時會特別說明。

我們的檢查器還會**掩蓋**這件事：蓋時間戳用的 `fetch_add` 在 x86 是 `lock` 指令，會順便清空 store buffer。它適合抓演算法邏輯錯誤，不適合抓 memory order 錯誤；後者要靠 TSan、herd7（[Ch 30](./30-litmus-herd7.md)）與推理。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 一把 mutex | 容易論證，自動 linearizable，輸家會睡 | 持鎖者停住就全停 | 預設選擇 |
| obstruction-free | 設計限制最少 | 需要退避策略才實用 | 軟體交易記憶體的研究與實作 |
| lock-free | 不怕任何人停住 | 個別執行緒可能餓死；記憶體回收困難（[Ch 39](./39-memory-reclamation.md)） | 需要整體前進、低延遲抖動 |
| wait-free | 每人都有步數上限 | 通常較複雜，常見路徑可能較慢 | 硬即時，或像 SPSC 這種天生容易的情況 |

正確性條件也有取捨。放寬 linearizability（例如允許順序稍微錯開）能換到擴展性，[Ch 41](./41-scalable-design.md) 會談；代價是使用者得理解更弱的規格。

## 踩雷集錦

1. **「程式裡沒有 mutex，所以是 lock-free」**：用 atomic 旗標自旋等待別人，仍是 blocking。用「把任一執行緒永遠停住」來檢查。[練習 E](./practice-e-mpmc-queue.md) 有一個知名的例子。
2. **「lock-free 就不會餓死」**：它只保證有某個人前進。要每個人都前進，得是 wait-free。
3. **「lock-free 一定比較快」**：競爭的 cache line 還在。量過再說。
4. **「TSan 沒報，所以資料結構正確」**：TSan 找 data race；`SplitQueue` 沒有 data race，卻重複交付。兩種檢查都要做。
5. **「跑完壓力測試就是 linearizable」**：檢查器只能證明某段歷史**不合法**。沒抓到，只代表這些交錯沒問題；要窮舉請用 [Ch 23](./23-model-checking.md) 的方法。

## 進階：再往深一層

- **Linearization point 不一定在自己的程式碼裡**。有些演算法的操作由別的執行緒「幫忙」完成，生效的那一刻是別人執行的 CAS。也有的要等未來發生的事才能確定是哪一點，Herlihy–Wing 論文第 4 節的 queue 就是這樣，這種證明困難得多。
- **Consensus number**：Herlihy 證明只用 atomic 讀寫，做不出兩個執行緒的 wait-free 共識；CAS 則能支援任意多個執行緒。這是硬體必須提供 CAS 或 LL/SC 的理論理由。
- **Strict serializability** 是資料庫的對應概念：把「一個操作」換成「一筆交易」，並維持真實時間。Jepsen 之類的分散式測試也用同樣的歷史檢查想法。

## 動手練習

1. 在 `known.cpp` 加一段歷史：兩個 `deq` 重疊，都回傳同一個值。預測兩種模式的結果，再執行。
2. 把 `apply` 換成 stack 的規格（後進先出），用 `live.cpp` 的架構測一個用 mutex 保護的 `std::vector`。
3. 把 `SplitQueue::deq` 的兩段鎖合併，確認十萬輪都通過。接著只把 `enq` 的鎖拿掉，看 TSan 與檢查器誰先抓到。
4. 分類：`std::atomic<long>::fetch_add`、`pthread_mutex_trylock` 失敗就返回、「自旋等旗標變成 1」。逐一說明停住誰會影響誰。

## 本章重點整理

- 進度保證問「會不會完成」，linearizability 問「答案對不對」，兩者獨立。
- Lock-free 保證整體前進，wait-free 保證人人前進；兩者都不承諾速度。
- Linearizable 等於「在呼叫與返回之間的某一瞬間生效」，而且可以組合；SC 不管真實時間，也不能組合。
- 歷史檢查器能抓到 TSan 看不見的邏輯錯誤，但看不見 memory order 錯誤，兩者互補。

## 自我檢核

- [ ] 不看表格，能否用「停住一個執行緒」分別說明四種等級？
- [ ] 能否解釋為什麼 CAS 失敗可以當成 lock-free 的證據，而交易互相 abort 不行？
- [ ] 能否畫出一段 SC 但不 linearizable 的歷史，並說出不合法的理由？
- [ ] 同事說「我們改成 lock-free，效能會提升」，你會問哪三個問題？

## 延伸閱讀

### 論文

- **[Linearizability: A Correctness Condition for Concurrent Objects](https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf)** — Herlihy、Wing，ACM TOPLAS（1990）
  - **核心貢獻**：提出 linearizability，並證明它具有 locality。
  - **讀哪裡**：第 1、2 節的 queue 例子與定義，3.1 節 Locality，3.3 節與其他條件的比較；附錄的證明可以跳過。
  - **和本章的關聯**：H1 到 H3 的觀念都出自這裡。
- **[Testing for Linearizability](https://www.cs.ox.ac.uk/people/gavin.lowe/LinearizabiltyTesting/paper.pdf)** — Gavin Lowe，Concurrency and Computation: Practice and Experience（2017）
  - **讀哪裡**：第 2 節定義、第 4 節 just-in-time 演算法、第 8 節實際抓到的錯誤。
  - **和本章的關聯**：我們的檢查器是它的簡化版；想檢查更長的歷史就從第 4 節下手。
- **[Obstruction-Free Synchronization: Double-Ended Queues as an Example](https://cs.brown.edu/people/mph/HerlihyLM03/main.pdf)** — Herlihy、Luchangco、Moir（2003）
  - **讀哪裡**：摘要與第 1 節，定義與動機都在這裡；後面的 deque 演算法等讀完 Ch 37 再看。
- **[Wait-Free Synchronization](https://cs.brown.edu/people/mph/Herlihy91/p124-herlihy.pdf)** — Maurice Herlihy，ACM TOPLAS（1991）
  - **能學到什麼**：consensus number 的由來。第 1 節與第 3 節開頭足以掌握結論；前提是熟悉本章的定義。

### 部落格 / 技術文章

- **[An Introduction to Lock-Free Programming](https://preshing.com/20120612/an-introduction-to-lock-free-programming/)** — Jeff Preshing（2012）
  - **讀哪裡**：整篇，特別是判斷是否 lock-free 的流程圖。
  - **為什麼值得讀**：用很短的篇幅把 CAS 迴圈、ABA 與 memory order 串起來，適合當 Part 6 的地圖。

有了兩把尺，先量最單純的對象：一個寫、一個讀的 ring buffer，它連 CAS 都不用。

→ [Ch 36 SPSC ring buffer](./36-spsc-ring-buffer.md)
