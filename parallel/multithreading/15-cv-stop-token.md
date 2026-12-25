# Ch 15 — condition_variable、stop_token 與取消

> **目標**：用 predicate 版 `wait` 寫出正確的等待，理解 `stop_source`、`stop_token`、`stop_callback` 如何傳遞「請停止」，並能安全關閉一條正在睡覺或卡在系統呼叫裡的 thread。

> **環境**：g++ 11.4.0（libstdc++ 11）、Ubuntu 22.04（WSL2）。編譯：`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。

## 為什麼需要這個？

讓 thread 開始工作有一行程式碼就夠，讓它**停下來**難得多。看看背景 thread 常處於哪些狀態：

- 正在計算：可以每隔一陣子檢查旗標。
- 睡在 condition variable 上：沒人叫就不會醒，自然也看不到旗標。
- 卡在 `read()`、`poll()` 裡：控制權在 kernel，C++ 的旗標管不到它。

以前的做法各有缺陷。`pthread_cancel` 能從外部中斷 thread，但它可能發生在許多函式呼叫的內部，每個可能的位置都要確保鎖與記憶體會被清理，幾乎沒有函式庫願意保證這件事。自己放一個 `bool stop` 配 `notify_all` 可行，但每個專案重寫一次，而且常漏掉其中一種狀態。

C++20 的回答是 `stop_token`：**合作式取消**。外面只能「請求」，何時停、停之前要收拾什麼，由 worker 自己決定。

## 先建立直覺

想像餐廳打烊。店長（`stop_source`）按下打烊鈴；每位員工身上有一個只能收訊的呼叫器（`stop_token`），做完手上這道菜就看一眼。有人在冷凍庫裡聽不到鈴聲，所以事先登記「鈴響時請順便敲冷凍庫的門」（`stop_callback`）。

```
stop_source ──request_stop()──►┌──────────────┐
 （可以發出請求）                │  共享的停止狀態 │◄── stop_token.stop_requested()
                               │  requested?   │      （只能查詢，可任意複製）
                               │  callback 清單 │
                               └──────┬───────┘
                                      └──► 執行每個 stop_callback（把睡著的人叫醒）
```

比喻的限制：打烊鈴響完不會取消，隔天還能再開店；停止請求是**一次性**的，設了就不能復原，要重來就得建新的 `stop_source`。

> condition variable 本身（為什麼要搭配 mutex、什麼是 spurious wakeup）請先讀 [Ch 7](./07-condition-variable.md)。本章只談 C++ 的寫法與取消。

## predicate 版 wait

Ch 7 的規則是「醒來要用 `while` 重新檢查條件」。C++ 把這個迴圈做進函式庫：第二個引數給一個回傳 `bool` 的函式（predicate，判斷式）。

```cpp
// pred.cpp — predicate 版 wait
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <queue>
#include <thread>

std::mutex m;
std::condition_variable cv;
std::queue<int> q;
bool done = false;

void consumer() {
    long sum = 0;
    for (;;) {
        std::unique_lock lk(m);
        cv.wait(lk, [] { return !q.empty() || done; });   // 等到條件成立
        if (q.empty()) break;                             // done 而且清空了
        int v = q.front();
        q.pop();
        lk.unlock();                                      // 處理資料時不持鎖
        sum += v;
    }
    std::printf("sum = %ld\n", sum);
}

int main() {
    std::jthread c(consumer);
    for (int i = 1; i <= 100; ++i) {
        { std::lock_guard lk(m); q.push(i); }
        cv.notify_one();
    }
    { std::lock_guard lk(m); done = true; }
    cv.notify_one();
}
```

```text
sum = 5050
```

`cv.wait(lk, pred)` 依標準等同於：

```cpp
while (!pred()) cv.wait(lk);
```

三件事由此得出：**先檢查再睡**，所以通知早到也不會錯過；**醒來會再檢查**，所以假喚醒無害；`pred` 執行時**一定持有鎖**，所以它可以放心讀共享資料。

### 沒有 predicate 會怎樣

```cpp
// lost.cpp — 沒有 predicate：通知先到，等待後到
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>

std::mutex m;
std::condition_variable cv;

int main() {
    std::jthread waiter([] {
        std::this_thread::sleep_for(std::chrono::milliseconds(50));   // 晚一步
        std::unique_lock lk(m);
        std::printf("waiting...\n");
        cv.wait(lk);                                                  // 沒有條件可查
        std::printf("never printed\n");
    });
    cv.notify_one();                                                  // 沒有人在等
}
```

```text
$ timeout 3 ./lost; echo "rc=$?"
waiting...
rc=124
```

condition variable **不會記住**通知。`notify_one()` 執行時沒有人在等，那次通知就消失了，之後才開始等的人永遠等不到。這叫 lost wakeup。

有期限的版本是 `wait_for`（一段時間）與 `wait_until`（一個時刻）。帶 predicate 時，它們回傳「條件最後是否成立」，而不是「有沒有超時」：

```cpp
bool ok = cv.wait_for(lk, 100ms, [&] { return ready; });   // false：100 ms 到了，條件仍不成立
```

不帶 predicate 的 `wait_for` 有個陷阱：放在迴圈裡時，每次假喚醒都會重新計算 100 ms。需要總期限時，先算好 `deadline` 再用 `wait_until`。

## stop_token 三件組

```cpp
// trio.cpp — source、token、callback 的關係
#include <cstdio>
#include <stop_token>

int main() {
    std::stop_source src;
    std::stop_token a = src.get_token();
    std::stop_token b = a;                             // 複製 token，共用同一份狀態

    std::stop_callback cb1(a, [] { std::printf("callback 1\n"); });
    std::stop_callback cb2(b, [] { std::printf("callback 2\n"); });
    {
        std::stop_callback cb3(a, [] { std::printf("callback 3\n"); });
    }                                                  // 解構即取消註冊

    std::printf("before: %d\n", b.stop_requested());
    std::printf("first request:  %d\n", src.request_stop());
    std::printf("second request: %d\n", src.request_stop());
    std::printf("after:  %d\n", b.stop_requested());

    std::stop_callback late(a, [] { std::printf("late callback runs at once\n"); });

    std::stop_token empty;
    std::printf("empty token: stop_possible = %d\n", empty.stop_possible());
}
```

```text
before: 0
callback 2
callback 1
first request:  1
second request: 0
after:  1
late callback runs at once
empty token: stop_possible = 0
```

逐行對照：

- **`request_stop()` 只有第一次回傳 `true`**。多條 thread 同時請求時，只有一條會成功並負責執行 callback。
- **`cb3` 沒有執行**：它在請求之前就解構了，解構等於取消註冊。這又是 RAII。
- **執行順序是 2、1**：GCC 11 把新的 callback 插在 linked list 開頭。標準沒有規定順序，不要依賴它。
- **`late` 在註冊時立刻執行**：已經停止了才註冊，建構子會當場呼叫它。因此沒有「註冊得太晚而錯過」的問題。
- **空的 token** 不連到任何狀態，`stop_possible()` 為 `false`，永遠不會被要求停止。函式可以用它當預設參數，表示「不支援取消」。

`std::jthread` 內建一個 `stop_source`。thread 函式的第一個參數若是 `std::stop_token` 就會收到它的 token，解構時則自動 `request_stop()` 再 `join()`（[Ch 13](./13-cpp-thread-jthread.md)）。

### callback 在哪條 thread 上執行？

```cpp
// cb_thread.cpp — callback 在哪條 thread 執行？
#include <cstdio>
#include <sstream>
#include <string>
#include <thread>

std::string me() { std::ostringstream os; os << std::this_thread::get_id(); return os.str(); }

int main() {
    std::printf("main     %s\n", me().c_str());
    std::jthread t([](std::stop_token st) {
        std::printf("worker   %s\n", me().c_str());
        std::stop_callback cb(st, [] { std::printf("callback %s\n", me().c_str()); });
        while (!st.stop_requested()) std::this_thread::yield();
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    t.request_stop();
}
```

```text
main     134251861948224
worker   134251854952000
callback 134251861948224
```

callback 雖然註冊在 worker 裡，卻在**呼叫 `request_stop()` 的那條 thread**（這裡是 main）上同步執行。所以：

- callback 要短，它會拖住要求停止的人。
- callback 碰到的資料可能與 worker 並行存取，需要同步。
- callback 丟出例外會直接 `std::terminate`。
- 不要在持有某把鎖時呼叫 `request_stop()`，除非確定沒有 callback 會去鎖它：

```cpp
// self_deadlock.cpp — callback 去鎖 request_stop() 呼叫者已持有的 mutex
#include <cstdio>
#include <mutex>
#include <stop_token>

int main() {
    std::mutex m;
    std::stop_source src;
    std::stop_callback cb(src.get_token(), [&] {
        std::lock_guard lk(m);
        std::printf("never printed\n");
    });
    std::lock_guard lk(m);
    std::printf("calling request_stop while holding m\n");
    src.request_stop();
}
```

```text
calling request_stop while holding m
（之後卡住，被 timeout 終止，rc=124）
```

## 停止請求叫不醒 std::condition_variable

把 `stop_token` 和 condition variable 直接湊在一起，看起來很合理：

```cpp
// hang.cpp — jthread 的停止請求叫不醒 std::condition_variable
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>

int main() {
    std::mutex m;
    std::condition_variable cv;
    std::jthread t([&](std::stop_token st) {
        std::unique_lock lk(m);
        cv.wait(lk, [&] { return st.stop_requested(); });   // 條件會變真，但沒人 notify
        std::printf("stopped\n");
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    std::printf("requesting stop\n");
}   // request_stop() 之後 join() 卡住
```

```text
requesting stop
（卡住，rc=124）
```

predicate 確實會變成 true，但 worker 睡著了，沒有人去執行 predicate。`request_stop()` 不知道有這個 condition variable，當然也不會 notify 它。

解法是 `std::condition_variable_any`，它多了接受 `stop_token` 的 `wait`：

```cpp
// cv_any.cpp — 可被取消的等待
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <queue>
#include <thread>
using namespace std::chrono_literals;

std::mutex m;
std::condition_variable_any cv;      // 注意 _any
std::queue<int> q;

void worker(std::stop_token st) {
    int handled = 0;
    for (;;) {
        std::unique_lock lk(m);
        // 回傳 predicate 的最終值：false 代表「被要求停止，而且沒有資料」
        if (!cv.wait(lk, st, [] { return !q.empty(); })) break;
        q.pop();
        lk.unlock();
        ++handled;
    }
    std::printf("worker: handled %d, exiting\n", handled);
}

int main() {
    std::jthread t(worker);
    for (int i = 0; i < 5; ++i) {
        { std::lock_guard lk(m); q.push(i); }
        cv.notify_one();
    }
    std::this_thread::sleep_for(50ms);
    std::printf("main: leaving\n");
}
```

```text
main: leaving
worker: handled 5, exiting
```

```cpp
bool wait(Lock& lk, std::stop_token st, Predicate pred);
```

回傳的是 **predicate 的最終值**，不是「有沒有被停止」：

| 佇列有資料 | 已要求停止 | 行為 | 回傳 |
|---|---|---|---|
| 是 | 否 | 立刻返回 | `true` |
| 是 | 是 | 立刻返回 | `true` |
| 否 | 否 | 睡 | — |
| 否 | 是 | 立刻返回（睡著的會被叫醒） | `false` |

因此 `if (!cv.wait(...)) break;` 的意思是「把剩下的資料處理完才離開」。若想**立刻**停、不管剩多少資料，就在迴圈開頭另外檢查 `st.stop_requested()`。兩種語意都合理，重點是你要有意識地選一種。[練習 B](./practice-b-thread-pool.md) 會兩種都做。

## 底層機制：它是怎麼運作的？

### std::condition_variable 與 _any 的差別

`std::condition_variable` 直接包著 `pthread_cond_t`，只收 `unique_lock<std::mutex>`。`_any` 能搭配任何有 `lock`/`unlock` 的型別（例如 `shared_lock`），代價是自己多帶一把內部 mutex。實測大小是 48 與 64 bytes，後者另有一塊 heap 記憶體存放內部 mutex。

可取消的 `wait` 在 GCC 11 的 `<condition_variable>` 裡大致是這樣（省略命名細節）：

```text
bool wait(Lock& lk, stop_token st, Pred p) {
    if (st.stop_requested()) return p();
    stop_callback cb(st, [this] { notify_all(); });   // ① 停止時幫忙敲門
    while (!p()) {
        unique_lock<mutex> inner(*_M_mutex);          // ② 先拿內部 mutex
        if (st.stop_requested()) return false;        // ③ 再看一次旗標
        lk.unlock();                                  // ④ 放開使用者的鎖
        _M_cond.wait(inner);                          // ⑤ 原子地放開 inner 並睡著
        inner.unlock();  lk.lock();                   // ⑥ 醒來，先放內鎖再拿外鎖
    }
    return true;
}
```

為什麼需要 ② 和 ③？假設沒有內部 mutex：

```
worker                               main
檢查旗標：還沒停
                                     request_stop()：設旗標
                                     callback：notify_all()  ← 還沒有人在睡，通知遺失
開始睡 ……永遠
```

有了內部 mutex，`notify_all()` 也必須先拿到它。callback 若在 ② 之前拿到，worker 之後在 ③ 會看到旗標；若在 ② 之後才來，就得等到 ⑤ 把 `inner` 放開，那時 worker 已經在睡，通知叫得醒它。兩種順序都不會漏。

這也解釋了為什麼不能自己寫 `std::stop_callback cb(st, [&] { cv.notify_all(); });` 配上普通的 `condition_variable` 就算了事：旗標不受你的 mutex 保護，會落入上圖的空隙。要自己做，callback 裡必須先鎖一次 worker 等待時用的 mutex，再 notify。

### 停止狀態裡有什麼

`<stop_token>` 的共享狀態放在 heap，由所有 source、token、callback 以參考計數共同持有。內容主要是：

```
_M_owners     幾個物件還在用這塊狀態，歸零時釋放
_M_value      一個 32-bit 整數：bit 0 = 已要求停止，bit 1 = 內部鎖，其餘 = 還有幾個 stop_source
_M_head       callback 的 linked list
_M_requester  執行 request_stop 的 thread id
```

`stop_requested()` 只是對 `_M_value` 做一次原子讀取再看 bit 0，放在迴圈裡輪詢很便宜。（原子操作見 [Ch 26](./26-atomics-cas.md)，這裡只要知道它能安全地跨 thread 讀寫。）

`_M_requester` 則處理一個棘手的情況：`stop_callback` 解構時，它的 callback 可能**正在另一條 thread 上執行**。此時解構子會等 callback 跑完才返回，否則 callback 會用到已經消失的物件。但如果解構就發生在該 callback 自己裡面，等待就成了自己等自己，所以要比對 thread id，是自己就不等。

## 卡在系統呼叫的 thread 怎麼停

`cv_any` 只解決「睡在 condition variable 上」。睡在 `poll()` 裡的 thread，要用 kernel 看得懂的方式叫醒：多監看一個專門用來喚醒的 fd，停止時對它寫入。

```cpp
// poll_read.cpp — 用 stop_callback 叫醒卡在 poll() 的 thread
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <poll.h>
#include <sys/eventfd.h>
#include <thread>
#include <unistd.h>

int main() {
    int data[2];
    if (pipe(data) != 0) return 1;
    int wake = eventfd(0, EFD_CLOEXEC);                // 計數器型的 fd：write 後變成可讀

    {
        std::jthread reader([&](std::stop_token st) {
            std::stop_callback cb(st, [wake] {
                std::uint64_t one = 1;                 // eventfd 規定一次寫 8 bytes
                [[maybe_unused]] ssize_t n = write(wake, &one, sizeof one);
            });
            for (;;) {
                pollfd fds[2] = {{data[0], POLLIN, 0}, {wake, POLLIN, 0}};
                poll(fds, 2, -1);                      // -1：無限等待
                if (fds[1].revents) break;             // 有人要求停止
                char c;
                if (read(data[0], &c, 1) == 1) std::printf("got '%c'\n", c);
            }
            std::printf("reader: clean exit\n");
        });
        [[maybe_unused]] ssize_t n = write(data[1], "x", 1);
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    close(data[0]); close(data[1]); close(wake);
}
```

```text
got 'x'
reader: clean exit
```

`eventfd` 是 Linux 專有的 fd，內部是一個 64-bit 計數器，寫入後就變成可讀。**寫入會留下狀態**，所以即使停止發生在 `poll()` 之前，下一次 `poll()` 也會立刻返回，不會有 lost wakeup。其他 Unix 系統可用 `pipe()` 達到相同效果。

另外兩種常見做法的問題：

- **從別的 thread `close()` 那個 fd**：不保證叫醒正在 `read()` 的 thread，而且 fd 編號可能馬上被重複使用，害 worker 去讀到別人的檔案。
- **設短 timeout 輪詢**：可行，但要在「停止的延遲」和「空轉的喚醒次數」之間取捨。

## 真實情境：可以安全關閉的背景 logger

```cpp
// order.cpp — 成員宣告順序決定誰先死
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <queue>
#include <thread>

class Logger {
    std::mutex m_;
    std::condition_variable_any cv_;
    std::queue<int> q_;
    std::jthread t_;                       // 最後宣告 → 最先解構 → 先停好 thread
public:
    Logger() : t_([this](std::stop_token st) { run(st); }) {}
    void log(int v) {
        { std::lock_guard lk(m_); q_.push(v); }
        cv_.notify_one();
    }
private:
    void run(std::stop_token st) {
        int n = 0;
        std::unique_lock lk(m_);
        while (cv_.wait(lk, st, [this] { return !q_.empty(); })) {
            q_.pop();
            ++n;
        }
        std::printf("logger drained %d items\n", n);
    }
};

int main() {
    Logger lg;
    for (int i = 0; i < 1000; ++i) lg.log(i);
}
```

```text
logger drained 1000 items
```

關鍵在成員宣告的順序。C++ 依宣告順序建構成員，解構則相反：

```
建構：m_ → cv_ → q_ → t_     thread 啟動時，它要用的東西都已就緒
解構：t_ → q_ → cv_ → m_     先停止並 join thread，才拆掉它用的東西
```

如果 `t_` 放在第一個，thread 可能在 `m_` 建構前就去鎖它，關閉時則會使用已解構的 `q_`。兩者都是 undefined behavior。實測把 `t_` 移到第一個，`-Wall -Wextra` 沒有警告，連跑三次輸出也都正常，但 TSan 立刻報出 `use of an invalid mutex (e.g. uninitialized or destroyed)`。所以規則是：**`jthread` 成員放最後**，並在旁邊寫註解說明原因。

## 對比與取捨

| 停止方式 | 能叫醒 cv 等待 | 能叫醒系統呼叫 | 清理是否安全 | 適用 |
|---|---|---|---|---|
| `pthread_cancel` | 能 | 多數能 | 很難保證 | 幾乎不建議；C++ 中尤其如此 |
| `bool` + mutex + `notify_all` | 能 | 不能 | 安全 | C++11–17；停止條件本來就在鎖內 |
| `atomic<bool>` 輪詢 | 不能 | 不能 | 安全 | 純計算迴圈 |
| `stop_token` + `cv_any` | 能 | 搭配 `stop_callback` 可以 | 安全 | C++20 的預設選擇 |
| 佇列塞入「結束」標記 | 能 | 不能 | 安全 | 多 producer 時要算清楚放幾個 |

`pred.cpp` 的 `done` 旗標就是第二列。它與 `q` 由同一把鎖保護，寫起來沒有比較差；`stop_token` 的優勢在於**可以組合**，同一個 token 能同時交給 cv、`poll` 與計算迴圈。

## 踩雷集錦

1. **「`request_stop()` 返回時，thread 已經停了」**：它只送出請求（並跑完 callback）。要確定結束，必須 `join()`。

2. **修改條件時不拿鎖**：以為 `done` 是 `atomic<bool>` 就不必鎖。waiter 可能剛檢查完 predicate、還沒睡著，此時設值加 notify 就會遺失，原理和上面的時間圖相同。修改 predicate 用到的資料時要持有同一把 mutex；`notify` 本身可以在放鎖之後。

3. **把 `stop_token` 以 `const&` 存下來**：token 是便宜的 handle，請以值傳遞、以值保存。存 reference 會多出一個生命週期問題。

4. **worker 一直有資料就停不下來**：`cv.wait(lk, st, pred)` 在佇列非空時永遠回傳 `true`。producer 如果不停手，drain 就不會結束。關閉流程要**先停 producer，再停 consumer**。

5. **thread 函式忘了收 `stop_token`**：`std::jthread t([] { while (true) work(); });` 能編譯，但解構時會永遠卡在 join。只要迴圈沒有自然終點，就要收 token。

## 進階：再往深一層

- **`std::jthread` 的停止狀態可以串接**：在 worker 內註冊 `std::stop_callback cb(parent_token, [&child] { child.request_stop(); });`，就能把取消往下傳給子任務。
- **關閉的期限**：正式服務常需要「最多等 5 秒，否則強制結束」。標準的 `join()` 沒有限時版本，常見做法是 worker 結束前通知一個 cv 或 latch，外面對它做限時等待；逾時就記錄狀態並結束整個行程，不要試著殺掉單一 thread。
- **`notify_all_at_thread_exit`**：等到 thread-local 物件都解構之後才通知，主要用在 detach 的 thread 上；能 join 就用不到它。

## 動手練習

1. 在 `hang.cpp` 加上 `std::stop_callback cb(st, [&] { std::lock_guard g(m); cv.notify_all(); });`。`cb` 應該在拿 `lk` 之前還是之後建構？提示：如果請求已經送出，callback 會在哪條 thread、什麼時候執行？
2. 把 `order.cpp` 的 `t_` 移到第一個成員，用 TSan 執行多次（見 [Ch 0](./00-environment-setup.md)），觀察報告。
3. 修改 `cv_any.cpp`，讓 worker 收到停止請求後立刻離開，並印出佇列還剩幾筆。

## 本章重點整理

- `wait(lk, pred)` 等同 `while (!pred()) wait(lk)`，同時解決假喚醒與太早到的通知。
- 取消是合作式的：source 發出請求，token 查詢，callback 負責叫醒睡著的人。
- `std::condition_variable` 不認得 `stop_token`；要能取消，用 `condition_variable_any`。
- 系統呼叫要用 fd 叫醒；`jthread` 成員放在最後宣告。

## 自我檢核

- [ ] 能畫出「檢查完旗標、還沒睡著」這個空隙，並說明 `cv_any` 如何補上它
- [ ] 能說出 `cv.wait(lk, st, pred)` 回傳 `false` 的精確意思
- [ ] 面試官問「怎麼停掉一條卡在 `read()` 的 thread」，你能給出做法並說明為什麼不用 `close()`
- [ ] 能解釋 callback 為什麼可能造成 deadlock
- [ ] 想一個你寫過的背景 thread，說出它的關閉順序

## 延伸閱讀

### 標準與提案

- **[[thread.stoptoken]](https://eel.is/c++draft/thread.stoptoken)** — C++ 標準草案
  - **讀哪裡**：開頭的 Introduction，以及 `stop_callback` 的建構與解構
  - **學到什麼**：「在哪條 thread 執行」「解構何時會等待」的正式規則。草案已加入較新的 `stoppable_token` 概念，用語比 C++20 抽象
- **[[thread.condvarany.intwait]](https://eel.is/c++draft/thread.condvarany.intwait)** — C++ 標準草案
  - **讀哪裡**：第一個 `wait` 的 Effects，只有幾行等價程式碼
  - **學到什麼**：回傳值為什麼是 `pred()`，可以和本章的表格互相驗證
- **[P0660R10: Stop Token and Joining Thread](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p0660r10.pdf)** — Nicolai Josuttis 等人（WG21，2019）
  - **讀哪裡**：動機與設計討論
  - **學到什麼**：為什麼選合作式取消，以及 `cv_any` 為什麼被選來支援它

### 官方文件

- **[eventfd(2)](https://man7.org/linux/man-pages/man2/eventfd.2.html)** — Linux man-pages
  - **讀哪裡**：DESCRIPTION 中 `read`、`write`、`poll` 三段
  - **學到什麼**：計數器語意，以及為什麼一次必須讀寫 8 bytes

### 書籍

- **《C++ Concurrency in Action》第 2 版** — Anthony Williams（Manning，2019）
  - **讀哪裡**：第 9 章中「Interrupting threads」一節
  - **學到什麼**：在沒有 `stop_token` 的年代從零打造可中斷的等待，會遇到本章的每一個空隙；讀過本章再看收穫最大

thread 能啟動也能停了。下一章換個角度：不管理 thread，而是直接等待「結果」。

→ [Ch 16 future、promise 與 async 的陷阱](./16-future-promise-async.md)
