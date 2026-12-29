# 練習 D：用 futex 寫出 mutex 與 condvar

> **目標**：把 Ch 31–34 拼起來，用 raw futex 做出一個三態 mutex 和一個序號式 condvar，並用壓力測試、TSan 和「故意改壞」證明每一行都有存在的理由。

## 背景與動機

有些環境用不了 pthread 的鎖：自製 runtime、想把鎖縮到 4 bytes 塞進每個物件、或是語言標準函式庫的作者。Rust 標準函式庫在 Linux 上的 `Mutex` 和 `Condvar` 就是直接建立在 futex 上，大小各 4 bytes 左右，核心和你要寫的東西非常接近。

mutex 的部分依照 Drepper《Futexes Are Tricky》的 mutex3。condvar 要先說清楚來源：**那篇論文沒有給出 condvar 的實作**，作者說它太複雜、超出該文範圍。這裡採用的是業界常見的 sequence counter（序號）做法，和論文裡 barrier 的 `event` 計數器是同一個想法。它比 glibc 的版本短很多，代價是幾個已知限制，本練習會要求你說明。

> 先備：[Ch 33](./33-futex.md) 的 wrapper 與期望值規則、[Ch 34](./34-glibc-mutex-condvar.md) 的三態 mutex、[Ch 28](./28-memory-orders.md) 的 acquire/release。

## 任務規格

用 C11 寫出 `futex_sync.c`，實作這份標頭檔（不可更動）：

```c
// futex_sync.h — 練習 D 參考解答：三態 mutex + 序號式 condvar（C11，Linux）
#ifndef FUTEX_SYNC_H
#define FUTEX_SYNC_H
#include <stdatomic.h>
#include <stdint.h>
#include <time.h>

typedef struct { _Atomic uint32_t state; } fmutex_t;  // 0 沒鎖、1 鎖住且沒人等、2 鎖住且可能有人等
typedef struct { _Atomic uint32_t seq; }   fcond_t;   // 每次 signal/broadcast 加 1

#define FMUTEX_INIT { 0 }
#define FCOND_INIT  { 0 }

void fmutex_lock(fmutex_t *m);
int  fmutex_trylock(fmutex_t *m);                      // 成功 0，否則 EBUSY
void fmutex_unlock(fmutex_t *m);

void fcond_wait(fcond_t *c, fmutex_t *m);
int  fcond_timedwait(fcond_t *c, fmutex_t *m,          // 0 或 ETIMEDOUT
                     const struct timespec *abs_monotonic);
void fcond_signal(fcond_t *c);
void fcond_broadcast(fcond_t *c);
#endif
```

| 項目 | 要求 |
|---|---|
| 互斥 | 同時最多一個 thread 在臨界區；上一位的寫入對下一位可見 |
| 無競爭成本 | `lock` + `unlock` 不得有任何 syscall |
| 等待 | 必須真的睡，不可以忙等或 `sleep` 輪詢 |
| `fcond_wait` | 對「持有 `m` 時修改條件，之後再 signal」的正確用法，不得遺失喚醒；允許假喚醒 |
| `fcond_timedwait` | 期限是 `CLOCK_MONOTONIC` 的**絕對**時間；不論成功或逾時，返回時都持有 `m` |
| `fcond_signal` / `broadcast` | 呼叫者持有或不持有 `m` 都要正確 |
| 誤用 | 解開沒鎖住的 mutex 要立刻 `abort`，不可默默繼續 |
| 限制 | 只能用 `<stdatomic.h>` 與 `syscall(SYS_futex, ...)`，不可呼叫任何 `pthread_mutex_*`、`pthread_cond_*`；只支援同一個 process |

不要求：公平性、recursive、跨 process、robust、PI。

## 期望輸出範例

```text
$ ./t 10
T1 基本語意 通過
T2 互斥 通過
T3 有界佇列 通過
T4 broadcast 通過
T5 逾時 通過
```

```text
邊界：對沒鎖住的 mutex 呼叫 fmutex_unlock
輸出：fmutex_unlock：這把鎖沒有被鎖住
      （abort，離開碼 134）
```

## 如果你卡住了

1. **從慢路徑拿到鎖時，`state` 該設多少？** 想想你怎麼知道還有沒有別人在睡。如果不知道，猜錯哪一邊的後果比較輕？
2. **程式偶爾卡住**：在 `fcond_wait` 中，讀 `seq` 和放開 mutex 誰先誰後？把 signal 放進兩者之間的每個空隙試一次。
3. **`futex_wait` 回傳 EAGAIN 該怎麼辦？** 對 mutex 和 condvar 分別想：它們各自的「重新檢查條件」是誰的責任？
4. **逾時測試提早或太晚回來**：檢查你用的是 `FUTEX_WAIT`（相對時間）還是 `FUTEX_WAIT_BITSET`（絕對時間）。
5. **卡住時想知道誰在睡**：`gdb -p <pid>` 後執行 `thread apply all bt`，再印出 `state` 和 `seq`。`state == 2` 卻沒有人持有鎖，代表有人改錯了狀態。

## 實作步驟建議

### Step 1：futex wrapper

包好 `futex_wait_abs(addr, expected, abs)` 與 `futex_wake(addr, n)`。把 EAGAIN、EINTR、ETIMEDOUT 當成正常結果回傳，其他錯誤 `abort`。先寫一個 5 行的 main 驗證 EAGAIN。

### Step 2：兩態 mutex（故意不夠好）

只用 0 和 1：`exchange(1)` 失敗就 `futex_wait(&state, 1)`，解鎖一律 `futex_wake(1)`。它是正確的，但每次解鎖都是 syscall。用 `strace -c` 看一次數字，記下來。

### Step 3：三態 mutex

加入狀態 2，讓沒有人等的解鎖不進 kernel。寫下這條 invariant，並確認每個操作都維持它：

> **只要有 thread 睡在 `state` 上（或已決定要睡），那麼 `state` 是 2，或者有一次 `futex_wake` 正要發出，或者有一個剛醒來、即將把它設回 2 的 thread。**

通過 T1、T2，再用 `strace -c` 確認單執行緒時沒有 futex 呼叫。

### Step 4：序號式 condvar

`wait` 四步：讀序號、放開 mutex、睡在序號上、重新取得 mutex。`signal` 兩步：序號加一、叫醒。通過 T3、T4。

### Step 5：期限、TSan 與故意改壞

加上 `fcond_timedwait` 並通過 T5。跑 TSan，最後做「改壞測試」：把解答說明中列出的三處逐一改壞，確認測試真的會抓到。**抓不到錯的測試不能證明你是對的。**

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作 futex_sync.c</summary>

```c
#define _GNU_SOURCE
#include "futex_sync.h"
#include <errno.h>
#include <limits.h>
#include <linux/futex.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <unistd.h>

_Static_assert(sizeof(_Atomic uint32_t) == 4, "futex word 必須是 32 位元");

static void die(const char *what) { perror(what); abort(); }

// 回傳 0（被叫醒，可能是假喚醒）、EAGAIN（值已改變）、EINTR、ETIMEDOUT。
// abs 為 NULL 表示不設期限；否則是 CLOCK_MONOTONIC 的絕對時間。
static int futex_wait_abs(_Atomic uint32_t *addr, uint32_t expected,
                          const struct timespec *abs) {
    long r = syscall(SYS_futex, addr, FUTEX_WAIT_BITSET | FUTEX_PRIVATE_FLAG,
                     expected, abs, NULL, FUTEX_BITSET_MATCH_ANY);
    if (r == 0) return 0;
    if (errno == EAGAIN || errno == EINTR || errno == ETIMEDOUT) return errno;
    die("futex_wait");
    return -1;
}

static void futex_wake(_Atomic uint32_t *addr, int n) {
    // unlock 之後 m 可能已被別人釋放，此時會得到 EFAULT；忽略它（見解答說明）
    if (syscall(SYS_futex, addr, FUTEX_WAKE | FUTEX_PRIVATE_FLAG, n, NULL, NULL, 0) < 0
        && errno != EFAULT)
        die("futex_wake");
}

/* ---------- mutex ---------- */

static void lock_contended(fmutex_t *m) {
    // 只要進過慢速路徑，拿到鎖時一律留下 2：不知道還有沒有別人在睡，寧可多叫一次
    while (atomic_exchange_explicit(&m->state, 2, memory_order_acquire) != 0)
        futex_wait_abs(&m->state, 2, NULL);
}

void fmutex_lock(fmutex_t *m) {
    uint32_t zero = 0;
    if (!atomic_compare_exchange_strong_explicit(&m->state, &zero, 1,
            memory_order_acquire, memory_order_relaxed))
        lock_contended(m);
}

int fmutex_trylock(fmutex_t *m) {
    uint32_t zero = 0;
    return atomic_compare_exchange_strong_explicit(&m->state, &zero, 1,
               memory_order_acquire, memory_order_relaxed) ? 0 : EBUSY;
}

void fmutex_unlock(fmutex_t *m) {
    uint32_t old = atomic_exchange_explicit(&m->state, 0, memory_order_release);
    if (old == 0) { fputs("fmutex_unlock：這把鎖沒有被鎖住\n", stderr); abort(); }
    if (old == 2) futex_wake(&m->state, 1);
}

/* ---------- condvar ---------- */

int fcond_timedwait(fcond_t *c, fmutex_t *m, const struct timespec *abs) {
    // 關鍵：放開 mutex「之前」先記下序號
    uint32_t seq = atomic_load_explicit(&c->seq, memory_order_relaxed);
    fmutex_unlock(m);
    int r = futex_wait_abs(&c->seq, seq, abs);
    lock_contended(m);                 // 用慢速路徑取鎖，理由見解答說明
    return r == ETIMEDOUT ? ETIMEDOUT : 0;
}

void fcond_wait(fcond_t *c, fmutex_t *m) { (void)fcond_timedwait(c, m, NULL); }

void fcond_signal(fcond_t *c) {
    atomic_fetch_add_explicit(&c->seq, 1, memory_order_relaxed);
    futex_wake(&c->seq, 1);
}

void fcond_broadcast(fcond_t *c) {
    atomic_fetch_add_explicit(&c->seq, 1, memory_order_relaxed);
    futex_wake(&c->seq, INT_MAX);
}
```

**解答說明**

**1. mutex 為什麼正確**

互斥來自 `state` 的 atomic RMW：只有把 0 換成非 0 的 thread 才拿到鎖，同一個 0 只會被一個 thread 換走。可見性來自 acquire/release：下一位的 exchange 讀到上一位解鎖寫入的 0，兩者之間就建立 happens-before。

不會遺失喚醒的論證：thread 睡之前一定剛把 `state` 換成 2。如果持有者在那之後、我進 kernel 之前解鎖，`state` 變成 0，或被別人搶到而變成 1，kernel 比對不等於 2，回 EAGAIN，我再試一次。如果解鎖發生在我入睡之後，解鎖者的 exchange 拿到 2，一定會呼叫 `futex_wake`。

被叫醒的人也許搶輸了插隊者，但他會先把 `state` 換成 2 再睡，所以插隊者解鎖時仍會叫人。

**2. condvar：先記序號，再放鎖**

正確用法下，修改條件的人必須持有 `m`。waiter 檢查條件、讀 `seq` 時也持有 `m`。因此修改條件必定發生在 waiter 放鎖之後，signal 的「加一」更在其後。waiter 手上的 `seq` 是舊值：

- 加一發生在 waiter 進 kernel 之前：比對失敗，EAGAIN，不睡。
- 發生在入睡之後：`futex_wake` 叫得到他。

`seq` 用 relaxed 就夠，因為保護資料的 happens-before 完全由 `m` 提供，`seq` 只負責「有沒有新消息」。

**3. 為什麼醒來用 `lock_contended` 而不是 `fmutex_lock`？**

以這份實作來說，用 `fmutex_lock` 也正確：醒來的人都在 user space 自己搶鎖，搶不到自然會走慢路徑。用 `lock_contended` 是保守的選擇，成本是可能多一次沒叫到人的 `futex_wake`；好處是將來把 broadcast 改成 requeue（延伸挑戰一）時，這裡已經是必要的寫法：被移到 mutex 佇列的人還在睡，拿到鎖的人必須留下 2，解鎖時才會叫醒他們。

**4. 解鎖後的 `futex_wake` 碰到已釋放的記憶體？**

`exchange(0)` 一完成，別人就可能拿到鎖、解鎖、釋放 `m` 的記憶體，然後我才呼叫 `futex_wake(&m->state)`。user space 沒有再讀寫 `m`，kernel 只拿位址當 key，所以不會破壞資料。最糟是那個位址已被另一個 futex 使用，造成一次假喚醒；或位址已經 unmap，得到 `EFAULT`。這是 futex 式 mutex 公認接受的行為，也是「一律假設有假喚醒」的原因之一。

**5. 序號式 condvar 的已知限制**

| 限制 | 說明 | 影響 |
|---|---|---|
| 後到者可能拿走喚醒 | signal 在「加一」與 `wake` 之間停住時，新來的 waiter 睡在同一個 futex 上，kernel 可能叫醒他而不是先到的人 | 不符合 POSIX 對 signal 的嚴格要求。所有 waiter 等同一個條件、又用 `while` 重查時，通常不會造成問題；**不同條件共用一個 condvar 時請用 broadcast** |
| 32 位元繞回 | waiter 讀完 `seq` 後停住，期間剛好發生 2³² 次 signal（或其倍數） | 理論上會遺失喚醒，實務上極難發生 |
| broadcast 的驚群 | 一次叫醒全部人去搶同一把鎖 | 只影響效能 |
| signal 一定進 kernel | 沒有記錄是否有人在等 | 只影響效能，見延伸挑戰二 |

glibc 2.25 之後的雙群組設計就是為了消除前兩項，代價是 [Ch 34](./34-glibc-mutex-condvar.md) 看到的複雜度。

**6. 三個故意改壞的版本，都實際跑過**

| 改法 | 結果 |
|---|---|
| 把讀 `seq` 移到 `fmutex_unlock(m)` 之後 | 跑 3 次，2 次在 T4 卡死（`timeout` 離開碼 124），1 次通過 |
| 從慢路徑拿到鎖時留下 1 而不是 2 | 跑 3 次，3 次卡死（T3 或 T4） |
| 解鎖的 exchange 改成 `memory_order_relaxed` | x86 上一般測試不會失敗；**TSan 立刻在 `counter` 回報 data race** |

第一列特別值得記住：錯誤的版本有三分之一的機率全部通過。

</details>

## 測試用例

| 測試 | 內容 | 能抓到什麼 |
|---|---|---|
| T1 基本語意 | 檢查 `state` 的值與 `trylock` 的回傳 | 狀態轉換寫錯 |
| T2 互斥 | 8 個 thread 各加 10 萬次非 atomic 計數器 | 互斥失敗、memory order 不足（配合 TSan） |
| T3 有界佇列 | 容量 4，4 個生產者、4 個消費者，兩個 condvar，在放鎖後 signal | 遺失喚醒 |
| T4 broadcast | 8 個 thread 用 condvar 做成 barrier，重複 5000 輪 | broadcast 少叫一個就卡住 |
| T5 逾時 | 沒人 signal，期限 50 ms | 相對/絕對時間搞混；逾時後沒持有鎖 |
| 誤用 | 解開沒鎖住的 mutex | 應 `abort` |

測試程式本身用 pthread 建立 thread，但不使用 pthread 的鎖：

<details>
<summary>點開 test_sync.c</summary>

```c
#define _GNU_SOURCE
#include "futex_sync.h"
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%s:%d 失敗：%s\n", __FILE__, __LINE__, #x); abort(); } } while (0)

static int scale = 1;                          // 命令列放大壓力測試的次數

/* T1：基本語意 */
static void t_basic(void) {
    fmutex_t m = FMUTEX_INIT;
    fmutex_lock(&m);   CHECK(atomic_load(&m.state) == 1);
    CHECK(fmutex_trylock(&m) == EBUSY);
    fmutex_unlock(&m); CHECK(atomic_load(&m.state) == 0);
    CHECK(fmutex_trylock(&m) == 0);
    fmutex_unlock(&m);
}

/* T2：互斥。counter 刻意不用 atomic，交給 TSan 檢查 happens-before */
enum { NT = 8 };
static fmutex_t cm = FMUTEX_INIT;
static long counter;
static void *inc(void *arg) {
    (void)arg;
    for (int i = 0; i < 100000 * scale; i++) { fmutex_lock(&cm); counter++; fmutex_unlock(&cm); }
    return NULL;
}
static void t_mutex(void) {
    pthread_t t[NT];
    for (int i = 0; i < NT; i++) pthread_create(&t[i], NULL, inc, NULL);
    for (int i = 0; i < NT; i++) pthread_join(t[i], NULL);
    CHECK(counter == (long)NT * 100000 * scale);
}

/* T3：有界佇列，兩個 condvar，signal。遺失喚醒會讓它卡住 */
enum { CAP = 4, NP = 4, NC = 4 };
static fmutex_t qm = FMUTEX_INIT;
static fcond_t not_empty = FCOND_INIT, not_full = FCOND_INIT;
static long q[CAP], produced_sum, consumed_sum;
static int head, count;
static void *producer(void *arg) {
    long id = (long)arg, sum = 0;
    for (long i = 1; i <= 50000L * scale; i++) {
        long v = id * 1000000000L + i;
        fmutex_lock(&qm);
        while (count == CAP) fcond_wait(&not_full, &qm);
        q[(head + count++) % CAP] = v;
        fmutex_unlock(&qm);
        fcond_signal(&not_empty);
        sum += v;
    }
    fmutex_lock(&qm); produced_sum += sum; fmutex_unlock(&qm);
    return NULL;
}
static void *consumer(void *arg) {
    (void)arg; long sum = 0;
    for (long i = 0; i < 50000L * scale * NP / NC; i++) {
        fmutex_lock(&qm);
        while (count == 0) fcond_wait(&not_empty, &qm);
        sum += q[head]; head = (head + 1) % CAP; count--;
        fmutex_unlock(&qm);
        fcond_signal(&not_full);
    }
    fmutex_lock(&qm); consumed_sum += sum; fmutex_unlock(&qm);
    return NULL;
}
static void t_queue(void) {
    pthread_t p[NP], c[NC];
    for (long i = 0; i < NP; i++) pthread_create(&p[i], NULL, producer, (void *)i);
    for (int i = 0; i < NC; i++) pthread_create(&c[i], NULL, consumer, NULL);
    for (int i = 0; i < NP; i++) pthread_join(p[i], NULL);
    for (int i = 0; i < NC; i++) pthread_join(c[i], NULL);
    CHECK(count == 0 && produced_sum == consumed_sum);
}

/* T4：broadcast。用 condvar 做可重複使用的 barrier，少叫醒一個就會卡住 */
static fmutex_t bm = FMUTEX_INIT;
static fcond_t bc = FCOND_INIT;
static int arrived; static long gen;
static void *barrier_user(void *arg) {
    (void)arg;
    for (int i = 0; i < 5000 * scale; i++) {
        fmutex_lock(&bm);
        long g = gen;
        if (++arrived == NT) { arrived = 0; gen++; fcond_broadcast(&bc); }
        else while (g == gen) fcond_wait(&bc, &bm);
        fmutex_unlock(&bm);
    }
    return NULL;
}
static void t_broadcast(void) {
    pthread_t t[NT];
    for (int i = 0; i < NT; i++) pthread_create(&t[i], NULL, barrier_user, NULL);
    for (int i = 0; i < NT; i++) pthread_join(t[i], NULL);
    CHECK(gen == 5000L * scale);
}

/* T5：逾時。沒有人 signal，必須在期限後回 ETIMEDOUT，而且回來時持有 mutex */
static void t_timeout(void) {
    fmutex_t m = FMUTEX_INIT; fcond_t c = FCOND_INIT;
    struct timespec t0, dl, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    dl = t0; dl.tv_nsec += 50 * 1000 * 1000;                       // 50 ms
    if (dl.tv_nsec >= 1000000000L) { dl.tv_nsec -= 1000000000L; dl.tv_sec++; }
    fmutex_lock(&m);
    int r = 0;
    while (r == 0) r = fcond_timedwait(&c, &m, &dl);
    CHECK(r == ETIMEDOUT);
    CHECK(fmutex_trylock(&m) == EBUSY);
    fmutex_unlock(&m);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    CHECK((t1.tv_sec - t0.tv_sec) * 1000000000L + (t1.tv_nsec - t0.tv_nsec) >= 50 * 1000 * 1000);
}

int main(int argc, char **argv) {
    if (argc > 1) scale = atoi(argv[1]);
    struct { const char *name; void (*fn)(void); } tests[] = {
        {"T1 基本語意", t_basic}, {"T2 互斥", t_mutex}, {"T3 有界佇列", t_queue},
        {"T4 broadcast", t_broadcast}, {"T5 逾時", t_timeout},
    };
    for (size_t i = 0; i < sizeof tests / sizeof *tests; i++) {
        tests[i].fn();
        printf("%s 通過\n", tests[i].name);
        fflush(stdout);
    }
}
```

</details>

### 執行壓力測試

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread futex_sync.c test_sync.c -o t
timeout 100 ./t 10                 # 參數是倍率；用 timeout 包住，卡住就會被砍掉
taskset -c 3 timeout 60 ./t 1      # 全部擠在一顆 CPU，逼出「持鎖者被搶占」的交錯
```

參考解答在本課環境兩者都全部通過；倍率 10 花了約 17 秒（當時機器有其他負載，你的時間會不同）。改變 CPU 數量是很便宜的一招：不同的排程方式會暴露不同的交錯（[Ch 22](./22-stress-reproduce.md)）。

長時間版本也跑過：一般建置倍率 100 花了約 3.5 分鐘，TSan 建置倍率 20，兩者都全部通過、沒有報告。

### 執行 TSan

```bash
gcc -std=c11 -Wall -Wextra -O1 -g -fsanitize=thread -pthread futex_sync.c test_sync.c -o tt
timeout 100 setarch -R ./tt 1      # setarch -R 的原因見 Ch 0
```

參考解答沒有任何報告。要正確解讀這個結果：

- TSan **不認得** raw `futex` syscall。它不知道 `futex_wake` 會叫醒誰，也不會把睡與醒當成同步。
- TSan **認得** atomic 操作。mutex 的 acquire/release 就是它判斷 happens-before 的依據，因此不需要額外標註。
- 所以 TSan 能抓「memory order 不夠」（上表第三列），**抓不到遺失喚醒**；後者要靠壓力測試。兩種工具缺一不可。

把解鎖改成 relaxed 後，TSan 的報告（截短）：

```text
WARNING: ThreadSanitizer: data race (pid=820026)
  Read of size 8 at 0x5555555590b0 by thread T4:
    #0 inc /home/ypp/mtlab/part5/pd/test_sync.c:28 (b3+0x18a7)

  Previous write of size 8 at 0x5555555590b0 by thread T1:
    #0 inc /home/ypp/mtlab/part5/pd/test_sync.c:28 (b3+0x18ba)
```

這個錯誤在 x86 上不容易以錯誤結果的形式出現，因為 x86 的 RMW 指令本來就帶有完整順序（[Ch 29](./29-fences-x86-arm.md)）；換到 ARM 才可能真的壞掉。

## 延伸挑戰（加分）

- **挑戰一：requeue 版的 broadcast**。用 `FUTEX_CMP_REQUEUE` 只叫醒一個，把其他人移到 mutex 的 futex。需要在 condvar 裡記住 mutex 的位址，並處理比對失敗的 EAGAIN。用 `strace -c` 比較 T4 前後的 futex 次數。
- **挑戰二：沒人等時 signal 不進 kernel**。加一個 waiter 計數。先想清楚「waiter 加一再讀 seq」與「signaler 加一 seq 再讀 waiter」是什麼形狀，需要哪一種 memory order。
- **挑戰三：自適應自旋**。在 `lock_contended` 前自旋最多 100 次，用 Ch 31 的 benchmark 比較；再測執行緒數大於 CPU 數的情況，看它是幫忙還是幫倒忙。
- **挑戰四：窮舉驗證**。用 [Ch 23](./23-model-checking.md) 的方法為「兩個 waiter、一個 signaler」建模，讓工具自己找出改壞版本一的反例。

## 自我檢核

- [ ] 能不看解答寫出三態 mutex，並口頭證明它不會遺失喚醒
- [ ] 能說明序號為什麼一定要在放開 mutex 之前讀
- [ ] 能說出序號式 condvar 不符合 POSIX 的那個交錯，以及為什麼多數程式碰不到
- [ ] 能說明 TSan 對這份程式能保證什麼、不能保證什麼
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

Part 5 到這裡結束。你的鎖無論多快，都還有一個根本性質：持有者停住，所有人就停住。Part 6 要拿掉這個性質。

→ [Ch 35 Lock-free、wait-free 與 linearizability](./35-progress-linearizability.md)
