# Ch 14 — Lock guard 與 scoped_lock

> **目標**：依情境選對 `lock_guard`、`unique_lock`、`scoped_lock`、`shared_lock`，說得出 `scoped_lock` 如何避免 deadlock，並認得「看起來有上鎖、其實沒有」的幾種寫法。

> **環境**：g++ 11.4.0（libstdc++ 11）、clang 14，Ubuntu 22.04（WSL2），x86-64。編譯：`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。與較新編譯器比較時，另用官方 Docker 映像 `gcc:14`、`gcc:15` 及 [Ch 0](./00-environment-setup.md) 的 `mtlab` 映像。

## 為什麼需要這個？

[Ch 6](./06-mutex.md) 的 mutex 有一條人工規則：每個離開 critical section 的地方都要 unlock。這條規則很容易在改程式時被打破：

```cpp
// early_return.cpp — 手動 unlock 漏掉一條路徑
#include <cstdio>
#include <mutex>

std::mutex m;
int balance = 100;

bool withdraw_manual(int amount) {
    m.lock();
    if (amount > balance) return false;   // 忘了 unlock
    balance -= amount;
    m.unlock();
    return true;
}

bool withdraw_guard(int amount) {
    std::lock_guard<std::mutex> lk(m);    // 建構子 lock
    if (amount > balance) return false;   // 解構子 unlock
    balance -= amount;
    return true;                          // 解構子 unlock
}

int main() {
    withdraw_guard(500);
    std::printf("after guard:  try_lock = %d\n", m.try_lock());
    m.unlock();
    withdraw_manual(500);
    std::printf("after manual: try_lock = %d\n", m.try_lock());
}
```

```text
after guard:  try_lock = 1
after manual: try_lock = 0
```

`withdraw_manual` 在餘額不足時提早返回，mutex 從此沒有人會解開；`withdraw_guard` 走一樣的路徑卻沒事。除了 `return`，例外也會造成同樣的漏洞，而且例外可能從任何一個函式呼叫冒出來，肉眼很難看出哪一行是出口。

## 先建立直覺

[Ch 13](./13-cpp-thread-jthread.md) 說 RAII 像房卡：物件存在，資源就在手上。lock guard 就是「持有鎖」這件事本身變成一個物件，**這個物件的生命週期就是 critical section**。

```
{
    ...                         未持鎖
    std::lock_guard lk(m);   ─┐ lock
    ...                       │ critical section = lk 活著的範圍
    if (x) return;  ──────────┤ 出口 1：unlock
    f();  （丟例外）──────────┤ 出口 2：unlock
}   ──────────────────────────┘ 出口 3：unlock
```

所以縮短 critical section 的方法，就是用一對大括號縮短 guard 的生命。你會在本課一直看到這種寫法：

```cpp
{ std::lock_guard lk(m); q.push(x); }   // 右大括號解鎖
cv.notify_one();
```

`std::lock_guard lk(m);` 省略了 `<std::mutex>`，因為 C++17 起編譯器能從引數 `m` 推出來。

## 四種 guard

| 型別 | 大小（實測） | 能力 | 何時用 |
|---|---|---|---|
| `lock_guard` | 8 bytes | 鎖一把，scope 結束才放 | 一般的 critical section |
| `scoped_lock`（C++17） | 每把鎖一個 reference | 一次鎖零到多把，避免 deadlock | 要同時持有兩把以上的鎖 |
| `unique_lock` | 16 bytes | 可提早放、再鎖、延後鎖、移交、限時 | condition variable；需要彈性時 |
| `shared_lock`（C++14） | 16 bytes | 以共享模式鎖 `shared_mutex` | 讀寫鎖的讀者端 |

選擇順序：先用能力最少的。讀到 `lock_guard`，就知道這把鎖一定持有到 scope 結束，不必往下找有沒有 `unlock()`。能力少，讀者要檢查的東西就少。

### unique_lock：記得自己有沒有持鎖

```cpp
// unique.cpp — unique_lock 多出來的能力
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>

std::mutex m;
std::timed_mutex tm;

std::unique_lock<std::mutex> acquire() {
    std::unique_lock lk(m);
    return lk;                                // 所有權移交給呼叫端
}

int main() {
    std::printf("sizeof: lock_guard %zu, unique_lock %zu\n",
                sizeof(std::lock_guard<std::mutex>), sizeof(std::unique_lock<std::mutex>));

    std::unique_lock lk = acquire();
    std::printf("after return: owns = %d\n", lk.owns_lock());
    lk.unlock();                              // 提早放開
    std::printf("after unlock: owns = %d\n", lk.owns_lock());
    lk.lock();                                // 再鎖回來

    std::unique_lock other(m, std::defer_lock);   // 先不鎖
    std::printf("deferred:     owns = %d\n", other.owns_lock());

    std::unique_lock held(tm);
    std::jthread([] {                         // 換一條 thread 來試
        std::unique_lock t(tm, std::chrono::milliseconds(10));
        std::printf("timed:        owns = %d\n", t.owns_lock());
    });
}
```

```text
sizeof: lock_guard 8, unique_lock 16
after return: owns = 1
after unlock: owns = 0
deferred:     owns = 0
timed:        owns = 0
```

`unique_lock` 比 `lock_guard` 多存一個布林值「我目前是否持有」，加上對齊變成 16 bytes。解構時它先看這個值，持有才解鎖，因此能支援：

- **提早 `unlock()`、再 `lock()`**：condition variable 的 `wait` 需要這個能力，它要在睡覺時放開、醒來時鎖回（[Ch 7](./07-condition-variable.md)）。這就是 `std::condition_variable::wait` 只收 `unique_lock` 的原因。
- **移交所有權**：`acquire()` 把「已上鎖的狀態」回傳給呼叫端。
- **延後或限時**：`std::defer_lock` 先不鎖；給一段時間則最多等那麼久（mutex 必須是 `std::timed_mutex`）。限時或 `try_to_lock` 之後**一定要檢查** `owns_lock()`，拿不到鎖時它不會丟例外。

它也會攔截兩種誤用，丟出 `std::system_error`：已持有時再 `lk.lock()`，`what()` 是 `Resource deadlock avoided`；已放開時再 `lk.unlock()`，則是 `Operation not permitted`（皆為實測訊息）。

它只知道「**這個 guard** 是否持有」。同一條 thread 用另一個 guard 去鎖同一把 `std::mutex`，仍是 undefined behavior，實務上通常是卡死。

### shared_lock：讀寫鎖的讀者端

[Ch 9](./09-rwlock.md) 的讀寫鎖在 C++17 是 `std::shared_mutex`。寫者用 `unique_lock` 或 `lock_guard`（獨占），讀者用 `shared_lock`（共享）：

```cpp
// shared.cpp — 讀者共享、寫者獨占
#include <cstdio>
#include <map>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <thread>

class Config {
    mutable std::shared_mutex m_;             // mutable：const 成員函式也能鎖
    std::map<std::string, int> kv_;
public:
    int get(const std::string& k) const {
        std::shared_lock lk(m_);              // lock_shared / unlock_shared
        auto it = kv_.find(k);
        return it == kv_.end() ? -1 : it->second;
    }
    void set(const std::string& k, int v) {
        std::unique_lock lk(m_);              // lock / unlock
        kv_[k] = v;
    }
};

int main() {
    Config c;
    c.set("port", 80);
    {
        std::jthread w([&] { for (int i = 0; i < 1000; ++i) c.set("port", 8000 + i); });
        std::jthread r1([&] { for (int i = 0; i < 1000; ++i) c.get("port"); });
        std::jthread r2([&] { for (int i = 0; i < 1000; ++i) c.get("port"); });
    }
    std::printf("port = %d, missing = %d\n", c.get("port"), c.get("nope"));
}
```

```text
port = 8999, missing = -1
```

- `mutable` 讓 `const` 成員函式也能鎖 mutex。「邏輯上唯讀」的操作仍要改動鎖的狀態，這是 `mutable` 的正當用途。
- `get` 回傳 `int` 的**複本**。若回傳 `const int&`，鎖一放開資料就可能被改掉，見 [Ch 18](./18-thread-safe-interfaces.md)。
- **不能升級**：持有 `shared_lock` 時再對同一把鎖要 `unique_lock`，就是自己等自己。標準沒有提供升級操作，要先放開再重拿，並**重新檢查**條件。
- 不要預設它比 `mutex` 快。讀者也要修改共享的計數，critical section 很短時可能更慢，取捨見 Ch 9。

## 一次鎖兩把：scoped_lock 如何避免 deadlock

先看錯的。兩條 thread 轉帳方向相反：

```cpp
// transfer_bad.cpp — 兩個方向的轉帳，順序相反
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>

struct Account { std::mutex m; long balance = 1000; };

void transfer(Account& from, Account& to, long amount) {
    std::lock_guard a(from.m);
    std::this_thread::sleep_for(std::chrono::milliseconds(10));   // 放大交錯的機會
    std::lock_guard b(to.m);
    from.balance -= amount;
    to.balance += amount;
}

int main() {
    Account x, y;
    {
        std::jthread t1([&] { transfer(x, y, 1); });
        std::jthread t2([&] { transfer(y, x, 1); });
    }
    std::printf("done\n");
}
```

```text
$ timeout 4 ./transfer_bad; echo "rc=$?"
rc=124
```

`124` 是 `timeout` 指令砍掉逾時程式的回傳碼。`t1` 拿著 x 等 y、`t2` 拿著 y 等 x，這是 [Ch 11](./11-deadlock-liveness.md) 的循環等待。修法是一次交出兩把：

```cpp
// transfer_good.cpp（Account 同上，不再需要 sleep）
void transfer(Account& from, Account& to, long amount) {
    if (&from == &to) return;                 // 同一把鎖不能傳兩次
    std::scoped_lock lk(from.m, to.m);
    from.balance -= amount;
    to.balance += amount;
}

int main() {
    Account x, y;
    {
        std::jthread t1([&] { for (int i = 0; i < 200'000; ++i) transfer(x, y, 1); });
        std::jthread t2([&] { for (int i = 0; i < 200'000; ++i) transfer(y, x, 2); });
    }
    std::printf("x = %ld, y = %ld, sum = %ld\n", x.balance, y.balance, x.balance + y.balance);
}
```

```text
x = 201000, y = -199000, sum = 2000
```

總和不變（本例允許負餘額，重點是總和守恆）。`from` 與 `to` 相同時必須先擋掉：把同一把鎖傳兩次，違反了 `std::lock` 的前提。

## 底層機制：它是怎麼運作的？

### 單把鎖：就是 lock 加 unlock

比較 `g++ -O2 -S` 的輸出（同一個 `++x`，節錄）：

```text
c_way():                              cpp_way():
  call pthread_mutex_lock               call pthread_mutex_lock
                                        testl %eax, %eax      ← 檢查錯誤碼
                                        jne  .L7              ← 失敗就丟例外
  addl $1, x(%rip)                      addl $1, x(%rip)
  jmp  pthread_mutex_unlock             jmp  pthread_mutex_unlock
```

guard 物件本身完全被最佳化掉，沒有額外的記憶體存取。多出來的兩個指令是 `std::mutex::lock()` 在檢查 `pthread_mutex_lock` 的回傳值，左邊的 C 版本則是忽略了它。

### 多把鎖：試鎖、退回、重來

`scoped_lock` 有兩把以上的鎖時會呼叫 `std::lock`。標準只規定它用一連串 `lock`、`try_lock`、`unlock` 完成，而且不會 deadlock，**沒有**指定演算法。各家實作的共同核心是 try-and-back-off：

```
     ┌──► lock(第一把)            ← 阻塞等待，此時手上沒有其他鎖
     │        │
     │    try_lock(其他每一把)     ← 絕不阻塞
     │      ├─ 全部成功 ──► 完成
     │      └─ 有一把失敗
     │            │
     └── 放開手上所有的鎖
```

為什麼不會 deadlock？Ch 11 說 deadlock 需要「持有並等待」（hold and wait）。這裡**唯一會阻塞的 `lock()` 發生在兩手空空的時候**，手上有鎖時只用不阻塞的 `try_lock`，四個必要條件少了一個，循環就形成不了。

它和「規定全域鎖順序」是兩條不同的路：鎖順序打破的是循環等待。`std::lock` 不需要順序，所以能處理 `transfer(a, b)` 這種由呼叫者決定順序的情況。

### 親眼看它退回：各版本的差別很大

`std::lock` 接受任何有 `lock`、`try_lock`、`unlock` 的型別，所以我們可以塞一個會記錄的 mutex 進去：

```cpp
// trace_lock.cpp — 觀察 std::lock 的動作：前 6 個印出來，全部計數
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>

std::atomic<int> steps{0};                    // 可安全並行累加的計數器，細節見 Ch 26

struct TracedMutex {                          // 有 lock/try_lock/unlock 就能給 std::lock 用
    const char* name;
    std::mutex m;

    void log(const char* what) {
        if (steps++ < 6) std::printf("  %s(%s)\n", what, name);
    }
    void lock()   { log("lock"); m.lock(); }
    void unlock() { log("unlock"); m.unlock(); }
    bool try_lock() {
        bool ok = m.try_lock();
        log(ok ? "try_lock ok" : "try_lock FAILED");
        return ok;
    }
};

int main() {
    TracedMutex a{"A", {}}, b{"B", {}};
    b.m.lock();                               // main 先占住 B
    std::jthread t([&] {
        std::scoped_lock lk(a, b);
        std::printf("got both after %d steps\n", steps.load());
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    b.m.unlock();                             // 20 ms 後才放開
}
```

左邊是 GCC 11.4，右邊是 `mtlab` 容器的 GCC 13.3（`gcc:15` 的結果相同）：

```text
GCC 11.4                              GCC 13.3
  lock(A)                               lock(A)
  try_lock FAILED(B)                    try_lock FAILED(B)
  unlock(A)                             unlock(A)
  lock(A)                               lock(B)          ← 改成先等 B
  try_lock FAILED(B)                    try_lock ok(A)
  unlock(A)                           got both after 5 steps
got both after 2625428 steps            unlock(A)        ← scoped_lock 解構
```

GCC 11 每次都從第一把重來：A 沒人用，它立刻拿到；B 被占住，立刻失敗。20 ms 內空轉了兩百多萬步（你的數字會不同），整段時間燒滿一顆 CPU。較新的版本改成「**哪一把失敗，下一輪就從那一把開始等**」，於是 thread 會睡在 B 上，總共 5 步。

結論：

- 兩種版本都正確，都不會 deadlock。
- 在 GCC 11 上，如果其中一把鎖常被長時間持有，把它放在 `scoped_lock` 的**第一個**參數可以避免空轉。這是針對實作的調校，不是標準的保證。
- 「不會 deadlock」不等於「公平」。標準沒有保證等待有上限，理論上仍可能反覆退回（livelock 或飢餓，見 Ch 11）。

### C++17 之前的寫法

舊程式碼常見這三行，`scoped_lock` 就是把它們合在一起：

```cpp
std::lock(a, b);                                     // 演算法在這裡
std::lock_guard<std::mutex> la(a, std::adopt_lock);  // adopt：已經鎖好了，只負責解鎖
std::lock_guard<std::mutex> lb(b, std::adopt_lock);
```

只寫第一行、忘了後兩行，就沒有人解鎖。

## 看起來有上鎖，其實沒有

這是本章最值得記住的一節。以下三種寫法在 GCC 11 都編得過。

### 一、忘記命名

```cpp
// unnamed.cpp — 忘記替 lock guard 命名
#include <cstdio>
#include <mutex>
#include <thread>

std::mutex m;
long good = 0, bad = 0;

int main() {
    auto work = [] {
        for (int i = 0; i < 1'000'000; ++i) {
            {
                std::lock_guard<std::mutex> lk(m);   // 有名字：活到右大括號
                ++good;
            }
            {
                std::lock_guard<std::mutex>{m};      // 沒名字：這個分號就解鎖了
                ++bad;
            }
        }
    };
    {
        std::jthread a(work), b(work);
    }
    std::printf("good = %ld\nbad  = %ld\n", good, bad);
}
```

```text
good = 2000000
bad  = 1999404
```

（三次執行的 `bad` 分別是 1999404、1999686、1999602，你的數字會不同。）

`std::lock_guard<std::mutex>{m};` 建立的是沒有名字的暫時物件（temporary），它在**那個分號**就解構了。鎖了又立刻放開，`++bad` 完全沒有保護。TSan 會明確回報 `++bad` 那一行的 data race，而數字只少了萬分之三，光看結果很容易放過。

編譯器會不會提醒？C++17 有 `[[nodiscard]]` 屬性，標在函式上表示「丟掉回傳值時請警告」；P1771 把它擴充到建構子。但**標準沒有要求** lock guard 的建構子標上它，由各家函式庫自行決定。以下是在各映像實際編譯（`-Wall -Wextra`）的結果：

| 編譯器與函式庫 | 對 `std::lock_guard<std::mutex>{m};` 警告？ |
|---|---|
| g++ 11.4 | 無 |
| g++ 13.3 | 無 |
| clang 14 / 18 搭配上述兩版 libstdc++ | 無 |
| g++ 14、15、16 | 有，`-Wunused-result` |

GCC 14 的訊息：

```text
unnamed.cpp:17:46: warning: ignoring return value of 'std::lock_guard<_Mutex>::lock_guard(mutex_type&) ...', declared with attribute 'nodiscard' [-Wunused-result]
```

所以**本課的主環境不會提醒你**。用 clang-tidy 可以補上（在 `mtlab` 容器內執行）：

```bash
clang-tidy -checks='-*,bugprone-unused-raii' unnamed.cpp -- -std=c++20
```

```text
unnamed.cpp:17:17: warning: object destroyed immediately after creation; did you mean to name the object? [bugprone-unused-raii]
```

### 二、用小括號，結果宣告了一個變數

```cpp
std::unique_lock<std::mutex>(m);          // 等同 std::unique_lock<std::mutex> m;
std::printf("local m owns a lock? %d\n", m.owns_lock());
```

```text
warning: unnecessary parentheses in declaration of ‘m’ [-Wparentheses]
local m owns a lock? 0
```

C++ 的語法規則是「能解讀成宣告，就當成宣告」。所以這行宣告了一個名叫 `m` 的區域 `unique_lock`，蓋住全域的 `m`，而且沒有連到任何 mutex。`-Wall` 會警告，但訊息說的是「多餘的括號」，很容易被當成風格問題。`lock_guard` 沒有無參數的建構子，同樣的寫法會編譯失敗，反而安全。

### 三、scoped_lock 忘了傳 mutex

```cpp
std::scoped_lock lk;      // 合法：鎖住零把鎖
++counter;
```

零把鎖是為了讓泛型程式碼處理邊界情況。GCC 11 與 15 都只給 `unused variable ‘lk’`，因為警告的是變數，不是漏掉的鎖。看到「未使用的 lock 變數」警告，不要用 `[[maybe_unused]]` 蓋掉它。

## 對比與取捨

| 需求 | 選擇 | 為什麼不選別的 |
|---|---|---|
| 鎖一把，用到 scope 結束 | `lock_guard` | `unique_lock` 也行，但讀者得多檢查有沒有中途 unlock |
| 同時鎖兩把以上 | `scoped_lock` | 分開寫兩個 `lock_guard`，就得自己保證全程式的鎖順序 |
| 等 condition variable | `unique_lock` | `wait` 必須能放開再鎖回 |
| 鎖已經拿著，還要第二把 | 固定鎖順序 | `scoped_lock` 只能保證**同一次呼叫**裡的鎖不互相 deadlock |
| 讀多寫少、critical section 較長 | `shared_lock` + `shared_mutex` | 先量測；短 critical section 用 `mutex` 常常更好 |

有人主張一律用 `scoped_lock`，它單把鎖時的行為與 `lock_guard` 相同。反方的理由是上面第三個坑：`lock_guard` 忘了傳 mutex 會編譯失敗。本課鎖單把時用 `lock_guard`，兩種風格在業界都看得到。

## 踩雷集錦

1. **「用了 `scoped_lock` 就不會 deadlock」**：它只管一次呼叫裡的那幾把。若外層已經持有另一把鎖，呼叫 `scoped_lock` 時就不是兩手空空，前面的論證不成立。

2. **guard 的 scope 太大**：把 `lock_guard` 放在函式第一行，後面的 I/O 或耗時計算全都在鎖內。用大括號圈出真正碰共享資料的那幾行。

3. **在 guard 管理期間直接呼叫 `m.unlock()`**：`lock_guard` 不知道你放開了，解構時會再 unlock 一次，這是 undefined behavior。要提早放開，就用 `unique_lock` 並呼叫 `lk.unlock()`。

4. **`return` 的運算式在鎖內還是鎖外？** 在鎖內。`return balance;` 先把值複製到回傳位置，再解構區域變數。所以回傳**複本**是安全的，回傳 reference 則不是。

5. **以為 guard 能跨 thread 解鎖**：`std::mutex` 必須由鎖它的那條 thread 解鎖。把 `unique_lock` 移動到另一條 thread 去解構，是 undefined behavior。需要「A 取得、B 釋放」時請用 semaphore（[Ch 17](./17-cpp20-sync-primitives.md)）。

## 進階：再往深一層

- **放開鎖的順序**：對正確性沒有影響，放鎖不會阻塞，構成不了等待循環。重要的是**取得**的順序。
- **階層鎖（hierarchical mutex）**：替每把鎖編一個層級，執行時檢查「只能往低層鎖」，違反就立刻報錯。這樣在測試階段就能發現潛在的 deadlock，不必等它真的發生。《C++ Concurrency in Action》第 3 章有完整實作；[Ch 20](./20-helgrind-static-analysis.md) 介紹自動檢查鎖順序的工具。
- **把鎖與資料綁在型別裡**：guard 解決「忘記解鎖」，沒有解決「忘記上鎖」。後者要靠介面設計，見 [Ch 18](./18-thread-safe-interfaces.md)。

## 動手練習

1. 把 `transfer_good.cpp` 的 `scoped_lock` 換成「依 `&from.m`、`&to.m` 的位址大小決定先後」，確認沒有 deadlock。（比較不相關的指標請用 `std::less<>{}`，直接用 `<` 的結果是未指定的。）
2. 在 GCC 11 上，把 `trace_lock.cpp` 的 `scoped_lock lk(a, b)` 改成 `lk(b, a)`。先預測步數，再執行。
3. 搜尋自己的 C++ 專案：`grep -nE 'lock_guard<[^>]*>[({]'`，看看有沒有未命名的 guard。

## 本章重點整理

- lock guard 的生命週期就是 critical section；用大括號控制它。
- `unique_lock` 多記一個「是否持有」，換來提早放、延後鎖與移交的彈性。
- `std::lock` 只在手上沒有鎖時阻塞，打破 hold and wait，因此不會 deadlock；GCC 11 的版本可能空轉。
- 沒有命名的 guard 在分號處就解鎖。GCC 14 起才有 `[[nodiscard]]` 警告，GCC 11 沒有。

## 自我檢核

- [ ] 不看筆記，解釋 `std::lock` 為什麼不會 deadlock，並指出它打破哪個必要條件
- [ ] 在 code review 看到 `std::lock_guard<std::mutex>{m};`，能向同事說明鎖在哪個字元解開
- [ ] 能說出 `scoped_lock` 仍然可能 deadlock 的一種情境
- [ ] 能解釋為什麼 `condition_variable::wait` 不能收 `lock_guard`
- [ ] 被問到「鎖單把用 `lock_guard` 還是 `scoped_lock`」時，能說出兩邊的理由

## 延伸閱讀

### 標準與文件

- **[[thread.lock]](https://eel.is/c++draft/thread.lock) 與 [[thread.lock.algorithm]](https://eel.is/c++draft/thread.lock.algorithm)** — C++ 標準草案
  - **讀哪裡**：後者只有一頁，看 `lock` 的 Effects 段落
  - **學到什麼**：標準只要求「不造成 deadlock」，並明說順序未指定，正好解釋本章兩版 GCC 為何可以不同
- **[P1771R1: [[nodiscard]] for constructors](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p1771r1.pdf)** — Peter Sommerlad（WG21，2019）
  - **讀哪裡**：第 1 節 Introduction 與第 2 節末尾的範例
  - **學到什麼**：為什麼丟棄建構結果值得警告；不需要其他前提知識
- **[clang-tidy：bugprone-unused-raii](https://clang.llvm.org/extra/clang-tidy/checks/bugprone/unused-raii.html)** — LLVM 官方文件
  - **讀哪裡**：整頁
  - **學到什麼**：它抓得到與抓不到的情況，適合決定要不要放進 CI

### 文章

- **[Dining Philosophers Rebooted](https://howardhinnant.github.io/dining_philosophers.html)** — Howard Hinnant（libc++ 的主要作者之一）
  - **讀哪裡**：四種演算法（Ordered、Persistent、Smart、Smart & Polite）的說明與圖表
  - **學到什麼**：GCC 11 的行為接近文中的 Persistent，較新的版本接近 Smart & Polite；作者用量測說明差別。先懂哲學家問題（Ch 11）會更好讀

### 書籍

- **《C++ Concurrency in Action》第 2 版** — Anthony Williams（Manning，2019）
  - **讀哪裡**：第 3 章「Sharing data between threads」中關於 deadlock 與 `unique_lock` 的小節
  - **學到什麼**：階層鎖的實作，以及跨 scope 移交鎖的真實用途

現在鎖會自己放開了。接下來處理「等待」：怎麼等到條件成立，又怎麼在程式要結束時把等待中的 thread 叫起來。

→ [Ch 15 condition_variable、stop_token 與取消](./15-cv-stop-token.md)
