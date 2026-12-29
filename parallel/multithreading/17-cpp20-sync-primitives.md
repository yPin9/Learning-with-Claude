# Ch 17 — C++20 的 semaphore、latch 與 barrier

> **目標**：依「限制數量、等一次、每回合等一次」選對 `counting_semaphore`、`latch`、`barrier`，並知道它們底下共用同一套 atomic 等待機制。

> **環境**：g++ 11.4.0（libstdc++ 11，第一個提供這三者的 GCC 大版本）、Ubuntu 22.04（WSL2）。編譯：`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。

## 為什麼需要這個？

mutex 加 condition variable 可以組出任何等待，但每次都要寫「變數、鎖、cv、predicate、notify」五件套，漏一件就是 bug。實務上反覆出現的等待其實只有幾種：

- 「同時最多 8 個連線」
- 「等 4 個 worker 都初始化完，主執行緒才往下」
- 「每一回合都要大家算完，才能進下一回合」

POSIX 早就有 `sem_t` 與 `pthread_barrier_t`（[Ch 8](./08-semaphore.md)、[Ch 10](./10-barrier-once-tls.md)），C++ 卻一直到 C++20 才補進標準。在那之前，跨平台專案要靠 Boost 或自己寫。C++20 版本除了可攜，還多了型別檢查、`chrono` 時間單位，以及 barrier 的 completion function。

## 先建立直覺

```
counting_semaphore        latch                       barrier
停車場剩餘車位             太空梭倒數                    跟團旅遊的集合點
┌──┬──┬──┐               3 → 2 → 1 → 0 發射           景點1 ─集合─ 景點2 ─集合─ 景點3
│██│██│  │ 還有 1 格      歸零就永遠是開的               每站都要等人到齊才開車
└──┴──┴──┘               不能倒回去再用                 自動重置，可以一直用
```

| 問自己 | 選擇 |
|---|---|
| 要限制「同時幾個」，而且會**歸還**？ | semaphore |
| 只等**一次**，等某件事發生 N 次？ | latch |
| 同一群 thread **反覆**互等？ | barrier |

比喻的限制：真實停車場不會讓你「還一個你沒停過的車位」，semaphore 會。這正是它的彈性，也是陷阱。

## counting_semaphore：限制同時數量

```cpp
// sem.cpp — 用 counting_semaphore 限制同時進行的數量
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <semaphore>
#include <thread>
#include <vector>

int main() {
    constexpr int limit = 3;
    std::counting_semaphore<limit> slots(limit);
    std::mutex m;
    int active = 0, peak = 0;
    {
        std::vector<std::jthread> ts;
        for (int i = 0; i < 10; ++i)
            ts.emplace_back([&] {
                slots.acquire();
                { std::lock_guard lk(m); peak = std::max(peak, ++active); }
                std::this_thread::sleep_for(std::chrono::milliseconds(20));
                { std::lock_guard lk(m); --active; }
                slots.release();
            });
    }
    std::printf("peak concurrency = %d\n", peak);
}
```

```text
peak concurrency = 3
```

十條 thread 都想進去，任何時刻最多三條。`acquire()` 把計數減一，若已是 0 就等待；`release()` 加一並喚醒等待者。

`std::counting_semaphore<limit>` 角括號裡的是 **least max value**：你承諾計數不會超過它，實作可據此挑選較小的表示法。它不是初值，初值寫在小括號裡。GCC 11 也不會因此替你檢查上限，見踩雷第 1 點。

### 沒有擁有者：可以由另一條 thread 釋放

mutex 規定誰鎖誰解，semaphore 沒有這條規則，所以適合當信號：

```cpp
// sem_signal.cpp — binary_semaphore 當成跨 thread 的信號
#include <cstdio>
#include <semaphore>
#include <thread>

int main() {
    std::binary_semaphore ping(0), pong(0);     // 初值 0：一開始都要等
    int ball = 0;                               // 由兩個 semaphore 輪流保護
    std::jthread t([&] {
        for (int i = 0; i < 3; ++i) {
            ping.acquire();
            std::printf("  worker sees %d\n", ball);
            ++ball;
            pong.release();                     // 由另一條 thread 來 acquire
        }
    });
    for (int i = 0; i < 3; ++i) {
        ping.release();
        pong.acquire();
        std::printf("main sees %d\n", ball);
    }
}
```

```text
  worker sees 0
main sees 1
  worker sees 1
main sees 2
  worker sees 2
main sees 3
```

`std::binary_semaphore` 就是 `counting_semaphore<1>`。兩個 semaphore 讓兩條 thread 嚴格輪流，`ball` 沒有 mutex 也沒有 data race：標準保證 `release()` 之前的寫入，對因此成功的 `acquire()` 可見。用 TSan 執行也沒有報告。

和 condition variable 最大的差別是**會記帳**。`release()` 早於 `acquire()` 也沒關係，計數留在那裡；condition variable 的通知則會消失（[Ch 15](./15-cv-stop-token.md) 的 `lost.cpp`）。

沒有擁有者也代表沒有 RAII guard。`acquire()` 之後若丟出例外，名額就永遠少一個。標準沒有附，自己寫一個：

```cpp
template <std::ptrdiff_t N>
struct SlotGuard {
    std::counting_semaphore<N>& s;
    explicit SlotGuard(std::counting_semaphore<N>& sem) : s(sem) { s.acquire(); }
    ~SlotGuard() { s.release(); }
    SlotGuard(const SlotGuard&) = delete;
    SlotGuard& operator=(const SlotGuard&) = delete;
};
// 用法：SlotGuard slot(slots);   ← 記得命名，理由見 Ch 14
```

## latch：倒數一次

```cpp
// latch.cpp — 一個等「都準備好」，一個等「都做完」
#include <chrono>
#include <cstdio>
#include <latch>
#include <thread>
#include <vector>

int main() {
    constexpr int n = 4;
    std::latch start(1), done(n);
    int result[n] = {};
    std::vector<std::jthread> ts;
    for (int i = 0; i < n; ++i)
        ts.emplace_back([&, i] {
            start.wait();                       // 起跑線
            result[i] = i * i;
            done.count_down();                  // 不等別人
        });
    std::printf("go\n");
    start.count_down();
    done.wait();                                // thread 不必結束，工作做完就能往下
    for (int r : result) std::printf("%d ", r);
    std::printf("\n");
}
```

```text
go
0 1 4 9 
```

一個 latch 當起跑線、一個當終點線，是壓力測試常見的寫法：讓所有 thread 盡量同時開始，race 才容易出現（[Ch 22](./22-stress-reproduce.md)）。

| 函式 | 作用 |
|---|---|
| `count_down(n = 1)` | 減 n，**不等待** |
| `wait()` | 等到 0；已經是 0 就立刻返回 |
| `arrive_and_wait()` | 減一並等到 0 |
| `try_wait()` | 不阻塞地查詢 |

為什麼不用 `join()` 代替終點線？`join` 等的是 **thread 結束**，latch 等的是**工作完成**。在 thread pool 裡，worker 做完任務還會繼續活著，沒有 `join` 可用。

latch 不記得「誰」減了計數。同一條 thread 可以減兩次，減到負數則是 undefined behavior。

## barrier：每回合等齊，並做一件收尾的事

用一維熱擴散當例子：每格的新溫度是左右鄰居的平均。每條 thread 負責一段，讀 `cur`、寫 `next`；大家都寫完才能交換兩個緩衝區。

```cpp
// barrier.cpp — 一維擴散：每一回合都要等大家算完才能交換緩衝區
#include <barrier>
#include <cstdio>
#include <thread>
#include <utility>
#include <vector>

int main() {
    constexpr int cells = 8, workers = 4, rounds = 3;
    std::vector<double> cur(cells, 0.0), next(cells, 0.0);
    cur[0] = next[0] = 80.0;                                 // 左端固定的熱源

    int round = 0;
    auto on_completion = [&]() noexcept {                    // 大家都到、還沒人放行時執行一次
        std::swap(cur, next);
        ++round;
        std::printf("round %d:", round);
        for (double c : cur) std::printf(" %5.1f", c);
        std::printf("\n");
    };
    std::barrier sync(workers, on_completion);

    std::vector<std::jthread> ts;
    for (int w = 0; w < workers; ++w)
        ts.emplace_back([&, w] {
            int lo = cells * w / workers, hi = cells * (w + 1) / workers;
            for (int r = 0; r < rounds; ++r) {
                for (int i = lo; i < hi; ++i)
                    if (i > 0 && i < cells - 1)
                        next[i] = (cur[i - 1] + cur[i + 1]) / 2;
                sync.arrive_and_wait();
            }
        });
}
```

```text
round 1:  80.0  40.0   0.0   0.0   0.0   0.0   0.0   0.0
round 2:  80.0  40.0  20.0   0.0   0.0   0.0   0.0   0.0
round 3:  80.0  50.0  20.0  10.0   0.0   0.0   0.0   0.0
```

重點是第二個參數，**completion function**。每回合的時間線：

```
W0 ──計算──┐到達                                 ┌──下一回合──
W1 ──計算────────┐到達                           ├──
W2 ──計算──┐到達                                 ├──
W3 ──計算─────────────┐最後到達 → on_completion() ┤──
           └──其他人都在等，沒有人碰 cur/next ──────┘
```

- 它在「所有人都到了、還沒有任何人離開」時執行**一次**，所以 `std::swap` 不需要鎖。
- 它在某一條參與的 thread 上執行，不要假設是哪一條，也不要依賴 thread-local。
- 標準要求它不丟例外：`std::is_nothrow_invocable_v<F&>` 必須為真，所以 lambda 要寫 `noexcept`。**libstdc++ 不會替你檢查**，實測 GCC 11 與 GCC 15 都能編譯沒寫 `noexcept` 的版本，換一套標準庫就可能編不過。
- 沒有 completion function 時，常見替代是「等齊、由 0 號做事、再等齊一次」，要過兩次 barrier（[Ch 10](./10-barrier-once-tls.md)）。

這種「大家同步前進」的模型叫 bulk-synchronous parallel（BSP），數值模擬與 GPU 程式很常見。它的速度由**最慢的人**決定，工作分配不均時，其他核心都在等。

### 提早離場

如果某條 thread 不想再參加，不能直接 `return`，否則其他人會永遠等它。用 `arrive_and_drop()`：這一回合算我到，之後的人數少一個。

```cpp
// drop.cpp — 提早離場要用 arrive_and_drop
#include <barrier>
#include <cstdio>
#include <thread>
#include <vector>

int main() {
    int phase = 0;
    std::barrier sync(3, [&]() noexcept { std::printf("phase %d complete\n", ++phase); });
    std::vector<std::jthread> ts;
    for (int id = 0; id < 3; ++id)
        ts.emplace_back([&, id] {
            for (int r = 0; r < 3; ++r) {
                if (id == 0 && r == 1) {        // 0 號只參加一回合
                    sync.arrive_and_drop();     // 換成 return 就會讓其他人永遠等下去
                    return;
                }
                sync.arrive_and_wait();
            }
        });
}
```

```text
phase 1 complete
phase 2 complete
phase 3 complete
```

把 `arrive_and_drop()` 那行刪掉，只留 `return`：

```text
phase 1 complete
（之後卡住，被 timeout 終止，rc=124）
```

例外也會造成同樣的離場。迴圈本體可能丟例外時，要在 `catch` 裡 `arrive_and_drop()`，或把錯誤記下來、繼續參加到最後。

## 底層機制：它是怎麼運作的？

三者在 GCC 11 都建立在 C++20 的 **atomic wait/notify** 上：

```cpp
// awaitnotify.cpp — atomic wait/notify：沒有 mutex 的等待
#include <atomic>
#include <cstdio>
#include <thread>

int main() {
    std::atomic<int> state{0};
    std::jthread t([&] {
        state.wait(0);                          // 值還是 0 就睡
        std::printf("woke, state = %d\n", state.load());
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    state.store(1);
    state.notify_one();                         // 忘了這行就可能睡死
}
```

```text
woke, state = 1
```

`state.wait(0)` 的意思是「值還是 0 就睡，直到不是 0」，不需要 mutex。這裡先記住它像一個沒有鎖的 condition variable。`atomic` 本身見 [Ch 26](./26-atomics-cas.md)，記憶體順序見 [Ch 28](./28-memory-orders.md)，它在 Linux 上依靠的 futex 見 [Ch 33](./33-futex.md)。現在不懂細節不影響使用本章的工具。

以 semaphore 為例，`acquire()` 的流程是：

```
讀計數 ──► 大於 0？──是──► 嘗試原子地減一 ──成功──► 返回（全程沒有系統呼叫）
             │                    └─失敗（被別人搶先）─► 重來
             否
             ▼
          先短暫重試幾次（賭對方馬上釋放）
             ▼
          futex 等待：「計數還是 0 就讓我睡」──► 醒來重新檢查
```

沒有競爭時只是幾個使用者空間的指令，睡眠才進 kernel。同一台機器上的物件大小：

| 型別 | bytes（GCC 11，x86-64） |
|---|---|
| `std::latch`、`std::binary_semaphore` | 4 |
| `sem_t` | 32 |
| `std::barrier<>` | 32，另有 heap 上的狀態 |
| `std::mutex` | 40 |
| `std::condition_variable` | 48 |

latch 與 semaphore 就是一個整數。barrier 比較複雜：libstdc++ 用的是 **tree barrier**，讓到達的 thread 兩兩配對、逐層往上，最後一個到頂的負責執行 completion function。這樣避免所有 thread 搶同一個計數器，代價是每個節點各占一條 cache line。為什麼搶同一個變數會慢，見 [Ch 24](./24-cache-coherence.md)。

GCC 11 還有一個可以從原始碼看到的細節：`release(1)` 遇到有人等待時，會叫醒**全部**等待者（`bits/semaphore_base.h` 裡留著一則 `FIXME`），沒搶到的再睡回去。結果正確，但等待者很多時會有多餘的喚醒，叫做 thundering herd（驚群）。這是該版本的實作細節，效能敏感時請量測你實際使用的版本。

另外要知道一個已知問題：libstdc++ 的 `counting_semaphore::acquire` 在競爭下可能永遠睡著（GCC Bugzilla PR104928，2025 年才有修補），本課的 GCC 11 早於該修補。我們沒有重現它。正式環境若停留在舊版 GCC，可以改用 mutex 加 condvar，或 [Ch 8](./08-semaphore.md) 的 POSIX semaphore。

## 對比與取捨

| 需求 | 首選 | 替代 | 為什麼 |
|---|---|---|---|
| 保護共享資料 | mutex | `binary_semaphore` | mutex 有 RAII guard、有擁有者概念，工具（TSan 等）也較能診斷 |
| 限制同時數量 | `counting_semaphore` | mutex + cv + 計數 | 需要「帶條件的等待」時才用後者 |
| 等 N 件事完成一次 | `latch` | `join`、N 個 future | 要結果或例外時用 future（[Ch 16](./16-future-promise-async.md)） |
| 反覆同步 | `barrier` | 每回合重建 latch | barrier 重用同一批 thread |
| 複雜條件、可取消 | `condition_variable_any` | — | 這三者都**不接受** `stop_token` |

最後一列值得強調。`latch::wait()` 與 `barrier` 沒有限時版本，semaphore 則有 `try_acquire_for`。會被取消或需要逾時的地方，不要把自己鎖進無法中斷的等待。

## 踩雷集錦

1. **以為 semaphore 會檢查上限**：`release()` 使計數超過 `max()` 是違反前置條件，屬於 undefined behavior，不會報錯：

```cpp
// sem_over.cpp — release 超過 max 是 UB，不會幫你檢查
#include <cstdio>
#include <semaphore>

int main() {
    std::binary_semaphore s(1);
    std::printf("max = %td\n", s.max());
    s.release();                                // 違反前置條件：計數超過 max
    int got = 0;
    while (s.try_acquire()) ++got;
    std::printf("acquired %d times\n", got);
}
```

   ```text
   max = 1
   acquired 2 times
   ```

   本來「最多一個」的 `binary_semaphore`，多一次 `release()` 就讓兩個人同時進去。最常見的成因是錯誤處理路徑重複釋放，用 guard 可以避免。

2. **`try_acquire()` 失敗就斷定沒有名額**：標準允許它**假失敗**，也就是計數大於 0 仍回傳 `false`。它適合「拿不到就先做別的」，不適合當成精確查詢。

3. **latch 人數算錯**：預期 N 次，但某條 thread 在 `count_down()` 之前丟例外或提早返回，`wait()` 就永遠不會醒。把 `count_down()` 放進 RAII 物件的解構子。

4. **barrier 還有人在用就被銷毀**：barrier 要活到所有 thread 都離開 `arrive_and_wait()`。本章的例子都把 `std::barrier` 宣告在 `vector<jthread>` **之前**，這樣 thread 會先 join，順序不能對調。

5. **用 barrier 跑少於參與人數的 thread**：在只有 2 個 worker 的 pool 裡，丟進 4 個會互等的任務，前兩個占住 worker 等後兩個，後兩個永遠排不到。barrier 需要所有參與者**同時在執行**。

## 進階：再往深一層

- **分開 `arrive()` 與 `wait()`**：barrier 的 `arrive()` 回傳一個 token，可以先去做不依賴他人的工作，之後再 `wait(std::move(token))`。這叫 split-phase 或 fuzzy barrier，能把等待時間拿來做事。
- **用兩個 semaphore 組成 bounded buffer**：一個數空位、一個數資料，加一把 mutex 保護佇列本身，是 Ch 8 的 C 版本直接翻譯過來。
- **面試常見題**：「用 semaphore 做出 barrier」「兩條 thread 輪流印 1 到 100」。後者就是 `sem_signal.cpp` 的變形，更多題型見 [Ch 44](./44-interview-patterns.md)。

## 動手練習

1. 把 `barrier.cpp` 的 `std::swap` 從 completion function 搬到迴圈裡，放在 `arrive_and_wait()` 之後，寫成 `if (w == 0) std::swap(cur, next);`。先預測哪兩個動作會衝突，再用 TSan 驗證（做法見 [Ch 0](./00-environment-setup.md)）。怎麼補一次 barrier 才能修好？
2. 用 `latch` 改寫 `sem.cpp`，讓十條 thread 同時起跑，看 `peak` 是否仍為 3。
3. 寫一個 `LatchGuard`，在解構子呼叫 `count_down()`，再讓其中一條 thread 丟例外並自行捕捉，驗證 `wait()` 仍會醒。

## 本章重點整理

- semaphore 管數量、latch 等一次、barrier 每回合等一次。
- semaphore 會記帳、沒有擁有者；兩者帶來彈性，也讓「多放一次」成為無聲的錯誤。
- barrier 的 completion function 在大家都停住時執行一次，必須 `noexcept`。
- 三者都建立在 atomic wait/notify 上，沒有競爭時不進 kernel；它們都不支援 `stop_token`。

## 自我檢核

- [ ] 看到「等所有 worker 初始化完」的需求，能說出選 latch 而不是 barrier 或 join 的理由
- [ ] 能解釋 `barrier.cpp` 的 `swap` 為什麼不需要鎖
- [ ] 能舉例說明 semaphore 記帳與 condition variable 不記帳造成的差別
- [ ] 被問到「binary semaphore 和 mutex 有什麼不同」，能說出至少三點
- [ ] 能說出在 thread pool 裡使用 barrier 的危險

## 延伸閱讀

### 標準與提案

- **[P1135R6: The C++20 Synchronization Library](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p1135r6.html)** — Bryce Adelstein Lelbach、Olivier Giroux 等人（WG21，2019）
  - **讀哪裡**：開頭的 Introduction 與各元件的簡介，條文可跳過
  - **學到什麼**：atomic wait、semaphore、latch、barrier 為什麼一起進標準
- **[[thread.barrier]](https://eel.is/c++draft/thread.barrier)** — C++ 標準草案
  - **讀哪裡**：phase 的定義（第 1 段）與 `arrive_and_drop`
  - **學到什麼**：completion step 在何時、由誰執行的精確說法
- **[[thread.sema.cnt]](https://eel.is/c++draft/thread.sema.cnt)** — C++ 標準草案
  - **讀哪裡**：`release` 的 Preconditions 與 `try_acquire` 的說明
  - **學到什麼**：踩雷第 1、2 點的條文依據

### 文章

- **[Semaphores are Surprisingly Versatile](https://preshing.com/20150316/semaphores-are-surprisingly-versatile/)** — Jeff Preshing（2015）
  - **讀哪裡**：全文；用到 atomic 的段落可以等讀完 Part 4 再回頭
  - **學到什麼**：以 semaphore 為底，組出輕量 mutex、auto-reset event 與讀寫鎖

### 書籍

- **《The Little Book of Semaphores》第 2 版** — Allen B. Downey（[Green Tea Press](https://greenteapress.com/wp/semaphores/)，免費）
  - **讀哪裡**：第 3 章的基本模式（rendezvous、barrier、turnstile）
  - **學到什麼**：先自己解、再看答案的謎題集，很適合準備面試。範例是類 Python 的虛擬碼

工具齊了。但是每個成員函式都上了鎖的類別，仍然可能是錯的。下一章談介面。

→ [Ch 18 執行緒安全的介面設計](./18-thread-safe-interfaces.md)
