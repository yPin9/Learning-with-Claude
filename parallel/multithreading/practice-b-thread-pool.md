# 練習 B：Thread pool

> **目標**：把 Ch 13–18 拼成一個可用的 thread pool：`submit()` 回傳 future、例外會送回呼叫者、能選擇「做完再關」或「立刻關」，並親手處理「任務等待任務」的 deadlock。

> **環境**：g++ 11.4.0、Ubuntu 22.04（WSL2），`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。參考解答另以 clang 14（同一份 libstdc++ 11）與 `gcc:15` 映像編譯並通過測試。

## 背景與動機

網頁伺服器收到請求就 `std::thread` 一條，看起來可行，直到同時來了一萬個請求：建立 thread 的時間比處理還長，記憶體被 stack 占滿，scheduler 忙著切換。`std::async` 在 GCC 上也是每次一條新 thread，問題相同。

thread pool 的做法是先建好固定數量的 worker，任務進佇列排隊，誰有空誰領。資料庫、瀏覽器、遊戲引擎裡都有它。這也是系統職位面試的常見實作題，因為它一次考到：condition variable、所有權轉移、例外、關閉順序。

```
submit(f) ──► [ 任務佇列 ] ──► worker 0 ─┐
   │              ▲            worker 1 ─┼─► 執行 f，結果寫入共享狀態
   │            mutex + cv     worker 2 ─┘              │
   └── 立刻返回 future ◄────────── get() ◄───────────────┘
```

## 任務規格

實作標頭檔 `pool.hpp`，提供以下介面：

```cpp
enum class Shutdown { drain, discard };

class ThreadPool {
public:
    explicit ThreadPool(std::size_t n);
    ~ThreadPool();                                   // 等同 shutdown(Shutdown::drain)

    template <typename F, typename... Args>
    auto submit(F&& f, Args&&... args);              // 回傳 std::future<結果型別>

    void shutdown(Shutdown how);

    bool run_one();                                  // 在目前 thread 執行一個排隊中的任務
    template <typename T> T wait_helping(std::future<T>& f);
};
```

| 項目 | 要求 |
|---|---|
| 建構 | 建立 n 條 worker；`n == 0` 丟 `std::invalid_argument` |
| `submit` | 不等待任務執行就返回；參數規則與 `std::thread` 相同（複製或移動，要 reference 就用 `std::ref`）；支援只能移動的參數 |
| 例外 | 任務丟出的例外由 `future::get()` 重新丟出；worker 不可因此結束 |
| `shutdown(drain)` | 不再收新任務；已排隊的**全部做完**才返回 |
| `shutdown(discard)` | 不再收新任務；**正在執行的做完**，排隊的丟棄，其 future 收到 `broken_promise` |
| 關閉後 | `submit` 丟 `std::runtime_error`；重複 `shutdown` 不出錯 |
| 執行任務時 | 不得持有 pool 的鎖 |

**合約（不必防護，但要寫在註解）**：不可從 worker 內呼叫 `shutdown()`；呼叫 `submit` 期間 pool 必須活著。

**限制**：不可用 `std::async`、`detach()`，也不可用固定時間的 `sleep` 來等待條件。只用標準函式庫。

**驗收**：下方測試全數通過、TSan 沒有報告、連續執行 100 次不失敗也不卡住。

## 期望輸出範例

```cpp
ThreadPool p(4);
auto a = p.submit([](int x) { return x * x; }, 12);
auto b = p.submit([]() -> int { throw std::domain_error("boom"); });
std::printf("%d\n", a.get());
try { b.get(); } catch (const std::domain_error& e) { std::printf("%s\n", e.what()); }
```

```text
144
boom
```

## 如果你卡住了

1. **佇列的元素該是什麼型別？** 每個任務的回傳型別不同，但 worker 只想「呼叫它」。想想怎麼把 `packaged_task<R()>` 包成一致的 `void()`。
2. **`std::function` 編譯失敗，說不能複製？** `std::function` 要求內容可複製，而 `packaged_task` 只能移動。隔一層可複製的東西指向它。
3. **關閉時 worker 不醒來？** 回想 [Ch 15](./15-cv-stop-token.md)：哪一種 condition variable 認得 `stop_token`？它的 `wait` 回傳 `false` 代表什麼？
4. **drain 時漏做任務？** 檢查 worker 是「先看停止旗標」還是「先看佇列」。
5. **發現 `broken_promise` 不用自己寫？** `packaged_task` 沒執行就被銷毀時，會發生什麼事？（[Ch 16](./16-future-promise-async.md)）

## 實作步驟建議

### Step 1：固定的 worker 與 `void()` 佇列

先只支援 `std::function<void()>`，不管結果。完成後，提交一百個累加任務，解構時全部做完。

先寫下不變量：`jobs_` 與 `accepting_` 只在持有 `m_` 時讀寫。

### Step 2：`submit` 回傳 future

用 `packaged_task` 包住函式與參數，取得 future 之後再放進佇列。順序不能反過來：任務一進佇列就可能被別人執行完並銷毀。例外傳遞會在這一步自動完成。

### Step 3：兩種關閉

- 在鎖內把 `accepting_` 設為 `false`，並把要丟棄的任務**搬到區域變數**。
- 放開鎖之後才要求停止、join，以及銷毀丟棄的任務。任務物件的解構子是別人的程式碼（[Ch 18](./18-thread-safe-interfaces.md)）。
- 先對**所有** worker 送停止請求，再逐一 join。

### Step 4：任務等待任務

先寫出會卡住的程式（見下一節），用 `timeout` 確認它真的卡住，再實作 `run_one()` 與 `wait_helping()`。

### Step 5：整合與測試

跑完整測試，接著用 TSan 與 100 次重複執行驗證。

## 討論：任務中再提交任務

這支程式只有一個 worker：

```cpp
// nested.cpp — 任務在 pool 裡等另一個任務
#include "pool.hpp"
#include <cstdio>

int main() {
    ThreadPool p(1);
    auto outer = p.submit([&p] {
        auto inner = p.submit([] { return 1; });
        std::printf("outer: waiting for inner\n");
        return inner.get() + 1;          // 唯一的 worker 在等，沒有人能執行 inner
    });
    std::printf("result = %d\n", outer.get());
}
```

```text
$ timeout 2 ./nested; echo "rc=$?"
outer: waiting for inner
rc=124
```

`outer` 占著唯一的 worker 等 `inner`，`inner` 在佇列裡等 worker。這是 [Ch 11](./11-deadlock-liveness.md) 的循環等待，只是資源從 mutex 變成了 **worker 名額**。

改成 4 個 worker 也沒有解決，只是需要 4 個 `outer` 同時執行才會發生。於是測試通過，上線後在尖峰時刻卡死。這種情況叫 thread pool starvation deadlock。

注意區分：在任務裡 `submit` **沒有問題**，問題出在**阻塞地等待**同一個 pool 的任務。

| 解法 | 做法 | 代價 |
|---|---|---|
| 不要在任務裡等 | 由外層等待，或把後續工作拆成下一個任務 | 程式要改成接力形式，較難閱讀 |
| 分開的 pool | 父任務與子任務用不同 pool | 層數必須固定；thread 變多 |
| 等待時幫忙 | 等的時候從佇列領任務來做 | 見下方說明 |
| 動態增加 worker | 偵測到全部阻塞就加人 | thread 數量失去上限 |

本練習採用「等待時幫忙」。把 `inner.get()` 換成 `p.wait_helping(inner)`，同一支程式就能完成，輸出 `result = 2`。它的限制是：

- 幫忙執行的可能是**不相干的任務**，它有多久，你就多等多久，call stack 也會隨之加深。
- 呼叫時**不可持有鎖**。領到的任務若要同一把鎖，就在自己的 thread 上 deadlock。
- 沒事可做時要短暫睡眠再檢查，會有一點延遲。

[Final Project](./final-project-work-stealing-scheduler.md) 的 work-stealing 排程器會把這個想法做得更完整。

另一個細節：drain 期間 `accepting_` 已是 `false`，仍在執行的任務若再 `submit`，會收到 `runtime_error`，並由該任務的 future 帶出去。另一種設計是允許 worker 在 drain 時繼續提交，直到佇列真正清空。兩者都合理，但前者保證關閉會結束，後者可能被不斷自我提交的任務拖住。

## 測試用例

| 測試 | 預期 | 說明 |
|---|---|---|
| `values` | 1000 個平方和為 332833500 | 正常路徑 |
| `args` | `std::ref` 有效、`unique_ptr` 可傳入 | 參數規則 |
| `exception` | `get()` 丟 `domain_error`，之後 pool 仍可用 | worker 存活 |
| `drain` | 50 個任務全部執行 | 解構等於 drain |
| `discard` | 執行中的 1 個完成，10 個 `broken_promise` | 立刻關閉 |
| `after_shutdown` | 重複關閉無事；`submit` 丟例外；0 個 worker 丟例外 | 非法使用 |
| `nested` | 只有 2 個 worker，遞迴 `fib(15)` 得 610 | 任務等任務 |
| `many_producers` | 4 條 thread 各提交 5000 個，全部執行 | 並行 `submit` |

```cpp
// pool_test.cpp
#include "pool.hpp"
#include <atomic>
#include <cstdio>
#include <string>
using namespace std::chrono_literals;

static int failures = 0;
#define CHECK(cond) \
    do { if (!(cond)) { ++failures; std::printf("  FAIL line %d: %s\n", __LINE__, #cond); } } while (0)

template <typename E, typename F>
bool throws(F f) {
    try { f(); } catch (const E&) { return true; }
    return false;
}

void t_values() {
    ThreadPool p(4);
    std::vector<std::future<int>> fs;
    for (int i = 0; i < 1000; ++i) fs.push_back(p.submit([](int x) { return x * x; }, i));
    long sum = 0;
    for (auto& f : fs) sum += f.get();
    CHECK(sum == 332833500);             // 0²+…+999² = 999·1000·1999/6
}

void t_args() {
    ThreadPool p(2);
    int hits = 0;
    p.submit([](int& h) { ++h; }, std::ref(hits)).get();
    CHECK(hits == 1);
    auto s = p.submit([](std::unique_ptr<std::string> q) { return q->size(); },
                      std::make_unique<std::string>("four"));
    CHECK(s.get() == 4);
}

void t_exception() {
    ThreadPool p(1);
    auto bad = p.submit([]() -> int { throw std::domain_error("boom"); });
    CHECK(throws<std::domain_error>([&] { bad.get(); }));
    CHECK(p.submit([] { return 7; }).get() == 7);   // worker 還活著
}

void t_drain() {
    std::atomic<int> ran{0};
    {
        ThreadPool p(2);
        for (int i = 0; i < 50; ++i)
            (void)p.submit([&] { std::this_thread::sleep_for(1ms); ++ran; });
    }                                    // 解構 = drain
    CHECK(ran == 50);
}

void t_discard() {
    ThreadPool p(1);
    std::promise<void> started;
    std::atomic<int> ran{0};
    auto running = p.submit([&] { started.set_value(); std::this_thread::sleep_for(50ms); ++ran; });
    std::vector<std::future<void>> waiting;
    for (int i = 0; i < 10; ++i) waiting.push_back(p.submit([&] { ++ran; }));
    started.get_future().wait();         // 確定第一個已經開始
    p.shutdown(Shutdown::discard);
    CHECK(ran == 1);                     // 正在跑的做完，排隊的都沒跑
    running.get();
    int broken = 0;
    for (auto& f : waiting) broken += throws<std::future_error>([&] { f.get(); });
    CHECK(broken == 10);
}

void t_after_shutdown() {
    ThreadPool p(1);
    p.shutdown(Shutdown::drain);
    p.shutdown(Shutdown::drain);         // 重複呼叫沒事
    CHECK(throws<std::runtime_error>([&] { (void)p.submit([] {}); }));
    CHECK(throws<std::invalid_argument>([] { ThreadPool zero(0); }));
}

int fib(ThreadPool& p, int n) {
    if (n < 2) return n;
    auto a = p.submit([&p, n] { return fib(p, n - 1); });
    int b = fib(p, n - 2);
    return p.wait_helping(a) + b;
}
void t_nested() {
    ThreadPool p(2);
    CHECK(p.submit([&] { return fib(p, 15); }).get() == 610);
}

void t_many_producers() {
    std::atomic<int> ran{0};
    {
        ThreadPool p(4);
        std::vector<std::jthread> producers;
        for (int t = 0; t < 4; ++t)
            producers.emplace_back([&] { for (int i = 0; i < 5000; ++i) (void)p.submit([&] { ++ran; }); });
    }
    CHECK(ran == 20000);
}

int main() {
    struct { const char* name; void (*fn)(); } tests[] = {
        {"values", t_values}, {"args", t_args}, {"exception", t_exception},
        {"drain", t_drain}, {"discard", t_discard}, {"after_shutdown", t_after_shutdown},
        {"nested", t_nested}, {"many_producers", t_many_producers}};
    for (auto& t : tests) { std::printf("%s\n", t.name); t.fn(); }
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures != 0;
}
```

```bash
g++ -std=c++20 -Wall -Wextra -O2 -g -pthread pool_test.cpp -o pool_test
for i in $(seq 100); do timeout 10 ./pool_test > /dev/null || echo "failed at $i"; done

g++ -std=c++20 -O2 -g -pthread -fsanitize=thread pool_test.cpp -o pool_test_tsan
setarch -R ./pool_test_tsan      # 為什麼要 setarch，見 Ch 0
```

參考解答的輸出：

```text
values
args
exception
drain
discard
after_shutdown
nested
many_producers
all passed
```

`discard` 測試值得細看：它用 `promise<void>` 確認第一個任務**已經開始**，才呼叫 `shutdown`。少了這一步，第一個任務也可能還在排隊而被丟棄，測試就會偶爾失敗。並行測試要等待**事件**，不要猜時間。

### 測試你的測試

測試全過之後，故意改壞實作，確認測試抓得到。以下是對參考解答實際改壞的結果：

| 改壞的地方 | 結果 |
|---|---|
| worker 迴圈改成 `while (!st.stop_requested())`，先看停止旗標 | `drain` 與 `many_producers` 失敗，任務被漏掉 |
| `shutdown` 不把 `accepting_` 設成 `false` | `after_shutdown` 失敗 |
| 執行 `job()` 時仍持有鎖 | `nested` 卡住，rc=124 |
| `discard` 時不清空佇列 | `discard` 失敗 |
| `wait_helping` 改成直接 `get()` | `nested` 卡住，rc=124 |

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作</summary>

```cpp
// pool.hpp — 固定大小的 thread pool
#pragma once
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <queue>
#include <stdexcept>
#include <stop_token>
#include <thread>
#include <type_traits>
#include <utility>
#include <vector>

enum class Shutdown { drain, discard };

class ThreadPool {
    using Job = std::function<void()>;

    std::mutex m_;                       // 保護下面三個成員
    std::queue<Job> jobs_;
    bool accepting_ = true;
    std::condition_variable_any cv_;
    std::vector<std::jthread> workers_;  // 最後宣告：建構失敗時最先解構，先停好 thread

    void run(std::stop_token st) {
        for (;;) {
            Job job;
            {
                std::unique_lock lk(m_);
                // false = 要求停止而且佇列是空的；佇列還有東西就會繼續領
                if (!cv_.wait(lk, st, [this] { return !jobs_.empty(); })) return;
                job = std::move(jobs_.front());
                jobs_.pop();
            }
            job();                       // 不持鎖；例外已被 packaged_task 收走
        }
    }

public:
    explicit ThreadPool(std::size_t n) {
        if (n == 0) throw std::invalid_argument("ThreadPool: need at least one worker");
        workers_.reserve(n);
        for (std::size_t i = 0; i < n; ++i)
            workers_.emplace_back([this](std::stop_token st) { run(st); });
    }
    ~ThreadPool() { shutdown(Shutdown::drain); }

    ThreadPool(const ThreadPool&) = delete;
    ThreadPool& operator=(const ThreadPool&) = delete;

    template <typename F, typename... Args>
    [[nodiscard]] auto submit(F&& f, Args&&... args) {
        using R = std::invoke_result_t<std::decay_t<F>, std::decay_t<Args>...>;
        // std::function 要求可複製，packaged_task 只能 move，所以隔一層 shared_ptr
        auto task = std::make_shared<std::packaged_task<R()>>(
            [fn = std::decay_t<F>(std::forward<F>(f)),
             ... as = std::decay_t<Args>(std::forward<Args>(args))]() mutable -> R {
                return std::invoke(std::move(fn), std::move(as)...);
            });
        std::future<R> fut = task->get_future();
        {
            std::lock_guard lk(m_);
            if (!accepting_) throw std::runtime_error("submit on stopped ThreadPool");
            jobs_.emplace([task] { (*task)(); });
        }
        cv_.notify_one();
        return fut;
    }

    // 可重複呼叫；不可從 worker 內呼叫（會 join 自己）
    void shutdown(Shutdown how) {
        std::queue<Job> dropped;
        std::vector<std::jthread> ws;
        {
            std::lock_guard lk(m_);
            accepting_ = false;
            if (how == Shutdown::discard) dropped.swap(jobs_);
            ws.swap(workers_);           // 只有第一個呼叫者拿得到 thread
        }
        for (auto& w : ws) w.request_stop();
        for (auto& w : ws) w.join();
    }   // dropped 在鎖外解構 → 被丟棄的 future 收到 broken_promise

    // 領一個任務在目前的 thread 上執行；沒有任務就回傳 false
    bool run_one() {
        Job job;
        {
            std::lock_guard lk(m_);
            if (jobs_.empty()) return false;
            job = std::move(jobs_.front());
            jobs_.pop();
        }
        job();
        return true;
    }

    // 在任務裡等另一個任務時用這個：等的時候順便幫忙做事
    template <typename T>
    T wait_helping(std::future<T>& f) {
        using namespace std::chrono_literals;
        while (f.wait_for(0ms) != std::future_status::ready)
            if (!run_one()) f.wait_for(1ms);   // 沒事可做，短暫睡一下再看
        return f.get();
    }
};
```

**解答說明**：

- **worker 迴圈只有一個離開條件**。`cv_.wait(lk, st, pred)` 回傳 `false` 時，代表「要求停止**而且**佇列是空的」，drain 的語意自然成立。discard 則是先清空佇列，再走同一條路，不需要第二個旗標。
- **`workers_` 是最後一個成員**。如果建立第 k 條 thread 時失敗，建構子丟出例外，已完成的成員會反向解構：`workers_` 先停止並 join 前面的 worker，此時 `cv_`、`jobs_`、`m_` 都還在。改用 `std::thread` 的話，這裡會直接 `std::terminate`。
- **`submit` 在鎖外配置記憶體與包裝任務**，鎖內只有檢查旗標與放入佇列，critical section 較短。
- **`[[nodiscard]]`**：丟棄 future 會讓例外無聲消失，所以要求呼叫者明確寫 `(void)`。這裡的 future 來自 `packaged_task`，丟棄它不會阻塞。
- **`ws.swap(workers_)`** 讓只有第一個呼叫者負責 join。同時呼叫的第二個執行緒會**提早返回**，不等 worker 結束。若需要「所有呼叫者都等到結束」，可以加一個 latch。
- **從任務裡呼叫 `shutdown()` 會怎樣？** 實測整個程式終止，訊息是 `Resource deadlock avoided`：`join()` 發現要等的是自己而丟出 `system_error`，接著 `ws` 解構時再 join 一次又丟例外，解構子不允許例外逃出，於是 `std::terminate`。這就是合約要寫明的原因。
- **C++23 的替代**：`std::move_only_function` 可以直接存放 `packaged_task`，省掉 `shared_ptr` 那次配置。GCC 11 沒有提供。

</details>

## 效能：任務要切多大？

固定總工作量（2 億次簡單運算），只改變切成幾個任務。`workers = 0` 表示不用 pool，直接用迴圈執行：

| 任務數 | 每個任務的運算次數 | 不用 pool | 8 個 worker |
|---|---|---|---|
| 100 | 2,000,000 | 250 ms | 79 ms |
| 10,000 | 20,000 | 253 ms | 135 ms |
| 1,000,000 | 200 | 202 ms | **8688 ms** |

條件：Ryzen 7 5700G，WSL2，5 次取中位數，以檔案鎖避免與其他量測重疊，但同機仍有其他負載，請把它當成數量級，不要當成精確的加速比。你的數字會不同。

切成一百萬個小任務時，用 pool 反而慢了四十多倍。每個任務都要付出 heap 配置、兩次上鎖、一次喚醒，而且所有人搶同一把鎖；當工作本身不到一微秒，這些成本就完全蓋過它。

教訓是**任務要夠大**，讓排程成本只占一小部分。實務上會讓一個任務處理一批資料，而不是一筆。降低單一佇列競爭的方法，見 [Ch 41](./41-scalable-design.md)。

<details>
<summary>量測程式 grain.cpp</summary>

```cpp
// grain.cpp — 任務太小時，排程成本會吃掉平行化的好處
#include "pool.hpp"
#include <cstdio>
#include <cstdlib>

long work(long iters) {                  // 編譯器無法省略的運算
    volatile long x = 0;
    for (long i = 0; i < iters; ++i) x = x + i;
    return x;
}

int main(int argc, char** argv) {
    long tasks = argc > 1 ? std::atol(argv[1]) : 1000;
    std::size_t workers = argc > 2 ? std::atol(argv[2]) : 8;
    constexpr long total = 200'000'000;  // 總工作量固定，只改切法

    auto t0 = std::chrono::steady_clock::now();
    if (workers == 0) {
        for (long i = 0; i < tasks; ++i) work(total / tasks);
    } else {
        ThreadPool p(workers);
        for (long i = 0; i < tasks; ++i) (void)p.submit(work, total / tasks);
    }
    std::chrono::duration<double, std::milli> ms = std::chrono::steady_clock::now() - t0;
    std::printf("%.1f\n", ms.count());
}
```

</details>

## 延伸挑戰（加分）

- **有界佇列**：加上容量上限，滿了讓 `submit` 等待，或提供 `try_submit`。先想清楚：從任務內呼叫會等待的 `submit`，會發生什麼事？
- **`submit_bulk`**：一次放入 N 個任務，只上鎖一次，並用上面的量測程式比較改善幅度。
- **取消個別任務**：讓 `submit` 額外回傳 `stop_source`，任務若收 `stop_token` 就自動傳入。
- **優先權**：把佇列換成 `priority_queue`，並說明如何避免低優先權任務永遠輪不到。

## 自我檢核

- [ ] 合上書能寫出 worker 迴圈，並說明 `wait` 回傳 `false` 的意義
- [ ] 能解釋例外從 worker 到 `get()` 的完整路徑
- [ ] 能說出 drain 與 discard 各適合什麼情境，以及 future 持有者會看到什麼
- [ ] 能畫出 thread pool starvation deadlock 的等待循環，並說出兩種解法與代價
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

你剛才靠 TSan 與重複執行建立信心。但是 TSan 到底看到了什麼、又漏掉什麼？Part 3 從它的原理開始。

→ [Ch 19 ThreadSanitizer 的用法與原理](./19-thread-sanitizer.md)
