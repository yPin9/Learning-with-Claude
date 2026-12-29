# Ch 33 — Futex

> **目標**：能自己包出 `futex_wait` / `futex_wake`，說得出 `WAIT` 為什麼一定要帶期望值，並看懂 `strace` 裡的 futex 呼叫在做什麼。

> **環境**：WSL2 Ubuntu 22.04、kernel 6.18、gcc 11.4、glibc 2.35，x86-64。futex 是 Linux 專屬介面；Windows 的 `WaitOnAddress`、macOS 的 `os_sync_wait_on_address` 是類似的東西，但語意不完全相同。

## 為什麼需要這個？

[Ch 31](./31-spinlock.md) 和 [Ch 32](./32-ticket-mcs-lock.md) 的鎖都有同一個弱點：等待時占著 CPU。要讓等待者真的去睡，必須請 kernel 幫忙，因為只有 kernel 能把 thread 移出排程。

早期的做法是把整個鎖放在 kernel 裡，例如 System V semaphore。每次上鎖、解鎖都是一次 system call，就算根本沒人跟你搶。system call 要切換權限、保存狀態，比一個 atomic 指令貴得多，而大多數上鎖其實沒有競爭。

futex（fast userspace mutex）在 Linux 2.6 進入主線，它把工作切成兩半：

- **狀態放在 user space**：一個 32 位元整數，用 atomic 指令修改。沒有競爭時完全不進 kernel。
- **排隊放在 kernel**：只有需要睡、或需要叫醒別人時才呼叫 `futex()`。

所以 futex 不是鎖，它是「在某個位址上睡覺與叫醒」的服務。鎖、condvar、semaphore 都是你用它拼出來的。

## 先建立直覺

想像一間沒有號碼牌的診所，門口有一塊白板（32 位元整數），候診室有一位管理員（kernel）。

- 白板上的字代表什麼，管理員完全不懂，那是病人和醫師之間的約定。
- 病人看到白板寫「看診中」，去跟管理員說：「如果白板**現在還是**寫『看診中』，就讓我去睡。」管理員親自看一眼白板，一樣才讓他睡。
- 醫師看完一位，先改白板，再跟管理員說：「叫醒一個在等這塊白板的人。」

```text
user space                        kernel
┌──────────────┐                 ┌──────────────────────────┐
│ uint32_t w=2 │  WAIT(&w, 2) ─→ │ w 還是 2 嗎？是 → 排隊、睡 │
│ （你定義意義）│                 │            否 → EAGAIN    │
│              │  WAKE(&w, 1) ─→ │ 叫醒最多 1 個在等 &w 的    │
└──────────────┘                 └──────────────────────────┘
```

關鍵在「管理員親自看一眼」。少了它，病人在走去候診室的路上，醫師剛好改了白板並喊人，那一聲就沒人聽到。

> 這正是 [Ch 7 — Condition variable](./07-condition-variable.md) 的 lost wakeup（遺失喚醒）。還不熟的話先回看那一章。

## syscall 介面與自己的 wrapper

glibc 沒有提供 `futex()` 函式，要用 `syscall()` 呼叫。它的六個參數會隨操作改變意義，是出名難用的介面，所以第一步是包起來：

```c
// futex.h — 本章共用的薄 wrapper
#ifndef MY_FUTEX_H
#define MY_FUTEX_H
#include <errno.h>
#include <linux/futex.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

// 若 *addr == expected 就睡。rel 是相對時間（NULL 表示一直等）。
// 回傳 0、EAGAIN、EINTR 或 ETIMEDOUT；0 也可能是假喚醒，呼叫者必須重新檢查條件。
static inline int futex_wait(_Atomic uint32_t *addr, uint32_t expected,
                             const struct timespec *rel) {
    if (syscall(SYS_futex, addr, FUTEX_WAIT_PRIVATE, expected, rel, NULL, 0) == 0)
        return 0;
    if (errno == EAGAIN || errno == EINTR || errno == ETIMEDOUT) return errno;
    perror("futex_wait"); abort();          // EINVAL、EFAULT 之類是程式寫錯
}

// 最多叫醒 n 個，回傳實際叫醒的數量
static inline int futex_wake(_Atomic uint32_t *addr, int n) {
    long r = syscall(SYS_futex, addr, FUTEX_WAKE_PRIVATE, n, NULL, NULL, 0);
    if (r < 0) { perror("futex_wake"); abort(); }
    return (int)r;
}
#endif
```

幾個決策：

- **`_Atomic uint32_t`**：futex word 固定 32 位元、必須 4-byte 對齊，64 位元平台也一樣。
- **EAGAIN、EINTR、ETIMEDOUT 是正常結果**，不是錯誤。EAGAIN 表示值已經變了；EINTR 表示被 signal 打斷。兩者都該回頭重新檢查條件。
- **其他錯誤直接 abort**：`EINVAL`（沒對齊）、`EFAULT`（位址無效）代表程式寫錯，悄悄忽略只會變成難查的 hang。

拿它做一個一次性的事件通知：

```c
#define _GNU_SOURCE
#include "futex.h"
#include <pthread.h>

static _Atomic uint32_t ready;              // 0：還沒好，1：好了
static int data;                            // 由 ready 發布

static void *waiter(void *arg) {
    (void)arg;
    while (atomic_load_explicit(&ready, memory_order_acquire) == 0) {
        int r = futex_wait(&ready, 0, NULL);
        printf("waiter：futex_wait 回傳 %d\n", r);
    }
    printf("waiter：data = %d\n", data);
    return NULL;
}
int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, waiter, NULL);
    usleep(100 * 1000);                     // 只是讓示範中的 waiter 先睡著，正確性不靠它
    data = 42;
    atomic_store_explicit(&ready, 1, memory_order_release);
    printf("main：叫醒 %d 個\n", futex_wake(&ready, 1));
    pthread_join(t, NULL);
}
```

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread event.c -o event && ./event
```

```text
main：叫醒 1 個
waiter：futex_wait 回傳 0
waiter：data = 42
```

`data` 是普通變數，靠 `ready` 的 release/acquire 發布（[Ch 28](./28-memory-orders.md)）。**記憶體順序的責任在 atomic 操作上，不要期待 futex 呼叫替你建立 happens-before。** 刪掉 `usleep` 程式一樣正確：waiter 可能在睡之前就看到 1，或是 `futex_wait` 直接回 EAGAIN。

## 為什麼 WAIT 要比對 expected value？

「檢查值」和「睡著」之間有空窗。下面把空窗放大到 100 ms，並讓 waker 剛好在中間行動。錯誤版本的失誤很常見：**進 kernel 前又讀了一次值，把新值當成期望值**。

```c
#define _GNU_SOURCE
#include "futex.h"
#include <pthread.h>
#include <string.h>

static _Atomic uint32_t ready;

static void *waiter(void *arg) {
    int reread = *(int *)arg;               // 1：錯誤版本，把「現在的值」當成期望值
    uint32_t seen = atomic_load(&ready);    // 看到 0，決定要睡
    usleep(100 * 1000);                     // 把空窗放大：waker 就在這裡插進來
    if (reread) seen = atomic_load(&ready);
    struct timespec limit = { .tv_sec = 1 };
    int r = futex_wait(&ready, seen, &limit);
    printf("%s：expected=%u，回傳 %s\n", reread ? "錯誤版本" : "正確版本",
           seen, r ? strerrorname_np(r) : "0");
    return NULL;
}
int main(void) {
    for (int reread = 0; reread < 2; reread++) {
        atomic_store(&ready, 0);
        pthread_t t;
        pthread_create(&t, NULL, waiter, &reread);
        usleep(50 * 1000);
        atomic_store(&ready, 1);
        printf("waker：叫醒 %d 個\n", futex_wake(&ready, 1));
        pthread_join(t, NULL);
    }
}
```

```text
waker：叫醒 0 個
正確版本：expected=0，回傳 EAGAIN
waker：叫醒 0 個
錯誤版本：expected=1，回傳 ETIMEDOUT
```

兩次 waker 都撲空（叫醒 0 個），因為那時 waiter 還沒睡。

- 正確版本把「我做決定時看到的值」交給 kernel。kernel 發現現在是 1、不是 0，拒絕讓它睡。
- 錯誤版本把 1 交出去。kernel 比對相符，讓它睡，而喚醒早就發生過了。沒有那個 1 秒的期限，它會永遠睡下去。

規則：**expected 必須是你據以決定「該睡」的那個值**，不是最新的值。

### kernel 怎麼讓「比對」和「排隊」不可分割

```text
      waiter                                waker
  futex(WAIT, &w, 0)                    w = 1            （user space，atomic）
    依位址算出 hash bucket               futex(WAKE, &w, 1)
    鎖住 bucket                            依位址算出同一個 bucket
    再讀一次 w                             沒有任何等待者？直接返回
      不等於 0 → 解鎖，回 EAGAIN           鎖住 bucket
      等於 0   → 把自己排進 bucket          找出在等 &w 的人，移出佇列、叫醒
    解鎖 bucket，睡                        解鎖 bucket
```

bucket 是 kernel 裡的一個 hash 表格子，裡面有一條等待佇列和一把 spinlock。因為比對和排隊都在 bucket 鎖裡面，waker 只有兩種可能：

1. 改值發生在 waiter 比對之前：waiter 讀到新值，不睡。
2. 改值發生在 waiter 比對之後：waiter 已經（或即將）在佇列裡，waker 拿到 bucket 鎖後一定找得到。

圖中「沒有任何等待者就直接返回」是一個不上鎖的捷徑，它自己也有 store buffer 問題（[Ch 25](./25-store-buffer-reordering.md)）：waiter 是「等待者數加一，再讀 w」，waker 是「寫 w，再讀等待者數」。kernel 在兩邊各放一個 full barrier，保證不會兩邊都讀到舊值。`kernel/futex/waitwake.c` 開頭的長註解把這件事畫得很清楚。請記住這個形狀，[Final Project](./final-project-work-stealing-scheduler.md) 的休眠協定會在 user space 再用一次。

### 回傳 0 不代表條件成立

man page 明說，呼叫者應該保守地假設回傳 0 可能是假喚醒。原因之一是位址會被重複使用：某個 mutex 解鎖後記憶體被釋放，另一個 futex 剛好配置在同一位址，遲到的 `WAKE` 就會叫到不相干的人。所以 `futex_wait` 永遠放在迴圈裡。

## 用 strace 觀察

`strace -f` 會跟著所有 thread，`-e trace=futex` 只留 futex：

```bash
strace -f -e trace=futex ./event
```

```text
[pid 1383580] futex(0x5c7bba606018, FUTEX_WAIT_PRIVATE, 0, NULL <unfinished ...>
[pid 1383579] futex(0x5c7bba606018, FUTEX_WAKE_PRIVATE, 1) = 1
[pid 1383580] <... futex resumed>)      = 0
[pid 1383580] futex(0x79c77241ca70, FUTEX_WAIT_PRIVATE, 2, NULL <unfinished ...>
[pid 1383579] futex(0x79c77241ca70, FUTEX_WAKE_PRIVATE, 1) = 1
[pid 1383580] <... futex resumed>)      = 0
[pid 1383579] futex(0x79c7721ff910, FUTEX_WAIT_BITSET|FUTEX_CLOCK_REALTIME, 1383580, NULL, FUTEX_BITSET_MATCH_ANY <unfinished ...>
```

（截短，pid 與位址每次不同。）前三行是我們的程式。後面有兩個意外的收穫：

- 第 4–6 行位址不同、期望值是 `2`：那是 `printf` 內部保護 stdout 的鎖。為什麼是 2，[Ch 34](./34-glibc-mutex-condvar.md) 會解釋。
- 最後一行的期望值 `1383580` 正是 waiter 的 tid：`pthread_join` 也是用 futex 等的。thread 結束時 kernel 會把那個位址清成 0 並叫醒等待者。

再看 futex 名字裡的「fast」。下面的程式讓每個 thread 對同一把 `pthread_mutex_t` 上鎖、加一、解鎖一百萬次；不帶參數是 1 個 thread，帶參數是 4 個：

```c
#include <pthread.h>
#include <stdio.h>
#include <string.h>
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static long n;
static void *work(void *arg) {
    (void)arg;
    for (int i = 0; i < 1000000; i++) { pthread_mutex_lock(&m); n++; pthread_mutex_unlock(&m); }
    return NULL;
}
int main(int argc, char **argv) {
    (void)argv;
    int threads = argc > 1 ? 4 : 1;
    pthread_t t[4];
    for (int i = 0; i < threads; i++) pthread_create(&t[i], NULL, work, NULL);
    for (int i = 0; i < threads; i++) pthread_join(t[i], NULL);
    printf("n = %ld\n", n);
}
```

```bash
strace -f -c -e trace=futex ./uncontended      # 1 個 thread
strace -f -c -e trace=futex ./uncontended x    # 4 個 thread
```

| 執行緒數 | 上鎖次數 | futex 呼叫次數 | 其中回傳錯誤（多為 EAGAIN） |
|---|---|---|---|
| 1 | 1,000,000 | 1 | 0 |
| 4 | 4,000,000 | 177 | 54 |

單一 thread 的那一次還是 `pthread_join` 用的，一百萬次上鎖**一次都沒有進 kernel**。4 個 thread 的數字變動很大，而且 `strace` 會大幅拖慢 system call、改變競爭型態，只能當作「量級」來看。

## Private flag

futex 預設可以跨 process 使用：兩個 process 把同一塊共享記憶體映射到不同虛擬位址，也能互相叫醒。代價是 kernel 必須先把虛擬位址換算成底層的頁或檔案，才能當作比對用的 key。

`FUTEX_PRIVATE_FLAG`（2.6.22 起）是承諾「只在同一個 process 內使用」，key 就能直接用虛擬位址。`FUTEX_WAIT_PRIVATE` 就是 `FUTEX_WAIT | FUTEX_PRIVATE_FLAG`。

量一次「沒有人在等的 `FUTEX_WAKE`」的成本，各 20 萬次、重複 5 輪：

```text
沒人在等的 FUTEX_WAKE：private 882 ns，shared 1068 ns
沒人在等的 FUTEX_WAKE：private 869 ns，shared 1098 ns
沒人在等的 FUTEX_WAKE：private 926 ns，shared 1154 ns
沒人在等的 FUTEX_WAKE：private 958 ns，shared 1142 ns
沒人在等的 FUTEX_WAKE：private 880 ns，shared 1065 ns
```

中位數是 882 對 1098 ns，shared 約貴兩成。兩者絕對值都偏高，可能和 WSL2 的虛擬化與當時的背景負載有關；裸機上的 syscall 通常快得多，請自己量。重點是順序：一個無競爭的 atomic 指令是幾奈秒，少一次 syscall 的價值遠大於挑選 flag。

規則有兩條：同一個 process 內一律加；`WAIT` 和 `WAKE` 必須一致。一邊加、一邊沒加，key 不同，永遠叫不到人，也不會有錯誤訊息。

## Timeout：相對還是絕對？

各操作並不一致，這是 futex 介面最容易出錯的地方：

| 操作 | timeout 的意義 | 預設時鐘 |
|---|---|---|
| `FUTEX_WAIT` | **相對**時間 | `CLOCK_MONOTONIC` |
| `FUTEX_WAIT_BITSET` | **絕對**時間 | `CLOCK_MONOTONIC` |
| `FUTEX_LOCK_PI` | **絕對**時間 | `CLOCK_REALTIME` |
| `futex_waitv` | **絕對**時間 | 由參數指定 |

相對時間放在迴圈裡會出問題：等 100 ms，第 90 ms 發生假喚醒，重來又是 100 ms，總時間沒有上限。絕對時間（「等到幾點幾分」）重試時不必重算，所以 [Ch 7](./07-condition-variable.md) 的 `pthread_cond_timedwait` 收的也是絕對時間。

想要絕對時間又不需要 bitset 功能，慣用寫法是用 `FUTEX_WAIT_BITSET` 並把 bitset 設成 `FUTEX_BITSET_MATCH_ANY`（全部位元為 1，任何 `WAKE` 都能叫到）。glibc 就是這樣做，上面 strace 的最後一行即是；[練習 D](./practice-d-futex-mutex-condvar.md) 也會用到。

## futex2 與 futex_waitv

老的 `futex()` 是把十多種操作塞進一個 syscall。新功能改以獨立的 syscall 提供，習慣上合稱 futex2。下表以 kernel 各版本的 `syscall_64.tbl` 與 `include/uapi/linux/futex.h` 核對過：

| 版本 | 新增 | x86-64 編號 |
|---|---|---|
| 5.16 | `futex_waitv`：同時等多個 futex | 449 |
| 6.7 | `futex_wake`、`futex_wait`、`futex_requeue` | 454–456 |
| 6.16 | `FUTEX2_MPOL` 旗標，以及 `prctl(PR_FUTEX_HASH)` | — |

`futex_waitv` 解決的是「等 A 或 B 任何一個」，這是遊戲相容層 Wine/Proton 模擬 Windows `WaitForMultipleObjects` 時的需求。

```c
#define _GNU_SOURCE
#include "futex.h"
#include <pthread.h>

// Ubuntu 22.04 的 linux/futex.h 還沒有這些定義，照 uapi 標頭補上
#ifndef SYS_futex_waitv
#define SYS_futex_waitv 449                 // x86-64，Linux 5.16 起
#endif
#ifndef FUTEX_32
#define FUTEX_32 2
struct futex_waitv { uint64_t val, uaddr; uint32_t flags, __reserved; };
#endif

static _Atomic uint32_t a, b;

static void *waker(void *arg) {
    (void)arg;
    usleep(100 * 1000);
    atomic_store(&b, 1);
    futex_wake(&b, 1);
    return NULL;
}
int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, waker, NULL);
    struct futex_waitv w[2] = {
        { .val = 0, .uaddr = (uintptr_t)&a, .flags = FUTEX_32 | FUTEX_PRIVATE_FLAG },
        { .val = 0, .uaddr = (uintptr_t)&b, .flags = FUTEX_32 | FUTEX_PRIVATE_FLAG },
    };
    struct timespec dl;                     // 注意：這裡是絕對時間
    clock_gettime(CLOCK_MONOTONIC, &dl);
    dl.tv_sec += 2;
    long i = syscall(SYS_futex_waitv, w, 2, 0, &dl, CLOCK_MONOTONIC);
    if (i < 0) perror("futex_waitv");
    else printf("第 %ld 個 futex 叫醒了我（a=%u b=%u）\n", i, atomic_load(&a), atomic_load(&b));
    pthread_join(t, NULL);
}
```

```text
第 1 個 futex 叫醒了我（a=0 b=1）
```

回傳值是被叫醒的那一個的索引（從 0 起算）。一次最多 128 個。`futex.h` 裡已經定義了 8、16、64 位元的大小旗標，但 6.18 版的文件仍寫明目前只支援 32 位元。

正式程式要考慮舊 kernel：`futex_waitv` 回 `ENOSYS` 時得有備案。需要同時等多種事件（socket、timer、另一個 thread）時，`eventfd` 加 `epoll` 通常更合適。

## 兩個特殊品種：robust 與 PI

### Robust futex：持鎖者死了怎麼辦

thread 拿著鎖結束（或 process 被 `kill -9`），鎖永遠停在「鎖住」。共享記憶體裡的鎖尤其怕這件事，因為其他 process 還活著。

robust futex 的做法是：每個 thread 在 user space 維護一條「我手上有哪些鎖」的鏈結串列，並用 `set_robust_list` 告訴 kernel 串列在哪。thread 結束時 kernel 走訪這條串列，把每把鎖標上 `FUTEX_OWNER_DIED` 並叫醒一個等待者。

```c
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

static pthread_mutex_t m;
static void *dies(void *arg) { (void)arg; pthread_mutex_lock(&m); return NULL; }  // 沒 unlock 就結束

int main(void) {
    pthread_mutexattr_t at;
    pthread_mutexattr_init(&at);
    pthread_mutexattr_setrobust(&at, PTHREAD_MUTEX_ROBUST);
    pthread_mutex_init(&m, &at);
    pthread_t t;
    pthread_create(&t, NULL, dies, NULL);
    pthread_join(t, NULL);
    int r = pthread_mutex_lock(&m);
    printf("lock 回傳 %s\n", r ? strerrorname_np(r) : "0");
    if (r == EOWNERDEAD) {                  // 我拿到鎖了，但資料可能改到一半
        /* 在這裡檢查並修復被保護的資料 */
        pthread_mutex_consistent(&m);
    }
    pthread_mutex_unlock(&m);
    printf("再次 lock 回傳 %d\n", pthread_mutex_lock(&m));
    pthread_mutex_unlock(&m);
}
```

```text
lock 回傳 EOWNERDEAD
再次 lock 回傳 0
```

`EOWNERDEAD` 的意思是「你拿到鎖了，但前任死在裡面」。你必須檢查資料，修好後呼叫 `pthread_mutex_consistent`；沒呼叫就解鎖，這把鎖會永久失效，之後都回 `ENOTRECOVERABLE`。robust 只救得了鎖，救不了改到一半的資料。

### PI futex：優先權繼承

[Ch 11](./11-deadlock-liveness.md) 講過 priority inversion：低優先權 thread 持有鎖、被中優先權 thread 搶走 CPU，害高優先權 thread 一直等。priority inheritance（PI）的解法是讓持鎖者暫時繼承等待者的優先權。

要做到這點，kernel 必須知道**誰**持有鎖。所以 PI futex 的值不再由你定義，而是 kernel 規定的格式：0 表示沒鎖，否則是持有者的 tid，最高位元 `FUTEX_WAITERS` 表示有人在等。沒有競爭時仍然只用一次 CAS（0 → tid）。

對一把 `PTHREAD_PRIO_INHERIT` 的 mutex 製造一次競爭，`strace` 看到的是另一組操作：

```text
[pid 1383593] futex(0x5ac548aff040, FUTEX_LOCK_PI_PRIVATE, NULL <unfinished ...>
[pid 1383592] futex(0x5ac548aff040, FUTEX_UNLOCK_PI_PRIVATE) = 0
[pid 1383593] <... futex resumed>)      = 0
```

注意回傳 0 時**鎖已經是你的**：擁有權由 kernel 直接移交，不像普通 futex 醒來還要再搶。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| spin | 交接快、不進 kernel | 等待時燒 CPU，持鎖者被搶占就崩壞 | kernel、極短且執行緒數受控的臨界區 |
| futex | 無競爭零 syscall，等待時真的睡 | 介面難用，協定要自己證明 | 實作同步原語 |
| `std::atomic::wait`（C++20） | 可攜，Linux 上底層通常是 futex | 沒有 timeout，不能指定等待策略 | 一般 C++ 程式的事件通知 |
| `pthread_mutex` / condvar | 測試多年、有工具支援 | 功能固定 | **預設選擇** |
| `eventfd` + `epoll` | 能和 I/O 一起等 | 每次通知都是 syscall | event loop |

為什麼不讓 kernel 管理全部狀態？因為無競爭路徑每次都要付 syscall。為什麼不全部放在 user space？因為 user space 無法安全地讓自己睡著：任何「檢查完再睡」都有空窗，需要 kernel 的鎖把它關起來。

## 踩雷集錦

1. **「futex 是一種鎖」**：不是。它只提供睡與醒，互斥來自你的 atomic 操作。值的意義、誰改值、何時叫醒都是你的責任。
2. **「先 WAKE 再改值也一樣」**：順序反了就會遺失喚醒。被叫醒的人看到舊值，又睡回去，之後沒有人再叫他。一定是**先改值，再叫醒**。
3. **「WAKE 會留著給之後來的人」**：不會。沒有人在等時，`WAKE` 不留下任何痕跡。這和 semaphore 不同，要記得事件，就得寫進那個整數裡。
4. **「回傳 0 表示條件成立」**：可能是假喚醒，也可能醒來時條件又被別人改掉。一律重新檢查。
5. **「回傳值裡有幾個人在等」**：`WAKE` 回傳的是**這次叫醒的數量**，不是剩餘人數。
6. **「TSan 會幫我檢查 futex 協定」**：TSan 不認得 raw futex syscall，但認得旁邊的 atomic 操作，所以抓得到順序不足造成的 data race，抓不到遺失喚醒。後者表現為 hang，要靠壓力測試加 `timeout`。

## 進階：再往深一層

- **喚醒順序**：kernel 的等待佇列依優先權排序，同優先權的普通 thread 大致先到先醒。這是實作細節，不是介面保證，演算法不能依賴它。
- **thundering herd（驚群）**：叫醒 100 個人去搶一把鎖，99 個又睡回去。`FUTEX_CMP_REQUEUE` 的對策是只叫醒一個，把其他人直接移到另一個 futex 的佇列。它會先比對來源的值，因為沒有比對的 `FUTEX_REQUEUE` 會有競爭。
- **32 位元會繞回來**：用計數器當 futex word 時，如果有人在「讀值」和「進 kernel」之間停住，期間剛好發生 2³² 次更新，比對會誤以為沒變。這是一種 ABA 問題（[Ch 37](./37-treiber-stack-aba.md) 會深入）。機率極低，但要知道它在那裡。
- **資安**：futex 的 kernel 端程式碼複雜，歷史上出過嚴重漏洞，例如 CVE-2014-3153（requeue 與 PI 的組合，曾被用於 Android root）。這也是 sandbox 常限制 futex 部分操作的原因。

## 動手練習

1. 在 `event.c` 中交換 `atomic_store` 和 `futex_wake`，並在兩者之間加 `usleep(100000)`。先預測，再用 `timeout 3 ./event` 驗證。
2. 把 wrapper 的 `futex_wake` 改用 `FUTEX_WAKE`（不加 private）、`futex_wait` 維持 private，用 `timeout 3 ./event` 觀察行為。
3. 對你常用的多執行緒程式跑 `timeout 5 strace -f -c -e trace=futex <程式>`，看 futex 次數和錯誤次數，推測它的鎖競爭程度。
4. 把 `robust.c` 的 `pthread_mutexattr_setrobust` 那行刪掉，用 `timeout` 執行，觀察差異。

## 本章重點整理

- futex 把鎖切成兩半：狀態在 user space 用 atomic 改，排隊與睡眠交給 kernel。
- kernel 在 bucket 鎖裡面比對期望值並排隊，讓「檢查」與「睡著」不可分割，關掉遺失喚醒的空窗。
- 期望值必須是你做決定時看到的值；先改值再叫醒；醒來一律重查。
- 同一 process 內使用 private flag，`WAIT` 和 `WAKE` 要一致。
- robust 處理持鎖者死亡，PI 處理優先權反轉；兩者的 futex word 格式都由 kernel 規定。

## 自我檢核

- [ ] 不看圖，能畫出 waiter 與 waker 的交錯，並說明 expected value 擋掉了哪一種
- [ ] 有人在 code review 說「`futex_wait` 前再讀一次最新值比較保險」，你會怎麼回應？
- [ ] 能解釋為什麼一百萬次無競爭的上鎖可以是零次 syscall
- [ ] 能說出 `FUTEX_WAIT` 放在迴圈裡、又要有總期限時，該怎麼處理 timeout
- [ ] 能說出什麼情況下**不**該直接用 futex

## 延伸閱讀

### 論文

- **[Futexes Are Tricky](https://www.akkadia.org/drepper/futex.pdf)** — Ulrich Drepper（當時的 glibc 維護者，2004 年起多次修訂）
  - **核心貢獻**：從一個有錯的 mutex 開始，逐步修到正確又快的版本，示範 futex 協定要怎麼論證
  - **讀哪裡**：第 2–6 節；第 6 節的 mutex3 就是下一章 glibc 鎖的骨架
  - **和本章的關聯**：本章講介面，它講怎麼用。需要 [Ch 26](./26-atomics-cas.md) 的 CAS 知識

### 部落格 / 技術文章

- **[Basics of Futexes](https://eli.thegreenplace.net/2018/basics-of-futexes/)** — Eli Bendersky（2018）
  - **這篇說什麼**：用跨 process 的共享記憶體示範 wait/wake，再做出一個 mutex
  - **為什麼值得讀**：篇幅短、程式可直接執行，適合讀完本章後複習；沒有額外前提
- **[A futex overview and update](https://lwn.net/Articles/360699/)** — Darren Hart（LWN，2009）
  - **讀哪裡**：Overview 一節；「Improvements」講 requeue PI 的由來，屬於選讀
  - **為什麼值得讀**：作者是 futex 子系統的開發者，說明 kernel 端的資料結構。文章較舊，bucket 的細節已有變動

### 官方文件

- **[FUTEX_WAIT(2const)](https://man7.org/linux/man-pages/man2/FUTEX_WAIT.2const.html) 與 [futex(2)](https://man7.org/linux/man-pages/man2/futex.2.html)**
  - **讀哪裡**：前者的 DESCRIPTION 講期望值的目的與 timeout 語意；後者的 Priority-inheritance futexes 一節
  - **注意**：各操作近年被拆成獨立的 man page，舊文章引用的單頁版本已經不同
- **[futex2](https://docs.kernel.org/userspace-api/futex2.html) 與 [Robust futexes](https://docs.kernel.org/locking/robust-futexes.html)** — kernel 官方文件
  - **讀哪裡**：前者整頁很短，是 `futex_waitv` 的規格；後者前半解釋為什麼串列要放在 user space

介面有了，接著看真正的工業級實作：glibc 怎麼用它做出 mutex 和 condvar，以及那裡曾經藏了好幾年的 bug。

→ [Ch 34 剖析 glibc 的 mutex 與 condvar](./34-glibc-mutex-condvar.md)
