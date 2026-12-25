# Ch 20 — Helgrind、DRD 與靜態 thread safety analysis

> **目標**：能用 Helgrind 與 DRD 檢查一支沒有重新編譯的程式，看得懂它們和 TSan 為什麼給出不同答案；再用 clang 的註解，讓「忘記拿鎖」在編譯時就出現警告。

> **環境**：valgrind 3.22.0 與 gcc 13.3 在 [Ch 0](./00-environment-setup.md) 的 `mtlab` 容器內執行；clang 14 的靜態分析與 Python 在 WSL2 Ubuntu 22.04 上執行。

## 為什麼需要這個？

[Ch 19](./19-thread-sanitizer.md) 的 TSan 很準，但有兩個前提：你能重新編譯，而且 bug 所在的路徑這次有跑到。現實常常不是這樣：

- 手上只有一個編譯好的執行檔，或相依函式庫沒有 TSan 版。
- 錯誤處理那條路徑一年才走一次，忘記解鎖的 bug 就藏在那裡。

前者用 **Valgrind** 家族：它在執行時把機器碼翻譯成帶檢查的版本，**不用重新編譯**。後者用**靜態分析**：不執行程式，編譯器讀 code 就指出「這行沒拿鎖」。

## 先建立直覺

偵測 race 有兩種思路，想成兩種稽核員：

```text
happens-before 稽核員：「這兩次修改之間，有沒有交接紀錄？」
   看這次真的發生的順序。準，但湊巧有紀錄時會放過你。

lockset 稽核員：「每次動這份文件的人，手上是不是都有同一把鑰匙？」
   看規矩。不靠運氣，但有人用鑰匙以外的正當方式交接，他也會開單。
```

lockset 是比較早的想法，1997 年的 Eraser 用的就是它。TSan、Helgrind、DRD 的 race 判斷現在都以 happens-before 為主。clang 的靜態分析則可以看成 lockset 的編譯期版本：規矩寫在型別上，由編譯器檢查。

> 不熟 happens-before 的話，先回看 [Ch 19](./19-thread-sanitizer.md) 的「先建立直覺」。

## Lockset：每個變數都該有一把固定的鎖

規則：對每個變數記住一個「候選鎖」集合。每次存取時，和手上的鎖取**交集**。交集變空，表示沒有任何一把鎖從頭到尾保護它。

```python
#!/usr/bin/env python3
"""迷你 Eraser：每個變數記住『每次存取都有拿的鎖』的交集。"""

def lockset(events):
    held, cand, users, wrote = {}, {}, {}, {}
    for t, op, obj in events:
        mine = held.setdefault(t, set())
        if op == "lock":
            mine.add(obj)
        elif op == "unlock":
            mine.discard(obj)
        elif op in ("read", "write"):
            users.setdefault(obj, set()).add(t)
            wrote[obj] = wrote.get(obj, False) or op == "write"
            if len(users[obj]) == 1:
                continue                     # 還只有一個 thread 用過，先不檢查
            # 第二個 thread 出現後才開始求交集
            cand[obj] = cand[obj] & mine if obj in cand else set(mine)
            bad = wrote[obj] and not cand[obj]
            print(f"  T{t} {op} {obj}: 手上={sorted(mine)} "
                  f"候選={sorted(cand[obj])}{'  <-- 警告' if bad else ''}")
        # "create" / "join" 之類的事件，純 lockset 完全不看

T0, T1 = 0, 1
print("[1] 都在鎖內")
lockset([(T0, "lock", "m"), (T0, "write", "x"), (T0, "unlock", "m"),
         (T1, "lock", "m"), (T1, "write", "x"), (T1, "unlock", "m")])
print("[2] Ch 19 的 hidden：都在鎖外，鎖湊巧補了箭頭")
lockset([(T0, "write", "x"), (T0, "lock", "m"), (T0, "unlock", "m"),
         (T1, "lock", "m"), (T1, "unlock", "m"), (T1, "write", "x")])
print("[3] 正確的 create/join 交接，沒有用鎖")
lockset([(T0, "write", "x"), (T0, "create", "T1"),
         (T1, "write", "x"), (T0, "join", "T1"), (T0, "read", "x")])
```

```text
[1] 都在鎖內
  T1 write x: 手上=['m'] 候選=['m']
[2] Ch 19 的 hidden：都在鎖外，鎖湊巧補了箭頭
  T1 write x: 手上=[] 候選=[]  <-- 警告
[3] 正確的 create/join 交接，沒有用鎖
  T1 write x: 手上=[] 候選=[]  <-- 警告
  T0 read x: 手上=[] 候選=[]  <-- 警告
```

- **[2]** 是 TSan 漏掉的 `hidden.c`。lockset 抓到了，而且和交錯順序無關。
- **[3]** 是完全正確的程式：建立 thread 前寫好、join 後再讀。lockset 冤枉它，因為它眼裡只有鎖。

「第二個 thread 出現才開始檢查」這條，是為了放過初始化階段不拿鎖的常見寫法；代價是第一個 thread 的存取不列入檢查。真正的 Eraser 狀態機更細，這裡是簡化版。

誤報太多，工程師就會開始忽略工具。這就是主流動態工具轉向 happens-before 的原因：寧可漏，也要讓每份報告值得看。

## Helgrind：不用重新編譯

這支程式的 `report` 忘了拿鎖：

```c
#include <pthread.h>
#include <stdio.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int balance = 100;

static void *deposit(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&m);
    balance += 10;
    pthread_mutex_unlock(&m);
    return NULL;
}

static void *report(void *arg)
{
    (void)arg;
    printf("balance = %d\n", balance);    /* 忘了拿鎖 */
    return NULL;
}

int main(void)
{
    pthread_t a, b;
    pthread_create(&a, NULL, deposit, NULL);
    pthread_create(&b, NULL, report, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    return 0;
}
```

```bash
# 在 mtlab 容器內。一般編譯，加 -g 才有行號
gcc -std=c11 -Wall -Wextra -O1 -g -pthread race.c -o ct_race
valgrind --tool=helgrind ./ct_race
```

輸出很長，節錄關鍵段落（省略 thread 建立位置，以及堆疊中 valgrind、glibc 內部的幾層）：

```text
==47==  Lock at 0x10C040 was first observed
==47==    by 0x10922A: deposit (race.c:10)
==47==  Address 0x10c040 is 0 bytes inside data symbol "m"
==47== 
==47== Possible data race during read of size 4 at 0x10C010 by thread #3
==47== Locks held: none
==47==    at 0x1091F1: printf (stdio2.h:86)
==47==    by 0x1091F1: report (race.c:19)
==47== 
==47== This conflicts with a previous write of size 4 by thread #2
==47== Locks held: 1, at address 0x10C040
==47==    at 0x10922B: deposit (race.c:11)
==47==  Address 0x10c010 is 0 bytes inside data symbol "balance"
balance = 110
==47== ERROR SUMMARY: 1 errors from 1 contexts (suppressed: 1 from 1)
```

讀法和 TSan 相同：現在的存取、之前衝突的存取。差別是 `Locks held` 會直接列出兩邊的鎖。一邊 `none`、一邊 1 把，答案就出來了。`==47==` 是 pid。

注意 exit code 是 0。CI 裡要加 `--error-exitcode=1` 才會失敗。

### 它抓 API 誤用

TSan 偏重記憶體存取，Helgrind 對 pthread API 的規矩管得更細：

```c
#include <pthread.h>
#include <stdio.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

static void *leaver(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&m);
    return NULL;                      /* 帶著鎖離開 */
}

int main(void)
{
    pthread_t t;
    pthread_create(&t, NULL, leaver, NULL);
    pthread_join(t, NULL);
    pthread_mutex_unlock(&m);         /* 不是擁有者卻來解鎖 */
    puts("done");
    return 0;
}
```

```text
==59== Thread #2: Exiting thread still holds 1 lock
==59==    at 0x4903836: start_thread (pthread_create.c:598)
==59== 
==59== Thread #1 unlocked lock at 0x10C040 currently held by thread #2
==59==    by 0x109251: main (misuse.c:18)
==59==  Lock at 0x10C040 was first observed
==59==    by 0x1091FC: leaver (misuse.c:9)
（節錄）
done
```

程式照樣印出 `done`、正常結束。一般的 mutex 不檢查擁有者，所以平常看不到任何症狀（[Ch 6](./06-mutex.md)）。DRD 也抓到同樣兩件事。

### 它抓鎖的順序

拿 [Ch 19](./19-thread-sanitizer.md) 的 `abba.c`（兩種順序、刻意先後執行、不會真的卡住）：

```text
==53== Thread #3: lock order "0x10C080 before 0x10C040" violated
==53== Observed (incorrect) order is: acquisition of lock at 0x10C040
==53==    by 0x109201: t2 (abba.c:20)
==53==  followed by a later acquisition of lock at 0x10C080
==53==    by 0x109210: t2 (abba.c:21)
==53== Required order was established by acquisition of lock at 0x10C080
==53==    by 0x109245: t1 (abba.c:10)
==53==  followed by a later acquisition of lock at 0x10C040
==53==    by 0x109254: t1 (abba.c:11)
==53==  Address 0x10c080 is 0 bytes inside data symbol "A"
==53==  Address 0x10c040 is 0 bytes inside data symbol "B"
（節錄）
```

「Required order」的意思不是你宣告過，而是**它先看到的那個順序**。哪個才是對的，要你自己決定。

## 底層機制：它們是怎麼運作的？

```text
        TSan                                 Valgrind（Helgrind / DRD）
  原始碼                                   已編譯好的執行檔
    │ 編譯時插入 __tsan_read8 等呼叫           │ 執行時一小塊一小塊翻譯
    ▼                                         ▼
  帶檢查的機器碼                            中間表示 ─► 插入檢查 ─► 重新產生機器碼
    │                                         │
    ▼                                         ▼
  多個 thread 真的平行跑                     一次只讓一個 thread 跑
```

這張圖解釋了三個現象：

1. **不用重新編譯，也看得到所有函式庫**。Valgrind 處理的是機器碼，沒有「沒插樁」的盲區。
2. **慢**。每條指令都要翻譯與檢查，而且 thread 輪流執行，多核心幫不上忙。Helgrind 手冊說嚴重時可以慢到約 100 倍。
3. **看不到程式語言層級的資訊**。這是下一個重點。

### 它不懂 C11 atomic

這支程式正確，TSan 也不會報：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

static int payload;
static atomic_int ready;

static void *producer(void *arg)
{
    (void)arg;
    payload = 42;
    atomic_store_explicit(&ready, 1, memory_order_release);
    return NULL;
}

int main(void)
{
    pthread_t t;
    pthread_create(&t, NULL, producer, NULL);
    while (!atomic_load_explicit(&ready, memory_order_acquire))
        ;
    printf("payload = %d\n", payload);    /* 正確的程式 */
    pthread_join(t, NULL);
    return 0;
}
```

```text
$ valgrind --tool=helgrind ./ct_atomic                         （節錄）
==63== Possible data race during read of size 4 at 0x10C014 by thread #1
==63==    at 0x1091F8: main (atomic.c:20)
==63==  Address 0x10c014 is 0 bytes inside data symbol "ready"
==63== Possible data race during read of size 4 at 0x10C018 by thread #1
==63==    by 0x109202: main (atomic.c:22)
==63==  Address 0x10c018 is 0 bytes inside data symbol "payload"
payload = 42
==63== ERROR SUMMARY: 2 errors from 2 contexts (suppressed: 0 from 0)
```

DRD 同樣報 2 個。原因在編譯結果：x86 上 release store 和 acquire load 都編譯成**普通的 `mov`**（[Ch 28](./28-memory-orders.md) 會看組合語言）。原始碼寫著 atomic，機器碼裡卻沒有任何標記，Valgrind 無從得知。

結論很實際：**用到 C11/C++11 atomic 的程式，優先用 TSan**。純 pthread 的程式，Helgrind 才是好選擇。

### Helgrind 與 DRD 的差別

兩個都看 happens-before，但留下的紀錄不同。同一個 race，DRD 這樣報：

```text
==50== Conflicting load by thread 3 at 0x0010c010 size 4
==50==    by 0x1091F1: report (race.c:19)
==50== Allocation context: Data section of /work/ch20/ct_race
==50== Other segment start (thread 2)
==50==    (thread finished, call stack no longer available)
（節錄）
```

DRD 以「segment」為單位，也就是兩次同步之間的一段執行，所以給的是另一方的**範圍**，而非確切那一行。這次另一方已結束，連範圍都不見了。實測 `abba.c` 時 DRD 回報 0 個錯誤：它不做鎖順序檢查。

DRD 有一個 Helgrind 沒有的功能，找**拿鎖太久**的地方：

```c
#define _DEFAULT_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

static void *slow(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&m);
    usleep(50 * 1000);                /* 抱著鎖做慢動作 */
    pthread_mutex_unlock(&m);
    return NULL;
}

int main(void)
{
    pthread_t t;
    pthread_create(&t, NULL, slow, NULL);
    pthread_join(t, NULL);
    puts("done");
    return 0;
}
```

```text
$ valgrind -q --tool=drd --exclusive-threshold=10 ./ct_hold    （節錄）
==76== Lock on mutex 0x10c040 was held during 53 ms (threshold: 10 ms).
==76==    by 0x10922E: slow (hold.c:13)
```

Valgrind 本身很慢，毫秒數會被放大。拿來找「誰抱著鎖做 I/O」，別當成效能數字。

## 靜態分析：讓編譯器記得你的規矩

[Ch 12](./12-invariants.md) 建議在註解寫「`balance` 由 `mu` 保護」。問題是註解不會檢查自己。clang 的 `-Wthread-safety` 把這句話變成屬性：

| 屬性（本章的 macro 名） | 意思 |
|---|---|
| `GUARDED_BY(mu)` | 碰這個變數，手上要有 `mu` |
| `REQUIRES(mu)` | 呼叫這個函式**之前**就要拿著 `mu` |
| `EXCLUDES(mu)` | 呼叫時**不可以**拿著 `mu`，函式會自己鎖 |
| `ACQUIRE(mu)` / `RELEASE(mu)` | 這個函式會拿／放 `mu` |

clang 把鎖稱為 **capability**（能力）：持有它才有權做某件事。g++ 沒有這組分析，所以用 macro 包起來，在 gcc 下展開成空的。libstdc++ 的 `std::mutex` 沒有附這些屬性，我們自己包一層（class、建構與解構的寫法見 [Ch 14](./14-lock-guards.md)）：

```cpp
#pragma once
#include <mutex>

#if defined(__clang__)
#define TSA(x) __attribute__((x))
#else
#define TSA(x)                 // gcc 沒有這組屬性，展開成空的
#endif

#define CAPABILITY(x)   TSA(capability(x))
#define SCOPED_CAP      TSA(scoped_lockable)
#define GUARDED_BY(x)   TSA(guarded_by(x))
#define REQUIRES(...)   TSA(requires_capability(__VA_ARGS__))
#define ACQUIRE(...)    TSA(acquire_capability(__VA_ARGS__))
#define RELEASE(...)    TSA(release_capability(__VA_ARGS__))
#define EXCLUDES(...)   TSA(locks_excluded(__VA_ARGS__))
#define ACQ_BEFORE(...) TSA(acquired_before(__VA_ARGS__))

class CAPABILITY("mutex") Mutex {
    std::mutex m_;
public:
    void lock() ACQUIRE() { m_.lock(); }
    void unlock() RELEASE() { m_.unlock(); }
};

class SCOPED_CAP MutexLock {
    Mutex &m_;
public:
    explicit MutexLock(Mutex &m) ACQUIRE(m) : m_(m) { m_.lock(); }
    ~MutexLock() RELEASE() { m_.unlock(); }
    MutexLock(const MutexLock &) = delete;
    MutexLock &operator=(const MutexLock &) = delete;
};
```

故意犯四個錯：

```cpp
#include "annot.h"
#include <cstdio>

class Account {
    Mutex mu_;
    long balance_ GUARDED_BY(mu_) = 0;

    void add_locked(long n) REQUIRES(mu_) { balance_ += n; }

public:
    void deposit(long n) EXCLUDES(mu_)
    {
        MutexLock g(mu_);
        add_locked(n);
    }
    void sneaky(long n) { add_locked(n); }        // 沒拿鎖就呼叫
    long peek() { return balance_; }              // 沒拿鎖就讀
    bool withdraw(long n)
    {
        mu_.lock();
        if (balance_ < n)
            return false;                         // 這條路忘了 unlock
        balance_ -= n;
        mu_.unlock();
        return true;
    }
    void twice(long n)
    {
        MutexLock g(mu_);
        deposit(n);                               // 自己再鎖一次：self-deadlock
    }
};

```

```bash
clang++ -std=c++20 -Wall -Wextra -Wthread-safety -fsyntax-only account_bad.cpp
```

`-fsyntax-only` 表示只檢查、不產生執行檔。（節錄，`main` 省略）

```text
account_bad.cpp:16:27: warning: calling function 'add_locked' requires holding mutex 'mu_' exclusively [-Wthread-safety-analysis]
    void sneaky(long n) { add_locked(n); }        // 沒拿鎖就呼叫
                          ^
account_bad.cpp:17:26: warning: reading variable 'balance_' requires holding mutex 'mu_' [-Wthread-safety-analysis]
    long peek() { return balance_; }              // 沒拿鎖就讀
                         ^
account_bad.cpp:26:5: warning: mutex 'mu_' is not held on every path through here [-Wthread-safety-analysis]
    }
    ^
account_bad.cpp:20:13: note: mutex acquired here
        mu_.lock();
            ^
account_bad.cpp:30:9: warning: cannot call function 'deposit' while mutex 'mu_' is held [-Wthread-safety-analysis]
        deposit(n);                               // 自己再鎖一次：self-deadlock
        ^
4 warnings generated.
```

四個都抓到。這支程式的 `main` 只呼叫了 `deposit` 和 `peek`，而且只有一個 thread。TSan 與 Helgrind 跑它**什麼都不會報**，因為出錯的路徑沒執行。

### 修好

- `sneaky`：刪掉，外部一律走 `deposit`。
- `peek`：進來先 `MutexLock g(mu_);`。
- `withdraw`：改用 `MutexLock`，每條 `return` 都會自動解鎖。
- `twice`：拿著鎖時呼叫內部版 `add_locked`，不呼叫會再鎖一次的 `deposit`。

```cpp
    }
    long peek() EXCLUDES(mu_)
    {
        MutexLock g(mu_);
        return balance_;
    }
    bool withdraw(long n) EXCLUDES(mu_)
    {
        MutexLock g(mu_);                         // 每條 return 都會解鎖
        if (balance_ < n)
            return false;
        add_locked(-n);
        return true;
    }
    void twice(long n) EXCLUDES(mu_)
    {
        MutexLock g(mu_);
        add_locked(n);
        add_locked(n);
    }
};

int main()
```

用 `-Wthread-safety -Werror` 編譯通過，g++ 也能編譯（屬性展開成空的），輸出相同。

「公開函式自己拿鎖、內部函式要求已經拿鎖」這個分工，在 [Ch 18](./18-thread-safe-interfaces.md) 講介面設計時出現過。註解讓這個約定變成編譯器會檢查的東西。

### C 也能用

屬性是 clang 的擴充，C 一樣支援。把 `pthread_mutex_t` 包進自己的 struct：

```c
#include <pthread.h>

#if defined(__clang__)
#define TSA(x) __attribute__((x))
#else
#define TSA(x)
#endif

struct TSA(capability("mutex")) lock { pthread_mutex_t m; };

static void lk(struct lock *l) TSA(acquire_capability(*l));
static void ul(struct lock *l) TSA(release_capability(*l));

/* 包裝函式的內部不檢查；它對外的承諾寫在上面的宣告 */
TSA(no_thread_safety_analysis) static void lk(struct lock *l)
{
    pthread_mutex_lock(&l->m);
}
TSA(no_thread_safety_analysis) static void ul(struct lock *l)
{
    pthread_mutex_unlock(&l->m);
}

static struct lock mu = { PTHREAD_MUTEX_INITIALIZER };
static int count TSA(guarded_by(mu));

static void good(void) { lk(&mu); count++; ul(&mu); }
static void bad(void)  { count++; }

int main(void)
{
    good();
    bad();
    return 0;
}
```

```text
plain_c.c:28:26: warning: writing variable 'count' requires holding mutex 'mu' exclusively [-Wthread-safety-analysis]
static void bad(void)  { count++; }
                         ^
1 warning generated.
```

### 鎖的順序

```cpp
#include "annot.h"

Mutex b;
Mutex a ACQ_BEFORE(b);        // 宣告順序：a 要在 b 之前拿

void good() { MutexLock x(a); MutexLock y(b); }
void bad()  { MutexLock y(b); MutexLock x(a); }

int main() { good(); bad(); }
```

在 clang 14 上，`-Wthread-safety` 對 `bad()` **沒有任何警告**；再加 `-Wthread-safety-beta` 才會說：

```text
order.cpp:7:41: warning: mutex 'a' must be acquired before 'b' [-Wthread-safety-analysis]
```

寫了屬性不等於有檢查。每加一種註解，先故意違反一次，確認工具真的會叫。

## 對比與取捨

| | TSan | Helgrind | DRD | clang `-Wthread-safety` |
|---|---|---|---|---|
| 需要重新編譯 | 要 | 不用 | 不用 | 用 clang 檢查即可 |
| 需要執行到 | 要 | 要 | 要 | **不用** |
| 主要方法 | happens-before | happens-before | happens-before（segment） | 編譯期的鎖集合 |
| `race.c` 實測／忘記拿鎖 | 抓得到同類問題 | 抓到 | 抓到 | 有註解就抓到 |
| `hidden.c` 實測 | 漏 | 漏 | 漏 | 有註解就抓到 |
| `abba.c` 實測 | 抓到 | 抓到 | 漏 | 要宣告順序並開 beta |
| 正確的 release/acquire | 懂 | **誤報** | **誤報** | 不檢查 |
| 速度 | 慢數倍 | 更慢 | 更慢 | 不影響執行 |

`hidden.c` 那列在容器內重跑過：Helgrind 與 DRD 和 TSan 一樣，沒交換順序時什麼都不報。三個工具犯同一種錯，因為原理相同，**多跑一個同原理的工具不會補上盲點**。

建議的組合：新的 C++ 專案從第一天就加註解；CI 跑 TSan；只有執行檔、或只用 pthread 的舊程式才拿 Helgrind。

## 踩雷集錦

1. **「Helgrind 報了一堆，這程式爛透了」**：先看有沒有用 atomic。如果有，換 TSan 重跑再判斷。
2. **「Helgrind 沒事，exit code 是 0」**：有錯時 exit code 也是 0。看 `ERROR SUMMARY`，或加 `--error-exitcode=1`。
3. **「靜態分析零警告，所以安全」**：沒寫 `GUARDED_BY` 的變數完全不檢查。零警告可能代表零註解。
4. **用 `NO_THREAD_SAFETY_ANALYSIS` 讓警告閉嘴**：那是給鎖的包裝函式用的。出現在業務邏輯裡，幾乎都是在藏 bug。
5. **條件式拿鎖**：`if (x) mu.lock(); ... if (x) mu.unlock();` 會被警告，即使邏輯正確。分析器不追蹤 `x` 的值。改成兩個函式，人也比較好讀。
6. **在 Valgrind 下忙等**：thread 輪流執行，`while (!flag);` 會空轉很久才輪到別人。本章的 `atomic.c` 夠短才沒感覺。

## 進階：再往深一層

- **`--history-level`**：Helgrind 預設 `full`，保留衝突雙方的完整堆疊。`approx` 或 `none` 比較快、比較省記憶體，代價是另一方的堆疊不精確或沒有。
- **`--free-is-write=yes`**：把 `free` 當成寫入，能抓「一個 thread 釋放、另一個還在用」。手冊標為實驗性功能，預設關閉。
- **教 Helgrind 認識自製的鎖**：`valgrind/helgrind.h` 提供 `ANNOTATE_HAPPENS_BEFORE` 等 macro，和 [Ch 19](./19-thread-sanitizer.md) 的 `__tsan_release` 是同一個想法。
- **其他靜態檢查**：clang-tidy 的 `bugprone-*` 與 `concurrency-*` 系列找的是可疑寫法，例如沒有放進迴圈的條件變數等待。它們不需要註解，但也不了解你的鎖規矩。
- **為什麼 clang 選擇要你寫註解？** 自動推論「哪把鎖保護哪個變數」要分析整個程式，慢而且容易猜錯。寫在宣告上之後，每個函式可以單獨檢查，成本接近普通的編譯警告，順便成為會被編譯器檢查的文件。

## 動手練習

1. 在容器內用 Helgrind 跑 [Ch 19](./19-thread-sanitizer.md) 的 `stats.c`，和 TSan 的報告對照：哪些欄位一樣？哪些只有一邊有？
2. 把 `account_ok.cpp` 的 `withdraw` 裡 `MutexLock` 那行刪掉，**先預測**會有幾個警告，再編譯。
3. 挑一支你在 Part 2 寫的 class，加上 `GUARDED_BY` 與 `EXCLUDES`。記下加註解的過程中，有沒有哪個變數你自己也說不出由誰保護。

## 本章重點整理

- lockset 查規矩、不靠運氣，但會冤枉不靠鎖的正確同步；happens-before 相反。
- Helgrind 與 DRD 不用重新編譯，但看不出機器碼裡的 C11 atomic。
- clang 的註解能查沒執行過的路徑，前提是你寫了註解。

## 自我檢核

- [ ] 不看筆記，用一個例子說明 lockset 抓得到、happens-before 抓不到的 bug，再舉一個反過來的
- [ ] 為什麼 Helgrind 會冤枉正確的 release/acquire？從「它看到的是什麼」回答
- [ ] 只有執行檔、有 atomic 的 C++ 程式、只有錯誤路徑會漏解鎖，這三種情況各選哪個工具？
- [ ] 能說出 `REQUIRES` 與 `EXCLUDES` 各適合放在哪種函式上

## 延伸閱讀

### 論文

- **[Eraser: A Dynamic Data Race Detector for Multithreaded Programs](https://homes.cs.washington.edu/~tom/pubs/eraser.pdf)** — Savage 等人（ACM TOCS，1997）
  - **核心貢獻**：提出 lockset 演算法，並用狀態機處理初始化與唯讀共享
  - **讀哪裡**：講 lockset 演算法的那節，對照 `lockset.py` 省略了哪些狀態
- **[C/C++ Thread Safety Analysis](https://research.google.com/pubs/archive/42958.pdf)** — DeLesley Hutchins、Aaron Ballman、Dean Sutherland（SCAM 2014）
  - **和本章的關聯**：clang 這套註解的設計論文，說明 capability 的概念與實作限制

### 官方文件

- **[Helgrind 手冊](https://valgrind.org/docs/manual/hg-manual.html)** — 讀 data race 演算法那段，以及「有效使用 Helgrind」的建議；後者列出它不擅長的程式寫法
- **[DRD 手冊](https://valgrind.org/docs/manual/drd-manual.html)** — 讀命令列選項，特別是 `--exclusive-threshold` 與 `--shared-threshold`
- **[Clang Thread Safety Analysis](https://clang.llvm.org/docs/ThreadSafetyAnalysis.html)** — 讀 Known Limitations；文件末尾有完整的 `mutex.h` 範例可以直接拿來用

這些工具會告訴你哪裡有錯。但程式如果已經卡在正式環境，你需要的是走進現場的方法。

→ [Ch 21 用 gdb 看 deadlock 與 core dump](./21-gdb-multithread.md)
