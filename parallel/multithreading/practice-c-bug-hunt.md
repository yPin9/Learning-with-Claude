# 練習 C：並行 bug 獵捕

> **目標**：面對 8 支有 bug 的程式，自己選工具、找出證據、解釋交錯、修好並驗證。做完後你能說出每一類 bug 的特徵，以及哪個工具**抓不到**它。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4、gdb 12.1；標明容器的部分用 [Ch 0](./00-environment-setup.md) 的 `mtlab` 映像。

## 背景與動機

你接手一個小團隊的 C 程式碼。離職的同事留下 8 個檔案和一張紙條：「偶爾會怪怪的，重跑就好。」

真實工作就是這樣：沒人告訴你 bug 是哪一種，也沒人告訴你該用 TSan 還是 gdb。有的程式會卡住，有的印出錯的數字，有的**每次輸出都對**。最後一種最危險。

## 任務規格

對 `h1.c` 到 `h8.c` 每一支，交出四樣東西：

| 項目 | 要求 |
|---|---|
| 證據 | 工具的真實輸出，或能穩定重現的錯誤結果。「我看 code 覺得」不算 |
| 解釋 | 寫出一條具體的壞交錯：T1 做了什麼、T2 接著做了什麼 |
| 修正 | 改最少的行數。**不可以**用 `sleep` 或 `volatile` 修，也不可以拿掉並行 |
| 驗證 | 修正後原本的證據消失，而且結果正確 |

驗收標準：

- 8 支修正後都能正常結束，連跑 20 次結果正確。
- `-fsanitize=thread` 版都是 exit 0。
- 每支都指出至少一個**抓不到**這個 bug 的工具。

會卡住的程式一律用 `timeout` 執行。

```bash
CF="-std=c11 -Wall -Wextra -g -pthread"
gcc $CF -O2 h1.c -o h1 && timeout 3 ./h1; echo "exit=$?"
gcc $CF -Og -fsanitize=thread h1.c -o t1 && timeout 25 setarch -R ./t1
```

八支都能通過 `-Wall -Wextra`，沒有任何警告。編譯器幫不了你。

## 八支程式

### h1.c

應該印出「載入完成」。

```c
#define _DEFAULT_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t c = PTHREAD_COND_INITIALIZER;
static int ready;

static void *loader(void *arg)
{
    (void)arg;
    ready = 1;
    pthread_cond_signal(&c);
    return NULL;
}

int main(void)
{
    pthread_t t;
    pthread_create(&t, NULL, loader, NULL);
    pthread_mutex_lock(&m);
    while (!ready) {
        usleep(1000);              /* 模擬等待前的一點準備工作 */
        pthread_cond_wait(&c, &m);
    }
    pthread_mutex_unlock(&m);
    pthread_join(t, NULL);
    puts("載入完成");
    return 0;
}
```

### h2.c

應該印出「總額 = 3000」。

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

enum { N = 3, ROUNDS = 200000 };
static struct { pthread_mutex_t lock; long money; } acct[N];

static void *mover(void *arg)
{
    unsigned seed = (unsigned)(size_t)arg;
    for (int i = 0; i < ROUNDS; i++) {
        int from = rand_r(&seed) % N, to = rand_r(&seed) % N;
        if (from == to)
            continue;
        pthread_mutex_lock(&acct[from].lock);
        pthread_mutex_lock(&acct[to].lock);
        acct[from].money--;
        acct[to].money++;
        pthread_mutex_unlock(&acct[to].lock);
        pthread_mutex_unlock(&acct[from].lock);
    }
    return NULL;
}

int main(void)
{
    pthread_t a, b;
    for (int i = 0; i < N; i++) {
        pthread_mutex_init(&acct[i].lock, NULL);
        acct[i].money = 1000;
    }
    pthread_create(&a, NULL, mover, (void *)1);
    pthread_create(&b, NULL, mover, (void *)2);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("總額 = %ld\n", acct[0].money + acct[1].money + acct[2].money);
    return 0;
}
```

### h3.c

應該印出一行 `work` 和三行 `line`，前綴都是 `[app]`。

```c
#define _DEFAULT_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct ctx { char prefix[16]; };

static void *logger(void *arg)
{
    struct ctx *c = arg;
    for (int i = 0; i < 3; i++) {
        usleep(1000);
        printf("%s line %d\n", c->prefix, i);
    }
    return NULL;
}

static void *worker(void *arg)
{
    struct ctx *c = arg;
    printf("%s work\n", c->prefix);
    return NULL;
}

int main(void)
{
    struct ctx *c = malloc(sizeof *c);
    pthread_t w, l;
    strcpy(c->prefix, "[app]");
    pthread_create(&l, NULL, logger, c);
    pthread_create(&w, NULL, worker, c);
    pthread_join(w, NULL);         /* 工作做完了，收拾 */
    free(c);
    pthread_join(l, NULL);
    return 0;
}
```

### h4.c

賣出的數量應該等於座位數。

```c
#include <pthread.h>
#include <stdio.h>

enum { SEATS = 100000, BUYERS = 8 };
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int left = SEATS;

static int seats_left(void)
{
    pthread_mutex_lock(&m);
    int n = left;
    pthread_mutex_unlock(&m);
    return n;
}

static void reserve(void)
{
    pthread_mutex_lock(&m);
    left--;
    pthread_mutex_unlock(&m);
}

static void *buyer(void *arg)
{
    long *mine = arg;
    while (seats_left() > 0) {
        reserve();
        ++*mine;
    }
    return NULL;
}

int main(void)
{
    pthread_t t[BUYERS];
    long bought[BUYERS] = {0}, total = 0;
    for (int i = 0; i < BUYERS; i++)
        pthread_create(&t[i], NULL, buyer, &bought[i]);
    for (int i = 0; i < BUYERS; i++) {
        pthread_join(t[i], NULL);
        total += bought[i];
    }
    printf("座位 %d，賣出 %ld，剩餘 %d\n", SEATS, total, left);
    return 0;
}
```

### h5.c

應該印出四個 8080。

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

struct config { int port; int workers; };
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static struct config *instance;

static struct config *get_config(void)
{
    if (instance == NULL) {                 /* 第一次檢查：不拿鎖，比較快 */
        pthread_mutex_lock(&m);
        if (instance == NULL) {             /* 第二次檢查 */
            struct config *c = malloc(sizeof *c);
            c->port = 8080;
            c->workers = 4;
            instance = c;
        }
        pthread_mutex_unlock(&m);
    }
    return instance;
}

static void *user(void *arg)
{
    *(int *)arg = get_config()->port;
    return NULL;
}

int main(void)
{
    pthread_t t[4];
    int port[4];
    for (int i = 0; i < 4; i++)
        pthread_create(&t[i], NULL, user, &port[i]);
    for (int i = 0; i < 4; i++)
        pthread_join(t[i], NULL);
    printf("%d %d %d %d\n", port[0], port[1], port[2], port[3]);
    free(instance);
    return 0;
}
```

### h6.c

應該印出 worker 0 到 3，順序不拘，不重複。

```c
#include <pthread.h>
#include <stdio.h>

enum { N = 4 };

static void *hello(void *arg)
{
    int id = *(int *)arg;
    printf("worker %d\n", id);
    return NULL;
}

int main(void)
{
    pthread_t t[N];
    for (int i = 0; i < N; i++)
        pthread_create(&t[i], NULL, hello, &i);
    for (int i = 0; i < N; i++)
        pthread_join(t[i], NULL);
    return 0;
}
```

### h7.c

應該印出「全部消費完畢」。

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

enum { ITEMS = 100000, CONSUMERS = 3 };
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t nonempty = PTHREAD_COND_INITIALIZER;
static int count, done;

static void *consumer(void *arg)
{
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&m);
        if (count == 0 && !done)
            pthread_cond_wait(&nonempty, &m);
        if (count == 0 && done) {
            pthread_mutex_unlock(&m);
            return NULL;
        }
        count--;
        if (count < 0) {
            printf("count = %d，從空的 queue 拿走了東西\n", count);
            abort();
        }
        pthread_mutex_unlock(&m);
    }
}

int main(void)
{
    pthread_t t[CONSUMERS];
    for (int i = 0; i < CONSUMERS; i++)
        pthread_create(&t[i], NULL, consumer, NULL);
    for (int i = 0; i < ITEMS; i++) {
        pthread_mutex_lock(&m);
        count++;
        pthread_mutex_unlock(&m);
        pthread_cond_broadcast(&nonempty);
    }
    pthread_mutex_lock(&m);
    done = 1;
    pthread_mutex_unlock(&m);
    pthread_cond_broadcast(&nonempty);
    for (int i = 0; i < CONSUMERS; i++)
        pthread_join(t[i], NULL);
    puts("全部消費完畢");
    return 0;
}
```

### h8.c

兩個 thread 各放棄一個參考，最後一個放棄的人負責釋放。

```c
#define _DEFAULT_SOURCE            /* pthread_barrier_t */
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

struct blob { atomic_int refs; int data; };
static pthread_barrier_t gate;

static void put_ref(struct blob *b)
{
    atomic_fetch_sub(&b->refs, 1);
    if (atomic_load(&b->refs) == 0)
        free(b);
}

static void *user(void *arg)
{
    pthread_barrier_wait(&gate);
    put_ref(arg);
    return NULL;
}

int main(void)
{
    pthread_barrier_init(&gate, NULL, 2);
    for (int i = 0; i < 2000; i++) {
        struct blob *b = malloc(sizeof *b);
        pthread_t t1, t2;
        atomic_init(&b->refs, 2);
        pthread_create(&t1, NULL, user, b);
        pthread_create(&t2, NULL, user, b);
        pthread_join(t1, NULL);
        pthread_join(t2, NULL);
    }
    puts("2000 個物件都釋放了");
    return 0;
}
```

## 期望輸出範例

下面是**修正前**在本機直接跑 5 次的結果。你的數字會不同，但類型應該相同：

```text
h1  exit=124（卡住）4 次；印出「載入完成」1 次
h2  exit=124（卡住）4 次；總額 = 3000 1 次
h3  [app] work 正常，三行 line 的前綴 5 次都是亂碼
h4  賣出 100004、100002、100002、100006、100004
h5  8080 8080 8080 8080（5 次都對）
h6  worker 2 / 3 / 4 / 4、worker 1 / 2 / 4 / 4……出現了不存在的 worker 4
h7  count = -1，從空的 queue 拿走了東西（5 次都 abort，exit=134）
h8  2000 個物件都釋放了（5 次都對）
```

h5 和 h8 看起來完全正常。它們確實有 bug。

## 如果你卡住了

1. **先分類症狀**。卡住 → [Ch 21](./21-gdb-multithread.md)。數字錯 → 先 TSan，它沒報就想 check-then-act（[Ch 22](./22-stress-reproduce.md)）。看起來正常 → TSan。
2. **TSan 沒報，不代表那個工具沒用**，也可能是它沒看到。這 8 支裡有一支明明有 use-after-free，TSan 預設編譯卻保持沉默。用 `nm` 看看執行檔到底呼叫了哪個 `printf`。
3. **h1 在 gdb 裡跑可能不會卡**，因為 gdb 改變了 thread 啟動的時序。先讓它自己卡住，再附加上去。
4. **對每個 `pthread_cond_wait` 問三件事**：條件是在鎖裡面改的嗎？外面是 `while` 嗎？通知時一定有人在等嗎？
5. **對每個指標問**：最後一個使用者是誰？`free` 的人怎麼知道對方用完了？

## 實作步驟建議

### Step 1：全部直接跑 5 次

用 `timeout` 記錄 exit code 與輸出，把 8 支分成「卡住、結果錯、看似正常」三堆。

### Step 2：全部用 TSan 跑一次

記下哪些有報告、報告類型、哪些沉默。沉默的那幾支先圈起來。

### Step 3：卡住的用 gdb

`thread apply all bt`，再看條件變數的條件或 mutex 的 `__owner`。

### Step 4：為每支寫下壞交錯

寫不出具體交錯，就還沒真的懂。用下面這種格式：

```text
T1: 讀 left = 1
T2: 讀 left = 1
T1: left = 0
T2: left = -1
```

### Step 5：修正並驗證

修一支、驗一支。先確認**修正前**抓得到，再確認修正後消失。沒有前半，後半沒有意義。

## 完整參考解答

**寫完再看！** 這份練習的價值在找的過程，看了答案就沒有第二次機會。以下輸出都是實際執行的結果，堆疊與路徑有節錄。

<details>
<summary>h1：lost wakeup（通知遺失）</summary>

**證據一**，TSan（有報告的那次剛好沒卡住）：

```text
WARNING: ThreadSanitizer: data race (pid=1000159)
  Read of size 4 at 0x555555558040 by main thread (mutexes: write M0):
    #0 main h1.c:23
  Previous write of size 4 at 0x555555558040 by thread T1:
    #0 loader h1.c:13
  Location is global 'ready' of size 4
```

main 那邊有鎖 `M0`，loader 那邊沒有。

**證據二**，在容器內（`--cap-add=SYS_PTRACE`）等它卡住再附加：

```text
Thread 1 (Thread 0x78f56be86740 (LWP 11) "v1"):
#4  ___pthread_cond_wait (cond=0x616f3c087060 <c>, mutex=0x616f3c0870a0 <m>) at ./nptl/pthread_cond_wait.c:627
#5  0x0000616f3c0841c5 in main () at h1.c:25
(gdb) p ready
$1 = 1
```

只剩一個 thread，它在等「ready 變成 1」，而 ready **已經是 1**。能通知它的人早就走了。

```text
main  : 拿鎖，檢查 ready == 0，準備去睡
loader: ready = 1（沒拿鎖，所以擋不住它插進來）
loader: signal，沒有人在等，通知消失
main  : cond_wait，永遠睡著
```

**修正**：在鎖裡面改條件。這樣 loader 就不可能插進「檢查」和「睡著」之間。

```c
    pthread_mutex_lock(&m);
    ready = 1;
    pthread_mutex_unlock(&m);
    pthread_cond_signal(&c);
```

**常見的錯誤修正**：把 `ready` 改成 atomic。TSan 會安靜，但上面的交錯原封不動，照樣卡住。這是「讓工具閉嘴」和「修好」不同的好例子。

</details>

<details>
<summary>h2：AB-BA deadlock</summary>

**證據一**，TSan 指出環，不必等真的卡住：

```text
WARNING: ThreadSanitizer: lock-order-inversion (potential deadlock) (pid=1001011)
  Cycle in lock order graph: M0 (0x555555558040) => M2 (0x5555555580a0) => M0
  Mutex M2 acquired here while holding mutex M0 in thread T1:
    #1 mover h2.c:16
  Mutex M0 acquired here while holding mutex M2 in thread T1:
    #1 mover h2.c:16
```

兩次都是同一行、同一個 thread。這裡的順序由**資料**決定，光讀 code 找「兩個地方順序不同」是找不到的。

**證據二**，gdb：

```text
Thread 3 (LWP 1346809)：#3 ___pthread_mutex_lock (mutex=0x5555555580a0 <acct+96>)
Thread 2 (LWP 1346805)：#3 ___pthread_mutex_lock (mutex=0x555555558040 <acct>)
(gdb) p acct[0].lock.__data.__owner
$1 = 1346809
(gdb) p acct[2].lock.__data.__owner
$3 = 1346805
```

每個元素 48 bytes（mutex 40 加 `long` 8），所以 `acct+96` 是 `acct[2]`。Thread 3 拿著 0 等 2，Thread 2 拿著 2 等 0。

**修正**：永遠先鎖編號小的。

```c
        int lo = from < to ? from : to, hi = from < to ? to : from;
        pthread_mutex_lock(&acct[lo].lock);
        pthread_mutex_lock(&acct[hi].lock);
```

解鎖順序不影響 deadlock。原本的 `from == to` 檢查不能刪，否則會對同一把鎖 lock 兩次。

</details>

<details>
<summary>h3：在使用者結束前釋放（join 錯人）</summary>

main 只 join 了 `worker`，就以為沒人用 `c` 了；`logger` 還在讀。

**陷阱**：用上面的指令編譯，TSan 和 ASan 都**沒有任何報告**，同時亂碼照印。原因：

```text
$ nm t3 | grep -i printf
                 U __printf_chk@GLIBC_2.3.4
```

Ubuntu 的 gcc 在開最佳化時預設啟用 `_FORTIFY_SOURCE`，把 `printf` 換成 `__printf_chk`。這版 sanitizer 只攔截 `printf`，而真正讀 `c->prefix` 的動作發生在沒插樁的 glibc 裡，於是誰都沒看見。加上 `-U_FORTIFY_SOURCE` 重新編譯：

```text
WARNING: ThreadSanitizer: data race (pid=1338955)
  Write of size 8 at 0x7b0400000000 by main thread:
    #0 free
    #1 main h3.c:35
  Previous read of size 1 at 0x7b0400000004 by thread T1:
    #0 vprintf
    #1 printf
    #2 logger h3.c:15
```

ASan（AddressSanitizer，專抓記憶體錯誤的 sanitizer）在釋放後真的有人讀到時，說得更直接：

```text
==1445804==ERROR: AddressSanitizer: heap-use-after-free on address 0x502000000010
READ of size 2 at 0x502000000010 thread T1
    #3 logger h3.c:15
freed by thread T0 here:
    #1 main h3.c:35
```

TSan 那次的 `logger` 已經讀完，free 才發生，它仍然報了，因為它看的是有沒有箭頭。

**修正**：先 join **所有**使用者，再 free。

```c
    pthread_join(w, NULL);
    pthread_join(l, NULL);
    free(c);
```

如果使用者的數量事先不知道，就需要參考計數，也就是 h8 的主題。

**教訓**：sanitizer 的建置加上 `-U_FORTIFY_SOURCE`。

</details>

<details>
<summary>h4：check-then-act</summary>

**證據**：賣出超過 100000，剩餘是負數。TSan 的 exit code 是 **0**，沒有報告，因為每次存取都有鎖。Helgrind 也用同樣的原理，幫不上忙。唯一的證據是結果不符合 invariant「賣出 + 剩餘 = 座位，且剩餘 ≥ 0」。

```text
T1: seats_left() 回傳 1，放開鎖
T2: seats_left() 回傳 1，放開鎖
T1: reserve()，left = 0
T2: reserve()，left = -1
```

最多超賣幾張？8 個買家可能同時通過最後一次檢查，所以最多 7 張。

**修正**：檢查和動作合成一個操作，在同一個 critical section 完成。

```c
static int try_reserve(void)
{
    pthread_mutex_lock(&m);
    int ok = left > 0;
    if (ok)
        left--;
    pthread_mutex_unlock(&m);
    return ok;
}
```

呼叫端變成 `while (try_reserve()) ++*mine;`。這是**介面**的問題：`seats_left()` 回傳的答案，在呼叫者看到時就可能過期了。見 [Ch 18](./18-thread-safe-interfaces.md)。

</details>

<details>
<summary>h5：錯誤的 double-checked locking</summary>

輸出每次都對，只有工具看得到：

```text
WARNING: ThreadSanitizer: data race (pid=1002994)
  Read of size 8 at 0x555555558040 by thread T2:
    #0 get_config h5.c:11
  Previous write of size 8 at 0x555555558040 by thread T1 (mutexes: write M0):
    #0 get_config h5.c:17
  Location is global 'instance' of size 8

WARNING: ThreadSanitizer: data race (pid=1002994)
  Read of size 4 at 0x7b0400000000 by thread T2:
    #0 user h5.c:26
  Previous write of size 8 at 0x7b0400000000 by thread T1 (mutexes: write M0):
    #0 malloc
    #1 get_config h5.c:14
```

第一份是指標本身，第二份更重要：**指標指向的內容**。沒有同步，就不保證看到新指標的人也看得到 `port = 8080`：

```text
T1: c = malloc；c->port = 8080；instance = c
    （編譯器或弱排序的 CPU 可以讓 instance 先被別人看到）
T2: 讀到非 NULL 的 instance，跳過鎖，讀 port ── 可能是垃圾值
```

本機沒看到錯誤值：x86 不會重排兩個寫入，這次編譯器也沒有。但標準上這是 undefined behavior，在 ARM 上硬體就可能重排（**未在 ARM 實測**）。

**修正**：指標改成 atomic，寫入用 release，讀取用 acquire。

```c
static _Atomic(struct config *) instance;

static struct config *get_config(void)
{
    struct config *c = atomic_load_explicit(&instance, memory_order_acquire);
    if (c == NULL) {
        pthread_mutex_lock(&m);
        c = atomic_load_explicit(&instance, memory_order_relaxed);
        if (c == NULL) {
            c = malloc(sizeof *c);
            c->port = 8080;
            c->workers = 4;                 /* 內容全部寫好，才公布指標 */
            atomic_store_explicit(&instance, c, memory_order_release);
        }
        pthread_mutex_unlock(&m);
    }
    return c;
}
```

還沒學 memory order 的話，先記住「release 之前寫的東西，acquire 讀到後都看得見」，細節在 [Ch 28](./28-memory-orders.md)。實務上**優先用 `pthread_once`**（[Ch 10](./10-barrier-once-tls.md)），不必自己寫。

</details>

<details>
<summary>h6：把迴圈變數的位址交給 thread</summary>

```text
WARNING: ThreadSanitizer: data race (pid=1003717)
  Write of size 4 at 0x7fffffffe08c by main thread:
    #0 main h6.c:16
  Previous read of size 4 at 0x7fffffffe08c by thread T1:
    #0 hello h6.c:8
  Location is stack of main thread.
```

跑這次 TSan 時，輸出剛好是正確的 0、1、2、3，仍然被抓到。四個 thread 拿到的是**同一個** `i` 的位址，讀到的是「那一刻 `i` 的值」。`worker 4` 就是迴圈結束後的 `i`。第二個迴圈也叫 `i`，但它是另一個變數；第一個 `i` 的生命期已經結束，再讀更是 undefined behavior。

**修正**：每個 thread 一格自己的資料，活到 join 之後。

```c
    int id[N];
    for (int i = 0; i < N; i++) {
        id[i] = i;
        pthread_create(&t[i], NULL, hello, &id[i]);
    }
```

另一種做法是把整數轉成指標傳進去。

</details>

<details>
<summary>h7：等待條件用了 if</summary>

TSan 沒有任何報告就 abort 了：所有存取都有鎖。用 gdb 停在 abort 的瞬間：

```text
Thread 2 "h7" received signal SIGABRT, Aborted.
#4  0x00007ffff7c287f3 in __GI_abort () at ./stdlib/abort.c:79
#5  0x000055555555541e in consumer (arg=<optimized out>) at h7.c:24

Thread 4：#2 __pthread_mutex_cond_lock  #4 ___pthread_cond_wait  #5 consumer h7.c:16
Thread 3：#4 ___pthread_cond_wait  #5 consumer h7.c:16
```

Thread 4 已被叫醒，正要重新拿鎖。它拿到鎖時，東西可能早就被別人拿走了：

```text
C1、C2 : 都在 cond_wait 裡
main   : count = 1，broadcast，兩個都醒來
C1     : 重新拿到鎖，count = 0，放鎖
C2     : 重新拿到鎖，不再檢查，count = -1
```

**修正**：`if` 改成 `while`，醒來一定重新檢查。

```c
        while (count == 0 && !done)
            pthread_cond_wait(&nonempty, &m);
```

把 `broadcast` 換成 `signal` **不算修好**：另一個消費者可能沒經過等待就搶先拿走，而且 POSIX 允許 spurious wakeup。見 [Ch 7](./07-condition-variable.md)。

</details>

<details>
<summary>h8：參考計數分成兩步</summary>

每個操作都是 atomic，輸出每次都正常。TSan 抓到了：

```text
WARNING: ThreadSanitizer: data race (pid=1405723)
  Write of size 8 at 0x7b0400000000 by thread T2:
    #0 free
    #1 put_ref h8.c:14
  Previous atomic read of size 4 at 0x7b0400000000 by thread T1:
    #0 __tsan_atomic32_load
    #1 put_ref h8.c:13
```

T1 還在讀 `refs`，T2 就把整塊記憶體釋放了。繼續跑下去，TSan 版自己也 SEGV 了，heap 已經被弄壞。

```text
T1: refs 2 → 1
T2: refs 1 → 0
T1: 讀 refs == 0，free
T2: 讀 refs == 0，再 free 一次          double free
    （或者 T2 讀的時候記憶體已經釋放：use-after-free）
```

ASan 跑 3 次都沒抓到：它要等到錯誤**真的發生**。TSan 只要看到沒有箭頭就會報。

**修正**：減一和判斷必須是同一個 atomic 操作。`atomic_fetch_sub` 回傳**舊值**，只有一個 thread 會拿到 1。

```c
    if (atomic_fetch_sub(&b->refs, 1) == 1)
        free(b);
```

這和 h4 是同一種錯：**兩個各自安全的操作，中間有縫**。這類錯誤在 kernel 和瀏覽器裡常常就是可利用的漏洞，見 [Ch 43](./43-concurrency-vulnerabilities.md)。

</details>

<details>
<summary>工具對照總表（全部看完再打開）</summary>

| 程式 | 直接跑 | TSan | 其他證據 | 類別 |
|---|---|---|---|---|
| h1 | 多半卡住 | data race | gdb：條件已成立還在等 | lost wakeup |
| h2 | 多半卡住 | lock-order-inversion | gdb：`__owner` 成環 | AB-BA |
| h3 | 亂碼 | 要加 `-U_FORTIFY_SOURCE` | ASan（同樣要加） | 生命期 |
| h4 | 數字錯 | **沉默** | 檢查 invariant | check-then-act |
| h5 | **每次都對** | data race | 無 | 不安全的公布 |
| h6 | 時對時錯 | data race | 無 | 生命期 + 共享 |
| h7 | abort | **沉默** | gdb：醒來沒重新檢查 | 等待沒用 while |
| h8 | **每次都對** | data race（在 `free`） | ASan 3 次都沒抓到 | 非原子的複合操作 |

沒有一個工具抓到全部。「直接跑 + TSan + 檢查 invariant」三者合起來才涵蓋 8 支。

</details>

## 測試用例

| 執行 | 修正後的預期 | 說明 |
|---|---|---|
| `timeout 3 ./h1` 連跑 20 次 | 都印「載入完成」，沒有 124 | 卡住類要看 exit code |
| `timeout 20 ./h2` | 總額 = 3000 | 20 萬輪仍不卡住 |
| `./h3` | 三行 `line` 前綴都是 `[app]` | TSan 版記得 `-U_FORTIFY_SOURCE` |
| `./h4` | 賣出 100000，剩餘 0 | 再把 `BUYERS` 改成 32 |
| `./h6` | 0–3 各出現一次 | 順序可以不同 |
| `./h7` | 全部消費完畢 | 再把 `CONSUMERS` 改成 1 和 8 |
| 8 支的 TSan 版 | exit 0，沒有報告 | 作者的修正版實測全部通過 |

## 延伸挑戰（加分）

- **寫出 h4 的確定性測試**：用 [Ch 22](./22-stress-reproduce.md) 的 semaphore hook，讓修正前 100% 超賣。
- **建模 h7**：用 [Ch 23](./23-model-checking.md) 的 `explore.py` 找出最短反例，再確認 `while` 版沒有反例。
- **自己種一個 bug**：寫第 9 支，條件是 TSan 沉默、直接跑 100 次都正常。然後寫出能抓到它的測試。
- **換工具**：在容器內用 Helgrind 跑全部 8 支。先預測它在 h5、h8 上會有哪些誤報，修正版會不會也被報？

## 自我檢核

- [ ] 8 支裡任挑一支，不看 code，口頭說出壞交錯與修正原理
- [ ] h1 改成 atomic 為什麼讓 TSan 安靜卻沒修好？
- [ ] h4、h7、h8 有什麼共同的結構？你能在自己的專案裡找到同樣的結構嗎？
- [ ] 你的修正和參考解答哪裡不同？誰的 critical section 比較大，差別重要嗎？

你已經能抓出並行 bug。但 h5 留下一個沒回答的問題：為什麼「先寫內容、再寫指標」這個順序，別的核心看到的可能相反？答案在硬體裡。

→ [Ch 24 Cache 與 MESI](./24-cache-coherence.md)
