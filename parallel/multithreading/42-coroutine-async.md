# Ch 42 — C++20 coroutine 與 async

> **目標**：能說出一條 thread 的實際成本，知道 event loop 與 coroutine 如何用少數 thread 服務大量等待中的工作，並且從 `promise_type` 與 awaiter 開始，自己寫出能跨 thread 的最小 `Task` 與排程器。

> **環境**：WSL2 Ubuntu 22.04、g++ 11.4、`-std=c++20`、glibc 2.35。C++20 只提供 coroutine 的語言機制，標準函式庫沒有附 `Task` 型別，所以本章的型別全部自己寫。

## 為什麼需要這個？

假設你要寫一個聊天伺服器，同時有一萬個使用者連線，絕大多數時間都在發呆。最直覺的寫法是**一條連線一個 thread**：每個 thread 呼叫 `read()`，沒資料就睡著。程式好讀，邏輯由上往下。

代價是一萬個 thread，每個都占資源，但幾乎都在等。1999 年 Dan Kegel 把這個問題稱為 C10K（一萬個 client）。當時的解法是 **event loop**：用一個 thread 等一萬個 fd，誰好了就處理誰。資源省了，但程式得拆成一堆 callback，「讀完標頭再讀內文」這種直線邏輯變成四散的狀態機。

Coroutine 想兩個都要：**寫起來像會阻塞的 thread，跑起來像 event loop**。

## 先建立直覺

一般函式像一通電話：接起來就得講完才能掛。Coroutine 像訊息對話：講到一半可以放著，去做別的事，之後從上次那一句接著講。

```text
Thread 版：每桌一個服務生，站在桌邊等客人點餐
  T1 ─讀──(睡)────────寫─        一萬桌 = 一萬個服務生
  T2 ─(睡)───讀──寫──(睡)─

Coroutine 版：一個服務生，哪桌舉手就去哪桌
  T1 ─A讀─B讀─A寫─C讀─B寫─       一萬桌 = 一萬張「做到哪裡」的便條
```

便條就是 **coroutine frame**：一塊記憶體，記錄區域變數和「下次從哪一行繼續」。

比喻的限制：服務生一次只能服務一桌。如果某桌要他當場煮一道菜（大量計算，或呼叫會阻塞的函式），其他桌全部要等。Coroutine **不會**讓運算變快，它省的是「等待」的成本。

> 如果你對 thread 的 stack 與 context switch 還不熟，先回看 [Ch 2](./02-process-vs-thread.md) 與 [Ch 5](./05-scheduling-context-switch.md)。

## 一條 thread 到底多貴

建立 N 個什麼都不做的 thread，讓它們全部停在同一把鎖上，再量時間與記憶體：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static sem_t done;
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
static void *idle(void *a) { (void)a; sem_post(&done); pthread_mutex_lock(&gate); pthread_mutex_unlock(&gate); return NULL; }
static long field(const char *key) {          /* 從 /proc/self/status 讀一欄（kB） */
    char line[256]; long v = -1; FILE *f = fopen("/proc/self/status", "r");
    while (fgets(line, sizeof line, f))
        if (!strncmp(line, key, strlen(key))) v = atol(line + strlen(key));
    fclose(f); return v;
}
int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 1000;
    pthread_t *t = malloc(n * sizeof *t);
    struct timespec a, b;
    sem_init(&done, 0, 0);
    long rss0 = field("VmRSS:"), vm0 = field("VmSize:");
    pthread_mutex_lock(&gate);                /* 先關門，讓全部 thread 停在裡面 */
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; i < n; i++)
        if (pthread_create(&t[i], NULL, idle, NULL)) { perror("create"); return 1; }
    for (int i = 0; i < n; i++) sem_wait(&done);
    clock_gettime(CLOCK_MONOTONIC, &b);
    double us = (b.tv_sec - a.tv_sec) * 1e6 + (b.tv_nsec - a.tv_nsec) / 1e3;
    printf("n=%d  create=%.1f us/thread  VmSize=+%ld KiB/thread  VmRSS=+%.1f KiB/thread\n",
           n, us / n, (field("VmSize:") - vm0) / n, (double)(field("VmRSS:") - rss0) / n);
    pthread_mutex_unlock(&gate);
    for (int i = 0; i < n; i++) pthread_join(t[i], NULL);
    free(t);
}
```

```text
n=1000  create=108.6 us/thread  VmSize=+8196 KiB/thread  VmRSS=+8.4 KiB/thread
n=10000  create=214.3 us/thread  VmSize=+8196 KiB/thread  VmRSS=+8.3 KiB/thread
```

（`n=1000` 跑三次為 108.6–153.5 us。這是在有其他負載的機器上量的，包含 thread 全部就位的時間，你的數字會不同。）

- **虛擬位址 8 MiB**：glibc 預設依 `ulimit -s` 決定 stack 大小，本機是 8192 KiB，另加 4 KiB 的 guard page（踩到就當掉，用來偵測溢位）。這只是保留位址，不是真的用掉。
- **實際占用約 8 KiB**：只有碰過的 page 才分配實體記憶體。這個數字**不含 kernel 端**：每個 thread 還有自己的 kernel stack 和 `task_struct`，不會顯示在行程的 RSS 裡。

所以「一萬個 thread 會吃掉 80 GB」是誤解，本機開得起來。真正的問題是：每次等待與喚醒都要進 kernel、每次切換都有成本、stack 用深了就不會還回來，而且你很難控制誰先跑。**幾百個 thread 通常沒問題，幾萬個以上就該考慮別的設計。**

對照 coroutine（量法在「進階」）：不含 buffer 的 frame 是 40 bytes，含 512 bytes buffer 的是 552 bytes；一次 resume 加 suspend 的中位數是 3.2 ns，因為它不進 kernel。

## 底層機制：編譯器把函式切成狀態機

函式本體只要出現 `co_await`、`co_yield` 或 `co_return`，它就是 coroutine。編譯器會改寫它，大致變成這樣（概念示意，不是真正的產出）：

```text
Task demo() {                       配置 frame（通常用 operator new）
    A;                              ┌────────────────────────┐
    int v = co_await x;    ──▶      │ resume 函式指標         │
    B(v);                           │ destroy 函式指標        │
}                                   │ promise 物件            │
                                    │ 目前停在第幾個暫停點     │
                                    │ 參數的複本、跨暫停的變數 │
                                    └────────────────────────┘
resume(): switch (停在哪) { case 0: A; ...暫停; case 1: B(v); ... }
```

它是 **stackless** 的：沒有自己的 stack，暫停時只留 frame。因此只能在 coroutine **自己的本體**裡暫停，不能在它呼叫的普通函式裡暫停。相對地，Go 的 goroutine 有自己的 stack，任何深度都能暫停，代價是每個都要管理一塊 stack。C++ 選 stackless，是為了讓成本更低，也不必讓 runtime 介入。

有兩組你要自己提供的東西，名字容易混淆：

| 角色 | 負責什麼 | 關鍵函式 |
|---|---|---|
| **promise_type** | 這個 coroutine 的**一生**：建立、開始、結束、例外 | `get_return_object`、`initial_suspend`、`final_suspend`、`return_void`／`return_value`、`unhandled_exception` |
| **awaiter** | **一次等待**：要不要停、停下來時做什麼、醒來給什麼值 | `await_ready`、`await_suspend`、`await_resume` |

`promise_type` 和 [Ch 16](./16-future-promise-async.md) 的 `std::promise` 是不同的東西，只是概念相近。`std::coroutine_handle` 則是指向 frame 的裸指標，呼叫 `.resume()` 繼續、`.destroy()` 釋放。它**不會**自動管理生命週期。

### 範例一：看它的執行順序

每個鉤子都印一行：

```cpp
#include <coroutine>
#include <cstdio>
#include <exception>
#include <utility>

struct Task {
    struct promise_type {
        Task get_return_object() { std::puts("  [promise] get_return_object"); return Task{std::coroutine_handle<promise_type>::from_promise(*this)}; }
        std::suspend_always initial_suspend() { std::puts("  [promise] initial_suspend"); return {}; }
        std::suspend_always final_suspend() noexcept { std::puts("  [promise] final_suspend"); return {}; }
        void return_void() { std::puts("  [promise] return_void"); }
        void unhandled_exception() { std::terminate(); }
    };
    std::coroutine_handle<promise_type> h;
    explicit Task(std::coroutine_handle<promise_type> h) : h(h) {}
    Task(Task &&o) noexcept : h(std::exchange(o.h, {})) {}
    ~Task() { if (h) h.destroy(); }
};
struct Awaiter {
    bool await_ready() { std::puts("  [awaiter] ready? no"); return false; }
    void await_suspend(std::coroutine_handle<>) { std::puts("  [awaiter] suspend"); }
    int await_resume() { std::puts("  [awaiter] resume"); return 42; }
};
Task demo() {
    std::puts("body: start");
    int v = co_await Awaiter{};
    std::printf("body: got %d\n", v);
}
int main() {
    std::puts("main: call demo()");
    Task t = demo();
    std::puts("main: resume #1"); t.h.resume();
    std::puts("main: resume #2"); t.h.resume();
    std::printf("main: done=%d\n", t.h.done());
}
```

先自己預測輸出，再看：

```text
main: call demo()
  [promise] get_return_object
  [promise] initial_suspend
main: resume #1
body: start
  [awaiter] ready? no
  [awaiter] suspend
main: resume #2
  [awaiter] resume
body: got 42
  [promise] return_void
  [promise] final_suspend
main: done=1
```

呼叫 `demo()` 時**本體一行都沒執行**，因為 `initial_suspend` 回傳 `suspend_always`。這叫惰性啟動。改成 `suspend_never` 就會立刻執行到第一個暫停點。

`co_await x` 展開後的流程：

```text
await_ready()? ── true ──────────────────────▶ await_resume() ─▶ 值
     │ false
     ▼
  存好狀態（此刻 coroutine 已算「暫停」）
     ▼
await_suspend(handle)
     ├─ 回傳 void     ：控制權回到呼叫 resume() 的人
     ├─ 回傳 bool     ：false 代表「算了，不停」，直接繼續
     └─ 回傳 handle   ：直接跳去執行那個 coroutine（symmetric transfer）
     ……之後某人呼叫 handle.resume()……
     ▼
await_resume() ─▶ co_await 運算式的值
```

重點是「**先暫停，才呼叫 `await_suspend`**」。所以在 `await_suspend` 裡把 handle 交給別的 thread 是合法的；對方可以在 `await_suspend` 返回之前就把它 resume。這條規則後面會變成一個陷阱。

## 範例二：單 thread 服務 200 條連線

把 awaiter 接上 epoll。epoll 是 Linux 的機制：登記一批 fd，一次等待其中任何一個就緒。`co_await Ready{fd, EPOLLIN}` 的意思是「這個 fd 可讀時再叫我」。

```cpp
// 單執行緒 event loop：epoll + coroutine 的 echo server，附內建 client
#include <arpa/inet.h>
#include <sys/epoll.h>
#include <sys/socket.h>
#include <unistd.h>
#include <cerrno>
#include <coroutine>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <thread>
#include <vector>

static int ep;
static int live = 0, served = 0;

static void die(const char *s) { std::perror(s); std::exit(1); }

struct Detached {                      // 沒有人等它：跑完自己銷毀 frame
    struct promise_type {
        Detached get_return_object() { return {}; }
        std::suspend_never initial_suspend() { return {}; }
        std::suspend_never final_suspend() noexcept { return {}; }
        void return_void() {}
        void unhandled_exception() { std::terminate(); }
    };
};
struct Ready {                         // co_await Ready{fd, EPOLLIN}：等到 fd 就緒
    int fd; unsigned events;
    bool await_ready() const noexcept { return false; }
    void await_suspend(std::coroutine_handle<> h) {
        epoll_event ev{};
        ev.events = events | EPOLLONESHOT;           // 觸發一次就停用，避免重複 resume
        ev.data.ptr = h.address();
        if (epoll_ctl(ep, EPOLL_CTL_MOD, fd, &ev) == 0) return;
        if (errno != ENOENT || epoll_ctl(ep, EPOLL_CTL_ADD, fd, &ev) != 0) die("epoll_ctl");
    }
    void await_resume() const noexcept {}
};
Detached session(int fd) {
    ++live;
    char buf[512];                     // 放在 coroutine frame 裡，不占 thread stack
    for (;;) {
        ssize_t n = read(fd, buf, sizeof buf);
        if (n < 0 && errno == EAGAIN) { co_await Ready{fd, EPOLLIN}; continue; }
        if (n <= 0) break;
        for (ssize_t off = 0; off < n;) {
            ssize_t w = write(fd, buf + off, n - off);
            if (w < 0 && errno == EAGAIN) { co_await Ready{fd, EPOLLOUT}; continue; }
            if (w <= 0) { n = -1; break; }
            off += w;
        }
        if (n < 0) break;
    }
    close(fd);
    --live; ++served;
}
Detached acceptor(int lfd) {
    for (;;) {
        int fd = accept4(lfd, nullptr, nullptr, SOCK_NONBLOCK);
        if (fd >= 0) session(fd);
        else if (errno == EAGAIN) co_await Ready{lfd, EPOLLIN};
        else die("accept4");
    }
}
int main() {
    constexpr int kClients = 200;
    ep = epoll_create1(0);
    int lfd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0);
    sockaddr_in a{}; a.sin_family = AF_INET; a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    socklen_t len = sizeof a;          // port 0：請 kernel 挑一個空的 port
    if (bind(lfd, (sockaddr *)&a, len) || listen(lfd, kClients)) die("bind/listen");
    getsockname(lfd, (sockaddr *)&a, &len);

    std::jthread client([a] {          // 200 條連線同時開著，各送一次、收一次
        std::vector<int> fds;
        for (int i = 0; i < kClients; ++i) {
            int fd = socket(AF_INET, SOCK_STREAM, 0);
            if (connect(fd, (const sockaddr *)&a, sizeof a)) die("connect");
            fds.push_back(fd);
        }
        int ok = 0;
        for (int i = 0; i < kClients; ++i) {
            char out[32], in[32] = {};
            int n = std::snprintf(out, sizeof out, "hello %d", i);
            if (write(fds[i], out, n) == n && recv(fds[i], in, n, MSG_WAITALL) == n && !std::strcmp(in, out)) ++ok;
        }
        std::printf("client: %d/%d echoes correct\n", ok, kClients);
        for (int fd : fds) close(fd);
    });
    acceptor(lfd);
    int peak = 0;
    while (served < kClients) {        // event loop 本體
        epoll_event ev[64];
        int n = epoll_wait(ep, ev, 64, -1);
        if (n < 0 && errno != EINTR) die("epoll_wait");
        for (int i = 0; i < n; ++i) std::coroutine_handle<>::from_address(ev[i].data.ptr).resume();
        if (live > peak) peak = live;
    }
    std::printf("server: served=%d peak=%d threads=1\n", served, peak);
}
```

```text
client: 200/200 echoes correct
server: served=200 peak=200 threads=1
```

`threads=1` 指 server 端，client 是另一條測試用的 thread。看 `session()`：它就是一個 `for` 迴圈，讀了就寫，和 thread 版幾乎同形。拆成 callback 時你得自己保存 `off` 和 `buf`，現在編譯器幫你放進 frame。

幾個細節：

- fd 必須設成**非阻塞**。只要有一個會阻塞的呼叫，200 條連線全部停住。
- 先試著 `read`，得到 `EAGAIN`（現在沒資料）才等待，可省下不必要的 epoll 往返。
- `EPOLLONESHOT` 讓 fd 觸發一次就停用。如果不停用，同一個 handle 可能被 resume 兩次，第二次它可能已經被釋放。
- `Detached` 的 `final_suspend` 回傳 `suspend_never`，結束時自動銷毀 frame。適合「放出去就不管」的工作，但呼叫者無從得知它何時完成。

## 範例三：可以組合的 Task 與多 thread 排程器

真實程式需要 coroutine 呼叫 coroutine，並拿到回傳值與例外。以下約 120 行，包含 `Task<T>` 與一個把 handle 分給 4 個 worker 的排程器。

```cpp
#include <atomic>
#include <condition_variable>
#include <coroutine>
#include <cstdio>
#include <deque>
#include <exception>
#include <latch>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <thread>
#include <utility>
#include <vector>

// ---- 可以 co_await 的 Task<T>：惰性啟動，結束時跳回等它的人 ----
template <class T>
class Task {
public:
    struct promise_type {
        std::optional<T> value;
        std::exception_ptr err;
        std::coroutine_handle<> cont;             // 誰在等我
        Task get_return_object() { return Task{std::coroutine_handle<promise_type>::from_promise(*this)}; }
        std::suspend_always initial_suspend() noexcept { return {}; }
        struct Final {
            bool await_ready() noexcept { return false; }
            std::coroutine_handle<> await_suspend(std::coroutine_handle<promise_type> h) noexcept {
                return h.promise().cont;          // symmetric transfer：直接跳到等待者
            }
            void await_resume() noexcept {}
        };
        Final final_suspend() noexcept { return {}; }
        void return_value(T v) { value = std::move(v); }
        void unhandled_exception() { err = std::current_exception(); }
    };
    Task(Task &&o) noexcept : h_(std::exchange(o.h_, {})) {}
    Task &operator=(Task &&) = delete;
    ~Task() { if (h_) h_.destroy(); }
    bool await_ready() const noexcept { return false; }
    std::coroutine_handle<> await_suspend(std::coroutine_handle<> caller) noexcept {
        h_.promise().cont = caller;
        return h_;                                // 現在才開始跑子 coroutine
    }
    T await_resume() {
        if (h_.promise().err) std::rethrow_exception(h_.promise().err);
        return std::move(*h_.promise().value);
    }
private:
    explicit Task(std::coroutine_handle<promise_type> h) : h_(h) {}
    std::coroutine_handle<promise_type> h_;
};

// ---- 排程器：一個 queue 放 coroutine_handle，N 個 worker 拿出來 resume ----
class Scheduler {
    std::mutex m_;
    std::condition_variable cv_;
    std::deque<std::coroutine_handle<>> q_;
    bool stop_ = false;
    std::vector<std::jthread> ws_;               // 最後宣告：最先解構、最先 join
    void run() {
        for (;;) {
            std::unique_lock lk(m_);
            cv_.wait(lk, [&] { return stop_ || !q_.empty(); });
            if (q_.empty()) return;
            auto h = q_.front(); q_.pop_front();
            lk.unlock();                          // resume 絕不能在持鎖時做
            h.resume();
        }
    }
public:
    explicit Scheduler(int n) { for (int i = 0; i < n; ++i) ws_.emplace_back([this] { run(); }); }
    ~Scheduler() { { std::lock_guard g(m_); stop_ = true; } cv_.notify_all(); }
    void post(std::coroutine_handle<> h) { { std::lock_guard g(m_); q_.push_back(h); } cv_.notify_one(); }
    auto schedule() {                             // co_await s.schedule()：換到 worker 上
        struct Aw {
            Scheduler &s;
            bool await_ready() noexcept { return false; }
            void await_suspend(std::coroutine_handle<> h) { s.post(h); }   // 這行之後不可再碰 *this
            void await_resume() noexcept {}
        };
        return Aw{*this};
    }
};
struct Detached {
    struct promise_type {
        Detached get_return_object() { return {}; }
        std::suspend_never initial_suspend() { return {}; }
        std::suspend_never final_suspend() noexcept { return {}; }
        void return_void() {}
        void unhandled_exception() { std::terminate(); }
    };
};

Task<long> sum(Scheduler &s, long lo, long hi) {
    co_await s.schedule();
    long t = 0;
    for (long i = lo; i < hi; ++i) t += i;
    co_return t;
}
Task<long> job(Scheduler &s, int id) {
    long a = co_await sum(s, 0, 500);
    long b = co_await sum(s, 500, 1000);
    if (id == 3) throw std::runtime_error("job 3 failed");
    co_return a + b;
}
Detached drive(Scheduler &s, int id, std::atomic<long> &total, std::latch &done) {
    try { total += co_await job(s, id); }
    catch (const std::exception &e) { std::printf("caught: %s\n", e.what()); }
    done.count_down();
}
int main() {
    constexpr int kJobs = 1000;
    std::atomic<long> total{0};
    std::latch done(kJobs);
    Scheduler s(4);
    for (int i = 0; i < kJobs; ++i) drive(s, i, total, done);
    done.wait();
    std::printf("total=%ld expected=%ld\n", total.load(), 999L * 499500);
}
```

```text
caught: job 3 failed
total=499000500 expected=499000500
```

一般編譯、TSan（`setarch -R`）、ASan 加 UBSan 三種都跑過，沒有警告。執行流程：

```text
job:  co_await sum(...)
        │ Task::await_suspend：記下「job 在等你」，回傳 sum 的 handle ─▶ 直接跳進 sum
sum:  co_await s.schedule()
        │ 把自己放進 queue ─▶ 目前的 thread 回去做別的事
        ⋮
worker 2：取出 handle，resume ─▶ sum 在 worker 2 上計算
sum:  co_return t ─▶ Final::await_suspend 回傳 job 的 handle ─▶ job 在 worker 2 上繼續
```

**`job` 由主執行緒啟動，卻在 worker 上繼續。** 誰把 coroutine 叫醒，它就在誰身上跑。

排程器本身就是 [練習 B](./practice-b-thread-pool.md) 的 thread pool，只是工作從 `std::function` 換成 `coroutine_handle`。跨 thread 的資料為什麼沒有 race？`post` 解鎖之前的寫入，happens-before 另一個 worker 對同一把鎖上鎖之後的讀取（[Ch 27](./27-memory-model.md)）。frame 的內容靠的就是這層保證。**如果你改用自己寫的 lock-free queue，就要自己負責 release／acquire。**

### 為什麼要 symmetric transfer

`await_suspend` 如果改成在裡面呼叫 `h.resume()`，每次完成都會多疊一層函式呼叫，迴圈跑一百萬次就會用光 stack。回傳 handle 讓編譯器可以用尾呼叫（tail call，用跳躍取代呼叫）完成轉移。

但請注意，這依賴編譯器真的做了尾呼叫。連續 `co_await` 一百萬個立即完成的 Task：

```cpp
Task<int> one() { co_return 1; }
Task<long> loop(int n) { long t = 0; for (int i = 0; i < n; ++i) t += co_await one(); co_return t; }
Detached run(int n) { std::printf("%ld\n", co_await loop(n)); }
int main() { run(1000000); }
```

| 編譯 | 結果 |
|---|---|
| g++ 11.4 `-O2` | `1000000` |
| g++ 11.4 `-O0` | Segmentation fault |
| gcc 14 `-O0` | Segmentation fault |
| clang 18 `-O0` | `1000000` |

（`co.hpp` 是上面 `Task` 到 `Detached` 的部分。）實測的兩個 GCC 版本在 `-O0` 都沒有做這個尾呼叫，clang 18 則有。除錯版莫名其妙 stack overflow，而正式版沒事，先懷疑這裡。

## 跨 thread 恢復的陷阱

以下片段都以 `#include "co.hpp"` 開頭，`100us` 另需 `<chrono>` 與 `using namespace std::chrono_literals;`，`done` 是全域的 `std::latch`。

### 陷阱一：`co_await` 前後可能是不同的 thread

```cpp
thread_local int calls = 0;
std::mutex mtx;
std::latch done(2);

Detached tls(Scheduler &s) {
    co_await s.schedule();
    auto before = std::this_thread::get_id();
    calls = 100;
    for (int i = 0; i < 50; ++i) {
        co_await s.schedule();
        std::this_thread::sleep_for(100us);
        if (std::this_thread::get_id() != before) break;
    }
    std::printf("same thread? %s  calls=%d (wrote 100)\n",
                std::this_thread::get_id() == before ? "yes" : "no", calls);
    done.count_down();
}
int main() { Scheduler s(4); tls(s); tls(s); done.wait(); }
```

```text
same thread? no  calls=0 (wrote 100)
same thread? no  calls=0 (wrote 100)
```

這是三次執行中的一次，另外兩次印出 `calls=100`，推測是剛好換到另一個 coroutine 也寫過 100 的 thread。**有時對、有時錯**，正是這類 bug 難找的原因。`thread_local`、`errno`、以 thread id 為索引的資料，都不能跨越 `co_await` 使用。

### 陷阱二：持有 mutex 時 `co_await`

```cpp
Detached bad(Scheduler &s) {
    co_await s.schedule();
    std::unique_lock lk(mtx);               // 在 worker A 上鎖
    for (int i = 0; i < 200; ++i) co_await s.schedule();   // 回來時可能在 worker B
    lk.unlock();                            // 由別的 thread 解鎖：UB
    done.count_down();
}
```

一般編譯會印出 `finished`，看起來正常。TSan：

```text
WARNING: ThreadSanitizer: unlock of an unlocked mutex (or by a wrong thread)
    #4 bad trap2.cpp:9
```

`std::mutex` 規定由上鎖的 thread 解鎖，否則是 undefined behavior。就算沒換 thread 也有問題：coroutine 暫停期間鎖一直被持有，如果 worker 上的下一個 coroutine 也要這把鎖，worker 會被卡住，而能解鎖的人正等著被 worker 執行，形成 deadlock。**做法：在 `co_await` 之前結束臨界區**，或使用專為 coroutine 設計的 async mutex。

### 陷阱三：參考參數活得不夠久

```cpp
Detached greet(Scheduler &s, const std::string &name) {   // 參考被存進 frame，不是字串
    co_await s.schedule();
    std::printf("hello %s\n", name.c_str());
    done.count_down();
}
int main() {
    Scheduler s(1);
    greet(s, std::string("a-temporary-string-long-enough-for-heap"));
    done.wait();
}
```

```text
ERROR: AddressSanitizer: stack-use-after-scope
READ of size 8 at 0x7ffed61449c0 thread T1
    #2 greet trap3.cpp:6
```

編譯器會把參數複製進 frame，但 `const std::string&` 複製的是**參考**，不是字串。暫存字串在呼叫的那行結束時就消失，coroutine 之後才醒來讀它。會跨越暫停點的參數要**傳值**。帶 capture 的 lambda coroutine 有同樣的問題：capture 存在 lambda 物件裡，不在 frame 裡。

### 陷阱四：交出 handle 之後又碰自己

```cpp
void await_suspend(std::coroutine_handle<> h) {
    s.post(h);        // 這一刻起，別的 worker 可能已經把整個 coroutine 跑完並銷毀
    ++posted_count_;  // awaiter 就放在 frame 裡：use-after-free
}
```

（示意片段，未單獨實測。）需要的值要在 `post` 之前複製到區域變數。

## 對比與取捨

| 方案 | 等待的成本 | 程式樣貌 | 適用 |
|---|---|---|---|
| 一條連線一個 thread | 一條 stack 加 kernel 資源，切換要進 kernel | 直線 | 連線數百以內、程式庫都是阻塞式 |
| Thread pool | 固定數量的 thread，被阻塞就少一個 | 工作切成小塊 | CPU 密集、短工作 |
| Event loop 加 callback | 很低 | 邏輯被切碎 | 大量連線，或只能用 C |
| Event loop 加 coroutine | 很低（一個 frame） | 直線，但有生命週期陷阱 | 大量並行 I/O |
| `std::async` | 可能每次一個 thread | 直線 | 少數獨立的背景計算（陷阱見 [Ch 16](./16-future-promise-async.md)） |

「thread 還是 event」是有歷史爭議的題目。2003 年 von Behren 等人就主張，thread 的缺點多半來自實作而非模型本身。Coroutine 可以看成兩派的折衷。

### 什麼時候不該開 thread

1. **工作比開 thread 還短**：本機建立一條約 100 us 以上，拿去做 1 us 的工作是虧本。用 pool。
2. **瓶頸在等待而不是計算**：用非阻塞 I/O。
3. **可執行的 thread 已經多於核心數**：再加只會增加切換。
4. **大家都要搶同一把鎖**：先改設計（[Ch 41](./41-scalable-design.md)）。
5. **數量由外部輸入決定**：每個請求一個 thread 等於讓對方決定你的資源用量，這是阻斷服務的入口。一定要有上限。

## 踩雷集錦

1. **「用了 coroutine 就會平行執行」**：不會。沒有排程器時，所有程式都在呼叫 `resume()` 的 thread 上依序執行。
2. **「`co_await` 會讓 thread 停下來等」**：停的是 coroutine，thread 會回去做別的事。真的讓 thread 停下來的是 `mutex.lock()`、`sleep_for()`、阻塞的 `read()`，它們在 coroutine 裡會拖住整個 worker。
3. **對已結束的 handle 呼叫 `resume()`**：undefined behavior。停在 `final_suspend` 之後只能 `destroy()`。
4. **`final_suspend` 用 `suspend_never`，外面又 `destroy()`**：frame 被釋放兩次。二選一：自動銷毀，或由 `Task` 的解構函式負責。
5. **丟掉 `Task` 沒有 `co_await`**：惰性啟動的 `Task` 不會執行，工作無聲消失。正式專案會在型別加 `[[nodiscard]]`。

## 進階：再往深一層

**量 frame 大小**：替 `promise_type` 定義 `operator new`，就能看到編譯器要多少記憶體。把這兩行加進 `gen.cpp` 的 `promise_type`（另外 `#include <cstdlib>`）：

```cpp
static void *operator new(std::size_t n) { std::printf("frame = %zu bytes\n", n); return std::malloc(n); }
static void operator delete(void *p) { std::free(p); }
```

我們用兩個最小的 coroutine（一個只有 `for (;;) co_await std::suspend_always{};`，另一個多了 `char buf[512]`）測試，並對第一個連續 resume 一億次。五次結果：`frame = 40 bytes`、`frame = 552 bytes`，resume 加 suspend 為 2.99、3.15、3.18、3.42、6.17 ns。這是最理想的情況：同一個 frame、一直在 cache 裡。實際系統的成本主要在排程 queue 和 cache miss。

**配置消除**：編譯器若能證明 frame 不會活得比呼叫者久，可以不配置 heap。這是允許的最佳化，不是保證。

**接 io_uring**：`Ready` 等的是「可以讀了」，io_uring 等的是「讀完了」，更適合搭配 coroutine：把 handle 放進提交的請求，完成時取出來 resume。可以接著看 [io_uring 課程](../../systems/io_uring/README.md)。

**結構化並行**：本章的 `Detached` 沒有人等，也沒有人能取消。成熟的函式庫會要求子工作一定在父工作結束前完成，並提供 `when_all` 與取消機制，概念和 [Ch 15](./15-cv-stop-token.md) 的 `stop_token` 相通。

## 動手練習

1. 把 `gen.cpp` 的 `initial_suspend` 改成回傳 `suspend_never`（函式的回傳型別也要改），先寫下新的輸出順序再執行。`main` 必須少 resume 一次；不改的話就是對已結束的 coroutine 呼叫 `resume()`，我們實測時程式直接異常結束。
2. 在 `sched.cpp` 的 `sum` 裡加 `std::this_thread::sleep_for(10ms)`，量總時間。4 個 worker 變成 8 個時差多少？這說明了什麼？
3. 替 `Scheduler` 寫一個 `AsyncMutex`：`lock()` 拿不到時把 handle 排進等待串列，`unlock()` 時 `post` 下一個。
4. 在 `loop.cpp` 的 `session` 裡放一個 1 秒的 `sleep`，觀察 200 個 client 發生什麼事。

## 本章重點整理

- Thread 的成本主要是 kernel 資源與切換，不是那 8 MiB 的虛擬位址。
- Coroutine 是編譯器產生的狀態機，狀態放在 frame；`promise_type` 管一生，awaiter 管一次等待。
- 誰呼叫 `resume()`，它就在誰的 thread 上執行，所以 `co_await` 前後的 thread 可能不同。
- 不要讓 mutex、`thread_local` 或指向暫存物件的參考跨越 `co_await`。
- Coroutine 降低等待的成本，不會增加計算能力。

## 自我檢核

- [ ] 不看筆記，依序說出呼叫 coroutine 到它結束之間，哪些 `promise_type` 函式會被呼叫
- [ ] 解釋為什麼在 `await_suspend` 裡把 handle 交出去之後，不能再存取 `this`
- [ ] 有人說「我們改用 coroutine，圖片壓縮就會變快」，你會怎麼回答？
- [ ] 說明除錯版 stack overflow、正式版正常的一個可能原因
- [ ] 你會在什麼條件下選擇一條連線一個 thread？

## 延伸閱讀

### 論文

- **[Why Events Are A Bad Idea (for high-concurrency servers)](https://people.eecs.berkeley.edu/~brewer/papers/threads-hotos-2003.pdf)** — von Behren、Condit、Brewer，HotOS 2003
  - **核心貢獻**：逐條反駁「高並行就該用 event」，主張問題出在 thread 的實作
  - **讀哪裡**：全文很短，先讀對各項批評的回應
  - **和本章的關聯**：看完會理解為什麼 coroutine 想保留 thread 的寫法

### 技術文章

- **[C++ Coroutines: Understanding operator co_await](https://lewissbaker.github.io/2017/11/17/understanding-operator-co-await)**、**[Understanding the promise type](https://lewissbaker.github.io/2018/09/05/understanding-the-promise-type)**、**[Understanding Symmetric Transfer](https://lewissbaker.github.io/2020/05/11/understanding_symmetric_transfer)** — Lewis Baker（cppcoro 作者）
  - **這系列說什麼**：把編譯器的轉換逐步展開；第一篇附有執行緒安全的非同步事件實作
  - **讀哪裡**：依序讀；卡在 stack overflow 那節的人直接看第三篇
  - **前提**：讀完本章的範例一與範例三
- **[The C10K problem](http://www.kegel.com/c10k.html)** — Dan Kegel
  - **讀哪裡**：開頭與 I/O strategies 的分類。內容是二十多年前的，數字已過時，分類仍有用

### 官方文件

- **[C++ 標準草案 \[dcl.fct.def.coroutine\]](https://eel.is/c++draft/dcl.fct.def.coroutine)**
  - **讀哪裡**：編譯器改寫後的等價程式碼，以及參數複製的規則
  - **注意**：措辭精確但難讀，拿來查證用
- **[C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines)** 的 CP.coro 小節
  - **學到什麼**：不要用帶 capture 的 lambda coroutine、不要持鎖跨越暫停點、參數不要用參考。正好對應本章的陷阱

這些陷阱大多是「檢查時成立，使用時已經不成立」。同樣的時間差出現在安全邊界上，就成了漏洞。

→ [Ch 43 並行漏洞](./43-concurrency-vulnerabilities.md)
