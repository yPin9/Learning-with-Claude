# Ch 7 — Condition variable

> **目標**：能用 condition variable 讓一個執行緒安全地「睡到某件事發生」，並說得出為什麼 `wait` 要收一把鎖、為什麼外面一定是 `while`，以及 lost wakeup 是怎麼發生的。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。race 的結果每次不同，你的數字會不一樣。

## 為什麼需要這個？

[Ch 6](./06-mutex.md) 的 mutex 解決「不要同時進來」。但多執行緒程式還有另一種需求：**等別人做完某件事**。消費者要等佇列裡有東西，主執行緒要等初始化完成。

mutex 不會告訴你「條件成立了」，你只能自己去看。最直接的寫法是一直看，也就是 busy-wait（忙等）。下面三個函式等的是同一件事：`ready` 變成 1。

```c
static void wait_spin(void) {                       // 第一代：不停地問
    for (;;) {
        pthread_mutex_lock(&m);
        int r = ready;
        pthread_mutex_unlock(&m);
        if (r) return;
    }
}

static void wait_sleep(void) {                      // 第二代：每 10 ms 問一次
    for (;;) {
        pthread_mutex_lock(&m);
        int r = ready;
        pthread_mutex_unlock(&m);
        if (r) return;
        usleep(10 * 1000);
    }
}

static void wait_cond(void) {                       // 第三代：請對方叫醒我
    pthread_mutex_lock(&m);
    while (!ready) pthread_cond_wait(&cv, &m);
    pthread_mutex_unlock(&m);
}
```

另一個 thread 在 200 ms 後把 `ready` 設為 1。量兩件事：整個 process 用掉多少 CPU 時間，以及條件成立後隔多久才發現。各跑 5 次取中位數：

| 等法 | 用掉的 CPU 時間 | 發現的延遲 |
|---|---|---|
| `wait_spin`：不停地問 | 201 ms | 0.023 ms |
| `wait_sleep`：每 10 ms 問一次 | 2.5 ms | 2.4 ms |
| `wait_cond`：請對方叫醒我 | 0.28 ms | 0.072 ms |

（量測時機器上有其他工作在跑，只看數量級。）

- 不停地問，反應最快，代價是燒掉一整個核心，而且一直搶同一把鎖，拖慢真正要改 `ready` 的人。
- 睡一下再問，省了 CPU，但平均會晚半個週期才發現。睡短一點就更耗 CPU，睡長一點就更慢，兩邊沒辦法兼得。
- condition variable（條件變數，常縮寫 condvar 或 cv）兩個都好：睡著時不用 CPU，事情發生時由對方叫醒。

## 先建立直覺

想像一間診所。診間一次只進一個人（mutex）。你進去問「報告好了嗎？」，還沒好。你有三個選擇：

1. 站在診間裡等。報告要由別人送進來，但你佔著診間，沒人進得來，於是永遠等下去。
2. 出去，馬上再進來問，一直重複。這是 busy-wait。
3. **到候診區坐著睡，請護理師有消息時叫你。** 被叫醒後，你還是要重新排隊進診間，親自看一眼報告。

condvar 就是候診區。它**不記得任何事**，沒有「報告好了」的狀態，也不知道你在等什麼。狀態在診間裡，是一個由 mutex 保護的普通變數。

```text
   mutex 保護的世界                      condvar（候診區）
 ┌─────────────────────┐   wait      ┌──────────────────┐
 │  ready = 0          │ ──────────> │  T1 zzz   T2 zzz │
 │  （真正的狀態在這）  │ <────────── │  （只有睡著的人） │
 └─────────────────────┘ signal 後回來 └──────────────────┘
                          要重新拿鎖
```

所以使用 condvar 永遠是**三件一組**：一把 mutex、一個被它保護的條件（英文叫 predicate，例如 `ready != 0`）、一個 condvar。少任何一個都是錯的。

## 標準寫法

```c
// 等的人
pthread_mutex_lock(&m);
while (!ready)                    // 條件不成立就睡
    pthread_cond_wait(&cv, &m);
/* 這裡：持有 m，而且 ready 成立 */
pthread_mutex_unlock(&m);

// 改條件的人
pthread_mutex_lock(&m);
ready = 1;                        // 在鎖裡改
pthread_cond_signal(&cv);         // 叫醒一個
pthread_mutex_unlock(&m);
```

四個操作的語意：

| 函式 | 做什麼 |
|---|---|
| `pthread_cond_wait(cv, m)` | 呼叫時必須持有 `m`。放開 `m` 並睡著；醒來後**先重新拿到 `m`** 才返回 |
| `pthread_cond_signal(cv)` | 叫醒至少一個正在等的 thread；沒人在等就什麼都不發生，**也不會留下紀錄** |
| `pthread_cond_broadcast(cv)` | 叫醒目前所有在等的 thread |
| `pthread_cond_timedwait(cv, m, &t)` | 同 `wait`，但到了絕對時間 `t` 就返回 `ETIMEDOUT` |

接下來三節分別說明：為什麼 `wait` 要收 `m`、為什麼改條件一定要在鎖裡、為什麼是 `while`。

## 底層機制：為什麼「放鎖」與「睡」必須是一個動作

假設 condvar 的 `wait` 不收 mutex，你得自己寫：

```c
pthread_mutex_lock(&m);
while (!ready) {
    pthread_mutex_unlock(&m);     // (1) 不放鎖的話，別人改不了 ready
    sleep_on(&cv);                // (2) 假想的函式：睡到有人 signal
    pthread_mutex_lock(&m);
}
```

(1) 與 (2) 之間有一條縫：

```text
等的人                               改條件的人
──────────────────────────────────  ─────────────────────────
lock；看到 ready == 0
unlock
                                     lock；ready = 1
                                     signal（沒人在睡，什麼都沒發生）
                                     unlock
sleep_on ── 睡著，再也沒人叫 ──
```

這叫 **lost wakeup**（遺失的喚醒）：叫醒的動作發生在你睡著之前，而 condvar 不記得它。

`pthread_cond_wait` 把放鎖與開始等待合成一個不可分割的動作。POSIX 的說法是「對於其他 thread 取得這把 mutex、再碰這個 condvar 而言」是原子的。意思是：任何人只要是在你放鎖**之後**才拿到 `m`，他的 `signal` 就一定看得到你在等。

實作上的關鍵是順序。概念流程如下（細節在 [Ch 34](./34-glibc-mutex-condvar.md)）：

```text
pthread_cond_wait(cv, m):
  1. 在 cv 上登記「我是等待者」     ← 此時還握著 m
  2. unlock(m)
  3. 請 kernel 讓我睡；若登記後已經有人 signal，就不睡
  4. 醒來
  5. lock(m)                        ← 可能要跟別人搶，等一陣子
  6. return
```

先登記再放鎖，縫就補起來了：signal 如果發生在第 2 與第 3 步之間，第 3 步會發現而不睡。「檢查後才睡」這個動作由 kernel 的 futex 提供，在 [Ch 33](./33-futex.md) 說明。

## 把 lost wakeup 跑出來

`wait` 保證的範圍只到「**拿過 `m` 的人**」。如果改條件的人根本不拿鎖，縫又會打開。這是實務上最常見的寫法錯誤，下面這支程式把它放大來看：

```c
// c2_lost.c：把 lost wakeup 跑出來
#define _GNU_SOURCE
// 每一回合：waiter 等 ready 變成 1，setter 設 ready 並發 signal。
// 正確的程式不該有任何一回合等到逾時。
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <time.h>

#define ROUNDS 50000

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static atomic_int ready;                // 用 atomic：排除 data race，只留下時序問題
static pthread_barrier_t start, finish; // 讓兩邊每回合同時起跑（Ch 10 會教）

static void *setter(void *arg) {
    (void)arg;
    for (int i = 0; i < ROUNDS; i++) {
        pthread_barrier_wait(&start);
#ifdef FIXED
        pthread_mutex_lock(&m);
        ready = 1;
        pthread_mutex_unlock(&m);
#else
        ready = 1;                      // 錯：改條件時沒有拿 waiter 用的那把鎖
#endif
        pthread_cond_signal(&cv);
        pthread_barrier_wait(&finish);
    }
    return NULL;
}

int main(void) {
    pthread_t t;
    int lost = 0;
    pthread_barrier_init(&start, NULL, 2);
    pthread_barrier_init(&finish, NULL, 2);
    pthread_create(&t, NULL, setter, NULL);
    for (int i = 0; i < ROUNDS; i++) {
        ready = 0;
        pthread_barrier_wait(&start);
        struct timespec dl;
        clock_gettime(CLOCK_REALTIME, &dl);
        dl.tv_nsec += 50 * 1000 * 1000;             // 50 ms 還沒醒就當作丟了
        if (dl.tv_nsec >= 1000000000) { dl.tv_nsec -= 1000000000; dl.tv_sec++; }
        pthread_mutex_lock(&m);
        while (!ready)
            if (pthread_cond_timedwait(&cv, &m, &dl) == ETIMEDOUT) { lost++; break; }
        pthread_mutex_unlock(&m);
        pthread_barrier_wait(&finish);
    }
    pthread_join(t, NULL);
    printf("rounds=%d  lost wakeups=%d\n", ROUNDS, lost);
}
```

`ready` 刻意宣告成 atomic。atomic 變數的單次讀寫不會撕裂、也不構成 data race（[Ch 26](./26-atomics-cas.md) 細講），所以這裡剩下的純粹是**時序**問題。`pthread_barrier_wait` 會讓兩邊互相等到齊才一起往下走，用來提高碰撞機率，[Ch 10](./10-barrier-once-tls.md) 會教。

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread c2_lost.c -o c2_bad
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DFIXED c2_lost.c -o c2_ok
```

```text
$ ./c2_bad
rounds=50000  lost wakeups=38
$ ./c2_bad
rounds=50000  lost wakeups=43
$ ./c2_bad
rounds=50000  lost wakeups=66
$ ./c2_ok
rounds=50000  lost wakeups=0
```

大約每一千回合丟一次。若用的是沒有逾時的 `pthread_cond_wait`，每一次都是永久卡死。錯誤的交錯是這樣：

```text
waiter（持有 m）                      setter（沒有拿 m）
while (!ready)  → 讀到 0
                                      ready = 1
                                      signal → cv 上沒有人，消失
pthread_cond_timedwait → 睡著，等不到
```

加上鎖之後，setter 的 `ready = 1` 只能落在兩個位置：waiter 拿鎖之前（waiter 檢查時就看到 1，根本不睡），或 waiter 在 `wait` 裡放鎖之後（已登記，signal 叫得到它）。中間那條縫不存在了。

> **規則**：改條件時一定要持有等待者用的那把 mutex。就算條件是 atomic 變數、就算「只是寫一個 1」，也一樣。

`signal` 本身放在 unlock 之前或之後都正確，因為保護的重點是**改條件**。放在 unlock 之後有時能少一次「醒來立刻又卡在鎖上」；但要小心，unlock 之後等待者可能已經看到條件成立並把 cv 所在的物件釋放掉，此時再 signal 就是 use-after-free。沒有量到差異之前，放在鎖裡比較不容易出錯。

## 為什麼一定是 `while`

`wait` 返回只代表「你醒了」，**不代表條件成立**。有兩個獨立的理由。

**理由一：被別人搶先。** 從 signal 到你重新拿到鎖之間，任何人都可能先進去把東西拿走。

**理由二：假喚醒（spurious wakeup）。** POSIX 明文允許 `wait` 在沒有人 signal 的情況下返回。允許這件事，可以讓實作更有效率，而使用者反正因為理由一已經要重查了。

來看把 `while` 換成 `if` 會怎樣：

```c
// c3_if_while.c：wait 外面用 if 還是 while？
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>

#define ITEMS     200000
#define CONSUMERS 4

#ifdef USE_IF
#define WAIT_UNTIL_NOT if
#else
#define WAIT_UNTIL_NOT while
#endif

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int count, done;                 // 都被 m 保護
static long underflow, consumed;        // 都被 m 保護

static void *consumer(void *arg) {
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&m);
        WAIT_UNTIL_NOT (count == 0 && !done)
            pthread_cond_wait(&cv, &m);
        if (count == 0 && done) { pthread_mutex_unlock(&m); return NULL; }
        if (count <= 0) underflow++;    // 佇列是空的，我卻以為有東西
        else { count--; consumed++; }
        pthread_mutex_unlock(&m);
    }
}

int main(void) {
    pthread_t t[CONSUMERS];
    for (int i = 0; i < CONSUMERS; i++) pthread_create(&t[i], NULL, consumer, NULL);
    for (int i = 0; i < ITEMS; i++) {
        pthread_mutex_lock(&m);
        count++;
        pthread_cond_signal(&cv);
        pthread_mutex_unlock(&m);
    }
    pthread_mutex_lock(&m);
    done = 1;
    pthread_cond_broadcast(&cv);
    pthread_mutex_unlock(&m);
    for (int i = 0; i < CONSUMERS; i++) pthread_join(t[i], NULL);
    printf("consumed=%ld  woke up to an empty queue=%ld\n", consumed, underflow);
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DUSE_IF c3_if_while.c -o c3_if && ./c3_if
consumed=200000  woke up to an empty queue=10
$ ./c3_if
consumed=200000  woke up to an empty queue=51
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread c3_if_while.c -o c3_while && ./c3_while
consumed=200000  woke up to an empty queue=0
```

每一次「empty queue」在真實程式裡，都是從空佇列拿資料。過程如下：

```text
C1（睡在 wait 裡）        producer             C2（剛處理完上一筆）
                          lock; count=1
                          signal → 叫醒 C1
                          unlock
醒來，要重新拿鎖……                             lock ← 搶先拿到
                                               count==1，不用等
                                               count=0; unlock
終於拿到鎖，wait 返回
if 不重查 → 以為 count > 0 → 錯
```

C2 從頭到尾沒有睡過，它只是剛好路過。這就是為什麼「我只叫醒一個人，所以他一定拿得到」是錯的。

### 歷史：Hoare 與 Mesa

1974 年 Hoare 提出的 monitor（管程，把鎖、狀態、條件包在一起的結構）裡，signal 會**立刻**把鎖交給被叫醒的人，條件保證成立，用 `if` 就對。代價是每次 signal 都要馬上切換 thread。1980 年 Lampson 與 Redell 介紹的 Mesa 語言改成：signal 只是「提示」，被叫醒的人自己重新排隊拿鎖、自己重查。這樣 signal 很便宜，也容許廣播與逾時。pthreads、Java、C++ 都採用 Mesa 語意，所以都要寫 `while`。

## signal 還是 broadcast？

判斷依據是：**這次改變之後，最多有幾個等待者能前進？是不是任何一個等待者都可以？**

- 多了一個項目，而所有等待者都在等「有項目」：`signal`。
- 關閉、設定更新、階段切換，所有人的條件都成立了：`broadcast`。
- 同一個 cv 上的人在等**不同條件**：`signal` 會叫錯人。

第三種最容易中招。容量 1 的 buffer，生產者與消費者共用一個 cv：

```c
static void *producer(void *arg) {
    for (int i = 0; i < ITEMS; i++) {
        pthread_mutex_lock(&m);
        while (full) { pthread_cond_wait(NOT_FULL, &m); wasted += full; }
        full = 1;
        WAKE(NOT_EMPTY);
        pthread_mutex_unlock(&m);
    }
    return arg;
}

static void *consumer(void *arg) {
    for (int i = 0; i < ITEMS; i++) {
        pthread_mutex_lock(&m);
        while (!full) { pthread_cond_wait(NOT_EMPTY, &m); wasted += !full; }
        full = 0;
        WAKE(NOT_FULL);
        pthread_mutex_unlock(&m);
    }
    return arg;
}
```

`NOT_FULL`、`NOT_EMPTY`、`WAKE` 是巨集，切換三種版本，各 3 個生產者、3 個消費者，共 60000 個項目：

| 版本 | 結果 | 白白醒來的次數 |
|---|---|---|
| 共用一個 cv + `signal` | 卡死（`timeout 3` 回傳 124，三次都是） | 不適用 |
| 共用一個 cv + `broadcast` | 正確 | 16812 |
| 兩個 cv（`not_full`、`not_empty`）+ `signal` | 正確 | 2800 |

第一種卡死的過程：生產者 P1 放入一個項目後 signal，叫到的卻是另一個生產者 P2。P2 發現還是滿的，回去睡。唯一的一次叫醒就這樣用掉了，消費者沒人叫，之後全部的人都睡著。

共用一個 cv 改用 `broadcast` 是對的，但每次都把所有人叫起來搶一把鎖，多數人看一眼又回去睡。這個現象叫 **thundering herd**（驚群）。較好的做法是**一個條件一個 cv**，這也是[練習 A](./practice-a-bounded-buffer.md) 的結構。

不確定時的優先順序：先用 `broadcast` 確保正確，量到問題再論證能不能縮成 `signal`。多餘的喚醒只是慢，少掉的喚醒會卡死。

## 逾時：絕對時間與 monotonic clock

`pthread_cond_timedwait` 收的是**絕對時間**（deadline），不是「等幾毫秒」。原因就是上面的 `while`：醒來重查後可能要再等，若參數是相對時間，每次重等都重新計時，有人一直亂叫你就永遠不會逾時。

第二個問題是用哪個時鐘。預設是 `CLOCK_REALTIME`，也就是牆上的時鐘，會被 NTP 或管理者往前後調。調整的瞬間，你的逾時可能提早或延後很久。量「經過多久」要用只會往前走的 `CLOCK_MONOTONIC`：

```c
static struct timespec deadline_after_ms(long ms) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);          // 要和 condattr 設的時鐘一致
    t.tv_sec += ms / 1000;
    t.tv_nsec += (ms % 1000) * 1000000;
    if (t.tv_nsec >= 1000000000) { t.tv_nsec -= 1000000000; t.tv_sec++; }
    return t;
}

// 回傳 0 表示條件成立，ETIMEDOUT 表示時間到了條件仍不成立
static int wait_ready(long ms) {
    struct timespec dl = deadline_after_ms(ms);  // 迴圈外算一次
    int e = 0;
    pthread_mutex_lock(&m);
    while (!ready && e == 0)
        e = pthread_cond_timedwait(&cv, &m, &dl);
    if (ready) e = 0;                            // 逾時與條件成立同時發生時，以條件為準
    pthread_mutex_unlock(&m);
    return e;
}

static void *noise(void *arg) {                  // 每 20 ms 亂發一次 signal，條件沒變
    for (int i = 0; i < 20; i++) {
        struct timespec ts = {0, 20 * 1000 * 1000};
        nanosleep(&ts, NULL);
        pthread_cond_signal(&cv);
    }
    return arg;
}
```

condvar 要在初始化時指定時鐘，所以不能用 `PTHREAD_COND_INITIALIZER`：

```c
    pthread_condattr_t a;
    pthread_condattr_init(&a);
    pthread_condattr_setclock(&a, CLOCK_MONOTONIC);
    pthread_cond_init(&cv, &a);
    pthread_condattr_destroy(&a);
```

`noise` 每 20 ms 亂發一次 signal，`ready` 始終是 0。結果仍然準時：

```text
$ ./c5_timed
result: Connection timed out, waited 100.1 ms
```

逾時後還有一個細節：`ETIMEDOUT` 返回時，條件可能**剛好**也成立了。以條件為準，不要以回傳值為準，否則會把已經到手的東西當成失敗。

> **時鐘不一致的後果**：cv 設成 `CLOCK_MONOTONIC`，deadline 卻用 `CLOCK_REALTIME` 算。前者從開機起算，後者從 1970 年起算，差了五十多年，等於永遠不會逾時。[練習 A](./practice-a-bounded-buffer.md) 有實際跑出來的例子。glibc 2.30 起另有 `pthread_cond_clockwait`，可以在呼叫時直接指定時鐘，POSIX.1-2024 也收錄了它。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 不停地問（spin） | 反應最快 | 燒滿一個核心 | 確定只等極短時間，見 [Ch 31](./31-spinlock.md) |
| `sleep` 輪詢 | 不用對方配合 | 延遲與耗電二選一 | 對方無法通知你（例如等檔案出現） |
| condvar | 不耗 CPU、條件可以任意複雜 | 要配 mutex 與 `while`，容易寫錯 | 等一個由共享狀態決定的條件 |
| semaphore（[Ch 8](./08-semaphore.md)） | 會記住 post，不怕先叫後等 | 只能表達「還剩幾個」 | 資源計數、限流 |
| `pthread_join` | 不用任何額外狀態 | 只能等 thread 結束 | 等 worker 收工 |

## 踩雷集錦

1. **「signal 之後條件就成立」**：signal 只是提示。條件要由醒來的人在持鎖時重查，所以是 `while` 不是 `if`。
2. **「條件是 atomic，改的時候不用拿鎖」**：會 lost wakeup，上面實際跑出來了。atomic 解決 data race，不解決「檢查與睡著之間」的時序。
3. **「先 signal，等一下別人 wait 時會收到」**：condvar 沒有記憶。要記住就得靠被保護的變數。
4. **「signal 比 broadcast 快，一律用 signal」**：不同條件共用一個 cv 時會叫錯人而卡死。
5. **「timedwait 的時間填 100 ms」**：它要的是絕對時間。填 `{0, 100000000}` 代表 1970 年 1 月 1 日的 0.1 秒，會立刻返回 `ETIMEDOUT`。
6. **「同一個 cv 可以搭不同的 mutex」**：同時在等的人必須用同一把 mutex，否則是 undefined behavior。

## 進階：再往深一層

**函式庫本身也會有 lost wakeup。** 2020 年回報的 glibc bug 25847，是 `pthread_cond_signal` 在罕見的交錯下叫不醒任何人。它列在 glibc 2.41（2025 年 1 月）的已修正清單。Ubuntu 則較早在自己的套件中加入緩解（20.04 的更新紀錄寫著 LP: #1899800）。22.04 的情況要看手上的二進位檔，[Ch 34](./34-glibc-mutex-condvar.md) 有完整案例與檢查方法。你寫的程式幾乎不會遇到，但它說明了兩件事：condvar 的實作相當困難，以及「跑很久都沒事」不等於正確。

**取消點。** `pthread_cond_wait` 是 cancellation point（`pthread_cancel` 會在這裡生效）。thread 在 `wait` 中被取消時，會先重新拿到 mutex 才執行清理函式，沒有用 `pthread_cleanup_push` 解鎖的話，那把鎖就永遠鎖著。較好的做法是用一個 `done` 旗標加 broadcast 請對方自己結束，[Ch 15](./15-cv-stop-token.md) 有 C++ 的版本。

**面試常問**：「condvar 為什麼要搭 mutex？」完整答案有兩層：條件是共享狀態，讀寫它需要互斥；放鎖與睡著必須原子化，否則會 lost wakeup。只答第一層不夠。

## 動手練習

1. 把 `c2_lost.c` 的 `pthread_cond_timedwait` 換成 `pthread_cond_wait`，用 `timeout 10 ./c2_bad` 執行，確認它會卡死。
2. 把 `c3_if_while.c` 的 `CONSUMERS` 改成 1，再跑 `USE_IF` 版。先預測結果，再說明為什麼還是不該寫 `if`。
3. 用 mutex + condvar 寫一個 `countdown_t`：`init(n)`、`done()`、`wait()`。`wait()` 要等到 `done()` 被呼叫 n 次。`done()` 裡該用 signal 還是 broadcast？

## 本章重點整理

- condvar 是等候區，沒有記憶；真正的狀態是由 mutex 保護的條件。
- `wait` 把「放鎖」與「開始等」合成一個原子動作，醒來會先拿回鎖。
- 改條件一定要持有同一把 mutex，否則會 lost wakeup。
- `wait` 一律包在 `while` 裡，因為可能被搶先，也可能假喚醒。
- 逾時用絕對時間與 `CLOCK_MONOTONIC`，返回後以條件為準。

## 自我檢核

- [ ] 不看筆記，畫出 lost wakeup 的交錯圖，並指出加鎖後哪一步不可能發生
- [ ] 有人說「我們只有一個消費者，用 `if` 沒關係」，你會怎麼回應？
- [ ] 能說出 signal 會導致卡死的一個具體情境，以及兩種修法
- [ ] 能解釋為什麼 `timedwait` 要設計成絕對時間

## 延伸閱讀

### 論文

- **[Monitors: An Operating System Structuring Concept](https://pages.cs.wisc.edu/~remzi/Classes/736/Spring2000/Papers/hoare-monitors.pdf)** — C. A. R. Hoare，CACM 17(10)（1974）
  - **核心貢獻**：把共享資料、操作與條件等待包成一個結構，並給出證明規則
  - **讀哪裡**：前三節與 bounded buffer 的例子
  - **和本章的關聯**：這裡的 signal 會立刻交出鎖，對照後就知道 `while` 從何而來
- **[Experience with Processes and Monitors in Mesa](https://research.cs.wisc.edu/areas/os/Qual/papers/mesa.pdf)** — Butler Lampson、David Redell，CACM 23(2)（1980）
  - **核心貢獻**：在真實系統中使用 monitor 的經驗，把 signal 改成提示性的 notify
  - **讀哪裡**：談 condition variable 與 notify 語意的段落
  - **和本章的關聯**：今天所有主流 condvar 的語意源頭；文中也提到 [Ch 11](./11-deadlock-liveness.md) 的優先權反轉

### 官方文件

- **[pthread_cond_wait（POSIX.1-2024）](https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_cond_wait.html)**
  - **讀哪裡**：DESCRIPTION 談 predicate 與 spurious wakeup 的段落，以及 RATIONALE
  - **注意**：前提知識是本章的標準寫法；談取消的段落可以先跳過

### 書籍

- **[《Operating Systems: Three Easy Pieces》Condition Variables 章](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-cv.pdf)** — Remzi 與 Andrea Arpaci-Dusseau
  - **讀哪裡**：整章，重點是 producer/consumer 從錯到對的三個版本
  - **為什麼值得讀**：用逐步的執行軌跡表說明 `if` 與單一 cv 為何會錯，和本章的兩個實驗互相印證

condvar 不記得叫過誰。下一章的 semaphore 剛好相反，它的本體就是一個會記住的計數器。

→ [Ch 8 Semaphore](./08-semaphore.md)
