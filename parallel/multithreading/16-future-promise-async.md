# Ch 16 — future、promise 與 async 的陷阱

> **目標**：用 `future` 系列工具把結果或例外從一條 thread 帶回另一條，並能預測 `std::async` 在哪裡執行、什麼時候會意外阻塞。

> **環境**：g++ 11.4.0（libstdc++ 11）、Ubuntu 22.04（WSL2）。編譯：`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。

## 為什麼需要這個？

到目前為止，要從 thread 拿回一個計算結果得湊齊四樣東西：一個共享變數、一把 mutex、一個 condition variable、一個 `ready` 旗標。每次都重寫一遍，而且還漏了一件事：**失敗怎麼辦？** 上一章說過，從 thread 函式逃出的例外會終止整個程式。

我們真正想說的是「去算這個，算好了給我結果；算不出來就告訴我為什麼」。`future` 就是把那四樣東西加上例外傳遞，包成一個物件。

這個想法不新：1977 年 Baker 與 Hewitt 就在論文裡使用 future 一詞，1980 年代 Liskov 與 Shrira 的 promise 進一步處理了型別與例外。今天 JavaScript 的 `Promise`、Rust 的 `Future`、Python 的 `concurrent.futures` 都是親戚，但行為細節不同，不要直接套用。

## 先建立直覺

想像洗衣店的取件單。你把衣服交出去，拿到一張單子（`future`）；店家手上有對應的掛牌（`promise`）。衣服洗好就掛上去，你憑單取件，還沒好就在櫃台等。衣服洗壞了，掛上去的是一張道歉函，你**取件時**才會看到它。

```
  寫入端                    共享狀態（heap）                讀取端
 promise ──set_value()──►┌───────────────────┐
         ──set_exception►│ 狀態：未就緒 / 就緒  │◄──get()── future
                         │ 內容：值 或 例外     │   未就緒就阻塞
                         └───────────────────┘
```

比喻的限制：這是一次性的單子。一個 promise 只能交件一次，一個 `future` 也只能取件一次。需要持續傳很多筆資料時，用 [Ch 7](./07-condition-variable.md) 的佇列。

## promise 與 future

```cpp
// basic.cpp — promise 是寫入端，future 是讀取端
#include <chrono>
#include <cstdio>
#include <future>
#include <thread>

int main() {
    std::promise<int> prom;
    std::future<int> fut = prom.get_future();
    std::jthread t([p = std::move(prom)]() mutable {     // promise 只能 move
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
        p.set_value(42);
    });
    std::printf("waiting...\n");
    std::printf("got %d\n", fut.get());                  // 阻塞到有值
    std::printf("valid after get? %d\n", fut.valid());
}
```

```text
waiting...
got 42
valid after get? 0
```

- `fut.get()` 阻塞到有值，然後把值**移動**出來，所以取過之後 `valid()` 變成 `false`。
- `promise` 不能複製，只能移動，因為「誰負責交件」必須只有一個答案。`[p = std::move(prom)]` 把它搬進 lambda；`mutable` 允許 lambda 修改自己持有的 `p`。
- 不需要額外上鎖。標準保證「讓狀態就緒」與「`get()` 返回」之間有同步關係：交件之前的所有寫入，取件之後都看得到。這種保證的正式名稱是 happens-before，見 [Ch 27](./27-memory-model.md)。

### 例外會搭同一班車

```cpp
// exc.cpp — 例外跨 thread
#include <cstdio>
#include <future>
#include <stdexcept>
#include <thread>

int parse(int x) {
    if (x < 0) throw std::invalid_argument("negative input");
    return x * 2;
}

int main() {
    std::promise<int> prom;
    auto fut = prom.get_future();
    std::jthread t([&prom] {
        try {
            prom.set_value(parse(-1));
        } catch (...) {
            prom.set_exception(std::current_exception());   // 裝進共享狀態
        }
    });
    try {
        fut.get();                                          // 在 main 重新丟出
    } catch (const std::invalid_argument& e) {
        std::printf("main caught: %s\n", e.what());
    }
}
```

```text
main caught: negative input
```

`std::current_exception()` 取得目前例外的 handle，`set_exception` 把它放進共享狀態，`fut.get()` 再於**呼叫者的 thread** 重新丟出。型別完整保留，可以用原本的 `catch` 處理。

反過來說，**沒有人呼叫 `get()`，錯誤就無聲消失**。如果你啟動了工作卻不在乎回傳值，至少要在工作內部記錄錯誤。

## packaged_task：把 try/catch 也包起來

每次手寫 `try { set_value(f()) } catch (...) { set_exception(...) }` 很煩，`std::packaged_task` 把函式與 promise 綁在一起，呼叫它就會自動處理兩條路徑：

```cpp
// ptask.cpp — packaged_task：函式 + promise 打包
#include <cstdio>
#include <future>
#include <stdexcept>
#include <thread>

int divide(int a, int b) {
    if (b == 0) throw std::domain_error("divide by zero");
    return a / b;
}

int main() {
    std::packaged_task<int(int, int)> ok(divide), bad(divide);
    auto f1 = ok.get_future();
    auto f2 = bad.get_future();
    std::jthread t1(std::move(ok), 84, 2);
    std::jthread t2(std::move(bad), 1, 0);
    std::printf("f1 = %d\n", f1.get());
    try { f2.get(); }
    catch (const std::domain_error& e) { std::printf("f2 threw: %s\n", e.what()); }
}
```

```text
f1 = 42
f2 threw: divide by zero
```

`packaged_task<int(int, int)>` 讀作「呼叫時收兩個 int、回傳 int 的任務」。它與下面的 `async` 不同：它**不決定在哪裡執行**。你可以交給 thread、放進佇列，或原地呼叫。[練習 B](./practice-b-thread-pool.md) 的 thread pool 正是靠它把任意函式變成「可以排隊、又能拿到結果」的東西。

## std::async：最方便，也最多陷阱

```cpp
// psum.cpp — 用 async 平行加總
#include <cstdio>
#include <future>
#include <numeric>
#include <vector>

long sum_range(const std::vector<int>& v, std::size_t lo, std::size_t hi) {
    return std::accumulate(v.begin() + lo, v.begin() + hi, 0L);
}

int main() {
    std::vector<int> v(1'000'003);                       // 刻意不能被 4 整除
    std::iota(v.begin(), v.end(), 1);

    constexpr std::size_t parts = 4;
    std::vector<std::future<long>> fs;
    for (std::size_t i = 0; i < parts; ++i)
        fs.push_back(std::async(std::launch::async, sum_range, std::cref(v),
                                v.size() * i / parts, v.size() * (i + 1) / parts));
    long total = 0;
    for (auto& f : fs) total += f.get();
    std::printf("total = %ld, expected = %ld\n", total,
                1'000'003L * 1'000'004L / 2);
}
```

```text
total = 500003500006, expected = 500003500006
```

一次呼叫就有 thread、參數傳遞、結果與例外。`std::cref(v)` 傳唯讀 reference，避免把一百萬個元素複製四次（參數規則與 [Ch 13](./13-cpp-thread-jthread.md) 的 `std::thread` 相同）。切割點用 `size * i / parts` 計算，除不盡時餘數會自然分散，不會漏掉尾巴。

### 陷阱一：它不一定開新 thread

```cpp
// policy.cpp — launch policy 決定在哪裡跑、什麼時候跑
#include <chrono>
#include <cstdio>
#include <future>
#include <thread>
using namespace std::chrono_literals;

int main() {
    auto main_id = std::this_thread::get_id();
    auto job = [main_id](const char* tag) {
        std::printf("  %-8s runs on %s thread\n", tag,
                    std::this_thread::get_id() == main_id ? "main" : "a new");
    };
    auto a = std::async(std::launch::async, job, "async");
    auto d = std::async(std::launch::deferred, job, "deferred");
    auto x = std::async(job, "default");

    std::this_thread::sleep_for(50ms);
    std::printf("50 ms later\n");
    std::printf("deferred status is deferred? %d\n",
                d.wait_for(0ms) == std::future_status::deferred);
    d.get();                         // 現在才在 main 上執行
    a.get();
    x.get();
}
```

```text
  async    runs on a new thread
  default  runs on a new thread
50 ms later
deferred status is deferred? 1
  deferred runs on main thread
```

（前兩行的順序不固定。）

| launch policy | 何時執行 | 在哪裡執行 |
|---|---|---|
| `std::launch::async` | 立刻 | 如同新的 thread |
| `std::launch::deferred` | 第一次 `get()` 或 `wait()` 時 | 呼叫 `get()` 的那條 thread |
| 不寫（等於兩者相 OR） | **實作自己選** | 上述任一 |

不寫 policy 時，標準允許實作選 `deferred`。GCC 11 的選擇寫在 `<future>` 裡：先試著開 thread，因為資源不足而失敗時才退回 deferred。也就是說，平常測試永遠是平行的，**系統壓力大時行為才改變**。

`deferred` 還會讓輪詢失效：

```cpp
// spin_forever.cpp — 對 deferred 的 future 輪詢，永遠等不到 ready
#include <chrono>
#include <cstdio>
#include <future>
using namespace std::chrono_literals;

int main() {
    auto f = std::async(std::launch::deferred, [] { return 1; });
    int polls = 0;
    while (f.wait_for(10ms) != std::future_status::ready) {
        if (++polls == 1000) {                       // 沒有這個上限就是無窮迴圈
            std::printf("gave up after %d polls\n", polls);
            return 0;
        }
    }
    std::printf("ready\n");
}
```

```text
gave up after 1000 polls
```

對 deferred 的 future 呼叫 `wait_for`，會立刻返回 `future_status::deferred`，不會執行任務，也永遠不會變成 `ready`。規則：**要平行就明寫 `std::launch::async`**。

### 陷阱二：future 解構會阻塞

```cpp
// dtor.cpp — async 的 future 解構會阻塞
#include <chrono>
#include <cstdio>
#include <future>
#include <thread>
using namespace std::chrono_literals;

long long ms_since(std::chrono::steady_clock::time_point t0) {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now() - t0).count();
}
void job() { std::this_thread::sleep_for(200ms); }

int main() {
    auto t0 = std::chrono::steady_clock::now();
    (void)std::async(std::launch::async, job);       // 暫時物件，分號處解構
    (void)std::async(std::launch::async, job);
    std::printf("discarded futures: %lld ms\n", ms_since(t0));

    t0 = std::chrono::steady_clock::now();
    {
        auto f1 = std::async(std::launch::async, job);
        auto f2 = std::async(std::launch::async, job);
    }
    std::printf("named futures:     %lld ms\n", ms_since(t0));

    t0 = std::chrono::steady_clock::now();
    std::jthread t;
    {
        std::packaged_task<void()> task(job);
        auto f = task.get_future();
        t = std::jthread(std::move(task));
    }                                                // 這個 future 解構不等
    std::printf("packaged_task:     %lld ms\n", ms_since(t0));
}
```

```text
discarded futures: 404 ms
named futures:     200 ms
packaged_task:     0 ms
```

兩個各睡 200 ms 的工作，丟棄回傳值時竟然花了 404 ms，等於循序執行。原因：

1. `std::async` 回傳的 future 沒有被存下來，是暫時物件，在分號處解構。
2. **由 `std::async(launch::async)` 產生、而且是最後一個指向該共享狀態的 future**，解構時會等任務完成。

於是第一行等到做完，第二行才開始。取了名字之後，兩個任務同時進行，在右大括號才一起等，總共 200 ms。

只有 `std::async` 來的 future 如此。`packaged_task` 與 `promise` 的 future 解構時**不等**，所以第三項是 0 ms。同一個型別 `std::future<void>`，行為卻取決於它的來源，光看函式簽名無法分辨。這是標準庫公認的設計爭議。

為什麼這樣設計？考慮 `auto f = std::async(std::launch::async, [&] { use(local); });`，然後中途丟出例外。若解構不等，任務會繼續使用已消失的 `local`，這和 Ch 13 的 `detach` 是同一種災難。委員會選了安全的一邊，代價是令人意外的阻塞。

`std::async` 在 C++20 標上了 `[[nodiscard]]`，丟棄回傳值會有警告。`dtor.cpp` 是刻意示範，才用 `(void)` 蓋掉它。

## 底層機制：它是怎麼運作的？

讀 GCC 11 的 `<future>`，共享狀態可以簡化成：

```
              ┌─ _State_baseV2 ────────────────────────┐
promise ─────►│ _M_result    unique_ptr：值或 exception_ptr │◄──── future
 shared_ptr   │ _M_status    就緒旗標，同時是等待用的 futex    │   shared_ptr
              │ _M_retrieved 是否已呼叫過 get_future        │
              │ _M_once      保證結果只設定一次              │
              └────────────────────────────────────────┘
                 ▲ 繼承
     ┌───────────┴─────────────┐
 _Deferred_state           _Async_state_impl
  存函式，wait 時執行          多一個 std::thread _M_thread
                            解構子：if (joinable()) _M_thread.join();
```

三件事可以從這張圖推出來：

- **「解構會阻塞」來自狀態的型別**。`future` 解構時把 `shared_ptr` 的計數減一；歸零才摧毀狀態，而 async 的狀態在解構子裡 `join`。其他狀態沒有 thread 可 join，所以不等。
- **每個結果有成本**：一次 heap 配置、參考計數的原子操作，以及可能的 futex 睡眠與喚醒（futex 是 Linux 讓 thread 在某個整數上睡覺的系統呼叫，見 [Ch 33](./33-futex.md)）。`launch::async` 還要加上建立 thread。所以不要對極小的工作用它。
- **`std::async` 在 libstdc++ 沒有 thread pool**。每次呼叫都是一條新 thread，連續呼叫一萬次就會嘗試建立一萬條。MSVC 的實作據其文件是使用 Windows thread pool，這是平台差異；本課以 Linux 為準。

## broken_promise 與其他誤用

```cpp
// broken.cpp — future_error 的四種常見情況
#include <cstdio>
#include <future>

template <typename F>
void show(const char* what, F f) {
    try { f(); }
    catch (const std::future_error& e) { std::printf("%-18s %s\n", what, e.code().message().c_str()); }
}

int main() {
    show("dropped promise", [] {
        std::future<int> fut;
        { std::promise<int> p; fut = p.get_future(); }   // 沒 set_value 就解構
        fut.get();
    });
    show("set twice", [] { std::promise<int> p; p.set_value(1); p.set_value(2); });
    show("get_future twice", [] {
        std::promise<int> p; auto a = p.get_future(); auto b = p.get_future();
    });
    show("get twice", [] {
        std::promise<int> p; p.set_value(1);
        auto f = p.get_future(); f.get(); f.get();       // 標準：UB；libstdc++ 會丟例外
    });
}
```

```text
dropped promise    Broken promise
set twice          Promise already satisfied
get_future twice   Future already retrieved
get twice          No associated state
```

**broken promise** 最有實務價值：promise 還沒交件就解構時，它會自動放進一個錯誤，讓等待的人收到例外，而不是永遠睡下去。這是 RAII 帶來的好處；自己用 mutex 與旗標拼的版本，worker 提早離開就會讓等待者卡死。

最後一項要小心：對 `valid()` 為 `false` 的 future 呼叫 `get()`，標準定義為 undefined behavior，只是建議實作丟例外。libstdc++ 會丟，但不要寫依賴它的程式碼。

## shared_future：很多人等同一個結果

`future` 只能取一次。要讓多條 thread 都拿到，用 `share()` 轉成 `shared_future`：

```cpp
// shared.cpp — 多個等待者共用一個結果
#include <cstdio>
#include <future>
#include <string>
#include <thread>
#include <vector>

int main() {
    std::promise<std::string> prom;
    std::shared_future<std::string> cfg = prom.get_future().share();
    {
        std::vector<std::jthread> ts;
        for (int i = 0; i < 3; ++i)
            ts.emplace_back([cfg, i] {                   // 每條 thread 一份自己的複本
                const std::string& s = cfg.get();        // 可以呼叫很多次
                std::printf("thread %d sees %s\n", i, s.c_str());
            });
        prom.set_value("config-v1");
    }
}
```

```text
thread 2 sees config-v1
thread 0 sees config-v1
thread 1 sees config-v1
```

- `shared_future` 可以複製，`get()` 回傳 `const&`，可以呼叫多次。
- 每條 thread 拿**自己的複本**（`[cfg, i]`）。多條 thread 對「同一個 `shared_future` 物件」操作需要另外同步，各自的複本指向同一份狀態則是安全的。
- 若 `get()` 得到的是可變物件的指標，指向的內容仍要自己保護。

它也能當一次性的「起跑信號」：大家等 `shared_future<void>`，主執行緒 `set_value()` 一次放行全部。C++20 有更直接的 `latch`，見 [Ch 17](./17-cpp20-sync-primitives.md)。

## 對比與取捨

| 工具 | 誰決定在哪跑 | 自動傳例外 | future 解構會等？ | 適用情境 |
|---|---|---|---|---|
| `std::async(launch::async)` | 標準庫，新 thread | 是 | **會** | 少量、耗時的工作 |
| `std::packaged_task` | 你 | 是 | 不會 | thread pool、事件迴圈 |
| `std::promise` | 你 | 手動 `set_exception` | 不會 | 結果由 callback 或多段流程產生 |
| mutex + cv | 你 | 自己做 | 不適用 | 會變動多次的狀態、佇列 |

`std::future` 沒有的東西也要知道：標準版本沒有 `then()`（完成後接著做），沒有「等任一個完成」，也不能取消。需要組合非同步流程時，看 [Ch 42](./42-coroutine-async.md) 的 coroutine，或 Boost、folly 等函式庫。

## 踩雷集錦

1. **`std::async(f);` 當成「射後不理」**：回傳的 future 立刻解構，等於同步呼叫。需要真正的背景工作，請用有明確擁有者的 `jthread` 或 pool。

2. **不寫 policy，卻依賴 thread-local 或鎖的行為**：deferred 時任務在呼叫 `get()` 的 thread 執行。如果你呼叫 `get()` 時正持有任務也要拿的鎖，平常沒事，退回 deferred 時就是 deadlock。

3. **在 `get()` 上等待一個永遠不會排到的任務**：pool 裡的任務等待同一個 pool 的另一個任務，可能把所有 worker 都占滿，見練習 B。

4. **一個一個 `get()`，第一個就丟例外**：迴圈提早結束，後面 future 的錯誤都沒看到。若是 async 的 future，解構時還會逐一等完，所以錯誤要延遲一陣子才浮現。需要完整資訊時，每個 `get()` 各自包 `try`。

5. **`set_value` 之後立刻銷毀共用資料**：`get()` 返回只代表結果已就緒，不代表 thread 函式已經結束。`set_value` 之後若還存取區域變數的 reference，仍可能懸空。要等 thread 結束就 `join`。

## 進階：再往深一層

- **`set_value_at_thread_exit`**：等到 thread 結束、thread-local 物件都解構之後才讓狀態就緒，用來處理上面第 5 點。
- **`std::exception_ptr` 可以單獨使用**：收集多個 worker 的例外、最後在主執行緒用 `std::rethrow_exception` 丟出。
- **取消**：`future` 沒有取消機制，但可以把 [Ch 15](./15-cv-stop-token.md) 的 `stop_token` 當成參數傳進任務，由任務自己檢查。
- **例外物件的共享**：多個 `shared_future` 重新丟出時，可能指向同一個例外物件。以 `const&` 捕捉、不要修改它。

## 動手練習

1. 把 `psum.cpp` 的 `std::launch::async` 改成 `std::launch::deferred`，在 `sum_range` 印出 thread id，確認它們都在 main 上執行。
2. 把 `fs.push_back(std::async(...))` 改成在同一行直接 `.get()`，結果仍然正確，但平行度變成多少？
3. 用 `promise<void>` 與 `shared_future<void>` 寫一個起跑信號，讓四條 thread 同時開始。

## 本章重點整理

- promise 是寫入端、future 是讀取端，中間是 heap 上的共享狀態；值與例外走同一條路。
- `packaged_task` 綁定函式與 promise，但不決定在哪裡執行，因此適合 thread pool。
- `std::async` 請明寫 `launch::async`，而且一定要把 future 存下來。
- 只有來自 `std::async` 的 future 會在解構時等待；promise 沒交件就解構，對方會收到 `broken_promise`。

## 自我檢核

- [ ] 不看筆記，解釋為什麼連續兩行 `std::async(std::launch::async, job);` 會循序執行
- [ ] 能說明委員會為什麼讓這種 future 在解構時阻塞，以及批評者的理由
- [ ] 能說出不寫 launch policy 時，哪種情況會讓只在生產環境出現的 deadlock 發生
- [ ] 如果要設計 thread pool 的 `submit()`，能說出為什麼選 `packaged_task` 而不是 `async`
- [ ] 能解釋 worker 提早離開時，等待 future 的人會看到什麼

## 延伸閱讀

### 標準與提案

- **[[futures.async]](https://eel.is/c++draft/futures.async) 與 [[futures.state]](https://eel.is/c++draft/futures.state)** — C++ 標準草案
  - **讀哪裡**：前者的 policy 說明與 Synchronization 段落；後者談「釋放共享狀態」的那幾條
  - **學到什麼**：「解構可能阻塞」的三個條件，對應本章陷阱二
- **[N3679: Async() future destructors must wait](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2013/n3679.html)** — Hans Boehm（WG21，2013）
  - **讀哪裡**：全文，重點是開頭的範例
  - **學到什麼**：不等待會造成什麼具體災難。這是「支持阻塞」一方的論述

### 論文

- **[Promises: Linguistic Support for Efficient Asynchronous Procedure Calls in Distributed Systems](https://www.heather.miller.am/teaching/cs7680/pdfs/liskov1988.pdf)** — Barbara Liskov 與 Liuba Shrira，PLDI 1988
  - **核心貢獻**：提出有型別、會傳遞例外的 promise，讓呼叫者可以先做別的事、之後再領結果
  - **讀哪裡**：前兩節的動機與語意；後面是 Argus 語言的細節，可跳過
  - **和本章的關聯**：`future::get()` 重新丟出例外的設計，在這裡已經看得到

### 文章

- **[std::futures from std::async aren't special!](https://scottmeyers.blogspot.com/2013/03/stdfutures-from-stdasync-arent-special.html)** — Scott Meyers（2013）
  - **讀哪裡**：全文與留言討論
  - **學到什麼**：阻塞行為屬於共享狀態，不屬於 `future` 型別，和本章的繼承圖互相對照

### 書籍

- **《Effective Modern C++》** — Scott Meyers（O'Reilly，2014）
  - **讀哪裡**：Item 35–38，談 async、launch policy、thread 與 future 的解構
  - **學到什麼**：更多實務判準。以 C++11/14 為準，沒有 `jthread`，其餘論點仍然適用

future 處理「一個結果」。下一章看 C++20 補上的協調工具：限制數量、等大家到齊、一回合一回合前進。

→ [Ch 17 C++20 的 semaphore、latch 與 barrier](./17-cpp20-sync-primitives.md)
