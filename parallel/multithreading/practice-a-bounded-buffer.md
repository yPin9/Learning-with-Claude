# 練習 A：Bounded buffer

> **目標**：把 Ch 6–12 學到的東西拼成一個可以放進真實專案的有界阻塞佇列，支援關閉與逾時，並用測試、TSan 與刻意植入的錯誤，確認它真的正確。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。

## 背景與動機

伺服器收到請求後，常把工作放進佇列，由一組 worker 取出處理。教科書上的 bounded buffer 只有 `push` 與 `pop`，放進真實系統就會遇到兩個問題：

- **怎麼收工？** worker 睡在 `pop` 裡等下一個工作。程式要結束時，誰來叫醒它們？佇列裡還沒處理的工作怎麼辦？
- **等多久？** 系統過載時佇列是滿的，接受請求的 thread 若無限期等下去，整個服務就沒有回應。它需要「等 100 ms，不行就拒絕」。

本練習做的就是這個版本。它也會是[練習 B](./practice-b-thread-pool.md) thread pool 的核心。

## 任務規格

實作 `bq.c`，介面固定如下：

```c
// bq.h：有界阻塞佇列（bounded blocking queue）
#ifndef BQ_H
#define BQ_H
#include <stddef.h>

typedef struct bq bq_t;

enum { BQ_OK = 0, BQ_CLOSED = 1, BQ_TIMEOUT = 2, BQ_INVALID = 3 };

bq_t  *bq_create(size_t cap);                 // cap 為 0 或記憶體不足：回傳 NULL
void   bq_destroy(bq_t *q);                   // 前提：已經沒有任何 thread 在使用 q
int    bq_push(bq_t *q, void *item, int timeout_ms);
int    bq_pop(bq_t *q, void **item, int timeout_ms);
void   bq_close(bq_t *q);                     // 可重複呼叫
size_t bq_size(bq_t *q);                      // 只是快照，回傳的瞬間就可能過期

#endif
```

### 行為

| 函式 | 規格 |
|---|---|
| `bq_create(cap)` | 建立容量為 `cap` 的空佇列；`cap` 為 0 或配置失敗時回傳 `NULL` |
| `bq_push` | 有空位就放到尾端，回傳 `BQ_OK`。滿了就依 `timeout_ms` 等待 |
| `bq_pop` | 有項目就從頭端取出，回傳 `BQ_OK`。空的就依 `timeout_ms` 等待 |
| `bq_close` | 關閉佇列，叫醒**所有**等待者；重複呼叫無害 |
| `bq_size` | 回傳目前的項目數 |
| `bq_destroy` | 釋放資源。佇列中剩餘項目指向的記憶體由呼叫者負責 |

`timeout_ms` 的意義：

| 值 | 行為 |
|---|---|
| `< 0` | 一直等，直到成功或佇列關閉 |
| `0` | 完全不等，不行就回傳 `BQ_TIMEOUT` |
| `> 0` | 最多等這麼多毫秒 |

### 關閉的語意

這是最容易做錯的部分，請逐條確認：

1. 關閉後，`bq_push` 一律回傳 `BQ_CLOSED`，不論有沒有空位。
2. 關閉後，`bq_pop` **仍然要把剩下的項目交完**，取完才開始回傳 `BQ_CLOSED`。
3. 關閉當下正在等待的生產者，要醒來並回傳 `BQ_CLOSED`，它的項目**沒有**被放入。
4. 關閉當下正在等待的消費者，要醒來；佇列是空的，所以回傳 `BQ_CLOSED`。

由這幾條可以得到一個可驗證的守恆性質：**回傳 `BQ_OK` 的 push 次數，等於最終回傳 `BQ_OK` 的 pop 次數。**

### 限制

- 只用 pthread mutex 與 condvar，不用 semaphore、atomic 或 `sleep` 輪詢。
- 等待時不可以佔用 CPU。
- 逾時不受系統時間調整影響，也不可以提早返回。
- `item` 可以是 `NULL`，所以不能拿 `NULL` 表示「沒有東西」。
- 在 `-Wall -Wextra` 下沒有警告，TSan 沒有回報。

## 期望輸出範例

```text
輸入：cap=1；push(A, 0)；push(B, 100)；pop(-1)
輸出：BQ_OK；約 100 ms 後 BQ_TIMEOUT；BQ_OK 並取得 A
```

```text
邊界輸入：cap=2；push(A)；push(B)；close()；push(C)；pop；pop；pop
輸出：OK；OK；─；CLOSED；OK(A)；OK(B)；CLOSED
```

## 如果你卡住了

1. **不知道從哪裡開始**：先寫不變量，不要先寫 code。`count`、`head`、`cap` 之間有什麼關係？`closed` 有什麼單向的性質？（[Ch 12](./12-invariants.md)）
2. **`while` 的條件寫不出來**：把句子反過來想。生產者在「有空位**或**已關閉」時可以前進，所以要在它的否定成立時等待。
3. **迴圈結束後不知道是哪種情況**：離開迴圈有三個可能原因，而且可能同時成立。不要看回傳值猜，而是在持鎖下重新檢查狀態，並決定誰優先。
4. **逾時的時間越等越久**：你是不是在迴圈裡面計算 deadline？（[Ch 7](./07-condition-variable.md) 的逾時一節）
5. **`close` 之後有些 thread 沒醒**：這次狀態改變，讓幾個等待者可以前進？

## 實作步驟建議

### Step 1：資料結構與不變量

定義 `struct bq`，在上方用註解寫下不變量，並標明每個欄位由誰保護。只寫 `create`、`destroy`、`size`。

**完成標準**：`test_args` 通過。

### Step 2：不等待的 push 與 pop

先只處理 `timeout_ms == 0`。這一步沒有等待，重點是環狀緩衝區的索引繞回。

**完成標準**：`test_fifo_and_wrap` 通過。

### Step 3：無限等待

加入 `not_full` 與 `not_empty` 兩個 condvar，處理 `timeout_ms < 0`。對照 Ch 7 的標準寫法。

**完成標準**：自己寫一個生產者、一個消費者的小程式，傳 10000 個項目不漏不重。

### Step 4：逾時

讓 condvar 使用 `CLOCK_MONOTONIC`，進迴圈前計算一次絕對時間。想清楚「逾時的同時條件也成立」時該回傳什麼。

**完成標準**：`test_timeout` 通過。

### Step 5：關閉

加入 `closed`，修改兩個 `while` 的條件，寫 `bq_close`。

**完成標準**：`test_close` 通過。

### Step 6：整合與測試

跑完整測試，再用 TSan 跑一次。最後做「測試你的測試」一節。

## 測試用例

把下面存成 `bq_test.c`。這是驗收測試，可以先看，它不會洩漏實作：

```c
// bq_test.c：練習 A 的驗收測試
#define _GNU_SOURCE
#include "bq.h"
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define CHECK(c) do { if (!(c)) { \
    printf("FAIL %s:%d: %s\n", __func__, __LINE__, #c); exit(1); } } while (0)

static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}
static void nap(int ms) { nanosleep(&(struct timespec){ms / 1000, ms % 1000 * 1000000L}, NULL); }
static void *P(intptr_t v) { return (void *)v; }

static void test_args(void) {
    void *x;
    CHECK(bq_create(0) == NULL);
    CHECK(bq_push(NULL, P(1), 0) == BQ_INVALID);
    CHECK(bq_pop(NULL, &x, 0) == BQ_INVALID);
    bq_close(NULL);
    bq_destroy(NULL);
}

static void test_fifo_and_wrap(void) {               // 容量 3，跑 10 輪讓 head 繞圈
    bq_t *q = bq_create(3);
    void *x;
    for (int r = 0; r < 10; r++) {
        CHECK(bq_push(q, P(r), 0) == BQ_OK);
        CHECK(bq_push(q, P(r + 100), 0) == BQ_OK);
        CHECK(bq_size(q) == 2);
        CHECK(bq_pop(q, &x, 0) == BQ_OK && x == P(r));
        CHECK(bq_pop(q, &x, 0) == BQ_OK && x == P(r + 100));
    }
    CHECK(bq_push(q, NULL, 0) == BQ_OK);             // NULL 也是合法的項目
    CHECK(bq_pop(q, &x, 0) == BQ_OK && x == NULL);
    bq_destroy(q);
}

static void test_timeout(void) {
    bq_t *q = bq_create(1);
    void *x;
    double s = now_ms();
    CHECK(bq_pop(q, &x, 0) == BQ_TIMEOUT);           // 0：完全不等
    CHECK(now_ms() - s < 50);
    s = now_ms();
    CHECK(bq_pop(q, &x, 100) == BQ_TIMEOUT);
    CHECK(now_ms() - s >= 99);                       // 不可以提早回來
    CHECK(bq_push(q, P(1), 0) == BQ_OK);
    s = now_ms();
    CHECK(bq_push(q, P(2), 100) == BQ_TIMEOUT);      // 滿了
    CHECK(now_ms() - s >= 99);
    CHECK(bq_size(q) == 1);                          // 逾時的 push 不能留下東西
    bq_destroy(q);
}

typedef struct { bq_t *q; int rc; } waiter_t;
static void *pop_forever(void *p) { waiter_t *w = p; void *x; w->rc = bq_pop(w->q, &x, -1); return NULL; }
static void *push_forever(void *p) { waiter_t *w = p; w->rc = bq_push(w->q, P(9), -1); return NULL; }

static void test_close(void) {
    enum { W = 4 };
    pthread_t t[W];
    waiter_t w[W];
    void *x;

    bq_t *q = bq_create(2);                          // 空佇列：叫醒所有消費者
    for (int i = 0; i < W; i++) { w[i] = (waiter_t){q, -1}; pthread_create(&t[i], NULL, pop_forever, &w[i]); }
    nap(50);
    bq_close(q);
    bq_close(q);                                     // 重複關閉無害
    for (int i = 0; i < W; i++) { pthread_join(t[i], NULL); CHECK(w[i].rc == BQ_CLOSED); }
    bq_destroy(q);

    q = bq_create(2);                                // 滿佇列：叫醒所有生產者
    CHECK(bq_push(q, P(1), 0) == BQ_OK && bq_push(q, P(2), 0) == BQ_OK);
    for (int i = 0; i < W; i++) { w[i] = (waiter_t){q, -1}; pthread_create(&t[i], NULL, push_forever, &w[i]); }
    nap(50);
    bq_close(q);
    for (int i = 0; i < W; i++) { pthread_join(t[i], NULL); CHECK(w[i].rc == BQ_CLOSED); }
    CHECK(bq_push(q, P(3), -1) == BQ_CLOSED);
    CHECK(bq_pop(q, &x, -1) == BQ_OK && x == P(1));  // 關閉前收下的要能領完
    CHECK(bq_pop(q, &x, -1) == BQ_OK && x == P(2));
    CHECK(bq_pop(q, &x, -1) == BQ_CLOSED);
    bq_destroy(q);
}

// 多生產者多消費者：每個項目剛好被領走一次，而且同一生產者的項目維持順序
enum { PROD = 4, CONS = 4, PER = 5000 };
static bq_t *mq;
static unsigned char seen[PROD][PER];                // 每格最多被一個 thread 寫一次
static int accepted[PROD], popped[CONS];
static int early_close;

static void *producer(void *arg) {
    int id = (int)(intptr_t)arg;
    for (int i = 0; i < PER; i++) {
        int r = bq_push(mq, P((intptr_t)id * PER + i), -1);
        if (r == BQ_CLOSED) { CHECK(early_close); break; }
        CHECK(r == BQ_OK);
        accepted[id]++;
    }
    return NULL;
}
static void *consumer(void *arg) {
    int id = (int)(intptr_t)arg, last[PROD];
    void *x;
    for (int i = 0; i < PROD; i++) last[i] = -1;
    while (bq_pop(mq, &x, -1) == BQ_OK) {
        int p = (int)((intptr_t)x / PER), i = (int)((intptr_t)x % PER);
        CHECK(i > last[p]);                          // 單一消費者看到的序號必須遞增
        last[p] = i;
        CHECK(seen[p][i] == 0);
        seen[p][i] = 1;
        popped[id]++;
    }
    return NULL;
}

static void mpmc(size_t cap, int close_early) {
    pthread_t p[PROD], c[CONS];
    long in = 0, out = 0;
    mq = bq_create(cap);
    early_close = close_early;
    for (int i = 0; i < PROD; i++) { accepted[i] = 0; for (int j = 0; j < PER; j++) seen[i][j] = 0; }
    for (int i = 0; i < CONS; i++) { popped[i] = 0; pthread_create(&c[i], NULL, consumer, P(i)); }
    for (int i = 0; i < PROD; i++) pthread_create(&p[i], NULL, producer, P(i));
    if (close_early) { nap(5); bq_close(mq); }
    for (int i = 0; i < PROD; i++) { pthread_join(p[i], NULL); in += accepted[i]; }
    bq_close(mq);                                    // 生產者都結束了才關
    for (int i = 0; i < CONS; i++) { pthread_join(c[i], NULL); out += popped[i]; }
    CHECK(in == out);                                // 收下多少，就要交出多少
    if (!close_early) CHECK(in == (long)PROD * PER);
    CHECK(bq_size(mq) == 0);
    bq_destroy(mq);
}
static void test_mpmc(void) { mpmc(1, 0); mpmc(8, 0); mpmc(1024, 0); }
static void test_mpmc_early_close(void) { for (int i = 0; i < 20; i++) mpmc(4, 1); }

#define RUN(t) do { printf("%-24s", #t); fflush(stdout); t(); puts("ok"); } while (0)
int main(void) {
    RUN(test_args);
    RUN(test_fifo_and_wrap);
    RUN(test_timeout);
    RUN(test_close);
    RUN(test_mpmc);
    RUN(test_mpmc_early_close);
    puts("ALL PASSED");
}
```

編譯與執行：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread bq.c bq_test.c -o bq_test
timeout 60 ./bq_test

gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=thread bq.c bq_test.c -o bq_tsan
timeout 120 setarch -R ./bq_tsan        # -R 的原因見 Ch 0

gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=address,undefined \
    bq.c bq_test.c -o bq_asan
timeout 60 ./bq_asan
```

參考解答在三種建置下的輸出相同：

```text
test_args               ok
test_fifo_and_wrap      ok
test_timeout            ok
test_close              ok
test_mpmc               ok
test_mpmc_early_close   ok
ALL PASSED
```

各測試涵蓋的情況：

| 輸入 | 預期輸出 | 說明 |
|---|---|---|
| `cap=3`，放二取二，重複 10 輪 | 先進先出 | 索引繞回 |
| 放入 `NULL` | `BQ_OK`，取回 `NULL` | `NULL` 是合法項目 |
| 空佇列 `pop`，`timeout_ms=0` | 立即 `BQ_TIMEOUT` | 不等待 |
| 空佇列 `pop`，`timeout_ms=100` | 至少 99 ms 後 `BQ_TIMEOUT` | 不可提早 |
| 滿佇列 `push`，`timeout_ms=100` | `BQ_TIMEOUT`，大小不變 | 逾時不留下項目 |
| 4 個消費者等在空佇列，`close` | 全部 `BQ_CLOSED` | 全部叫醒 |
| 4 個生產者等在滿佇列，`close` | 全部 `BQ_CLOSED`，原有項目可取完 | 關閉後清空 |
| 4 對 4，容量 1、8、1024 | 每個項目恰好取出一次 | 多生產者多消費者 |
| 傳輸途中 `close`，重複 20 次 | push 成功數 = pop 成功數 | 守恆 |
| `q` 為 `NULL`、`cap` 為 0 | `BQ_INVALID`、`NULL` | 非法輸入 |

> **順序測試檢查什麼？** 有多個消費者時，「全域先進先出」從外面觀察不到，因為取出之後誰先記錄並不一定。測試檢查的是較弱、但可觀察的性質：**同一個消費者看到同一個生產者的項目，序號必定遞增。**

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作</summary>

```c
// bq.c：參考解答
#define _GNU_SOURCE
#include "bq.h"
#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <time.h>

// 不變量（持有 m 且不在 critical section 中途時成立）：
//   I1: count <= cap
//   I2: buf[head], buf[head+1], ... 共 count 格（環狀）是依放入順序排列的項目
//   I3: closed 一旦為 1 就不會變回 0；closed 之後 count 只減不增
struct bq {
    pthread_mutex_t m;
    pthread_cond_t  not_full;                 // 等待條件：count < cap || closed
    pthread_cond_t  not_empty;                // 等待條件：count > 0  || closed
    void  **buf;
    size_t  cap, head, count;                 // cap 建立後不變；head、count 被 m 保護
    int     closed;                           // 被 m 保護
};

static struct timespec deadline_in(int ms) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    t.tv_sec  += ms / 1000;
    t.tv_nsec += (long)(ms % 1000) * 1000000;
    if (t.tv_nsec >= 1000000000) { t.tv_nsec -= 1000000000; t.tv_sec++; }
    return t;
}

// 呼叫前提：持有 m。回傳 0 表示被叫醒（條件要由呼叫者重查），ETIMEDOUT 表示時間到。
static int wait_on(pthread_cond_t *cv, pthread_mutex_t *m,
                   int timeout_ms, const struct timespec *dl) {
    if (timeout_ms == 0) return ETIMEDOUT;    // 不等：直接當作時間到
    if (timeout_ms < 0) return pthread_cond_wait(cv, m);
    return pthread_cond_timedwait(cv, m, dl);
}

bq_t *bq_create(size_t cap) {
    if (cap == 0) return NULL;
    bq_t *q = calloc(1, sizeof *q);
    if (!q) return NULL;
    q->buf = calloc(cap, sizeof *q->buf);     // calloc 會檢查 cap * size 溢位
    if (!q->buf) { free(q); return NULL; }
    q->cap = cap;

    pthread_condattr_t a;
    pthread_condattr_init(&a);
    pthread_condattr_setclock(&a, CLOCK_MONOTONIC);
    pthread_mutex_init(&q->m, NULL);
    pthread_cond_init(&q->not_full, &a);
    pthread_cond_init(&q->not_empty, &a);
    pthread_condattr_destroy(&a);
    return q;
}

void bq_destroy(bq_t *q) {
    if (!q) return;
    pthread_cond_destroy(&q->not_empty);
    pthread_cond_destroy(&q->not_full);
    pthread_mutex_destroy(&q->m);
    free(q->buf);
    free(q);
}

int bq_push(bq_t *q, void *item, int timeout_ms) {
    if (!q) return BQ_INVALID;
    struct timespec dl = {0, 0};
    if (timeout_ms > 0) dl = deadline_in(timeout_ms);   // 進迴圈前算一次

    int r = BQ_OK, e = 0;
    pthread_mutex_lock(&q->m);
    while (q->count == q->cap && !q->closed && e == 0)
        e = wait_on(&q->not_full, &q->m, timeout_ms, &dl);

    if (q->closed) {                          // 關閉優先於一切：不再收新項目
        r = BQ_CLOSED;
    } else if (q->count == q->cap) {          // 沒關、還是滿的：只可能是時間到
        r = BQ_TIMEOUT;
    } else {
        q->buf[(q->head + q->count) % q->cap] = item;
        q->count++;
        pthread_cond_signal(&q->not_empty);   // 多一個項目，最多一個消費者能前進
    }
    pthread_mutex_unlock(&q->m);
    return r;
}

int bq_pop(bq_t *q, void **item, int timeout_ms) {
    if (!q || !item) return BQ_INVALID;
    struct timespec dl = {0, 0};
    if (timeout_ms > 0) dl = deadline_in(timeout_ms);

    int r = BQ_OK, e = 0;
    pthread_mutex_lock(&q->m);
    while (q->count == 0 && !q->closed && e == 0)
        e = wait_on(&q->not_empty, &q->m, timeout_ms, &dl);

    if (q->count > 0) {                       // 有東西就給，就算已經關閉或剛好逾時
        *item = q->buf[q->head];
        q->head = (q->head + 1) % q->cap;
        q->count--;
        pthread_cond_signal(&q->not_full);
    } else {
        r = q->closed ? BQ_CLOSED : BQ_TIMEOUT;
    }
    pthread_mutex_unlock(&q->m);
    return r;
}

void bq_close(bq_t *q) {
    if (!q) return;
    pthread_mutex_lock(&q->m);
    q->closed = 1;
    pthread_cond_broadcast(&q->not_empty);    // 所有等待者的條件都成立了，全部叫醒
    pthread_cond_broadcast(&q->not_full);
    pthread_mutex_unlock(&q->m);
}

size_t bq_size(bq_t *q) {
    if (!q) return 0;
    pthread_mutex_lock(&q->m);
    size_t n = q->count;
    pthread_mutex_unlock(&q->m);
    return n;
}
```

**解答說明**

**等待條件。** 兩個 `while` 都有三個部分：條件不成立、沒有關閉、還沒逾時。任何一個改變就離開迴圈，然後在持鎖下重新判斷結果，不依賴是哪個原因讓它離開。

**優先順序不對稱，這是規格要求的。** `push` 先看 `closed`，因為關閉後不可以再收。`pop` 先看 `count`，因為關閉後仍要交完。把 `pop` 也寫成先看 `closed`，就會遺失項目。

**逾時與成功同時發生。** `wait_on` 回傳 `ETIMEDOUT` 時，若剛好有項目，`pop` 仍然回傳 `BQ_OK`。條件優先於計時器。

**`signal` 為什麼足夠？** 一次 `push` 多一個項目，最多一個消費者能前進，而且 `not_empty` 上只有消費者，叫到誰都可以。`close` 讓所有等待者的條件同時成立，所以用 `broadcast`。

**signal 會不會被即將逾時的人浪費掉？** 假設 signal 叫到的消費者剛好也逾時了。它醒來後先檢查 `count > 0`，會把項目領走，所以沒有浪費。如果寫成「逾時就直接返回」，這次 signal 就可能白費，讓另一個還在睡的消費者錯過項目。這是「以條件為準」的第二個理由。

**`bq_destroy` 的前提。** 函式無法自己確認沒有人在使用。正確的收工順序是：`bq_close`，`pthread_join` 所有使用者，最後 `bq_destroy`。

**`calloc(cap, size)`。** 用乘法自己算 `cap * sizeof(void *)`，極大的 `cap` 會溢位成很小的數字，配置成功卻寫超界。`calloc` 會檢查這件事。

</details>

## 測試你的測試

「ALL PASSED」只有在測試**有能力失敗**時才有意義。逐一把下面的錯誤植入你的 `bq.c`，看哪個測試抓得到。以下是對參考解答實際操作的結果，每種跑兩次以上，以 5 到 8 秒為時限：

| 植入的錯誤 | 結果 |
|---|---|
| 兩個 `while` 改成 `if` | `test_mpmc` 失敗：`FAIL producer:105: r == BQ_OK` |
| `bq_close` 用 `signal` 取代 `broadcast` | `test_close` 卡死 |
| `pop` 在關閉後直接回傳 `BQ_CLOSED`，不交完 | `test_close` 失敗：`bq_pop(q, &x, -1) == BQ_OK && x == P(1)` |
| `pop` 忘了 `signal(&not_full)` | `test_mpmc` 卡死 |
| 用 `CLOCK_REALTIME` 算 deadline | `test_timeout` 卡死 |
| `bq_close` 不拿鎖 | **全部通過**；TSan 回報 data race |

倒數第二個值得多想一下。cv 設定的是 `CLOCK_MONOTONIC`，它在 Linux 上從開機附近起算；`CLOCK_REALTIME` 則從 1970 年起算。拿後者的值當前者的 deadline，就是要等五十多年。

最後一個更重要：**測試全數通過，但程式是錯的。** 等待者檢查完 `closed`、還沒睡著時，`close` 剛好設定並 broadcast，這個等待者就會永遠睡下去，也就是 Ch 7 的 lost wakeup。測試在關閉前先等了 50 ms，讓大家都睡好了，所以碰不到這個時機。TSan 不需要剛好碰到，就能指出問題：

```text
WARNING: ThreadSanitizer: data race (pid=1011240)
  Write of size 4 at 0x7b2c000000a8 by main thread:
    #0 bq_close /home/ypp/mtlab/part1/mut_closenolock.c:114 (mct+0x25c2)
...（截短）
  Previous read of size 4 at 0x7b2c000000a8 by thread T4 (mutexes: write M2):
    #0 bq_pop /home/ypp/mtlab/part1/mut_closenolock.c:96 (mct+0x2437)
...（截短）
SUMMARY: ThreadSanitizer: data race /home/ypp/mtlab/part1/mut_closenolock.c:114 in bq_close
```

反過來，TSan 對「少一個 signal」「關閉後不交完」這類邏輯錯誤無能為力，得靠測試。兩者要一起用，再加上你自己的論證。

## 延伸挑戰（加分）

- **不變量檢查**：仿照 [Ch 12](./12-invariants.md) 加入 `check()`，在每次拿鎖後與放鎖前執行，並重跑所有測試。
- **批次取出**：`int bq_pop_many(q, void **items, int max, int timeout_ms)`，一次最多取 `max` 個，減少上鎖次數。想清楚：一次空出多個位置後，`signal` 還夠嗎？
- **強化測試**：設計一個測試，不靠 TSan 就能抓到「`close` 不拿鎖」。提示：讓 `pop` 與 `close` 同時起跑，重複很多回合。
- **換成 semaphore**：用 [Ch 8](./08-semaphore.md) 的方式重做，再嘗試加上關閉語意，體會為什麼這裡選 condvar。

## 自我檢核

- [ ] 能不看解答說出 `push` 與 `pop` 檢查 `closed` 的順序為什麼不同
- [ ] 能用不變量論證 `buf[(head + count) % cap]` 一定是空格
- [ ] 能說明為什麼 `push` 用 `signal` 足夠，而 `close` 必須用 `broadcast`
- [ ] 能舉出一個「測試抓得到、TSan 抓不到」與一個反過來的錯誤
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

你已經用 C 把鎖、等待、關閉與逾時全部手動處理過一遍，也體會到漏掉一個 unlock 有多容易。Part 2 會看 C++ 如何讓編譯器替你負責其中一部分。

→ [Ch 13 std::thread、jthread 與 RAII](./13-cpp-thread-jthread.md)
