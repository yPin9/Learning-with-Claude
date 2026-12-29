# Ch 18 — 執行緒安全的介面設計

> **目標**：看出「每個函式都上鎖、組合起來仍然錯」的介面，設計出不容易誤用的執行緒安全類別，並正確處理一次性初始化。

> **環境**：g++ 11.4.0（libstdc++ 11）、Ubuntu 22.04（WSL2）。編譯：`g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`；ASan 版本另加 `-fsanitize=address`，TSan 版本加 `-fsanitize=thread` 並以 `setarch -R` 執行（原因見 [Ch 0](./00-environment-setup.md)）。

## 為什麼需要這個？

拿到一個單執行緒的 `stack`，要讓它能多 thread 使用，最直覺的做法是「替每個成員函式加一把鎖」。Java 早期的 `Vector` 與 `Hashtable` 就是這樣設計的，每個方法都是 `synchronized`。結果使用者仍然寫出 race，還付了每次呼叫都上鎖的成本。

問題不在鎖的實作，而在**介面切割的位置**。鎖保護的是「一次呼叫」，使用者需要的卻常是「連續幾次呼叫」不被打斷。這一章談的是：函式該長什麼樣子，使用者才很難用錯。

## 先建立直覺

你在售票網站看到「剩 1 張」，按下購買，卻得到「已售完」。網站的每個頁面都正確，查詢當時確實剩一張。錯的是把「查詢」和「購買」拆成兩步，中間別人可以插進來。正確的介面是一個按鈕：「買一張，買不到就告訴我」。

```
thread A: empty()? 否 ──── top() = 9 ─────────────── pop()  拿掉 9
thread B:       empty()? 否 ──── top() = 9 ── pop()  拿掉 9？不，拿掉的是下一個
                                                     ↑ 9 被處理兩次，8 沒人處理
```

這種「檢查時成立、使用時已經變了」的錯誤叫 **TOCTOU**（time-of-check to time-of-use）。它也是一大類安全漏洞的來源，見 [Ch 43](./43-concurrency-vulnerabilities.md)。

> 「不變量」與「前置條件會過期」的觀念在 [Ch 12](./12-invariants.md)，本章把它們變成介面設計的規則。

## top() 與 pop() 的介面競爭

```cpp
// race_stack.cpp — 每個成員函式都有鎖，組合起來還是錯
#include <atomic>
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>

class LockedStack {                       // 每個操作單獨看都正確
    mutable std::mutex m_;
    std::vector<int> v_;
public:
    void push(int x)   { std::lock_guard lk(m_); v_.push_back(x); }
    bool empty() const { std::lock_guard lk(m_); return v_.empty(); }
    int  top() const   { std::lock_guard lk(m_); return v_.empty() ? -1 : v_.back(); }
    bool pop()         { std::lock_guard lk(m_); if (v_.empty()) return false; v_.pop_back(); return true; }
};

int main() {
    constexpr int n = 100'000;
    LockedStack s;
    for (int i = 0; i < n; ++i) s.push(i);

    std::vector<std::atomic<int>> seen(n);   // 每個元素被處理幾次；atomic 見 Ch 26
    std::atomic<int> underflow{0};
    auto consumer = [&] {
        while (!s.empty()) {              // 檢查
            int x = s.top();              // 看
            if (x >= 0) ++seen[x];
            if (!s.pop()) ++underflow;    // 拿：可能已經不是剛才看到的那個
        }
    };
    { std::jthread a(consumer), b(consumer); }

    int lost = 0, dup = 0;
    for (auto& c : seen) { lost += (c == 0); dup += (c > 1); }
    std::printf("lost %d, processed twice %d, pop on empty %d\n", lost, dup, underflow.load());
}
```

五次執行的結果（你的數字會不同）：

```text
lost 1306, processed twice 1306, pop on empty 0
lost 0, processed twice 0, pop on empty 0
lost 977, processed twice 977, pop on empty 0
lost 154, processed twice 154, pop on empty 1
lost 0, processed twice 0, pop on empty 0
```

兩件事值得注意：

- **五次裡有兩次完全正常**。只測一次很可能就過關了。
- **TSan 沒有任何報告**。每次存取都有鎖，所以沒有 data race；錯的是時序邏輯，屬於 race condition。兩者的差別見 [Ch 4](./04-race-condition.md)。工具乾淨不等於設計正確。

### 修法：把整個交易做成一個操作

```cpp
// good_stack.cpp — 把「檢查、看、拿」合成一個操作
#include <atomic>
#include <cstdio>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>
#include <vector>

template <typename T>
class ThreadSafeStack {
    std::mutex m_;
    std::vector<T> v_;
public:
    void push(T x) {
        std::lock_guard lk(m_);
        v_.push_back(std::move(x));
    }
    std::optional<T> try_pop() {          // optional：可能有值，也可能沒有
        std::lock_guard lk(m_);
        if (v_.empty()) return std::nullopt;
        std::optional<T> out(std::move(v_.back()));
        v_.pop_back();
        return out;
    }
};

int main() {
    constexpr int n = 100'000;
    ThreadSafeStack<int> s;
    for (int i = 0; i < n; ++i) s.push(i);

    std::vector<std::atomic<int>> seen(n);
    auto consumer = [&] {
        while (auto x = s.try_pop()) ++seen[*x];
    };
    { std::jthread a(consumer), b(consumer); }

    int lost = 0, dup = 0;
    for (auto& c : seen) { lost += (c == 0); dup += (c > 1); }
    std::printf("lost %d, processed twice %d\n", lost, dup);
}
```

```text
lost 0, processed twice 0
```

`try_pop()` 在同一個 critical section 內完成檢查、讀取、移除，中間沒有縫隙。`std::optional<T>` 是「可能有值、可能沒有」的型別，迫使呼叫者面對空的情況。原本的 `empty()` 與 `top()` 被**刻意拿掉**：它們回傳的答案一離開函式就過期，留著等於邀請別人誤用。

為什麼標準的 `std::stack` 要把 `top` 和 `pop` 分開？為了例外安全。若 `pop()` 直接回傳物件，而複製到呼叫端時丟出例外，元素已經從 stack 移除，資料就遺失了；拆成兩步，複製失敗時元素還在。這個理由在單執行緒下成立，在多執行緒下則由上面的 race 壓過。我們的 `try_pop` 先把值搬進 `out`、成功後才 `pop_back`，所以搬移時丟例外也不會遺失元素。

### 檢查介面的方法

對每個公開函式問兩個問題：

1. 它的回傳值，在函式返回後還保證為真嗎？（`empty()`、`size()` 不保證）
2. 使用者會不會**根據它決定下一次呼叫**？

兩題答案是「不保證」和「會」，就該合併成一個操作。常見的改法：

| 有縫隙的介面 | 合併後 |
|---|---|
| `if (!s.empty()) { s.top(); s.pop(); }` | `try_pop()` |
| `if (!m.contains(k)) m.insert(k, v);` | `insert_if_absent(k, v)`，回傳是否插入 |
| `x = c.get(); c.set(x + 1);` | `c.update(f)` 或 `fetch_add(1)` |
| `if (q.size() < cap) q.push(v);` | `try_push(v)`，滿了回傳 `false` |

## 把鎖藏進型別

[Ch 14](./14-lock-guards.md) 的 guard 解決「忘記解鎖」。「忘記上鎖」則需要另一招：讓沒拿鎖的人**碰不到資料**。

```cpp
// sync.cpp — 沒拿鎖就碰不到資料的包裝
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

template <typename T>
class Synchronized {
    std::mutex m_;
    T value_;
public:
    explicit Synchronized(T v = T{}) : value_(std::move(v)) {}

    template <typename F>
    auto with(F&& f) {                    // 唯一的入口：鎖住之後才把資料交給 f
        std::lock_guard lk(m_);
        return std::forward<F>(f)(value_);
    }
};

int main() {
    Synchronized<std::vector<std::string>> names;
    {
        std::jthread a([&] { names.with([](auto& v) { v.push_back("ada"); }); });
        std::jthread b([&] { names.with([](auto& v) { v.push_back("bob"); }); });
    }
    // 檢查再新增，整段是一個 critical section
    bool added = names.with([](auto& v) {
        for (auto& s : v) if (s == "ada") return false;
        v.push_back("ada");
        return true;
    });
    std::printf("size = %zu, added again = %d\n",
                names.with([](auto& v) { return v.size(); }), added);
}
```

```text
size = 2, added again = 0
```

`with` 收一個函式，鎖好之後才把資料的 reference 交給它。資料是 private，沒有第二條路。多步驟的操作由使用者自己組合，「檢查再新增」整段落在同一個 critical section 裡，不必替每種組合都開一個成員函式。

folly 的 `Synchronized<T>`、Boost 的 `synchronized_value` 都是這個想法；Rust 的 `Mutex<T>` 更進一步，由編譯器保證 reference 不能活得比鎖久。C++ 沒有這層檢查，以下程式碼可以編譯：

```cpp
std::vector<std::string>* leaked;
names.with([&](auto& v) { leaked = &v; });   // 把位址偷渡出去，鎖形同虛設
```

## 回傳 reference：資料從側門溜走

```cpp
// leak_bad.cpp — 回傳 reference，把受保護的資料帶出鎖外
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

class Registry {
    std::mutex m_;
    std::vector<std::string> names_;
public:
    void add(std::string s) { std::lock_guard lk(m_); names_.push_back(std::move(s)); }
    const std::string& first() {
        std::lock_guard lk(m_);
        return names_.front();            // 返回時鎖就放開了，但位址流出去了
    }
};

int main() {
    Registry r;
    r.add("ada");
    const std::string& name = r.first();
    std::jthread([&] {                    // 另一條 thread 照規矩拿鎖新增
        for (int i = 0; i < 100; ++i) r.add("x");
    }).join();
    std::printf("first = %s\n", name.c_str());   // vector 早已搬家
}
```

```text
$ ./leak_bad
Segmentation fault (core dumped)
```

ASan 的報告：

```text
==1436597==ERROR: AddressSanitizer: heap-use-after-free on address 0x503000000040 ...
READ of size 8 at 0x503000000040 thread T0
```

`first()` 有鎖，`add()` 也有鎖，但鎖在 `return` 之後就放開，位址卻留在外面。`vector` 空間不足時會搬到新的記憶體並釋放舊的，`name` 因此指向已釋放的區塊。若兩邊同時執行，還會加上 data race。

原則是**受保護資料的 reference、指標、iterator 都不能離開鎖的範圍**。替代方案：

- 回傳**複本**：`std::string first()`。這是預設選擇。
- 資料很大而且多半只讀：存成 `std::shared_ptr<const T>`，回傳 `shared_ptr` 的複本。更新時建立新物件再換掉指標，舊讀者繼續看舊版本。
- 收一個 callback 在鎖內執行，像 `with()`，但要注意下一節。

「傳進去的函式」也是側門：`with()` 裡若呼叫使用者的程式碼，使用者就可能把 reference 存起來。

## 持鎖時呼叫別人的程式碼

```cpp
// callback_bad.cpp — 持鎖時呼叫別人給的函式
#include <cstdio>
#include <functional>
#include <mutex>
#include <vector>

class EventBus {
    std::mutex m_;
    std::vector<std::function<void(int)>> handlers_;   // function：能裝任何可呼叫物件
public:
    void subscribe(std::function<void(int)> h) {
        std::lock_guard lk(m_);
        handlers_.push_back(std::move(h));
    }
    void publish(int ev) {
        std::lock_guard lk(m_);
        for (auto& h : handlers_) h(ev);               // 不知道 h 會做什麼
    }
};

int main() {
    EventBus bus;
    bus.subscribe([&](int ev) {
        std::printf("event %d, subscribing another\n", ev);
        bus.subscribe([](int) {});                     // 再鎖同一把 mutex
        std::printf("subscribed\n");
    });
    bus.publish(1);
}
```

```text
event 1, subscribing another
（之後卡住，被 timeout 終止，rc=124）
```

handler 呼叫 `subscribe`，想鎖一把自己這條 thread 已經持有的 mutex。`std::mutex` 不可重入，標準定義為 undefined behavior，在 Linux 上的表現就是永遠等待。

更難查的情況是 handler 去拿**另一把鎖**。你的類別從此參與了一個自己不知道的鎖順序，別處只要反過來拿，就形成 [Ch 11](./11-deadlock-liveness.md) 的循環等待。你無法檢查，因為 handler 是別人寫的。

修法是在鎖內複製清單，放開鎖再呼叫（其他部分不變）：

```cpp
void publish(int ev) {
    std::vector<std::function<void(int)>> snapshot;
    {
        std::lock_guard lk(m_);
        snapshot = handlers_;
    }
    for (auto& h : snapshot) h(ev);                // 此時沒有持鎖
}
```

```text
event 1, subscribing another
subscribed
```

代價要說清楚：

- 每次 publish 複製一次清單。清單很少變動時，可改存 `shared_ptr<const vector<...>>`，只複製指標。
- 取消訂閱之後，handler **仍可能被呼叫一次**，因為快照已經拿走了。這點必須寫進文件，否則使用者會在取消後立刻銷毀 handler 要用的物件。

「別人的程式碼」不只 callback：虛擬函式、樣板參數的比較函式、使用者型別的複製建構子與**解構子**都算。這也是[練習 B](./practice-b-thread-pool.md) 要在鎖外銷毀被丟棄任務的原因。

為什麼不改用 `std::recursive_mutex`？它讓同一條 thread 可以重複上鎖，確實不會卡住。但 `publish` 正在走訪 `handlers_`，handler 又往裡面 `push_back`，走訪中的 iterator 就失效了。鎖住了，不變量卻被自己人破壞。它也對「另一把鎖」的問題毫無幫助。

## 只初始化一次

```cpp
// once.cpp — 三種「只初始化一次」
#include <cstdio>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>

struct Config {
    explicit Config(const char* how) { std::printf("init via %s\n", how); }
};

Config& magic() {
    static Config c("magic static");      // C++11 起保證只有一條 thread 初始化
    return c;
}

std::once_flag flag;
void with_call_once() {
    std::call_once(flag, [] { Config c("call_once"); });
}

std::once_flag retry_flag;
int attempts = 0;                         // 只在 call_once 內修改，由它同步
void flaky() {
    try {
        std::call_once(retry_flag, [] {
            if (++attempts < 3) throw std::runtime_error("not yet");
            std::printf("succeeded on attempt %d\n", attempts);
        });
    } catch (const std::runtime_error&) {
        // 丟例外不算完成，下一個呼叫者會重試
    }
}

int main() {
    std::vector<std::jthread> ts;
    for (int i = 0; i < 8; ++i)
        ts.emplace_back([] { magic(); with_call_once(); flaky(); });
}
```

```text
init via magic static
init via call_once
succeeded on attempt 3
```

八條 thread 同時搶，每種初始化都只成功一次。

- **magic static**：C++11 起，區域 `static` 變數的初始化保證只由一條 thread 執行，其他 thread 會等它完成。這是**首選**。
- **`std::call_once`**：旗標可以是成員變數，適合「每個物件各自延遲初始化」。
- 兩者遇到例外都**不算完成**，下一個呼叫者會重試，`flaky` 示範了前兩次失敗、第三次成功。

> `once.cpp` 用 TSan 執行時，本課環境（GCC 11 的 libtsan）會在 `flaky` 這段卡住，一般執行則正常。`call_once` 在 libstdc++ 底層是 `pthread_once`，我們推測是 TSan 攔截該函式後沒有處理例外離開的情況，但沒有進一步查證。要用 TSan 檢查時，請先拿掉會丟例外的部分。

### 底層：magic static 編譯出什麼

`Config& instance() { static Config c; return c; }` 用 `g++ -O2 -S` 編譯，節錄如下：

```text
instance():
    movzbl  guard variable for instance()::c(%rip), %eax
    testb   %al, %al
    je      .L13                      ← 還沒初始化才走慢路徑
    ret                               ← 平常：讀 1 byte、比較、返回
.L13:
    call    __cxa_guard_acquire       ← 搶到初始化權，或等別人做完
    call    Config::Config()
    call    __cxa_guard_release       ← 標記完成，喚醒等待者
    （建構子丟例外 → __cxa_guard_abort，讓下一個人重試）
```

編譯器替你產生的正是「先不上鎖檢查一次，沒好才進慢路徑再檢查」，也就是下面要談的 double-checked locking，而且是正確的版本。

## Double-checked locking 的歷史

在 C++11 之前，標準裡沒有 thread，延遲初始化的 singleton 若每次都上鎖又嫌慢，於是出現這個聰明的寫法：

```cpp
// dcl_bad.cpp — 經典的錯誤 double-checked locking
#include <cstdio>
#include <mutex>
#include <thread>
#include <vector>

struct Widget { int a = 1, b = 2; };

std::mutex m;
Widget* instance = nullptr;               // 普通指標

Widget* get() {
    if (instance == nullptr) {            // 第一次檢查：沒有鎖
        std::lock_guard lk(m);
        if (instance == nullptr)          // 第二次檢查：有鎖
            instance = new Widget;
    }
    return instance;
}

int main() {
    std::vector<std::jthread> ts;
    for (int i = 0; i < 4; ++i)
        ts.emplace_back([] { if (get()->a + get()->b != 3) std::printf("broken\n"); });
}
```

在我們的機器上執行沒有異常，TSan 則立刻抓到：

```text
WARNING: ThreadSanitizer: data race (pid=956799)
  Read of size 8 at 0x55555555a040 by thread T2:
    #0 get() .../dcl_bad.cpp:13
  Previous write of size 8 at 0x55555555a040 by thread T1 (mutexes: write M9):
    #0 get() .../dcl_bad.cpp:16
```

問題在 `instance = new Widget;` 其實是三步：

```
① 配置記憶體    ② 在裡面建構 Widget    ③ 把位址存進 instance
```

編譯器或 CPU 可以讓別的 thread 先看到 ③、後看到 ②。第一次檢查沒有鎖，於是另一條 thread 可能看到非 null 的指標，拿去用時 `Widget` 還沒建構完。Java 社群在 2000 年前後公開聲明這個寫法是壞的；C++ 則由 Meyers 與 Alexandrescu 在 2004 年的文章說明，當時的標準下**沒有可攜的方法能寫對**，加 `volatile` 也不行。

C++11 定義了 memory model 之後，才有正確版本：

```cpp
// dcl_good.cpp（main 與上例相同）
std::atomic<Widget*> instance{nullptr};

Widget* get() {
    Widget* p = instance.load(std::memory_order_acquire);
    if (p == nullptr) {
        std::lock_guard lk(m);
        p = instance.load(std::memory_order_relaxed);   // 鎖內已有同步
        if (p == nullptr) {
            p = new Widget;
            instance.store(p, std::memory_order_release);   // 建構完才發布
        }
    }
    return p;
}
```

TSan 執行沒有報告。`release` 與 `acquire` 成對使用，保證「看到指標的人，也看得到指標之前的所有寫入」，完整解釋在 [Ch 28](./28-memory-orders.md)，現在先知道有這個對應關係即可。

實務結論：**不要自己寫，用 magic static**。知道這段歷史的價值在於，你會在舊程式碼與面試裡遇到它，也能看懂它錯在哪一步。

## 對比與取捨

| 保護方式 | 優點 | 缺點 | 適用 |
|---|---|---|---|
| 內部上鎖（類別自己鎖） | 使用者不必知道有鎖 | 無法跨多次呼叫 | 操作可以合併成完整交易時 |
| `with(f)` 型 | 可任意組合、不會忘記上鎖 | `f` 太長會拖住大家；`f` 內可能 deadlock | 內部狀態複雜、操作多變 |
| 外部上鎖（文件要求使用者鎖） | 最有彈性，單執行緒時沒有成本 | 完全靠自律 | 標準容器就是這種 |
| 不可變物件 + 換指標 | 讀者不互相阻塞 | 更新要複製整份 | 讀遠多於寫的設定檔 |

標準容器選擇外部上鎖，保證是「多條 thread 同時**只讀**同一個物件沒問題；只要有人寫，就要自己同步」。它沒有承諾更多。C++ 慣例上，`const` 成員函式也意味著可以並行呼叫，所以 `const` 函式裡若有 `mutable` 的快取，要自己加鎖。

## 踩雷集錦

1. **「每個函式都有鎖，所以類別是 thread-safe」**：本章第一個例子就是反例。要看使用者會怎麼**組合**這些函式。

2. **`size()` 拿來做決定**：在並行容器中，它只能用於監控或記錄，不能當下一步操作的依據。

3. **在 public 函式裡呼叫另一個 public 函式**：兩個都上鎖，就自己等自己。慣例是把實作放在 private 的 `xxx_locked()`，前提是「呼叫者已持鎖」，public 函式只負責上鎖再轉呼叫。

4. **在建構子裡就啟動 thread 並傳出 `this`**：thread 可能在物件建構完成前就開始使用它，若有衍生類別更明顯，虛擬函式會叫到錯的版本。讓 thread 是最後一個成員、並把類別標成 `final`，或改用另外的 `start()`。

5. **用一把鎖保護 `a`、另一把保護 `b`，但規則同時涉及兩者**：例如 `a + b` 必須固定。不變量跨越哪些資料，鎖就要涵蓋哪些資料。

## 進階：再往深一層

- **讓編譯器檢查鎖**：clang 的 thread safety analysis 可以標註「這個成員由 `m_` 保護」，沒拿鎖就存取會在編譯時警告，見 [Ch 20](./20-helgrind-static-analysis.md)。這也讓 `xxx_locked()` 的前提變成可檢查的。
- **縮小鎖的範圍**：一把大鎖成為瓶頸時，可以把資料切成多份、各自上鎖（sharding），見 [Ch 41](./41-scalable-design.md)。先把介面做對，日後才有空間換內部實作；會洩漏 reference 的介面則很難再改。
- **Lock-free 不會自動解決介面問題**：把 mutex 換成 atomic，分開的 `empty()` 與 `pop()` 依然有縫隙。

## 動手練習

1. 替 `LockedStack` 寫一個壓力測試，統計跑 20 次中有幾次出錯。加上 `std::this_thread::yield()` 在 `top()` 與 `pop()` 之間，比例怎麼變？
2. 用 `Synchronized<std::map<std::string, int>>` 實作字數統計，四條 thread 同時累加。
3. 替 `EventBus` 加上 `unsubscribe`，並寫出一段文件，說明取消之後 handler 是否還可能被呼叫。

## 本章重點整理

- 執行緒安全的單位是「使用者的一次交易」，不是「一次函式呼叫」。
- 不讓 reference、指標、iterator 離開鎖的範圍；不在持鎖時呼叫不認識的程式碼。
- 一次性初始化用 magic static；需要每物件一個旗標時用 `call_once`。
- double-checked locking 錯在未同步地發布指標，C++11 起可用 acquire/release 寫對。

## 自我檢核

- [ ] 給你一個陌生的「thread-safe queue」標頭檔，能說出你會先檢查哪些函式簽名
- [ ] 能解釋為什麼 TSan 對 `race_stack.cpp` 沒有報告
- [ ] 不看筆記，畫出錯誤的 double-checked locking 會出事的交錯順序
- [ ] 能說服同事不要用 `recursive_mutex` 解決 callback deadlock
- [ ] 想一個你用過的 API，指出它有沒有「檢查與使用分開」的縫隙

## 延伸閱讀

### 論文與歷史文件

- **[C++ and the Perils of Double-Checked Locking](https://www.aristeia.com/Papers/DDJ_Jul_Aug_2004_revised.pdf)** — Scott Meyers 與 Andrei Alexandrescu（Dr. Dobb's Journal，2004）
  - **核心貢獻**：逐步推翻每一種看似可行的修補，包括 `volatile`
  - **讀哪裡**：全文；最後的結論寫於 C++11 之前，現在已有正確解法
  - **和本章的關聯**：`dcl_bad.cpp` 為何錯的完整論證
- **[The "Double-Checked Locking is Broken" Declaration](https://www.cs.umd.edu/~pugh/java/memoryModel/DoubleCheckedLocking.html)** — David Bacon 等多位作者連署
  - **讀哪裡**：前半段；後面是 JDK 5 之後 `volatile` 的修正
  - **學到什麼**：Java 遇到的同一個問題。注意 Java 的 `volatile` 與 C++ 的意義不同

### 文章

- **[Double-Checked Locking is Fixed In C++11](https://preshing.com/20130930/double-checked-locking-is-fixed-in-cpp11/)** — Jeff Preshing（2013）
  - **讀哪裡**：全文，含各平台產生的指令
  - **學到什麼**：acquire/release 版本為什麼正確。適合讀完 Ch 28 再回來看第二次

### 官方文件

- **[C++ Core Guidelines](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines)** — Bjarne Stroustrup、Herb Sutter 主編
  - **讀哪裡**：CP.22（持鎖時不要呼叫未知程式碼）、CP.50（mutex 與它保護的資料定義在一起）、CP.110（不要自己寫 double-checked locking）
  - **學到什麼**：可以直接引用在 code review 的規則與理由

### 書籍

- **《C++ Concurrency in Action》第 2 版** — Anthony Williams（Manning，2019）
  - **讀哪裡**：第 3 章「Spotting race conditions inherent in interfaces」一節，以及第 6 章的鎖式資料結構
  - **學到什麼**：`stack` 介面的其他修法及各自的例外安全分析

Part 2 的零件都齊了：會自己收尾的 thread、鎖、可取消的等待、future，以及介面設計的原則。把它們組成一個 thread pool。

→ [練習 B：Thread pool](./practice-b-thread-pool.md)
