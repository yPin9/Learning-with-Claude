# Ch 13 — std::thread、jthread 與 RAII

> **目標**：從 C 的角度讀懂本課會用到的 C++ 語法，能正確啟動、傳參數、結束一條 C++ thread，並說得出 `std::thread` 底下那層 pthread 做了什麼。

> **環境**：g++ 11.4.0、glibc 2.35，Ubuntu 22.04（WSL2），x86-64。除非另外說明，編譯指令都是 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread 檔名.cpp -o 檔名`。

## 為什麼需要這個？

[Ch 3](./03-first-pthread.md) 的 `pthread_create` 有三個地方全靠人自律：

1. **參數是 `void*`**。轉型轉錯，編譯器不會說話；要傳兩個值就得自己包 struct，還要想好誰負責 `free`。
2. **`pthread_join` 要自己記得呼叫**。函式中間多一個 `return`，那條路徑就漏掉了。
3. **`pthread_mutex_unlock` 也一樣**，漏掉一次就可能整個程式卡死。

第 2、3 點其實是同一種問題：「取得某樣東西之後，不管從哪條路離開，都要歸還」。C 的慣用解法是 `goto cleanup`，它可行，但每加一條離開路徑都要人工檢查一次。C++ 把這件事交給編譯器，做法叫 RAII。Part 2 的所有工具（`jthread`、`lock_guard`、`future`）都建立在它上面，所以我們先花一節把語法補齊。

## 先建立直覺：從 C 到「讀得懂本課的 C++」

想像飯店的房卡：進房時插卡取電，離開時抽卡，電就斷了。你不需要記得關燈，因為「離開」這個動作本身就包含斷電。RAII（Resource Acquisition Is Initialization，資源取得即初始化）就是這張房卡：**物件誕生時取得資源，物件消失時歸還**。而區域變數何時消失，由大括號決定。

```
{                          C 的寫法                C++ 的 RAII
  取得資源                  lock(&m);               Guard g(m);   ← 建構子 lock
  做事、可能提早 return      每條路徑都要 unlock      （不用寫）
}                          unlock(&m);             ← 編譯器在每個出口插入解構子
```

比喻的限制：房卡管不到「你把鑰匙影印給別人」。如果你把資源的位址偷偷留到物件消失之後再用，RAII 救不了你，本章後面會看到。

先整支跑一次，再逐項對照：

```cpp
// cpp_tour.cpp — 本課會用到的 C++ 語法，一次看完
#include <cstdio>
#include <memory>    // unique_ptr
#include <utility>   // move

// 1. RAII：建構子取得資源，解構子歸還
struct Tracer {
    const char* name;
    explicit Tracer(const char* n) : name(n) { std::printf("+ %s\n", name); }
    ~Tracer() { std::printf("- %s\n", name); }
};

// 2. reference：int& 是別名，不是複本
void add_by_value(int x) { x += 10; }
void add_by_ref(int& x)  { x += 10; }

// 3. template：T 由呼叫處的引數推出來
template <typename T>
T bigger(T a, T b) { return a > b ? a : b; }

int main() {
    {
        Tracer a("a");
        Tracer b("b");
        std::printf("in scope\n");
    }   // 編譯器在這個右大括號插入 b、a 的解構

    int n = 1;
    add_by_value(n);
    std::printf("by value: n = %d\n", n);
    add_by_ref(n);
    std::printf("by ref:   n = %d\n", n);

    // 4. lambda：[n] 複製一份，[&n] 存 reference
    auto copy = [n] { return n; };
    auto ref  = [&n] { return n; };
    n = 99;
    std::printf("copy sees %d, ref sees %d\n", copy(), ref());

    // 5. move：把所有權交出去，不複製
    std::unique_ptr<int> p = std::make_unique<int>(7);
    std::unique_ptr<int> q = std::move(p);
    std::printf("p is %s, *q = %d\n", p ? "non-null" : "null", *q);

    std::printf("bigger: %d, %.1f\n", bigger(3, 5), bigger(2.5, 1.5));
}
```

```text
+ a
+ b
in scope
- b
- a
by value: n = 1
by ref:   n = 11
copy sees 11, ref sees 99
p is null, *q = 7
bigger: 5, 2.5
```

| C++ 寫法 | 用 C 來想 | 要記住的事 |
|---|---|---|
| `struct T { T(...); ~T(); };` | `T_init()` 與 `T_destroy()` | 建構子（constructor）在宣告處執行；解構子（destructor）在離開 scope 時**自動**執行，順序與宣告相反 |
| `int& x`（reference，參考） | `int *const x`，使用時自動加 `*` | 它是別名，不是複本。被指的東西消失了，它一樣會懸空 |
| `[n] { ... }`（lambda） | 一個匿名 struct 加一個函式；`n` 是 struct 的欄位 | `[n]` 複製值、`[&n]` 存位址、`[&]` 代表用到的全部存位址 |
| `std::move(p)`（移動） | 把指標交給別人，自己設成 `NULL` | `move` 本身不搬任何東西，它表示「這個物件的內容可以被拿走」 |
| `template <typename T>` | 會做型別檢查的巨集，每種型別產生一份程式碼 | `vector<int>` 讀作「元素是 int 的 vector」；角括號裡是型別參數 |
| `auto` | 讓編譯器填型別 | 型別仍然是固定的，不是動態型別 |
| `throw` / `try` / `catch`（例外） | 會自動逐層返回的錯誤碼 | 逐層返回時，沿途區域物件的解構子**都會執行**，這叫 stack unwinding |

另外兩個符號：`std::` 是標準函式庫的命名空間（namespace，名稱的前綴，避免撞名）；`= delete` 表示「禁止這個操作」，例如 mutex 不能複製。

想把這些學扎實，本 repo 的現代 C++ 課有對應章節：[RAII](../../programming/modern_cpp/03-raii.md)、[reference](../../programming/modern_cpp/02-references-and-const.md)、[lambda](../../programming/modern_cpp/09-lambdas.md)、[move](../../programming/modern_cpp/05-move-semantics.md)、[template](../../programming/modern_cpp/07-templates-basics.md)。讀本課不必先讀完它們，卡住再去查。

## 啟動一條 std::thread

```cpp
// hello.cpp
#include <cstdio>
#include <thread>

void greet(int id, const char* word) {
    std::printf("thread %d says %s\n", id, word);
}

int main() {
    std::thread t1(greet, 1, "hi");                       // 函式 + 參數
    std::thread t2([] { std::printf("lambda thread\n"); }); // lambda
    t1.join();
    t2.join();
}
```

```text
thread 1 says hi
lambda thread
```

兩行的先後順序不固定。和 `pthread_create` 相比：

- **建構物件就是啟動**，沒有另外的 `start()`。
- 第一個引數是任何「可以呼叫的東西」（函式、lambda），後面的引數照順序交給它。型別由編譯器檢查，不再經過 `void*`。
- thread 函式的回傳值會被**丟棄**。要拿結果，用 [Ch 16](./16-future-promise-async.md) 的 future。

### 忘記 join：直接終止程式

```cpp
// forget_join.cpp — 故意忘記 join
#include <cstdio>
#include <thread>

int main() {
    std::thread t([] { std::printf("working\n"); });
    std::printf("main is leaving\n");
}   // t 仍是 joinable，解構子呼叫 std::terminate()
```

```text
main is leaving
working
terminate called without an active exception
Aborted (core dumped)
```

`std::thread` 物件只要還「代表一條 thread」，就稱為 **joinable**。呼叫 `join()`（等它結束）或 `detach()`（放棄管理）之後就不再是。解構時若仍 joinable，標準規定呼叫 `std::terminate()`，它預設以 `abort()` 結束整個行程。`without an active exception` 的意思是「這次 terminate 不是由例外引起的」，看到這行，第一個懷疑對象就是沒 join 的 thread。

> 輸出的前兩行順序不固定，`working` 也可能來不及印。另外，把輸出接到管線或檔案時，`printf` 的緩衝區可能還沒寫出就被 `abort()` 丟掉，前兩行會一起消失。上面是用 `stdbuf -oL ./forget_join` 強制逐行輸出的結果。

為什麼這麼兇？看看另外兩個選項：

- **解構時自動 detach**：thread 可能還握著區域變數的 reference，而那些變數正要消失。結果是安靜的記憶體毀損。
- **解構時自動 join**：不會毀損，但程式可能在你沒預期的右大括號停住；要是那條 thread 在等一個永遠不會來的事件，就是 deadlock。

委員會在 C++11 選了「都不要猜，立刻失敗」。C++20 有了停止機制之後，才補上會自動 join 的 `jthread`。

### join 寫了，例外卻跳過它

```cpp
// exc_bad.cpp — join 寫了，但例外跳過它
#include <cstdio>
#include <stdexcept>
#include <thread>

void step2() { throw std::runtime_error("step2 failed"); }

void run() {
    std::thread t([] { std::printf("background\n"); });
    step2();        // 丟出例外，下一行不會執行
    t.join();
}

int main() {
    try {
        run();
    } catch (const std::exception& e) {
        std::printf("caught: %s\n", e.what());
    }
}
```

```text
background
terminate called without an active exception
Aborted (core dumped)
```

`main` 明明有 `catch`，卻沒有印出 `caught`。因為例外離開 `run()` 時，stack unwinding 會先解構 `t`，而 `t` 仍是 joinable，程式在到達 `catch` 之前就被終止了。提早 `return` 會踩到一樣的坑。這正是 RAII 要解決的問題。

## jthread：把 join 放進解構子

把上例的 `run()` 換成 `std::jthread`（joining thread），並刪掉 `t.join()`，其他不動：

```cpp
void run() {
    std::jthread t([] { std::printf("background\n"); });
    step2();        // 丟出例外，離開 run() 時 t 的解構子照樣執行
}
```

```text
background
caught: step2 failed
```

`jthread` 還多了一項能力：取消。如果 thread 函式的第一個參數是 `std::stop_token`，`jthread` 會自動傳一個進去，解構時先送出停止請求再 join：

```cpp
// jthread_stop.cpp
#include <chrono>
#include <cstdio>
#include <thread>
using namespace std::chrono_literals;   // 讓 50ms 這種寫法成立

int main() {
    {
        std::jthread worker([](std::stop_token st) {
            int ticks = 0;
            while (!st.stop_requested()) {
                std::this_thread::sleep_for(50ms);
                ++ticks;
            }
            std::printf("worker: stopped after %d ticks\n", ticks);
        });
        std::this_thread::sleep_for(220ms);
        std::printf("main: leaving scope\n");
    }   // 解構子：request_stop()，再 join()
    std::printf("main: worker is gone\n");
}
```

```text
main: leaving scope
worker: stopped after 5 ticks
main: worker is gone
```

停止是**合作式**的：`request_stop()` 只設定一個旗標，worker 不檢查就不會停，解構子也就會一直等。完整機制見 [Ch 15](./15-cv-stop-token.md)。

**本課的預設選擇是 `jthread`**。只有編譯器不支援（C++20 之前），或要示範底層行為時，才用 `std::thread`。

## 參數怎麼傳進去：先複製，再交付

新 thread 執行時，呼叫端的區域變數可能已經不在了。所以 `std::thread` 的規則是：**所有參數都先複製（或移動）一份到新 thread 自己的儲存空間**，不管函式參數怎麼宣告。

```cpp
// args.cpp
#include <cstdio>
#include <functional>   // std::ref
#include <memory>
#include <string>
#include <thread>

struct Noisy {
    Noisy() = default;
    Noisy(const Noisy&) { std::printf("  copy\n"); }
    Noisy(Noisy&&) noexcept { std::printf("  move\n"); }
};

void take(const Noisy&) { std::printf("  running\n"); }
void add(int& total) { total += 5; }
void own(std::unique_ptr<std::string> s) { std::printf("got \"%s\"\n", s->c_str()); }

int main() {
    Noisy n;
    std::printf("pass n:\n");
    std::thread(take, n).join();               // 參數型別是 const&，仍然會複製
    std::printf("pass std::ref(n):\n");
    std::thread(take, std::ref(n)).join();     // 明說要傳 reference

    int total = 0;
    std::thread(add, std::ref(total)).join();
    std::printf("total = %d\n", total);

    auto msg = std::make_unique<std::string>("moved in");
    std::thread(own, std::move(msg)).join();   // unique_ptr 只能 move
    std::printf("msg is %s\n", msg ? "still here" : "null");
}
```

```text
pass n:
  copy
  running
pass std::ref(n):
  running
total = 5
got "moved in"
msg is null
```

`take` 的參數是 `const Noisy&`，照一般呼叫的直覺不會複製，實際上卻複製了一次。要傳 reference 就得用 `std::ref` 明說，它的意思是「我知道風險，我保證這個物件活得比 thread 久」。

如果函式要的是可修改的 `int&`，你又忘了 `std::ref`，編譯器會擋下來：

```cpp
// ref_err.cpp — 這支編不過
#include <thread>

void add(int& total) { total += 5; }

int main() {
    int total = 0;
    std::thread t(add, total);
    t.join();
}
```

```text
/usr/include/c++/11/bits/std_thread.h:130:72: error: static assertion failed: std::thread arguments must be invocable after conversion to rvalues
```

（錯誤訊息很長，這是關鍵的一行。）內部那份複本會以「可以被拿走的暫時值」（rvalue）身分交給函式，而 `int&` 不接受暫時值。這是刻意的保護：否則函式改到的是內部複本，你的 `total` 永遠是 0，而且沒有任何警告。

### lambda 的 [&] 沒有這層保護

```cpp
// dangling.cpp — 故意錯：thread 活得比它引用的變數久
#include <chrono>
#include <cstdio>
#include <thread>

std::thread start() {
    int local = 42;
    return std::thread([&local] {               // 存的是 local 的位址
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        std::printf("local = %d\n", local);     // start() 早就返回了
    });
}

int main() {
    std::thread t = start();
    t.join();
}
```

這是 undefined behavior，不同編譯選項的結果如下（你的數字會不同）：

```text
$ ./dangling          # -O2
local = 42
$ ./dangling_O0       # -O0
local = 23721
```

`-O2` 印出「正確」的 42，這是最危險的情況：測試會過，換個編譯選項就壞。用 AddressSanitizer（ASan，偵測記憶體錯誤的編譯器工具）可以抓到：

```bash
g++ -std=c++20 -O2 -g -pthread -fsanitize=address dangling.cpp -o dangling_asan
ASAN_OPTIONS=detect_stack_use_after_return=1 ./dangling_asan
```

```text
==525838==ERROR: AddressSanitizer: stack-use-after-return on address 0x7210020000b0 ...
READ of size 4 at 0x7210020000b0 thread T1
    #0 0x5edd24cb2cd9 in operator() .../dangling.cpp:10
```

判斷規則：thread 若會在目前 scope 結束前 join（例如同一個大括號內的 `jthread`），用 `[&]` 沒問題；thread 物件若會離開這個 scope，就把需要的值複製（`[local]`）或移動（`[p = std::move(p)]`）進去。

## 底層機制：它是怎麼運作的？

我們直接讀 GCC 11 的 `/usr/include/c++/11/bits/std_thread.h`。`std::thread` 唯一的資料成員是一個 id，內容就是 `pthread_t`。以下是保留原意的節錄：

```text
class thread {
    id _M_id;                              // 內含 pthread_t
    ~thread()  { if (joinable()) std::terminate(); }
    bool joinable() const { return !(_M_id == id()); }     // 不是「空 id」就是 joinable
    thread(const thread&) = delete;        // 不能複製
    thread(thread&& t)    { swap(t); }     // 可以移動：交換 id
};
```

建構時發生的事：

```
呼叫端 thread                                   新 thread
─────────────                                   ─────────
std::thread t(f, a, b)
 1. new _State_impl：在 heap 上
    存放 f、a、b 的複本
 2. pthread_create(&_M_id, NULL,
      固定的進入點函式, state 指標)  ──clone3──►  3. 進入點把 void* 轉回 state
                                                 4. state->_M_run() → f(a, b)
 5. 建構子返回                                    6. 刪除 state（參數的解構子在此執行）
                                                 7. 返回 → thread 結束
t.join() → pthread_join(_M_id) → futex 等待 ◄──── kernel 在 thread 結束時喚醒
```

這正是你在 Ch 3 手寫的「包一個 struct、傳 `void*`、在另一邊轉回來並 `free`」。差別在於編譯器替每種 `f(a, b)` 的組合產生型別正確的 struct，你沒有機會轉錯。

用 gdb 在 thread 函式設中斷點，可以看到這幾層：

```text
Thread 2 "bt" hit Breakpoint 1, body () at bt.cpp:4
#0  body () at bt.cpp:4
#1  0x00007ffff7cdc283 in ?? () from /lib/x86_64-linux-gnu/libstdc++.so.6
#2  0x00007ffff78949e3 in start_thread (arg=<optimized out>) at ./nptl/pthread_create.c:442
#3  0x00007ffff7926760 in clone3 () at ../sysdeps/unix/sysv/linux/x86_64/clone3.S:81
```

`#2` 與 `#3` 和 C 程式相同，多出來的 `#1` 是 libstdc++ 的進入點（系統沒裝它的除錯符號，所以是 `??`）。

既然底下是 pthread，就能用 `native_handle()` 拿回 `pthread_t`，去做標準 C++ 沒有提供的事，例如命名或綁定 CPU：

```cpp
// native.cpp
#include <cstdio>
#include <pthread.h>
#include <thread>

int main() {
    std::jthread t([] { std::this_thread::sleep_for(std::chrono::milliseconds(50)); });
    pthread_setname_np(t.native_handle(), "part2-worker");   // Linux 限制：含結尾 '\0' 共 16 bytes
    char name[16];
    pthread_getname_np(t.native_handle(), name, sizeof name);
    std::printf("name = %s, hardware_concurrency = %u\n", name, std::thread::hardware_concurrency());
    std::printf("sizeof(std::thread) = %zu, sizeof(pthread_t) = %zu\n",
                sizeof(std::thread), sizeof(pthread_t));
}
```

```text
name = part2-worker, hardware_concurrency = 16
sizeof(std::thread) = 8, sizeof(pthread_t) = 8
```

`std::thread` 和 `pthread_t` 一樣大，抽象沒有增加物件大小。額外成本是一次 heap 配置（存放參數）。`hardware_concurrency()` 只是提示值，標準允許它在無法得知時回傳 0，拿來決定 thread 數時要處理這種情況。

> **要不要加 `-pthread`？** glibc 2.34 起 pthread 併入 libc，所以在本課環境漏掉它也能連結並執行（實測可行）。在較舊的系統上，漏掉它常見的結果是執行時丟出 `std::system_error`。請一律加上，這樣程式碼換環境也不會壞。

## 自己寫一個會 join 的包裝

在 C++11/14/17 的專案裡沒有 `jthread`，這個小類別很常見：

```cpp
// joining.cpp — 自己寫一個 jthread 的核心
#include <cstdio>
#include <thread>
#include <utility>
#include <vector>

class JoiningThread {
    std::thread t_;
public:
    explicit JoiningThread(std::thread t) : t_(std::move(t)) {}
    ~JoiningThread() { if (t_.joinable()) t_.join(); }

    JoiningThread(JoiningThread&&) noexcept = default;              // 可以移動
    JoiningThread(const JoiningThread&) = delete;                   // 不能複製
    JoiningThread& operator=(const JoiningThread&) = delete;
};

int main() {
    long sums[4] = {};
    {
        std::vector<JoiningThread> pool;
        for (int i = 0; i < 4; ++i)
            pool.emplace_back(std::thread([i, &sums] {
                for (int k = 1; k <= 1000; ++k) sums[i] += k * (i + 1);
            }));
    }   // vector 解構 → 每個元素解構 → 全部 join 完才往下
    for (long s : sums) std::printf("%ld ", s);
    std::printf("\n");
}
```

```text
500500 1001000 1501500 2002000 
```

三個重點：

- **`thread` 不能複製、可以移動**，因為「同一條 thread 有兩個擁有者」沒有意義：誰負責 join？所以要放進 `vector` 時必須 `std::move`，或直接給它暫時物件。
- 四條 thread 各寫 `sums` 的不同元素，沒有 data race；`join` 又保證它們的寫入在主執行緒讀取之前完成。（四個 `long` 擠在同一條 cache line 會影響效能，那是 [Ch 40](./40-false-sharing-contention.md) 的主題。）
- `[i, &sums]`：`i` 必須複製。寫成 `[&i]`，迴圈下一圈就把它改掉了，那是 data race。

## 對比與取捨

| 方案 | 忘記 join | 參數型別檢查 | 取消機制 | 適用情境 |
|---|---|---|---|---|
| `pthread_create` | 無聲洩漏 thread 資源 | 無（`void*`） | `pthread_cancel`，很難用對 | C 程式；需要自訂 stack 大小等屬性 |
| `std::thread` | `std::terminate` | 有 | 無，自己做 | C++11–17；要包進自己的 RAII 型別 |
| `std::jthread` | 自動 join | 有 | `stop_token` | C++20 的預設選擇 |
| `std::async` / thread pool | 由 future 或 pool 管理 | 有 | 視實作而定 | 想要「結果」而不是「thread」，見 [Ch 16](./16-future-promise-async.md) 與[練習 B](./practice-b-thread-pool.md) |

標準的 `std::thread` 沒有介面可以設定 stack 大小。真的需要時，直接用 `pthread_attr_t` 搭配 `pthread_create`。

## 踩雷集錦

1. **「在 main 包 try/catch 就能接到 thread 的例外」**：不行。每條 thread 有自己的 call stack，例外不會跨過去。從 thread 函式逃出的例外一律觸發 `std::terminate`。在 `try` 區塊裡執行 `std::jthread t([] { throw std::runtime_error("lost"); });`，`catch` 永遠不會執行：

   ```text
   terminate called after throwing an instance of 'std::runtime_error'
     what():  lost
   Aborted (core dumped)
   ```

   換成 `jthread` 也一樣。要把例外帶回來，用 [Ch 16](./16-future-promise-async.md) 的 future。

2. **對還在跑的 `std::thread` 重新賦值**：`t = std::thread(...)` 時若舊的 `t` 仍 joinable，一樣會 `std::terminate`（實測確認）。先 `join` 再賦值。`jthread` 的賦值則會先停止並 join 舊的。

3. **「函式參數是 `const T&`，所以不會複製」**：會複製。大型物件請用 `std::ref`，或移動進去。

4. **`std::jthread(work);` 忘了取名字**：這是暫時物件，在分號處就解構，也就是立刻 join，程式變成循序執行。這和 [Ch 14](./14-lock-guards.md) 忘記替 lock guard 命名是同一類錯誤。

5. **用 `detach()` 讓編譯器或 terminate 閉嘴**：detach 之後沒有任何標準方法能知道它何時結束。`main` 返回後，全域物件開始解構，被 detach 的 thread 若還在使用它們，就是 undefined behavior。除非能證明它不碰任何可能先消失的東西，否則不要用。

## 進階：再往深一層

- **成員 thread 的宣告順序**：把 `jthread` 放在 class 裡時，請**最後**宣告。成員依宣告順序建構、反向解構；`jthread` 最後宣告，才會在它使用的 mutex、queue 都建好之後啟動，並在它們消失之前 join。[Ch 15](./15-cv-stop-token.md) 有完整例子。
- **建立一堆 thread 時中途失敗**：`std::thread` 建構失敗會丟 `std::system_error`（例如行程數達到上限）。若用 `vector<std::thread>`，前面已建立的那些會在 unwinding 時觸發 terminate；用 `vector<std::jthread>` 則會被正常 join。
- **structured concurrency（結構化並行）**：「子任務不能活得比建立它的 scope 久」這個原則，讓並行程式可以像一般函式呼叫那樣推理。`jthread` 配合 scope 就是它的雛形，延伸閱讀有一篇專文。

## 動手練習

1. 把 `forget_join.cpp` 的 `t` 改成 `t.detach()`，在 lambda 開頭加 `sleep_for(100ms)`。`working` 還會出現嗎？為什麼？
2. 把 `joining.cpp` 的 `[i, &sums]` 改成 `[&]`，用 TSan 執行（做法見 [Ch 0](./00-environment-setup.md)，記得 `setarch -R`），找出報告指到哪個變數。
3. 刪掉 `JoiningThread` 的解構子，先預測輸出再執行。

## 本章重點整理

- RAII 把「歸還資源」綁在 scope 結束，`return` 與例外都逃不掉。
- `std::thread` 是包著 `pthread_t` 的可移動、不可複製物件；仍 joinable 就解構會 `std::terminate`。
- 參數先複製到 heap 上的 state，再交給新 thread；要傳 reference 必須用 `std::ref`，並自己保證生命週期。
- `std::jthread` 的解構子會 `request_stop()` 再 `join()`；若 worker 不理會停止請求，解構子就會一直等。

## 自我檢核

- [ ] 不看筆記，解釋為什麼 C++11 選擇 `std::terminate`，而不是自動 join 或自動 detach
- [ ] 能畫出 `std::thread t(f, a)` 從建構到 `f` 開始執行之間的步驟
- [ ] 給你一段用 `[&]` 建立 thread 的程式碼，能說出判斷它是否安全的依據
- [ ] 同事說「我有 join，所以不會 terminate」，你能舉出一個反例
- [ ] 能說出什麼情況下 `jthread` 的解構子會卡住

## 延伸閱讀

### 標準與提案

- **[[thread.thread.class]](https://eel.is/c++draft/thread.thread.class)** — C++ 標準草案
  - **讀哪裡**：建構子 `[thread.thread.constr]` 與解構子 `[thread.thread.destr]` 兩小節
  - **學到什麼**：「先複製再呼叫」與「joinable 就 terminate」的正式條文；讀過本章的節錄後就能看懂
- **[P0660R10: Stop Token and Joining Thread](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p0660r10.pdf)** — Nicolai Josuttis 等人（WG21，2019）
  - **讀哪裡**：開頭的動機；後面的條文可以跳過
  - **學到什麼**：`jthread` 為什麼要同時處理 join 與停止。建議先讀完 Ch 15 再看細節
- **[N2802: A plea to reconsider detach-on-destruction for thread objects](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2008/n2802.html)** — Hans Boehm（WG21，2008）
  - **讀哪裡**：全文，篇幅很短
  - **學到什麼**：早期草案真的採用過自動 detach，這篇說明它為什麼危險，對應本章「為什麼這麼兇」

### 文章

- **[Notes on structured concurrency, or: Go statement considered harmful](https://vorpus.org/blog/notes-on-structured-concurrency-or-go-statement-considered-harmful/)** — Nathaniel J. Smith（2018）
  - **讀哪裡**：前半段對 `go` 與 `goto` 的類比；後半段是 Python Trio 的設計，可略讀
  - **學到什麼**：為什麼 thread 的生命週期應該跟著 scope 走。不需要會 Go 或 Python

### 書籍

- **《C++ Concurrency in Action》第 2 版** — Anthony Williams（Manning，2019）
  - **讀哪裡**：第 2 章「Managing threads」
  - **學到什麼**：更多傳參數與轉移所有權的例子。這本書以 C++17 為準，書中自製的 `joining_thread` 就是 `jthread` 的前身

thread 的生命週期有 RAII 顧著了，下一章用同一招處理鎖。

→ [Ch 14 Lock guard 與 scoped_lock](./14-lock-guards.md)
