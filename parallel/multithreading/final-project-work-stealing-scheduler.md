# Final Project：Work-stealing 任務排程器

> **目標**：用 C++20 從零寫出一個 work-stealing 排程器：lock-free deque、不漏喚醒的休眠協定、fork-join、例外傳遞與乾淨的關閉。更重要的是，你能論證它為什麼正確，並用工具證明測試真的抓得到錯。

> **環境**：WSL2 Ubuntu 22.04、g++ 11.4、x86-64 8 核 16 緒。herd7 在 [Ch 0](./00-environment-setup.md) 的 `mtlab` 容器裡執行。休眠使用 futex，僅支援 Linux。

## 背景與動機

[練習 B](./practice-b-thread-pool.md) 的 thread pool 讓所有 worker 共用一個上鎖的佇列。任務夠大時沒有問題；任務小到幾微秒以下，worker 大部分時間都在搶那把鎖，加核心反而更慢。

Work stealing 的想法是：每個 worker 有自己的雙端佇列（deque）。自己產生的任務放自己這裡、也從自己這裡拿，平常不和別人碰面；沒事做時才去別人的佇列**偷**。同步成本從「每個任務都付」變成「偷的時候才付」。Cilk、Intel oneTBB、Java 的 ForkJoinPool、Go runtime、Rust 的 Rayon 和 Tokio 都採用這個架構的某種變形。

```text
              外部提交 ─→ [ 注入佇列（mutex） ]
                                 │
   worker 0                worker 1                worker 2（沒事做）
   ┌───────────┐           ┌───────────┐           ┌───────────┐
   │ 新 ↑↓ 自己 │ bottom   │ 新 ↑↓ 自己 │           │   （空）   │
   │    ...    │           │    ...    │           └─────┬─────┘
   │ 舊        │ top ←─────│───────────│──── 偷最舊的 ────┘
   └───────────┘           └───────────┘
```

owner 從「新」端拿（LIFO），資料多半還在 cache 裡；小偷從「舊」端拿，在遞迴切分的程式中，舊任務通常代表比較大塊的工作，偷一次可以忙比較久。兩端分開，只有剩最後一個元素時才會真正衝突。

### 這個專案會用到

| 主題 | 章節 |
|---|---|
| RAII、`std::thread` 生命週期、例外 | [Ch 13](./13-cpp-thread-jthread.md)、[Ch 16](./16-future-promise-async.md) |
| Lost wakeup、invariant | [Ch 7](./07-condition-variable.md)、[Ch 12](./12-invariants.md) |
| TSan、壓力測試、模型檢查 | [Ch 19](./19-thread-sanitizer.md)、[Ch 22](./22-stress-reproduce.md)、[Ch 30](./30-litmus-herd7.md) |
| Store buffer、memory order、fence | [Ch 25](./25-store-buffer-reordering.md)、[Ch 28](./28-memory-orders.md)、[Ch 29](./29-fences-x86-arm.md) |
| Futex | [Ch 33](./33-futex.md)、[練習 D](./practice-d-futex-mutex-condvar.md) |
| ABA 與記憶體回收 | [Ch 37](./37-treiber-stack-aba.md)、[Ch 39](./39-memory-reclamation.md) |
| False sharing、可擴展設計 | [Ch 40](./40-false-sharing-contention.md)、[Ch 41](./41-scalable-design.md) |

## 任務規格

交付三個標頭檔，介面如下（內部怎麼做由你決定）：

```cpp
template <class T> class WorkDeque {      // 元素是 T*
    explicit WorkDeque(int64_t cap);      // cap 是 2 的次方，滿了要自動加倍
    void push(T*);                        // 只有 owner
    T*   pop();                           // 只有 owner；空則 nullptr
    T*   steal();                         // 任何 thread；空或搶輸則 nullptr
};

class Scheduler {
    explicit Scheduler(unsigned n);
    void shutdown();                      // 可重複呼叫；解構子也會呼叫
};

template <class S> class TaskGroup {
    explicit TaskGroup(S&);
    template <class F> void run(F&&);     // 可在任務裡呼叫，也可在外部 thread 呼叫
    void wait();                          // 等全部完成；有例外就丟出第一個
};

template <class S, class F>
void parallel_for(S&, int64_t begin, int64_t end, int64_t grain, const F&);
```

| 項目 | 要求 |
|---|---|
| 執行次數 | 每個已接受的任務**恰好執行一次** |
| 巢狀 | 任務裡可以建立 `TaskGroup` 並 `wait()`；等待中的 worker 必須繼續做別的任務，1 個 worker 也不能 deadlock |
| 休眠 | 沒有工作時 worker 必須真的睡著，不可長時間忙等；不可遺失喚醒 |
| 例外 | 任務丟出的例外在 `wait()` 重新丟出；其他任務照常完成；group 之後仍可使用 |
| 關閉 | `shutdown()` 後外部的 `run()` 要丟例外；已接受的任務、以及它們再產生的任務都要做完 |
| 同步可見性 | `wait()` 返回後，可直接讀取任務寫入的普通變數 |
| 工具 | TSan 零報告，不使用 suppression |
| 不要求 | 公平性、優先權、任務取消、NUMA |

**使用前提**：排程器必須活得比所有 `TaskGroup` 久；`shutdown()` 不可在任務裡呼叫。

## 階段里程碑

每一階段都要通過測試再往下走。測試程式附在參考解答後面，用 `./test <倍率> M1` 可以只跑一個階段。

| 階段 | 完成什麼 | 驗收 |
|---|---|---|
| M1 | Chase–Lev deque | 初始容量 2，owner 邊 push/pop、3 個小偷邊偷，20000 個元素每個恰好取出一次 |
| M2 | worker 迴圈、注入佇列、隨機偷取 | 3 個外部 thread 同時提交，總數正確 |
| M3 | 休眠與喚醒 | 兩萬輪「只有一個任務」不卡住；閒置 0.3 秒的 CPU 時間小於 0.05 秒 |
| M4 | fork-join 與 `parallel_for` | 遞迴 fib 正確；每個 index 恰好一次；grain 為 0、空區間都正常 |
| M5 | 例外傳遞 | 多個任務同時丟例外也只收到一個；group 可再用；例外能穿過巢狀的 `parallel_for` |
| M6 | 關閉 | 還沒 `wait` 就 `shutdown`，已接受的任務仍全部完成；連續建立、銷毀數百次 |
| M7 | 效能 | 和單一佇列版本比較，寫出你的解釋 |

### M1：Chase–Lev deque

三個變數撐起整個結構：`top`（小偷端，只增不減）、`bottom`（只有 owner 寫）、一個環狀 buffer。索引是一直往上加的 64 位元整數，取餘數才對應到 slot。因為 `top` 永不回頭，不會有 ABA。

**唯一困難的地方**是 owner 的 `pop` 和小偷搶最後幾個元素。owner 先寫 `bottom = b`（宣告我要拿 b），再讀 `top`；小偷先讀 `top`，再讀 `bottom`。這正是 [Ch 25](./25-store-buffer-reordering.md) 的 store buffering：如果 owner 的寫入還停在 store buffer 裡就去讀 `top`，兩邊會同時認為某個元素是自己的。

```text
deque 有元素 0 和 1（top=0，bottom=2）
owner pop：            小偷：
  bottom = 1             偷走 0（top = 1）
  讀 top → 0（舊值！）     讀 top → 1，讀 bottom → 2（舊值！）
  0 < 1，不必 CAS          1 < 2，用 CAS 偷走 1
  拿走 1                 ← 元素 1 被拿了兩次
```

用 herd7 對 C11 memory model 問「兩邊都讀到舊值可不可能」：

```c
C pop_release
{ [top]=0; [bottom]=2; [e]=0; }
P0 (atomic_int* top, atomic_int* bottom) {
  atomic_store_explicit(bottom, 1, memory_order_release);
  int r0 = atomic_load_explicit(top, memory_order_seq_cst);
}
P1 (atomic_int* top, atomic_int* bottom, int* e) {
  int ok = atomic_compare_exchange_strong_explicit(top, e, 1, memory_order_seq_cst, memory_order_relaxed);
  int r1 = atomic_load_explicit(top, memory_order_seq_cst);
  int r2 = atomic_load_explicit(bottom, memory_order_seq_cst);
}
exists (0:r0=0 /\ 1:r1=1 /\ 1:r2=2)
```

| `bottom` 的寫入方式 | herd7 結果 |
|---|---|
| `memory_order_release` | `Sometimes 1 3`：會發生 |
| `memory_order_seq_cst`（搭配兩邊的 `seq_cst` 讀取） | `Never 0 3` |
| relaxed，兩邊各加一個 `atomic_thread_fence(seq_cst)` | `Never 0 3` |

這個小模型只涵蓋一次 `pop` 與一次重複的偷取，不是整個演算法的證明；完整的證明請看延伸閱讀的論文。

**Fence 還是 seq_cst 操作？** Lê 等人 2013 年的 C11 版本使用第三列的 fence 寫法。本專案的解答改用第二列，原因是工具：**TSan 不支援獨立的 fence**，看不到 fence 建立的 happens-before。我把解答改成 fence 版實測：

- 一般建置：M1 通過。
- TSan 建置：在「小偷讀取元素內容」處回報 data race。這是**誤報**。
- 更麻煩的是 g++ 11 雖然有 `-Wtsan` 警告，但 `std::atomic_thread_fence` 的實作位於系統標頭，警告預設被隱藏，要加 `-Wsystem-headers` 才看得到。

把誤報壓掉會連真的 bug 一起壓掉，所以改用 TSan 看得懂的寫法比較划算。在 x86 上兩者的成本相近：`seq_cst` 的 store 通常編譯成 `xchg`，fence 編譯成 `mfence` 或等效的 `lock` 指令，都要清空 store buffer。

**Buffer 成長**：owner 配置兩倍大的新 buffer、複製 `[top, bottom)`、用 release 發布指標。舊 buffer **不能立刻釋放**，因為小偷可能已經拿到舊指標、正要讀。解答把所有舊 buffer 留到 deque 解構時才放：容量每次加倍，全部舊 buffer 加起來小於目前這一個，所以浪費不超過一倍，換來完全不需要 [Ch 39](./39-memory-reclamation.md) 的 hazard pointer 或 epoch。小偷從舊 buffer 讀到的值仍然正確，因為 owner 換 buffer 之後不再寫舊的。

論文的程式碼有兩個已知陷阱，抄的時候要避開：

1. 索引型別是 `size_t`。對初始的空 deque 呼叫 `take`，`0 - 1` 會變成極大的數，以為裡面有很多元素。本解答用有號的 `int64_t`。
2. Norris 與 Demsky 的模型檢查工具 CDSChecker 在這個 C11 版本中，找到 `push` 觸發擴容並與 `steal` 並行時，會讀到未初始化的記憶體；論文作者確認了這個 bug。關鍵是新 buffer 的內容必須在指標發布前對小偷可見，這裡用 release store 配 acquire load。

### M2：worker 迴圈

找工作的順序：自己的 deque → 外部注入佇列 → 從隨機位置開始輪流偷所有人。

- **為什麼隨機？** 如果大家都從 0 號開始偷，所有小偷會撞在同一個 `top` 上。Blumofe 與 Leiserson 對 work stealing 的理論分析也建立在隨機選擇受害者上。
- **外部 thread 為什麼不能直接 push？** deque 的 `push` 只允許 owner 呼叫，因此外部任務要走另一個上鎖的佇列。這條路徑只有外部提交時才付出代價。
- 用 `thread_local` 記住「我是哪個排程器的幾號 worker」，`spawn` 據此決定放哪裡。

### M3：不遺失喚醒的休眠

天真的寫法「掃一圈沒工作 → 睡」有空窗：掃完之後、睡著之前，別人放了工作並決定不叫人。協定如下：

```text
要睡的 worker                         放工作的 thread
(1) sleepers += 1                    (A) 把任務放進佇列（bottom = b+1）
(2) e = epoch                        (B) 讀 sleepers；是 0 就結束
(3) 再檢查一次所有佇列                 (C) epoch += 1
(4) futex_wait(&epoch, e)            (D) futex_wake(&epoch, 1)
(5) sleepers -= 1
```

證明分兩層：

- **(1)(3) 對 (A)(B)**：一邊是「寫 sleepers、讀佇列」，另一邊是「寫佇列、讀 sleepers」，又是 store buffering。四個操作都是 `seq_cst`，就不可能兩邊都讀到舊值：要嘛 worker 在 (3) 看到任務，要嘛放工作的人在 (B) 看到有人要睡。
- **(2)(4) 對 (C)(D)**：放工作的人決定叫醒之後，如果 (C) 在 (2) 之前，那麼 worker 讀到新的 epoch，也就看得到 (A)，(3) 會發現工作；如果 (C) 在 (2) 之後、(4) 之前，futex 比對失敗，不會睡；如果 (C) 在睡著之後，(D) 叫得到人。

好處是大家都在忙的時候，放工作只多讀一個很少變動的變數，不進 kernel。

**誠實的補充**：把 `push` 中 `bottom` 的寫入從 `seq_cst` 降成 `release`，M2、M3 的測試不會失敗。原因是 worker 放進自己 deque 的任務，最差也會由它自己做完；漏掉的喚醒損失的是平行度，不會卡死。真正會卡死的是外部注入那條路徑。測試抓不到不代表可以改弱，它的症狀會是「偶爾只有一個核心在忙」，非常難查。

### M4：fork-join

`TaskGroup` 用一個計數器記錄未完成任務數。worker 在 `wait()` 時不能乾等，否則 1 個 worker 的情況下，等待者占著唯一能做事的人，必然 deadlock。所以 worker 的 `wait()` 就是主迴圈，只是結束條件不同。外部 thread 沒有 deque，直接睡覺。

最危險的是**最後一個任務完成時**：

```cpp
if (pending_.fetch_sub(1) == 1) s_.notify_done();   // 錯：s_ 是 this 的成員
```

`fetch_sub` 一完成，等待者就可能看到 0、從 `wait()` 返回、銷毀放在 stack 上的 `TaskGroup`。接著讀 `s_` 就是 use-after-free。這和 [Ch 34](./34-glibc-mutex-condvar.md) 中 glibc 先算好 `private` 再解鎖是同一個道理：先把需要的東西抄到區域變數，之後不再碰 `*this`。

第二個設計重點是**誰需要被叫醒**。我的第一版在每個 group 完成時都通知所有人，結果 `fib(25)` 用 1 個 worker 要約 200 ms，因為每個小 group 完成都叫醒一次在外面等的 main。改成等待者睡前在 `pending_` 的最低位元留下「有人在睡」的記號，完成者從 `fetch_sub` 的回傳值就知道要不要通知，時間降到約 8 ms。（同一台有背景負載的機器上各跑 3 次的中位數，只看量級。）

### M5：例外

任務以 `noexcept` 函式包住，`catch (...)` 後用一個 `exchange` 決定誰是第一個，存進 `std::exception_ptr`。`error_` 是普通變數，靠 `pending_` 的遞減（release）與等待者的讀取（acquire）建立 happens-before，不需要另外上鎖。

順序也很重要：先銷毀 closure，再宣布完成。closure 裡可能捕捉了物件，它的解構子若在 `wait()` 返回之後才執行，會碰到已經離開 scope 的變數。

### M6：關閉

結束條件是「已要求停止**而且**看不到任何工作」。

- 先看到 `stop`，再檢查佇列。`closed_` 和注入佇列用同一把鎖保護，所以看到 `stop` 時，不會再有新的外部任務。
- 正在執行的任務可能還會產生新任務，那些任務在它自己的 deque 裡，它自己會做完，因此別的 worker 可以先走。

### M7：效能

比較對象是 `single_queue.hpp`：介面相同，但所有 worker 共用一個 `mutex` + `condition_variable` 的佇列，讓差異只來自排程方式。

## 期望輸出範例

```text
$ ./test 1
M1 通過（0.24 秒）
M2 通過（0.03 秒）
M3 通過（0.99 秒）
M4 通過（0.08 秒）
M5 通過（0.14 秒）
M6 通過（1.61 秒）
```

時間會因機器與負載而不同；重點是全部通過，而且每次都通過。

## 如果你卡住了

1. **M1 偶爾有元素被取出兩次**：看 `pop` 中寫 `bottom` 和讀 `top` 之間，有沒有東西能阻止 StoreLoad 重排。在 x86 上 release 不夠。
2. **M1 偶爾 crash 或讀到垃圾**：小偷是不是先 CAS 才讀元素？CAS 成功後，owner 就有權覆寫那個 slot。另外檢查舊 buffer 是否被提早釋放。
3. **M3 卡住**：用 `gdb -p` 看 `sleepers_`、`epoch_` 和各佇列。有任務而所有人都在 `futex_wait`，就是喚醒協定漏了；先檢查「登記之後有沒有再掃一次」。
4. **M4 用 1 個 worker 就卡住，多個就正常**：`wait()` 裡的 worker 沒有去執行任務。
5. **TSan 在 `TaskGroup` 的建構或解構處報 race**：某個任務在宣布完成之後還碰了 group。
6. **加了 worker 反而變慢**：先用 `strace -c -f -e trace=futex` 數喚醒次數，再懷疑 cache。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開 deque.hpp</summary>

```cpp
// deque.hpp — Chase–Lev work-stealing deque（元素是指標）
#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>

template <class T>
class WorkDeque {
    struct Buffer {
        int64_t cap;                                  // 一定是 2 的次方
        std::unique_ptr<std::atomic<T*>[]> slot;
        explicit Buffer(int64_t c) : cap(c), slot(new std::atomic<T*>[static_cast<size_t>(c)]) {}
        T*   get(int64_t i) const   { return slot[static_cast<size_t>(i & (cap - 1))].load(std::memory_order_relaxed); }
        void put(int64_t i, T* x)   { slot[static_cast<size_t>(i & (cap - 1))].store(x, std::memory_order_relaxed); }
    };
    alignas(64) std::atomic<int64_t> top_{0};         // 小偷從這端拿，只增不減
    alignas(64) std::atomic<int64_t> bottom_{0};      // 只有 owner 會寫
    std::atomic<Buffer*> buf_;
    std::vector<std::unique_ptr<Buffer>> keep_;       // 所有用過的 buffer，只有 owner 碰

    Buffer* grow(Buffer* old, int64_t t, int64_t b) {
        auto next = std::make_unique<Buffer>(old->cap * 2);
        for (int64_t i = t; i < b; ++i) next->put(i, old->get(i));
        Buffer* p = next.get();
        keep_.push_back(std::move(next));             // 可能丟 bad_alloc；此時還沒改到共享狀態
        buf_.store(p, std::memory_order_release);     // 舊 buffer 留著：可能還有小偷在讀
        return p;
    }

public:
    explicit WorkDeque(int64_t cap = 256) {
        keep_.push_back(std::make_unique<Buffer>(cap));
        buf_.store(keep_.back().get(), std::memory_order_relaxed);
    }
    WorkDeque(const WorkDeque&) = delete;
    WorkDeque& operator=(const WorkDeque&) = delete;

    void push(T* x) {                                 // 只有 owner 可呼叫
        int64_t b = bottom_.load(std::memory_order_relaxed);
        int64_t t = top_.load(std::memory_order_acquire);
        Buffer* a = buf_.load(std::memory_order_relaxed);
        if (b - t >= a->cap) a = grow(a, t, b);
        a->put(b, x);
        bottom_.store(b + 1, std::memory_order_seq_cst);   // 發布元素；seq_cst 是給休眠協定用的
    }

    T* pop() {                                        // 只有 owner 可呼叫
        int64_t b = bottom_.load(std::memory_order_relaxed) - 1;
        Buffer* a = buf_.load(std::memory_order_relaxed);
        bottom_.store(b, std::memory_order_seq_cst);       // 先宣告「我要拿 b」
        int64_t t = top_.load(std::memory_order_seq_cst);  // 再看小偷拿到哪
        if (t > b) {                                       // 本來就是空的
            bottom_.store(b + 1, std::memory_order_release);
            return nullptr;
        }
        T* x = a->get(b);
        if (t == b) {                                      // 最後一個：和小偷用同一個 CAS 決勝負
            if (!top_.compare_exchange_strong(t, t + 1, std::memory_order_seq_cst,
                                              std::memory_order_relaxed))
                x = nullptr;
            bottom_.store(b + 1, std::memory_order_release);
        }
        return x;
    }

    T* steal() {                                      // 任何執行緒；nullptr 表示空的或搶輸了
        int64_t t = top_.load(std::memory_order_seq_cst);
        int64_t b = bottom_.load(std::memory_order_seq_cst);
        if (t >= b) return nullptr;
        Buffer* a = buf_.load(std::memory_order_acquire);
        T* x = a->get(t);                             // 一定要在 CAS 之前讀
        if (!top_.compare_exchange_strong(t, t + 1, std::memory_order_seq_cst,
                                          std::memory_order_relaxed))
            return nullptr;                           // x 可能是過期的值，丟掉
        return x;
    }

    bool looks_empty() const {
        int64_t t = top_.load(std::memory_order_seq_cst);
        return bottom_.load(std::memory_order_seq_cst) <= t;
    }
    size_t buffers() const { return keep_.size(); }   // 測試用，只有 owner 可呼叫
};
```

**為什麼 `pop` 拿到非最後一個元素時可以不用 CAS？** 讀到 `t < b` 時，若有小偷想拿 `b`，它讀 `top` 必須得到 `b`，這個值是我讀完 `top` 之後才寫入的。依 `seq_cst` 的總順序，它接著讀 `bottom` 一定看得到我寫的 `b`，於是 `t >= b`，放棄。

**slot 為什麼是 atomic 而順序是 relaxed？** 小偷可能讀到一個正被 owner 覆寫的 slot。值會因 CAS 失敗而丟掉，但普通變數的同時讀寫本身就是 undefined behavior，所以必須是 atomic；順序則由 `bottom` 的發布負責。

</details>

<details>
<summary>點開 scheduler.hpp</summary>

```cpp
// scheduler.hpp — work-stealing 排程器、TaskGroup、parallel_for
#pragma once
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <exception>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <type_traits>
#include <utility>
#include <immintrin.h>
#include <linux/futex.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "deque.hpp"

// ---------- 休眠與喚醒 ----------
class EventCount {
    static_assert(sizeof(std::atomic<uint32_t>) == 4);
    alignas(64) std::atomic<uint32_t> epoch_{0};      // futex word
    alignas(64) std::atomic<int> sleepers_{0};        // 「準備睡」加上「正在睡」的人數

    long futex(int op, uint32_t val) {
        return syscall(SYS_futex, &epoch_, op | FUTEX_PRIVATE_FLAG, val, nullptr, nullptr, 0);
    }
public:
    // ready() 必須用 seq_cst 讀取狀態。可能提早回來，呼叫者要自己重新檢查。
    template <class Ready>
    void sleep_unless(Ready ready) {
        sleepers_.fetch_add(1, std::memory_order_seq_cst);          // (1) 先登記
        uint32_t e = epoch_.load(std::memory_order_seq_cst);        // (2) 記下 epoch
        if (!ready()) {                                             // (3) 登記之後再查一次
            if (futex(FUTEX_WAIT, e) < 0 && errno != EAGAIN && errno != EINTR) {
                std::perror("futex_wait"); std::abort();
            }
        }
        sleepers_.fetch_sub(1, std::memory_order_seq_cst);
    }
    // 呼叫前，狀態必須已用 seq_cst 寫入。
    void notify(int n) {
        if (sleepers_.load(std::memory_order_seq_cst) == 0) return; // 沒人睡：不進 kernel
        epoch_.fetch_add(1, std::memory_order_seq_cst);
        futex(FUTEX_WAKE, static_cast<uint32_t>(n));
    }
};

// ---------- 任務 ----------
struct Task {
    void (*invoke)(Task*) noexcept;                   // 執行，並負責刪除自己
};

// ---------- 排程器 ----------
class Scheduler {
    struct alignas(64) Worker {
        WorkDeque<Task> dq;
        std::atomic<uint64_t> steals{0};              // 只有自己寫；atomic 是為了讓別人能讀
        std::thread th;
    };
    static constexpr int kSpinRounds = 32;            // 睡之前多掃幾輪；經驗值，可用 benchmark 調整

    std::vector<std::unique_ptr<Worker>> workers_;
    EventCount work_;                                 // worker 睡在這裡
    EventCount done_;                                 // 外部等待者睡在這裡
    std::mutex inj_m_;                                // 保護 inj_ 與 closed_
    std::deque<Task*> inj_;                           // 外部執行緒提交的任務
    bool closed_ = false;
    std::atomic<size_t> inj_n_{0};                    // inj_.size() 的副本，免鎖檢查用
    std::atomic<bool> stop_{false};

    static inline thread_local Scheduler* tl_sched_ = nullptr;
    static inline thread_local unsigned   tl_id_ = 0;
    static inline thread_local uint32_t   tl_rng_ = 0;

    static uint32_t next_random() {                   // xorshift32，狀態不可為 0
        uint32_t x = tl_rng_;
        x ^= x << 13; x ^= x >> 17; x ^= x << 5;
        return tl_rng_ = x;
    }
    Task* pop_injected() {
        if (inj_n_.load(std::memory_order_seq_cst) == 0) return nullptr;
        std::lock_guard lk(inj_m_);
        if (inj_.empty()) return nullptr;
        Task* t = inj_.front();
        inj_.pop_front();
        inj_n_.store(inj_.size(), std::memory_order_seq_cst);
        return t;
    }
    Task* find_task() {                               // 自己的 → 外部的 → 偷別人的
        Worker& me = *workers_[tl_id_];
        if (Task* t = me.dq.pop()) return t;
        if (Task* t = pop_injected()) return t;
        const unsigned n = static_cast<unsigned>(workers_.size());
        const unsigned start = next_random() % n;
        for (unsigned k = 0; k < n; ++k) {
            unsigned v = (start + k) % n;
            if (v == tl_id_) continue;
            if (Task* t = workers_[v]->dq.steal()) {
                me.steals.store(me.steals.load(std::memory_order_relaxed) + 1, std::memory_order_relaxed);
                return t;
            }
        }
        return nullptr;
    }
    bool has_work() const {
        if (inj_n_.load(std::memory_order_seq_cst) != 0) return true;
        for (auto& w : workers_) if (!w->dq.looks_empty()) return true;
        return false;
    }
    // worker 的主迴圈，也用在 worker 內的巢狀 wait：一直找事做，直到 finished() 為真。
    // last_check() 在登記休眠之後才呼叫，意思同 finished()，但可以順便留下「我要睡了」的記號
    template <class Finished, class LastCheck>
    void work_until(Finished finished, LastCheck last_check) {
        int idle = 0;
        while (!finished()) {
            if (Task* t = find_task()) { t->invoke(t); idle = 0; continue; }
            if (++idle < kSpinRounds) { _mm_pause(); continue; }
            work_.sleep_unless([&] { return last_check() || has_work(); });
            idle = 0;
        }
    }
    void worker_main(unsigned id) {
        tl_sched_ = this; tl_id_ = id; tl_rng_ = id * 2654435761u + 1u;
        // 先看到 stop、再看到沒有工作，才能離開
        auto quit = [this] { return stop_.load(std::memory_order_seq_cst) && !has_work(); };
        work_until(quit, quit);
    }

public:
    explicit Scheduler(unsigned n = std::thread::hardware_concurrency()) {
        if (n == 0) n = 1;
        for (unsigned i = 0; i < n; ++i) workers_.push_back(std::make_unique<Worker>());
        try {                                         // workers_ 建好之後才開執行緒，之後不再變動
            for (unsigned i = 0; i < n; ++i)
                workers_[i]->th = std::thread([this, i] { worker_main(i); });
        } catch (...) { shutdown(); throw; }
    }
    ~Scheduler() { shutdown(); }
    Scheduler(const Scheduler&) = delete;
    Scheduler& operator=(const Scheduler&) = delete;

    // 停止接受外部任務，做完所有已接受的任務，再回收執行緒。不可在 worker 內呼叫。
    void shutdown() {
        { std::lock_guard lk(inj_m_); closed_ = true; }
        stop_.store(true, std::memory_order_seq_cst);
        work_.notify(INT_MAX);
        for (auto& w : workers_) if (w->th.joinable()) w->th.join();
    }
    void spawn(Task* t) {                             // 失敗會丟例外，且不取得 t 的所有權
        if (tl_sched_ == this) {
            workers_[tl_id_]->dq.push(t);
        } else {
            std::lock_guard lk(inj_m_);
            if (closed_) throw std::runtime_error("Scheduler 已關閉");
            inj_.push_back(t);
            inj_n_.store(inj_.size(), std::memory_order_seq_cst);
        }
        work_.notify(1);
    }
    template <class Done, class LastCheck>
    void wait_until(Done done, LastCheck last_check) {
        if (tl_sched_ == this) { work_until(done, last_check); return; }  // worker：邊等邊做事
        while (!done()) done_.sleep_unless(last_check);                   // 外部執行緒：睡覺
    }
    void notify_done() { work_.notify(INT_MAX); done_.notify(INT_MAX); }

    unsigned size() const { return static_cast<unsigned>(workers_.size()); }
    uint64_t steals() const {
        uint64_t s = 0;
        for (auto& w : workers_) s += w->steals.load(std::memory_order_relaxed);
        return s;
    }
};

// ---------- fork-join ----------
// S 需要提供 spawn(Task*)、wait_until(done, last_check)、notify_done()
template <class S>
class TaskGroup {
    // pending_ = 未完成任務數 × 2，加上最低位元「有人睡著等這個 group」
    static constexpr int64_t kOne = 2, kWaiter = 1;
    S& s_;
    std::atomic<int64_t> pending_{0};
    std::atomic<bool> failed_{false};
    std::exception_ptr error_;                        // 只有搶到 failed_ 的任務會寫

    template <class F>
    struct Closure : Task {
        TaskGroup* g;
        F f;
        template <class G>
        Closure(TaskGroup* grp, G&& fn) : Task{&Closure::call}, g(grp), f(std::forward<G>(fn)) {}
        static void call(Task* base) noexcept {
            auto* self = static_cast<Closure*>(base);
            TaskGroup* g = self->g;
            try { self->f(); }
            catch (...) {
                if (!g->failed_.exchange(true, std::memory_order_relaxed))
                    g->error_ = std::current_exception();
            }
            delete self;                              // 先銷毀 closure，再宣布完成
            g->finish_one();
        }
    };
    void finish_one() {
        S& s = s_;                                    // 先抄出來：下一行之後 *this 可能已被銷毀
        // 是最後一個、而且有人在睡，才需要叫醒
        if (pending_.fetch_sub(kOne, std::memory_order_seq_cst) == kOne + kWaiter) s.notify_done();
    }
    void wait_all() {
        s_.wait_until([this] { return pending_.load(std::memory_order_seq_cst) < kOne; },
                      [this] { return pending_.fetch_or(kWaiter, std::memory_order_seq_cst) < kOne; });
        pending_.fetch_and(~kWaiter, std::memory_order_relaxed);    // 清掉記號，group 可以再用
    }
public:
    explicit TaskGroup(S& s) : s_(s) {}
    ~TaskGroup() { wait_all(); }                      // 沒呼叫 wait() 也不會留下懸空的任務
    TaskGroup(const TaskGroup&) = delete;
    TaskGroup& operator=(const TaskGroup&) = delete;

    template <class F>
    void run(F&& f) {
        auto t = std::make_unique<Closure<std::decay_t<F>>>(this, std::forward<F>(f));
        pending_.fetch_add(kOne, std::memory_order_relaxed);
        try { s_.spawn(t.get()); }
        catch (...) { finish_one(); throw; }
        t.release();                                  // 已交給排程器（可能已經執行完了）
    }
    void wait() {                                     // 等全部完成，再丟出第一個例外
        wait_all();
        if (failed_.load(std::memory_order_relaxed)) {
            std::exception_ptr e = std::exchange(error_, nullptr);
            failed_.store(false, std::memory_order_relaxed);
            std::rethrow_exception(std::move(e));
        }
    }
};

template <class S, class F>
void split_range(TaskGroup<S>& g, int64_t lo, int64_t hi, int64_t grain, const F& f) {
    while (hi - lo > grain) {                         // 右半邊給別人偷，左半邊自己繼續切
        int64_t mid = lo + (hi - lo) / 2;
        g.run([&g, mid, hi, grain, &f] { split_range(g, mid, hi, grain, f); });
        hi = mid;
    }
    for (int64_t i = lo; i < hi; ++i) f(i);
}
template <class S, class F>
void parallel_for(S& s, int64_t begin, int64_t end, int64_t grain, const F& f) {
    if (begin >= end) return;
    if (grain < 1) grain = 1;
    TaskGroup<S> g(s);
    g.run([&] { split_range(g, begin, end, grain, f); });
    g.wait();
}
```

**`notify(1)` 會不會叫醒一個「剛好要離開」的 worker，讓任務沒人做？** 假設 X 在巢狀 `wait` 中睡著，任務 T 的喚醒給了 X，但 X 的 group 同時完成，X 直接返回而沒有做 T，另一個 worker A 還在睡。X 能睡著，代表它已經在 `pending_` 留下記號；最後完成的任務看到記號，會在計數歸零**之後**呼叫 `notify_done()`，叫醒所有睡著的 worker，A 會重新掃描並發現 T。若 `notify_done()` 早於 T 的喚醒，X 那時就已經醒了，不會占用 T 的喚醒。

**為什麼外部等待者用另一個 `EventCount`？** 外部 thread 不能執行任務。如果和 worker 睡在同一個 futex 上，`notify(1)` 可能叫到它，喚醒就浪費掉了。

**已知限制**：等待中的 worker 可能偷到一個很大的無關任務，延後返回，巢狀過深時也會增加 stack 用量；任務若長時間阻塞（I/O、`sleep`），會占住一個 worker；`epoch_` 是 32 位元，理論上有 [Ch 33](./33-futex.md) 提過的繞回問題。

</details>

<details>
<summary>點開 single_queue.hpp（對照組）</summary>

```cpp
// single_queue.hpp — 對照組：全部 worker 共用一個 mutex 保護的佇列，介面和 Scheduler 相同
#pragma once
#include <condition_variable>
#include "scheduler.hpp"

class SingleQueuePool {
    std::mutex m_;
    std::condition_variable work_cv_, done_cv_;
    std::vector<Task*> q_;                            // LIFO：fork-join 用 FIFO 會讓佇列暴增
    bool stop_ = false;
    std::vector<std::thread> th_;
    static inline thread_local SingleQueuePool* tl_pool_ = nullptr;

    template <class Finished>
    void work_until(Finished finished) {
        std::unique_lock lk(m_);
        for (;;) {
            work_cv_.wait(lk, [&] { return finished() || !q_.empty(); });
            if (finished()) return;
            Task* t = q_.back(); q_.pop_back();
            lk.unlock();
            t->invoke(t);
            lk.lock();
        }
    }
public:
    explicit SingleQueuePool(unsigned n) {
        for (unsigned i = 0; i < n; ++i)
            th_.emplace_back([this] { tl_pool_ = this; work_until([this] { return stop_ && q_.empty(); }); });
    }
    ~SingleQueuePool() {
        { std::lock_guard lk(m_); stop_ = true; }
        work_cv_.notify_all();
        for (auto& t : th_) t.join();
    }
    void spawn(Task* t) {
        { std::lock_guard lk(m_); q_.push_back(t); }
        work_cv_.notify_one();
    }
    template <class Done, class LastCheck>
    void wait_until(Done done, LastCheck last_check) {
        if (done()) return;
        if (tl_pool_ == this) { work_until(last_check); return; }
        std::unique_lock lk(m_);
        done_cv_.wait(lk, last_check);
    }
    void notify_done() {
        { std::lock_guard lk(m_); }                   // 避開「檢查完條件、還沒睡」的空窗
        work_cv_.notify_all();
        done_cv_.notify_all();
    }
};
```

</details>

## 測試用例

<details>
<summary>點開 test.cpp（M1–M6）</summary>

```cpp
// test.cpp — ./test [倍率] [只跑某個里程碑]
#include <sys/resource.h>
#include <chrono>
#include <cstring>
#include "scheduler.hpp"

#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "%s:%d 失敗：%s\n", __FILE__, __LINE__, #x); std::abort(); } } while (0)
static int scale = 1;
static unsigned W = 4;                                // worker 數

// ---- M1：deque ----
struct Item { int id; int seen = 0; };                // 刻意不用 atomic：重複取出就是 data race
static void m1_deque() {
    {   // 循序語意：owner 端 LIFO，小偷端 FIFO，空的時候不會壞
        WorkDeque<Item> d(2);
        Item a{1}, b{2}, c{3};
        CHECK(d.pop() == nullptr && d.steal() == nullptr && d.pop() == nullptr);
        d.push(&a); d.push(&b); d.push(&c);           // 第三個觸發成長
        CHECK(d.buffers() == 2);
        CHECK(d.steal() == &a && d.pop() == &c && d.pop() == &b && d.pop() == nullptr);
    }
    for (int round = 0; round < 20 * scale; ++round) {
        constexpr int N = 20000;
        WorkDeque<Item> d(2);                         // 從 2 開始，強迫成長和偷取同時發生
        std::vector<Item> items(N);
        std::atomic<bool> finished{false};
        std::atomic<int> got{0};
        auto consume = [&](Item* p) {
            CHECK(&items[p->id] == p);                // 讀 owner 在 push 前寫的欄位：驗證有正確發布
            ++p->seen;
            got.fetch_add(1, std::memory_order_relaxed);
        };
        std::vector<std::thread> thieves;
        for (int i = 0; i < 3; ++i)
            thieves.emplace_back([&] {
                while (!finished.load(std::memory_order_acquire))
                    if (Item* p = d.steal()) consume(p);
            });
        for (int i = 0; i < N; ++i) {
            items[i].id = i; d.push(&items[i]);
            if (i % 3 == 0) if (Item* p = d.pop()) consume(p);
        }
        while (Item* p = d.pop()) consume(p);
        while (got.load(std::memory_order_relaxed) < N) std::this_thread::yield();
        finished.store(true, std::memory_order_release);
        for (auto& t : thieves) t.join();
        for (auto& it : items) CHECK(it.seen == 1);   // 不多不少
    }
}

// ---- M2：外部提交 ----
static void m2_submit() {
    Scheduler s(W);
    std::atomic<int> n{0};
    std::vector<std::thread> clients;
    for (int c = 0; c < 3; ++c)
        clients.emplace_back([&] {
            TaskGroup g(s);
            for (int i = 0; i < 5000 * scale; ++i) g.run([&] { n.fetch_add(1, std::memory_order_relaxed); });
            g.wait();
        });
    for (auto& t : clients) t.join();
    CHECK(n.load() == 3 * 5000 * scale);
}

// ---- M3：休眠 ----
static double cpu_seconds() {
    rusage u; getrusage(RUSAGE_SELF, &u);
    return u.ru_utime.tv_sec + u.ru_stime.tv_sec + (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6;
}
static void m3_sleep() {
    Scheduler s(W);
    int plain = 0;                                    // 靠 wait() 的 happens-before 保護
    for (int i = 0; i < 20000 * scale; ++i) {         // 每輪只有一個任務：漏掉一次喚醒就卡死
        TaskGroup g(s);
        g.run([&] { ++plain; });
        g.wait();
        if (i % 1000 == 0) std::this_thread::sleep_for(std::chrono::milliseconds(1));  // 讓大家都睡著
    }
    CHECK(plain == 20000 * scale);
    double c0 = cpu_seconds();
    std::this_thread::sleep_for(std::chrono::milliseconds(300));
    CHECK(cpu_seconds() - c0 < 0.05);                 // 閒置 0.3 秒，不該燒 CPU
}

// ---- M4：fork-join 與 parallel_for ----
static long fib(Scheduler& s, int n) {
    if (n < 2) return n;
    long a = 0, b = 0;
    TaskGroup g(s);
    g.run([&] { a = fib(s, n - 1); });
    b = fib(s, n - 2);
    g.wait();
    return a + b;
}
static void m4_forkjoin() {
    Scheduler s(W);
    for (int r = 0; r < 3 * scale; ++r) {
        long ans = 0;
        TaskGroup g(s);
        g.run([&] { ans = fib(s, 18); });
        g.wait();
        CHECK(ans == 2584);
        for (int64_t grain : {0, 1, 7, 100000}) {
            std::vector<int> hit(10007, 0);           // 不是 atomic：重複或同時寫會被抓到
            parallel_for(s, 0, 10007, grain, [&](int64_t i) { ++hit[i]; });
            for (int h : hit) CHECK(h == 1);
        }
        parallel_for(s, 5, 5, 1, [](int64_t) { CHECK(false); });
        parallel_for(s, 5, -5, 1, [](int64_t) { CHECK(false); });
    }
}

// ---- M5：例外 ----
static void m5_exceptions() {
    Scheduler s(W);
    for (int r = 0; r < 200 * scale; ++r) {
        std::atomic<int> ran{0};
        TaskGroup g(s);
        for (int i = 0; i < 20; ++i)
            g.run([&, i] { ran.fetch_add(1); if (i % 5 == 0) throw i; });
        int caught = -1;
        try { g.wait(); } catch (int e) { caught = e; }
        CHECK(caught >= 0 && caught % 5 == 0);
        CHECK(ran.load() == 20);                      // 例外不會取消其他任務
        g.run([&] { ran.fetch_add(1); });             // 同一個 group 可以繼續用
        g.wait();
        CHECK(ran.load() == 21);
        bool ok = false;                              // 巢狀：例外從 parallel_for 一路傳到外部
        try { parallel_for(s, 0, 1000, 10, [](int64_t i) { if (i == 777) throw std::runtime_error("777"); }); }
        catch (const std::runtime_error& e) { ok = std::strcmp(e.what(), "777") == 0; }
        CHECK(ok);
    }
}

// ---- M6：關閉 ----
static void m6_shutdown() {
    for (int r = 0; r < 200 * scale; ++r) {
        Scheduler s(W);
        std::atomic<int> n{0};
        TaskGroup g(s);
        for (int i = 0; i < 50; ++i)
            g.run([&] {                               // 關閉期間，任務仍可再產生任務
                TaskGroup inner(s);
                for (int k = 0; k < 4; ++k) inner.run([&] { n.fetch_add(1); });
                inner.wait();
            });
        s.shutdown();                                 // 還沒 wait 就關：已接受的都要做完
        CHECK(n.load() == 200);
        bool rejected = false;
        try { g.run([] {}); } catch (const std::runtime_error&) { rejected = true; }
        CHECK(rejected);
        g.wait();
    }
    for (int r = 0; r < 200 * scale; ++r) Scheduler s(W);   // 沒做事就關
}

int main(int argc, char** argv) {
    if (argc > 1) scale = std::atoi(argv[1]);
    const char* only = argc > 2 ? argv[2] : nullptr;
    if (argc > 3) W = static_cast<unsigned>(std::atoi(argv[3]));
    struct { const char* name; void (*fn)(); } tests[] = {
        {"M1", m1_deque}, {"M2", m2_submit}, {"M3", m3_sleep},
        {"M4", m4_forkjoin}, {"M5", m5_exceptions}, {"M6", m6_shutdown}};
    for (auto& t : tests) {
        if (only && std::strcmp(only, t.name)) continue;
        auto t0 = std::chrono::steady_clock::now();
        t.fn();
        std::printf("%s 通過（%.2f 秒）\n", t.name,
                    std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        std::fflush(stdout);
    }
}
```

</details>

```bash
F="-std=c++20 -Wall -Wextra -g -pthread"
g++ $F -O2 test.cpp -o test                              && timeout 100 ./test 1
g++ $F -O1 -fsanitize=thread test.cpp -o test_t          && timeout 200 setarch -R ./test_t 1
g++ $F -O1 -fsanitize=address,undefined test.cpp -o test_a && timeout 200 ./test_a 1
timeout 100 taskset -c 5,7 ./test 1        # 4 個 worker 擠 2 顆 CPU
timeout 100 ./test 1 M4 16                 # 第三個參數是 worker 數
```

### 參考解答通過了哪些驗證

以下都在本課環境實際執行，全部通過，TSan 與 ASan/UBSan 皆無報告：

| 建置 | 內容 |
|---|---|
| `-O2` | 倍率 100，4 個 worker；另以 16 個 worker 跑 M1、M4（倍率 60）與 M6（倍率 20），共約 5 分鐘 |
| TSan | 倍率 15，連續 3 次；另以 8 個 worker 跑 M1、M3、M4、M5、M6（倍率 5），共約 6 分鐘 |
| ASan + UBSan | 倍率 5 |
| CPU 不足 | 4 個 worker 限制在 2 顆 CPU（倍率 5）與 1 顆 CPU（倍率 1） |

執行期間機器還有其他繁重工作在跑，這對找並行 bug 反而有利：thread 被搶占的位置更多樣。這是很強的證據，但仍然不是證明；正確性的理由在前面的論證。

### 你的測試抓得到錯嗎？

把解答逐一改壞，下表都是實際執行的結果：

| 改法 | 一般建置 | TSan |
|---|---|---|
| `pop` 寫 `bottom` 改成 `release` | M1 失敗：元素被取出兩次（3 次中 3 次） | **通過，沒有報告** |
| 最後一個元素不做 CAS | M1 失敗（3 次中 3 次） | data race |
| 擴容後立刻釋放舊 buffer | crash 2 次、卡死 1 次 | data race（釋放與讀取之間） |
| 睡前不再檢查一次佇列 | M2、M3 卡死（各 3 次中 3 次） | 未測 |
| `finish_one` 在遞減後才讀 `s_` | 未測 | M3 立刻回報 data race；同一改法用 ASan 跑 M4 則沒抓到 |

第一列最值得想一想。改成 `release` 後所有存取仍是 atomic，**沒有 data race**，所以 TSan 無話可說；程式卻是錯的。TSan 用自己的方式執行 atomic 操作，也讓這個重排更難出現。反過來，最後一列在一般測試下不容易看出來，TSan 卻一抓就中。**壓力測試、TSan、模型檢查各有盲點，三個都要做。**

## Benchmark

兩種負載，兩種極端：

- `fib`：`fib(25)`，不設 cutoff，產生約 12 萬個幾乎沒有內容的任務。它量的是**排程成本**。
- `for`：`parallel_for` 兩萬次，第 i 次的計算量隨 i 增加，grain 8。它量的是**負載平衡**。

<details>
<summary>點開 bench.cpp</summary>

```cpp
// bench.cpp — ./bench <ws|sq> <fib|for> <worker 數> [重複次數]
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include "single_queue.hpp"

template <class S> long fib(S& s, int n) {            // 刻意不設 cutoff：任務極小，壓榨排程成本
    if (n < 2) return n;
    long a = 0;
    TaskGroup<S> g(s);
    g.run([&] { a = fib(s, n - 1); });
    long b = fib(s, n - 2);
    g.wait();
    return a + b;
}
static long fib_seq(int n) { return n < 2 ? n : fib_seq(n - 1) + fib_seq(n - 2); }

template <class S> double once(const char* what, unsigned n) {
    S s(n);
    auto t0 = std::chrono::steady_clock::now();
    if (!std::strcmp(what, "fib")) {
        long r = 0;
        TaskGroup<S> g(s);
        g.run([&] { r = fib(s, 25); });
        g.wait();
        if (r != 75025) std::abort();
    } else {                                          // 工作量不平均：第 i 項的成本隨 i 增加
        std::vector<double> out(20000);
        parallel_for(s, 0, 20000, 8, [&](int64_t i) {
            double x = static_cast<double>(i);
            for (int64_t k = 0; k < i / 20; ++k) x = std::sqrt(x + 1.0);
            out[static_cast<size_t>(i)] = x;
        });
        if (!(out[19999] > 0)) std::abort();
    }
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}
int main(int argc, char** argv) {
    if (argc < 4) {                                   // 不帶參數：印出循序版的時間當基準
        auto t0 = std::chrono::steady_clock::now();
        volatile int arg = 25;
        long r = fib_seq(arg);
        std::printf("fib_seq(25)=%ld  %.3f ms\n", r,
                    std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count());
        return 0;
    }
    unsigned n = static_cast<unsigned>(std::atoi(argv[3]));
    int reps = argc > 4 ? std::atoi(argv[4]) : 5;
    std::vector<double> v;
    for (int i = 0; i < reps; ++i)
        v.push_back(!std::strcmp(argv[1], "ws") ? once<Scheduler>(argv[2], n) : once<SingleQueuePool>(argv[2], n));
    std::sort(v.begin(), v.end());
    std::printf("%s %s n=%-2u 中位數 %8.2f ms（最小 %.2f，最大 %.2f）\n", argv[1], argv[2], n, v[v.size() / 2], v.front(), v.back());
}
```

</details>

參考解答的結果（ms，至少 6 次的中位數，越小越好；每個 worker 一顆實體核心）：

| 負載 | 實作 | 1 worker | 2 | 4 | 8 |
|---|---|---|---|---|---|
| `fib` | work stealing | 4.1 | 4.4 | 1.4 | 1.3 |
| `fib` | 單一佇列 | 24.9 | 66.7 | 321 | 958 |
| `for` | work stealing | 58.2 | 34.4 | 17.5 | 8.0 |
| `for` | 單一佇列 | 58.0 | 29.4 | 15.5 | 8.3 |

怎麼讀這張表：

- **任務極小時，差距是數量級的**。單一佇列加 worker 反而更慢，8 個 worker 是 1 個的 38 倍時間，所有人都在搶鎖與叫醒彼此。work stealing 在 8 個 worker 時快了約 750 倍，但這是刻意挑的極端案例，不要拿去當一般結論。
- **任務夠大時，兩者沒有差別**。`for` 每個任務數微秒以上，那把鎖不是瓶頸，兩者從 1 到 8 個 worker 都加速約 7 倍。這種負載用一般的 thread pool 就好。
- **從 1 到 2 個 worker，`fib` 沒有變快**。有人可偷之後，才開始出現喚醒的 syscall 和 cache line 搬移，抵銷了多一顆核心的好處；4 到 8 也幾乎沒有再進步。
- **別忘了和循序版比**：單執行緒遞迴的 `fib(25)` 只要 0.12 ms，比 8 個 worker 的 work stealing 還快約 10 倍。排程器再快，每個任務仍有配置記憶體與數個 atomic 操作的固定成本。實務上一定要設 cutoff：問題小到一定程度就改用循序執行，`parallel_for` 的 `grain` 就是這個用途。

報告 benchmark 時，請附上 worker 數、重複次數、中位數與離散程度，並解釋曲線的轉折點。只寫「快了 N 倍」不算分析。

## 評分標準

| 項目 | 分數 | 滿分的樣子 |
|---|---|---|
| Deque 正確性（M1） | 20 | 壓力測試通過，並能說明每個 memory order 改弱會怎樣 |
| 休眠協定（M3） | 20 | 不卡死、不空轉，能在白板上寫出兩層證明 |
| Fork-join 與生命週期（M2、M4） | 15 | 1 個 worker 也能巢狀 `wait`；完成後不碰 group |
| 例外與關閉（M5、M6） | 15 | 所有路徑都不漏任務、不洩漏記憶體 |
| 驗證 | 15 | TSan 無報告且沒有 suppression；自己做過至少三個改壞測試並記錄結果 |
| 效能分析（M7） | 10 | 有對照組、有重複次數，能解釋為什麼某種負載沒有變快 |
| 可讀性 | 5 | 每個非顯而易見的順序都有註解說明理由 |

低於 60 分通常是休眠協定靠 `sleep` 或 timeout 掩蓋問題。**帶期限的等待可以當成保險，但不能拿來當作正確性的理由。**

## 延伸挑戰（加分）

- **限制喚醒次數**：目前有人在睡時，每次 `spawn` 都會叫人。Go 和 Tokio 的做法是「已經有人在找工作，就不再叫」，被叫醒的人找到工作後再叫下一位。先證明它不會漏，再量 `fib` 的改善。
- **一次偷一半**：偷一個改成偷一半，適合大量小任務。想清楚這和 Chase–Lev 的 `top` CAS 如何相容。
- **取消**：group 收到例外後，還沒開始的任務直接跳過；進一步接上 [Ch 15](./15-cv-stop-token.md) 的 `std::stop_token`。
- **Coroutine 前端**：讓 [Ch 42](./42-coroutine-async.md) 的 coroutine 可以 `co_await` 一個 `TaskGroup`，等待時不占住 worker 的 stack。
- **弱記憶體驗證**：在 ARM 機器上跑 M1，或用 herd7 為 `steal` 對 `steal`、擴容對 `steal` 寫 litmus test。

## 自我檢核

- [ ] 能不看程式碼畫出 deque 的 `top`、`bottom`，並說明哪一步需要 StoreLoad 順序
- [ ] 能向同事證明休眠協定不會漏掉喚醒，包括「登記後再檢查」為什麼不能省
- [ ] 能說明舊 buffer 為什麼可以留到最後才釋放，以及浪費的上限怎麼來
- [ ] 能舉出一個 TSan 抓不到、壓力測試抓得到的錯，和一個相反的例子
- [ ] 能說出什麼負載**不**適合 work stealing

## 延伸閱讀

### 論文

- **[Dynamic Circular Work-Stealing Deque](https://www.dre.vanderbilt.edu/~schmidt/PDF/work-stealing-dequeue.pdf)** — David Chase、Yossi Lev，SPAA 2005
  - **核心貢獻**：用一直遞增的索引加上環狀陣列，得到可成長的 work-stealing deque
  - **讀哪裡**：演算法本文與成長的部分；它假設 sequential consistency，適合先讀懂邏輯
- **[Correct and Efficient Work-Stealing for Weak Memory Models](https://fzn.fr/readings/ppopp13.pdf)** — Lê、Pop、Cohen、Zappa Nardelli，PPoPP 2013
  - **核心貢獻**：給出 C11 與 ARMv7 版本，並證明 ARM 版的正確性
  - **讀哪裡**：Figure 1 對照本專案的 `deque.hpp`；證明的部分需要 [Ch 27](./27-memory-model.md) 以上的程度，可先跳過
- **[CDSChecker: Checking Concurrent Data Structures Written with C/C++ Atomics](http://plrg.eecs.uci.edu/publications/c11modelcheck.pdf)** — Norris、Demsky，OOPSLA 2013
  - **讀哪裡**：評估一節中 Chase-Lev Deque 的段落，說明他們如何在已發表的程式碼裡找到 bug
  - **和本章的關聯**：說明為什麼「論文上的程式碼」也要驗證

### 部落格 / 技術文章

- **[Making the Tokio scheduler 10x faster](https://tokio.rs/blog/2019-10-scheduler)** — Carl Lerche（Tokio，2019）
  - **讀哪裡**：從「The next generation Tokio scheduler」開始，特別是「Throttle stealing」與「Reducing cross thread synchronization」
  - **為什麼值得讀**：第一個延伸挑戰的真實答案，每項最佳化都附理由
- **[On "Correct and Efficient Work-Stealing for Weak Memory Models"](https://wingolog.org/archives/2022/10/03/on-correct-and-efficient-work-stealing-for-weak-memory-models)** — Andy Wingo（2022）
  - **這篇說什麼**：在平行垃圾回收器裡用這個 deque，加上 `take` 之後踩到論文 `size_t` 的問題
  - **為什麼值得讀**：短，而且示範了怎麼帶著懷疑讀論文

## 學完之後往哪裡走

你從「一個 `counter++` 為什麼會錯」走到自己寫出排程器，並且知道它為什麼對。接下來依興趣選一條：

- **想把理論補完整**：讀《The Art of Multiprocessor Programming》第 2 版，重點放在 linearizability、consensus 與 lock-free 資料結構的證明；再讀 McKenney 的 [perfbook](https://mirrors.edge.kernel.org/pub/linux/kernel/people/paulmck/perfbook/perfbook.html)，看 kernel 開發者如何權衡。
- **想往系統底層走**：本 repo 的 [io_uring](../../systems/io_uring/README.md)，它的 submission/completion ring 就是 [Ch 36](./36-spsc-ring-buffer.md) 的概念，跨越 user space 與 kernel。
- **想往資安走**：[kernel_pwn](../../security/kernel_pwn/README.md)，那裡的 race condition 漏洞會用到 [Ch 43](./43-concurrency-vulnerabilities.md) 的所有觀念。
- **想往大規模平行計算走**：[gpu_cuda](../gpu_cuda/README.md)，從十幾個 thread 換成上萬個，瓶頸變成記憶體頻寬與資料配置。
- **想用在工作上**：拿一個現有的服務，畫出它的鎖與 invariant，把 TSan 放進 CI。多數實際收穫來自把共享狀態變少，而不是把鎖變快。

最後留一個習慣：每次寫下 `memory_order_relaxed` 或「這裡不用上鎖」，都試著用一句話說出理由。說不出來，就先用 mutex。
