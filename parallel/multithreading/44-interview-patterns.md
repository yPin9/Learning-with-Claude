# Ch 44 — 面試題型總整理

> **目標**：能在白板或編輯器前，於 20–30 分鐘內寫出七種常見的並行題，說明它為什麼正確，並接得住「如果……呢」的追問。

> **環境**：WSL2 Ubuntu 22.04、g++ 11.4、`-std=c++20 -Wall -Wextra -O2 -g -pthread`。七題解答都編譯執行過，也都用 TSan（`setarch -R`）跑過，沒有警告。

## 為什麼需要這個？

並行題受面試官歡迎，是因為它很難靠背答案過關。程式跑起來對，不代表它是對的，所以面試官看的是你**怎麼論證**。

常見的失敗不是不會寫，而是：一拿到題目就寫 code，沒問清楚關閉時怎麼辦；wait 寫成 `if`；被問「為什麼這裡不會漏掉通知」時答不出來。這一章把整門課壓縮成一套可以重複使用的解題流程，再用七題練習它。

## 先建立直覺

幾乎每一題都能化成同一張表。先填表，再寫 code：

```text
┌ 共享狀態 ────── 哪些變數被多個 thread 碰？
├ 不變條件 ────── 鎖放開時，什麼一定成立？（Ch 12）
├ 誰要等什麼 ──── 每一種等待寫成一個布林條件
├ 誰改變條件 ──── 改完要通知誰？一個還是全部？
└ 怎麼結束 ────── 關閉、取消、例外時，等待的人怎麼醒？
```

以 blocking queue 為例：共享狀態是 queue 與 closed；不變條件是「大小不超過容量」；取的人等「不空或已關閉」；放的人等「不滿或已關閉」；關閉時叫醒所有人。表填完，程式就幾乎寫完了。

### 作答流程

1. **先問規格**（1–2 分鐘）：幾個 producer 和 consumer？有沒有容量？要不要關閉？要不要公平？
2. **填上面那張表**，說給面試官聽。
3. **先寫一把 mutex 加 condition variable 的版本**。正確而且好講，優於寫到一半的 lock-free。
4. **自己提出測試方式**：總和檢查、TSan、壓力測試（[Ch 19](./19-thread-sanitizer.md)、[Ch 22](./22-stress-reproduce.md)）。
5. **最後才談最佳化**，而且先說要量什麼（[Ch 40](./40-false-sharing-contention.md)）。

## 底層機制：為什麼「mutex 加 condvar」幾乎能解所有題

這個組合稱為 **monitor**：狀態藏在物件裡，每個公開函式先上鎖，條件不成立就等。它好論證，是因為三件事由機制保證：

```text
wait(lk, 條件)
  ├─ 檢查條件 ──成立──▶ 帶著鎖離開
  └─ 不成立：「解鎖並睡著」對通知者來說是一個不可分割的步驟
        │                 ▲
        ▼                 │ 醒來重新上鎖，回到檢查
   被 notify 或假喚醒 ─────┘
```

- **檢查和睡著之間沒有縫隙**：改條件的人必須拿同一把鎖，所以不會在你檢查完、還沒睡著時溜過去。這是「不會漏掉通知」的標準答案（[Ch 7](./07-condition-variable.md)）。
- **離開 `wait` 時條件一定成立**，而且你持有鎖，所以接下來的動作可以放心依賴它。
- **unlock 與下一次 lock 之間有 happens-before**，資料可見性不必另外處理（[Ch 27](./27-memory-model.md)）。

## 手寫題

每題先自己寫，再展開解答。

### 題 1：Blocking queue

> 實作有容量上限的 queue。滿了 `push` 要等，空了 `pop` 要等。`close()` 之後不能再放，但已在裡面的要能取完。

對應：[Ch 7](./07-condition-variable.md)、[Ch 15](./15-cv-stop-token.md)、[練習 A](./practice-a-bounded-buffer.md)。

<details>
<summary>解答</summary>

```cpp
#include <cassert>
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <mutex>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <thread>
#include <vector>

template <class T>
class BlockingQueue {
    std::mutex m_;
    std::condition_variable not_empty_, not_full_;
    std::deque<T> q_;
    const std::size_t cap_;
    bool closed_ = false;
public:
    explicit BlockingQueue(std::size_t cap) : cap_(cap) {
        if (cap == 0) throw std::invalid_argument("capacity must be > 0");
    }
    bool push(T v) {                              // false：queue 已關閉，沒放進去
        std::unique_lock lk(m_);
        not_full_.wait(lk, [&] { return closed_ || q_.size() < cap_; });
        if (closed_) return false;
        q_.push_back(std::move(v));
        lk.unlock();
        not_empty_.notify_one();
        return true;
    }
    std::optional<T> pop() {                      // nullopt：已關閉而且清空
        std::unique_lock lk(m_);
        not_empty_.wait(lk, [&] { return closed_ || !q_.empty(); });
        if (q_.empty()) return std::nullopt;
        T v = std::move(q_.front());
        q_.pop_front();
        lk.unlock();
        not_full_.notify_one();
        return v;
    }
    void close() {
        { std::lock_guard g(m_); closed_ = true; }
        not_empty_.notify_all();                  // 狀態是永久的，兩邊的人全部要醒
        not_full_.notify_all();
    }
};
int main() {
    BlockingQueue<int> q(4);
    constexpr int kPer = 50000, kProd = 4, kCons = 3;
    std::vector<long> sums(kCons), counts(kCons);
    {
        std::vector<std::jthread> cons;
        for (int c = 0; c < kCons; ++c)
            cons.emplace_back([&, c] {
                long s = 0, n = 0;
                while (auto v = q.pop()) { s += *v; ++n; }
                sums[c] = s; counts[c] = n;
            });
        {
            std::vector<std::jthread> prod;
            for (int p = 0; p < kProd; ++p)
                prod.emplace_back([&, p] { for (int i = 0; i < kPer; ++i) q.push(p * kPer + i); });
        }                                         // 所有 producer join
        q.close();
    }
    long n = std::accumulate(counts.begin(), counts.end(), 0L);
    long s = std::accumulate(sums.begin(), sums.end(), 0L);
    long N = kPer * kProd;
    std::printf("count=%ld/%ld sum_ok=%d push_after_close=%d\n", n, N, s == N * (N - 1) / 2, q.push(1));
}
```

```text
count=200000/200000 sum_ok=1 push_after_close=0
```

</details>

**評分重點**

- `wait` 有帶條件，不是裸的 `wait(lk)`，也不是 `if`。
- `close` 用 `notify_all`，兩個 condvar 都要通知。
- `pop` 回傳 `optional`，讓「取到值」與「結束了」分得開，而不是分成 `empty()` 加 `front()` 兩個呼叫（[Ch 18](./18-thread-safe-interfaces.md)）。

**追問**

- *為什麼用兩個 condvar？* 用一個也能做對，但必須 `notify_all`；只用 `notify_one` 可能叫醒同類的人，該醒的沒醒。
- *能不能先解鎖再 notify？* 可以，條件在鎖內就改好了。但要確定 queue 不會在解鎖後、notify 前被別人解構。
- *`T` 的移動建構會丟例外怎麼辦？* `pop` 可能取出一半而遺失元素。常見做法是要求 `T` 的移動不丟例外，並寫進文件。

### 題 2：讀寫鎖

> 用 mutex 與 condvar 實作：多個讀者可同時進入，寫者獨占。不要讓寫者餓死。

對應：[Ch 9](./09-rwlock.md)。

<details>
<summary>解答</summary>

```cpp
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <shared_mutex>
#include <thread>
#include <vector>

class RwLock {                                    // 寫者優先
    std::mutex m_;
    std::condition_variable rd_, wr_;
    int readers_ = 0, waiting_writers_ = 0;
    bool writer_ = false;
public:
    void lock_shared() {
        std::unique_lock lk(m_);
        rd_.wait(lk, [&] { return !writer_ && waiting_writers_ == 0; });
        ++readers_;
    }
    void unlock_shared() {
        std::unique_lock lk(m_);
        if (--readers_ == 0) wr_.notify_one();
    }
    void lock() {
        std::unique_lock lk(m_);
        ++waiting_writers_;
        wr_.wait(lk, [&] { return !writer_ && readers_ == 0; });
        --waiting_writers_;
        writer_ = true;
    }
    void unlock() {
        std::unique_lock lk(m_);
        writer_ = false;
        if (waiting_writers_ > 0) wr_.notify_one();
        else rd_.notify_all();
    }
};
int main() {
    RwLock rw;
    long a = 0, b = 0;                            // 不變條件：a == b
    std::atomic<int> torn{0}, inside{0}, peak{0};
    {
        std::vector<std::jthread> ts;
        for (int w = 0; w < 2; ++w)
            ts.emplace_back([&] { for (int i = 0; i < 20000; ++i) { std::unique_lock g(rw); ++a; ++b; } });
        for (int r = 0; r < 4; ++r)
            ts.emplace_back([&] {
                for (int i = 0; i < 20000; ++i) {
                    std::shared_lock g(rw);
                    int now = ++inside, p = peak.load();
                    while (now > p && !peak.compare_exchange_weak(p, now)) { }
                    if (a != b) ++torn;
                    --inside;
                }
            });
    }
    std::printf("a=%ld b=%ld torn=%d peak_readers>1:%d\n", a, b, torn.load(), peak.load() > 1);
}
```

```text
a=40000 b=40000 torn=0 peak_readers>1:1
```

`torn` 是讀者看到 `a != b` 的次數；`peak_readers>1:1` 表示確實有多個讀者同時在裡面，不是退化成互斥鎖。

</details>

**評分重點**

- 有記錄「等待中的寫者」，新讀者因此會讓路。
- `unlock_shared` 只有最後一個讀者需要通知。
- 測試有驗證讀者真的能並行。只測互斥，一把普通的 mutex 也會通過。

**追問**

- *這樣誰會餓死？* 換成讀者：寫者源源不絕時，讀者進不來。折衷是讓寫者離開時先放行一批已在等的讀者。
- *同一個 thread 重複取得讀鎖會怎樣？* 如果中間有寫者開始等待，第二次取得會等寫者，寫者等第一次的讀鎖釋放，形成 deadlock。
- *什麼時候讀寫鎖比 mutex 慢？* 臨界區很短時。讀者也要改計數，那條 cache line 照樣在核心間搬。

### 題 3：Thread pool

> 固定 N 個 worker，`submit(f)` 回傳 future，解構時做完剩下的工作。

對應：[Ch 16](./16-future-promise-async.md)、[練習 B](./practice-b-thread-pool.md)。

<details>
<summary>解答</summary>

```cpp
#include <condition_variable>
#include <cstdio>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <queue>
#include <stdexcept>
#include <thread>
#include <type_traits>
#include <vector>

class ThreadPool {
    std::mutex m_;
    std::condition_variable cv_;
    std::queue<std::function<void()>> q_;
    bool stop_ = false;
    std::vector<std::jthread> ws_;                // 放最後：最先解構，join 時其他成員還活著
    void run() {
        for (;;) {
            std::unique_lock lk(m_);
            cv_.wait(lk, [&] { return stop_ || !q_.empty(); });
            if (q_.empty()) return;               // stop 且排空
            auto job = std::move(q_.front());
            q_.pop();
            lk.unlock();
            job();                                // 絕不在持鎖時執行使用者的程式
        }
    }
public:
    explicit ThreadPool(unsigned n) {
        if (n == 0) throw std::invalid_argument("n must be > 0");
        for (unsigned i = 0; i < n; ++i) ws_.emplace_back([this] { run(); });
    }
    ~ThreadPool() {
        { std::lock_guard g(m_); stop_ = true; }
        cv_.notify_all();
    }
    template <class F>
    auto submit(F f) -> std::future<std::invoke_result_t<F &>> {
        using R = std::invoke_result_t<F &>;
        // std::function 要求可複製，packaged_task 只能移動，所以用 shared_ptr 包一層
        auto t = std::make_shared<std::packaged_task<R()>>(std::move(f));
        auto fut = t->get_future();
        {
            std::lock_guard g(m_);
            if (stop_) throw std::runtime_error("pool stopped");
            q_.emplace([t] { (*t)(); });
        }
        cv_.notify_one();
        return fut;
    }
};
int main() {
    std::vector<std::future<long>> fs;
    long sum = 0;
    {
        ThreadPool p(4);
        for (long i = 0; i < 1000; ++i) fs.push_back(p.submit([i] { return i * i; }));
        auto bad = p.submit([]() -> int { throw std::runtime_error("boom"); });
        try { bad.get(); } catch (const std::exception &e) { std::printf("caught: %s\n", e.what()); }
    }                                             // 解構：排空後 join
    for (auto &f : fs) sum += f.get();
    std::printf("sum=%ld expected=%ld\n", sum, 999L * 1000 * 1999 / 6);
}
```

```text
caught: boom
sum=332833500 expected=332833500
```

</details>

**評分重點**

- `job()` 在鎖外執行。放在鎖內，整個 pool 就變成單 thread，工作裡再 `submit` 還會 deadlock。
- 例外走 future 傳回去。`packaged_task` 會接住它；直接執行裸函式的話，例外逃出 thread 會呼叫 `std::terminate`。
- 成員宣告順序：`ws_` 在最後，所以最先解構並 join，此時 mutex 與 queue 還在。

**追問**

- *工作裡等另一個工作的 future 會怎樣？* 所有 worker 都在等，沒有人執行被等的工作，deadlock。可以讓等待的人幫忙執行，這正是 [Final Project](./final-project-work-stealing-scheduler.md) 的主題。
- *queue 沒有上限有什麼問題？* 生產比消費快時記憶體無限增長。加上限後要決定：阻塞、拒絕，還是由呼叫者自己執行。
- *N 設多少？* CPU 密集接近核心數；會阻塞的工作要更多，或改用非阻塞 I/O（[Ch 42](./42-coroutine-async.md)）。

### 題 4：交替印出

> K 個 thread 輪流印出 1 到 N，順序必須正確。

對應：[Ch 7](./07-condition-variable.md)、[Ch 8](./08-semaphore.md)、[Ch 17](./17-cpp20-sync-primitives.md)。

<details>
<summary>解答</summary>

```cpp
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <semaphore>
#include <string>
#include <thread>
#include <vector>

std::string by_cv(int k, int n) {                 // k 個 thread 輪流輸出 1..n
    std::mutex m; std::condition_variable cv; int next = 1; std::string out;
    {
        std::vector<std::jthread> ts;
        for (int id = 0; id < k; ++id)
            ts.emplace_back([&, id] {
                for (;;) {
                    std::unique_lock lk(m);
                    cv.wait(lk, [&] { return next > n || (next - 1) % k == id; });
                    if (next > n) return;
                    out += std::to_string(next++) + ' ';
                    cv.notify_all();              // 等的條件各不相同，notify_one 可能叫錯人
                }
            });
    }
    return out;
}
std::string by_sem(int n) {                       // 兩個 thread：各自一個 semaphore
    std::binary_semaphore odd{1}, even{0}; std::string out;
    {
        std::jthread a([&] { for (int i = 1; i <= n; i += 2) { odd.acquire();  out += std::to_string(i) + ' '; even.release(); } });
        std::jthread b([&] { for (int i = 2; i <= n; i += 2) { even.acquire(); out += std::to_string(i) + ' '; odd.release(); } });
    }
    return out;
}
int main() {
    std::printf("cv  k=3: %s\n", by_cv(3, 10).c_str());
    std::printf("sem k=2: %s\n", by_sem(10).c_str());
    std::string want;
    for (int i = 1; i <= 500; ++i) want += std::to_string(i) + ' ';
    int bad = 0;
    for (int r = 0; r < 50; ++r) bad += by_cv(4, 500) != want || by_sem(500) != want;
    std::printf("50 rounds, wrong=%d\n", bad);
}
```

```text
cv  k=3: 1 2 3 4 5 6 7 8 9 10 
sem k=2: 1 2 3 4 5 6 7 8 9 10 
50 rounds, wrong=0
```

</details>

**評分重點**

- 條件寫成「輪到我」，而且包含結束條件，否則最後幾個 thread 永遠醒不來。
- 能說明為什麼這裡必須用 `notify_all`。我們把它換成 `notify_one` 實測，K=3 時程式卡住，被 `timeout` 結束：叫醒的可能不是下一個該印的人，他檢查後又睡回去，通知就用掉了。
- semaphore 版的初始值是 1 和 0，它們決定誰先。

**追問**

- *`notify_all` 叫醒 K 個人只有一個有用，怎麼改進？* 每個 thread 一個 condvar 或 semaphore，直接交棒給下一個人。
- *這個程式有平行度嗎？* 沒有，它完全循序，會比單執行緒慢。這題考的是同步，不是效能。能主動說出這點是加分。

### 題 5：H2O

> 每個 thread 是一個 H 或 O。湊齊兩個 H 和一個 O 才能一起通過，而且同一個分子的三個 `bond()` 都完成後，下一個分子才能開始。

對應：[Ch 10](./10-barrier-once-tls.md)、[Ch 17](./17-cpp20-sync-primitives.md)。

<details>
<summary>解答</summary>

```cpp
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

class H2O {
    std::mutex m_;
    std::condition_variable h_cv_, o_cv_, gen_cv_;  // 等 H 名額、等 O 名額、等分子完成
    int h_ = 0, o_ = 0;                           // 目前這個分子已經收了幾個
    int bonded_ = 0;                              // 其中幾個已經做完 bond()
    unsigned long gen_ = 0;                       // 第幾個分子
    template <class F> void join(std::condition_variable &cv, int &count, int limit, F bond) {
        std::unique_lock lk(m_);
        cv.wait(lk, [&] { return count < limit; });    // 名額滿了：等下一個分子
        ++count;
        lk.unlock();
        bond();                                   // 使用者的程式在鎖外執行
        lk.lock();
        if (++bonded_ == 3) {                     // 最後一個做完的人開新的一輪
            h_ = o_ = bonded_ = 0;
            ++gen_;
            gen_cv_.notify_all();                 // 同一分子的另外兩個人
            h_cv_.notify_one(); h_cv_.notify_one();
            o_cv_.notify_one();                   // 下一個分子：2 個 H、1 個 O
        } else {
            gen_cv_.wait(lk, [&, g = gen_] { return gen_ != g; });
        }
    }
public:
    template <class F> void hydrogen(F bond) { join(h_cv_, h_, 2, bond); }
    template <class F> void oxygen(F bond)   { join(o_cv_, o_, 1, bond); }
};
int main() {
    constexpr int kMol = 200;
    int bad = 0;
    for (int r = 0; r < 10; ++r) {
        H2O w; std::mutex m; std::string out;
        auto put = [&](char c) { return [&, c] { std::lock_guard g(m); out += c; }; };
        {
            std::vector<std::jthread> ts;
            for (int i = 0; i < kMol * 2; ++i) ts.emplace_back([&] { w.hydrogen(put('H')); });
            for (int i = 0; i < kMol; ++i)     ts.emplace_back([&] { w.oxygen(put('O')); });
        }
        for (std::size_t i = 0; i < out.size(); i += 3) {
            int h = 0;
            for (int j = 0; j < 3; ++j) h += out[i + j] == 'H';
            bad += h != 2;
        }
        if (r == 0) std::printf("first molecules: %s\n", out.substr(0, 18).c_str());
    }
    std::printf("molecules=%d bad=%d\n", kMol * 10, bad);
}
```

```text
first molecules: HHOHHOHHOHOHHHOHHO
molecules=2000 bad=0
```

輸出每三個字元一組，組內順序不拘，但必定是兩個 H 一個 O。

</details>

**評分重點**

- 用 `gen_`（世代編號）判斷「我的分子完成了沒」。如果改成等 `bonded_ == 0`，下一個分子可能已經讓它變成 1，較慢醒來的人就得再等一輪；如果後面湊不齊，他就永遠出不來，明明自己的分子早已完成。
- `bond()` 是外部程式，在鎖外呼叫。
- 能說出三種等待分開後，`notify_one` 為什麼夠：新的一輪剛好放出 2 個 H 與 1 個 O 的名額，就算名額被新來的人先拿走，被叫醒的人再睡回去也不會漏，因為名額沒有空著。

**追問**

- *用 semaphore 加 barrier 能不能更短？* 可以：H 的名額 2、O 的名額 1，拿到名額後 `bond()`，在 3 人的 `std::barrier` 會合，再還名額。我們寫過也跑過這個版本，結果正確。但 libstdc++ 的 `counting_semaphore::acquire` 有一個在競爭下可能永遠睡著的已知問題（PR104928，2025 年才有修補），本課的 gcc 11 早於該修補，所以主解答用 mutex 加 condvar。
- *H 的數量不是 O 的兩倍會怎樣？* 多出來的 thread 永遠等待。要加上取消機制。

### 題 6：Singleton

> 執行緒安全的延遲初始化。

對應：[Ch 10](./10-barrier-once-tls.md)、[Ch 28](./28-memory-orders.md)。

<details>
<summary>解答</summary>

```cpp
#include <atomic>
#include <cstdio>
#include <mutex>
#include <set>
#include <thread>
#include <vector>

struct Config { static inline std::atomic<int> built{0}; int v; Config() : v(7) { ++built; } };

Config &meyers() { static Config c; return c; }   // 首選：C++11 起保證只初始化一次

Config *dclp() {                                  // 考 memory order 用的 double-checked locking
    static std::atomic<Config *> p{nullptr};
    static std::mutex m;
    Config *c = p.load(std::memory_order_acquire);
    if (!c) {
        std::lock_guard g(m);
        c = p.load(std::memory_order_relaxed);
        if (!c) { c = new Config; p.store(c, std::memory_order_release); }
    }
    return c;                                     // 刻意不釋放：活到行程結束
}
template <class F> void check(const char *name, F get) {
    Config::built = 0;
    std::mutex m; std::set<Config *> seen;
    { std::vector<std::jthread> ts;
      for (int i = 0; i < 32; ++i) ts.emplace_back([&] { Config *c = get(); std::lock_guard g(m); seen.insert(c); }); }
    std::printf("%-6s built=%d distinct=%zu\n", name, Config::built.load(), seen.size());
}
int main() { check("meyers", [] { return &meyers(); }); check("dclp", dclp); }
```

```text
meyers built=1 distinct=1
dclp   built=1 distinct=1
```

</details>

**評分重點**

- 先寫函式內的 `static`。C++11 起，標準保證多個 thread 同時進入時只初始化一次，其他人會等它完成。
- 如果被要求寫 double-checked locking（先不上鎖檢查，沒有才上鎖再查一次），指標必須是 atomic，用 release 發布、acquire 讀取。

**追問**

- *指標不用 atomic 會怎樣？* 這是 data race，undefined behavior。具體的壞法是：另一個 thread 看到非空指標，卻還看不到物件內容，因為「寫指標」可能比「寫內容」先被看見。
- *x86 上不加 acquire／release 好像也沒事？* x86 不會重排這兩種寫入，但**編譯器會**（[Ch 25](./25-store-buffer-reordering.md)、[Ch 29](./29-fences-x86-arm.md)）。
- *建構函式丟例外呢？* 函式內 `static` 會視為尚未初始化，下一個進來的人再試一次。
- *你會用 singleton 嗎？* 說出缺點：隱藏的相依、難測試、解構順序。能傳參數就傳參數。

### 題 7：Rate limiter

> 限制每秒最多 R 次，允許累積最多 B 次的突發。

對應：[Ch 6](./06-mutex.md)、[Ch 41](./41-scalable-design.md)。

想像一個桶子，每秒滴進 R 個 token，最多裝 B 個。每個請求拿走一個，沒有就拒絕。這叫 token bucket。

<details>
<summary>解答</summary>

```cpp
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>

class TokenBucket {
    using Clock = std::chrono::steady_clock;      // 單調時鐘：不受校時影響
    std::mutex m_;
    const double rate_, burst_;                   // 每秒補幾個、最多存幾個
    double tokens_;
    Clock::time_point last_;
public:
    TokenBucket(double rate, double burst, Clock::time_point t0 = Clock::now())
        : rate_(rate), burst_(burst), tokens_(burst), last_(t0) {
        if (!(rate > 0) || !(burst >= 1)) throw std::invalid_argument("bad rate/burst");
    }
    bool try_acquire(Clock::time_point now) {     // 時間由外部傳入，測試才不必 sleep
        std::lock_guard g(m_);
        if (now > last_) {                        // 較舊的 now 可能較晚搶到鎖，不可倒退
            std::chrono::duration<double> dt = now - last_;
            tokens_ = std::min(burst_, tokens_ + dt.count() * rate_);
            last_ = now;
        }
        if (tokens_ < 1) return false;
        tokens_ -= 1;
        return true;
    }
    bool try_acquire() { return try_acquire(Clock::now()); }
};
int main() {
    using namespace std::chrono_literals;
    auto t0 = std::chrono::steady_clock::now();
    TokenBucket b(10, 5, t0);                     // 每秒 10 個，最多累積 5 個
    auto burst = [&](auto t) { int n = 0; for (int i = 0; i < 20; ++i) n += b.try_acquire(t); return n; };
    std::printf("t=0ms:%d ", burst(t0));
    std::printf("t=250ms:%d ", burst(t0 + 250ms));
    std::printf("t=10s:%d ", burst(t0 + 10s));
    std::printf("clock back:%d\n", burst(t0 + 5s));

    TokenBucket c(1000, 50);
    std::atomic<int> ok{0};
    auto s = std::chrono::steady_clock::now();
    { std::vector<std::jthread> ts;
      for (int i = 0; i < 8; ++i) ts.emplace_back([&] {
          while (std::chrono::steady_clock::now() - s < 500ms) ok += c.try_acquire(); }); }
    std::chrono::duration<double> d = std::chrono::steady_clock::now() - s;
    std::printf("8 threads: granted=%d limit=%.0f\n", ok.load(), 50 + d.count() * 1000 + 1);
}
```

```text
t=0ms:5 t=250ms:2 t=10s:5 clock back:0
8 threads: granted=542 limit=560
```

第一行可以手算：起始 5 個用完；250 ms 補 2.5 個，只能放行 2 次；10 秒補滿到上限 5；時間倒退時不補。

</details>

**評分重點**

- **不需要背景 thread 來補 token**，取用時依經過時間計算即可。
- 用單調時鐘 `steady_clock`。系統時鐘被校正時會跳動。
- 時間由參數傳入，測試就不必真的等待。
- 處理 `now` 比 `last_` 舊的情況：thread 先讀時間、後搶到鎖，順序可能顛倒。

**追問**

- *要能阻塞等待而不是拒絕？* 計算還差多少時間，在鎖外睡，醒來再檢查。
- *每個使用者一個 bucket，有百萬使用者？* 分片的 map（Ch 41），加上清掉久未使用的項目。
- *多台機器共用一個限制？* 這已經不是 thread 的問題，需要共享的儲存或把配額分給各台，並接受誤差。

## 觀念題

先蓋住右欄，自己說 30 秒。

| 問題 | 回答要點 | 章節 |
|---|---|---|
| Process 和 thread 差在哪？ | 位址空間是否共享；共享帶來便利，也帶來 race；隔離性不同 | [Ch 2](./02-process-vs-thread.md) |
| Race condition 等於 data race 嗎？ | 不等於。前者是結果取決於時序；後者是未同步的衝突存取，屬 UB。全用 atomic 仍可能有前者 | [Ch 4](./04-race-condition.md) |
| `volatile` 能用來同步嗎？ | 不能。不保證原子性，也不建立 happens-before | [Ch 26](./26-atomics-cas.md) |
| Deadlock 的四個條件？怎麼破？ | 互斥、持有並等待、不可搶奪、循環等待；最實用的是固定上鎖順序或 `scoped_lock` | [Ch 11](./11-deadlock-liveness.md) |
| `wait` 為什麼要放在迴圈？ | 假喚醒，而且醒來到拿到鎖之間，條件可能又被別人改掉 | [Ch 7](./07-condition-variable.md) |
| Mutex 和 semaphore？ | mutex 有擁有者，上鎖的人解鎖；semaphore 是計數，誰都能 release | [Ch 8](./08-semaphore.md) |
| Spinlock 何時合適？ | 持有時間極短，而且持有者不會被切走；使用者空間通常不該用 | [Ch 31](./31-spinlock.md) |
| Mutex 沒競爭時貴嗎？ | 只有使用者空間的 atomic 操作，不進 kernel；有競爭才用 futex 睡覺 | [Ch 33](./33-futex.md) |
| acquire／release 保證什麼？ | release 之前的寫入，對讀到該值的 acquire 之後可見；兩邊要成對 | [Ch 28](./28-memory-orders.md) |
| ABA 是什麼？ | CAS 只比值，A 變 B 又變回 A 它看不出來；用版本號或安全的記憶體回收 | [Ch 37](./37-treiber-stack-aba.md) |
| Lock-free 一定比較快嗎？ | 不一定。它保證的是整體有進展，不是速度 | [Ch 35](./35-progress-linearizability.md) |
| False sharing？怎麼發現？ | 不同變數、同一條 line；IPC 低、miss 來自別的核 | [Ch 40](./40-false-sharing-contention.md) |
| 8 核為什麼沒有快 8 倍？ | 循序部分（Amdahl）、鎖、cache 一致性、記憶體頻寬 | [Ch 1](./01-why-concurrency.md)、[Ch 41](./41-scalable-design.md) |
| 怎麼證明沒有 race？ | 測試只能找到 bug。用不變條件論證，再以 TSan、壓力測試、model checking 補強 | [Ch 12](./12-invariants.md)、[Ch 23](./23-model-checking.md) |
| TOCTOU 怎麼修？ | 讓檢查與使用是同一個物件，或交給一個原子操作；不是縮小窗口 | [Ch 43](./43-concurrency-vulnerabilities.md) |

### 找錯題

面試官常給一段 code 要你審查。先自己找，再看答案。

```cpp
class Cache {
    std::mutex m_;
    std::unordered_map<int, std::string> map_;
public:
    bool has(int k) { std::lock_guard g(m_); return map_.count(k); }
    const std::string &get(int k) { std::lock_guard g(m_); return map_[k]; }
    void set(int k, std::string v) { std::lock_guard g(m_); map_[k] = std::move(v); }
};
// 使用：if (cache.has(1)) use(cache.get(1));
```

（這段是供審查的反例，未執行。）

<details>
<summary>答案</summary>

1. **回傳參考**：`get` 解鎖之後，呼叫者還在讀字串，另一個 thread 的 `set` 可以同時改它。這是 data race。應回傳複本，或 `shared_ptr<const std::string>`。
2. **`has` 加 `get` 是 TOCTOU**：若之後加入刪除功能，中間項目可能消失，`map_[k]` 還會默默建立空字串。應合併成一個回傳 `optional` 的操作。
3. **每個函式都有鎖，不代表組合起來安全**（[Ch 18](./18-thread-safe-interfaces.md)）。

</details>

## 對比與取捨

被問「你會選哪個工具」時，用這張表開頭，再補一句理由：

| 需求 | 首選 | 為什麼不選別的 |
|---|---|---|
| 保護幾個相關變數 | `mutex` 加 RAII | 多個 atomic 之間沒有整體的不變條件 |
| 單一計數或旗標 | `atomic` | mutex 能用，但較重 |
| 等待一個條件 | `condition_variable` | 忙等浪費 CPU，`sleep` 輪詢又慢又不準 |
| 等 N 件事做完，一次 | `latch` | barrier 是重複使用的，語意過多 |
| 限制同時數量 | `counting_semaphore` | 用 condvar 也行，但要自己寫計數 |
| 讀多寫少，且臨界區長 | 讀寫鎖或不可變快照 | 臨界區短時，mutex 往往不輸 |
| 傳遞工作 | blocking queue | 共享狀態越少越好論證 |

## 踩雷集錦

1. **一開始就寫 lock-free**：你還要解釋記憶體回收與 memory order，時間通常不夠。先給 mutex 版，被問到再談。
2. **用 `sleep` 讓順序「看起來對」**：這會直接扣分。順序必須來自同步。
3. **說「跑了很多次都沒問題」**：正確的說法是「不變條件是……，每條路徑都維持它；另外我會用 TSan 驗證」。
4. **忘記結束**：worker 永遠睡在 `wait` 裡，程式無法退出。寫完一定要走一遍關閉流程。
5. **不敢說不確定**：memory order 記不清楚時，說「我先用預設的 seq_cst，正確後再考慮放寬」，這是專業的答案。

## 進階：再往深一層

資深職位的追問通常往三個方向走，可以預先準備一段自己的說法：

- **量測**：「你怎麼知道鎖是瓶頸？」說出競爭比例、等待時間、futex 次數，以及你會先改哪裡。
- **失敗模式**：「持有鎖的 thread 當掉呢？」同一行程內通常整個行程一起結束；跨行程的共享 mutex 才需要 robust mutex。
- **演進**：「流量變成十倍呢？」先分片，再減少共享，最後才換演算法。

準備一個**你真的遇過的並行 bug**：症狀、錯誤的第一個猜測、怎麼縮小範圍、根因、如何確認修好、之後加了什麼防止再犯。沒有的話，[練習 C](./practice-c-bug-hunt.md) 與 [練習 F](./practice-f-race-vulnerability.md) 就是你的素材。

## 動手練習

1. 計時 25 分鐘，合上書寫題 1，再用題 1 的 `main` 測試。卡住的地方就是要複習的章節。
2. 把題 5 的 `gen_` 拿掉，改成等 `bonded_ == 0`，用 `timeout 12` 執行。我們跑了三次都**沒有**卡住，因為之後的分子完成時會再次歸零。請畫出會卡住的交錯，再設計一組 H 與 O 的數量讓它現形。這是「測試通過不等於正確」的好例子。
3. 替題 1 加上 `pop_for(timeout)`。超時與關閉要能區分。
4. 找一個人（或錄音）聽你講題 6 的 double-checked locking，限時兩分鐘。

## 本章重點整理

- 先填表：共享狀態、不變條件、誰等什麼、誰通知、怎麼結束。
- mutex 加 condvar 是預設解法，因為它最容易論證。
- 每一題都要能回答：為什麼不會漏通知、為什麼不會 deadlock、怎麼關閉。
- 測試是旁證，論證才是答案。

## 自我檢核

- [ ] 能在 25 分鐘內，不看筆記寫出可關閉的 blocking queue 並說明其不變條件
- [ ] 能說出題 4 用 `notify_one` 會卡住的具體交錯
- [ ] 觀念題的每一列，都能在 30 秒內講完並舉一個例子
- [ ] 拿到一段陌生的並行程式，知道先找哪三個東西
- [ ] 能講出一個自己除錯過的並行 bug，包含一開始猜錯的地方

## 延伸閱讀

### 書籍

- **[The Little Book of Semaphores](https://greenteapress.com/wp/semaphores/)** — Allen B. Downey（免費）
  - **讀哪裡**：先做 rendezvous、barrier、producer-consumer、readers-writers；書中也有 H2O 題
  - **學到什麼**：把同步題拆成可重複使用的小模式。前提是懂 semaphore
- **《Java Concurrency in Practice》** — Brian Goetz 等人（Addison-Wesley，2006）
  - **讀哪裡**：談執行緒安全與組合物件的前幾章。語言是 Java 而且年代較久，但「如何論證一個類別是安全的」仍然適用

### 線上教材

- **[OSTEP：Lock-based Concurrent Data Structures](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-locks-usage.pdf)** — Arpaci-Dusseau
  - **讀哪裡**：計數器、linked list、queue、hash table 四個例子，以及章末習題
  - **和本章的關聯**：面試常見的「把某資料結構變成執行緒安全」就是這一類

### 官方文件

- **[C++ Core Guidelines：CP 小節](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines)**
  - **讀哪裡**：搜尋 `CP.` 開頭的規則，每條都有理由與範例
  - **學到什麼**：審查題的理由可以直接引用。例如持鎖時不要呼叫未知的程式碼

寫得出來，也要攻得破。下一個練習給你一支看起來正常的服務，請你找出它的兩個 race。

→ [練習 F：Race 漏洞分析與修補](./practice-f-race-vulnerability.md)
