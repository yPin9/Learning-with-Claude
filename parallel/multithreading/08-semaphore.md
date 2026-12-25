# Ch 8 — Semaphore

> **目標**：理解 semaphore 是「會記住次數的計數器」，能用它做通知、限流與 bounded buffer，並判斷何時該用 mutex 或 condvar 而不是它。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。

## 為什麼需要這個？

[Ch 7](./07-condition-variable.md) 的 condition variable 沒有記憶：signal 時沒人在等，這次通知就消失了，所以必須另外維護一個被鎖保護的條件。

有些問題的條件剛好就是一個數字：「還有幾個空位」「已經完成幾件」「還能再開幾條連線」。如果通知本身會被記成一個數字，先通知後等待也不會丟，程式就短很多。

歷史上順序是反過來的。Dijkstra 在 1960 年代就提出 semaphore，是最早被廣泛採用的同步原語之一，當時互斥與等待都靠它。後來人們發現用同一個工具做兩件事容易寫錯，才發展出 monitor，也就是今天的 mutex 加 condvar。所以本章除了教你怎麼用它，也要說明它何時**不**適合。

## 先建立直覺

停車場入口有一個顯示剩餘車位的牌子。

- 進場前看牌子：大於 0 就減 1 然後進去；等於 0 就在門口等。
- 出場時加 1；有人在等，就放一台進去。

牌子只管數量，不管是誰停的，也不管離場的人是不是當初進場的人。

```text
          sem_wait                         sem_post
  value > 0 → value-- 然後通過      value++，若有人在等就叫醒一個
  value == 0 → 睡著等

  初值 3：   3 → 2 → 1 → 0 → （第四個人等）→ 有人離開 → 第四個人進去
```

核心不變量（永遠成立的事實）只有一句：

> **成功通過 `wait` 的次數 ≤ 初值 + `post` 的次數。**

後面每個用法，都是挑一個初值，讓這句話剛好等於你要的規則。

| 初值 | 這句話變成 | 用途 |
|---|---|---|
| 0 | 沒有 post 過就沒人能通過 | 通知、等待完成 |
| 1 | 同一時間最多一個在裡面 | 當鎖用（有風險，見後文） |
| N | 同一時間最多 N 個在裡面 | 限流、資源池 |

## 基礎：先 post 後 wait 也不會丟

POSIX semaphore 的函式：

| 函式 | 做什麼 |
|---|---|
| `sem_init(&s, pshared, value)` | `pshared` 為 0 表示同一個 process 內使用 |
| `sem_wait(&s)` | 減 1；若為 0 就等。別名是 P 或 down |
| `sem_post(&s)` | 加 1，必要時叫醒一個。別名是 V 或 up |
| `sem_trywait(&s)` | 不等；為 0 時回傳 -1，`errno` 是 `EAGAIN` |
| `sem_timedwait(&s, &abs)` | 等到絕對時間為止，用 `CLOCK_REALTIME` |
| `sem_destroy(&s)` | 銷毀；此時不可以還有人在等 |

注意錯誤回報方式和 pthread 系列不同：**失敗回傳 -1 並設定 `errno`**，而 `pthread_*` 是直接回傳錯誤碼。

```c
// s1_signal.c：post 先發生也不會丟
#define _GNU_SOURCE
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include <unistd.h>

static sem_t done;
static int result;              // 由 done 的 post/wait 保證先寫後讀

static void *worker(void *arg) {
    result = 42;
    sem_post(&done);            // 此時 main 還沒開始等
    puts("worker: posted");
    return arg;
}

int main(void) {
    pthread_t t;
    int v;
    sem_init(&done, 0, 0);      // pshared=0：同一個 process 內使用；初值 0
    pthread_create(&t, NULL, worker, NULL);
    usleep(100 * 1000);         // 故意晚到
    sem_getvalue(&done, &v);
    printf("main  : value before wait = %d\n", v);
    sem_wait(&done);
    sem_getvalue(&done, &v);
    printf("main  : result = %d, value after wait = %d\n", result, v);
    pthread_join(t, NULL);
    sem_destroy(&done);
}
```

```text
$ ./s1_signal
worker: posted
main  : value before wait = 1
main  : result = 42, value after wait = 0
```

`main` 晚了 100 ms 才來等，通知仍然在。若換成只有 condvar、沒有搭配條件的寫法，`main` 會永遠睡下去。

`result` 沒有上鎖卻是正確的，因為 semaphore 也提供**可見性**：某個 `sem_wait` 因為某個 `sem_post` 而通過時，post 之前的寫入，wait 之後都看得到。這和 [Ch 6](./06-mutex.md) 中 unlock 與下一個 lock 的關係相同，正式的說法（happens-before）在 [Ch 27](./27-memory-model.md)。

## 限流：同時最多 N 個

最能發揮 semaphore 的場景。12 個 worker 要下載，但對方伺服器只容許 3 條連線：

```c
// s2_limit.c：12 個 worker，同時最多 3 個在「下載」
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include <time.h>

#define WORKERS 12
#define LIMIT   3

static sem_t slots;
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int active, peak;                       // 被 m 保護，只用來驗證

static void track(int delta) {
    pthread_mutex_lock(&m);
    active += delta;
    if (active > peak) peak = active;
    pthread_mutex_unlock(&m);
}

static void *worker(void *arg) {
    while (sem_wait(&slots) == -1 && errno == EINTR) { }   // 被 signal handler 打斷就重等
    track(+1);
    nanosleep(&(struct timespec){0, 50 * 1000 * 1000}, NULL);   // 假裝下載 50 ms
    track(-1);
    sem_post(&slots);
    return arg;
}

int main(void) {
    pthread_t t[WORKERS];
    struct timespec a, b;
    sem_init(&slots, 0, LIMIT);
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; i < WORKERS; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < WORKERS; i++) pthread_join(t[i], NULL);
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("peak concurrency = %d, elapsed = %.0f ms\n", peak,
           (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6);
}
```

```text
$ ./s2_limit
peak concurrency = 3, elapsed = 201 ms
```

最多同時 3 個。12 件工作、每批 3 件、每件 50 ms，共 4 批，剛好約 200 ms。`peak` 是另外用 mutex 統計的，目的是**驗證**限流真的生效，不是只相信它。

用 mutex 加 condvar 也做得到，需要一個計數變數、一把鎖、一個 cv。semaphore 把這三個包成一個物件。

> **要在所有路徑上 post。** 若 worker 在中途因錯誤 `return` 而沒有 post，名額就永久少一個。漏掉三次之後，整個程式停在 `sem_wait`，而且看不出是誰漏的。

## Bounded buffer：兩個計數、一把鎖

生產者等「空位」，消費者等「項目」，兩者都是數字，各給一個 semaphore：

```c
static int buf[CAP];
static int head, tail;                         // 被 m 保護
static sem_t empty_slots, full_slots;          // 空位數、已填數
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

static void put(int v) {
#ifdef WRONG_ORDER
    pthread_mutex_lock(&m);                    // 錯：抱著鎖去等空位
    sem_wait(&empty_slots);
#else
    sem_wait(&empty_slots);                    // 先拿到空位的「票」
    pthread_mutex_lock(&m);                    // 再進臨界區
#endif
    buf[tail] = v;
    tail = (tail + 1) % CAP;
    pthread_mutex_unlock(&m);
    sem_post(&full_slots);
}

static int get(void) {
    sem_wait(&full_slots);
    pthread_mutex_lock(&m);
    int v = buf[head];
    head = (head + 1) % CAP;
    pthread_mutex_unlock(&m);
    sem_post(&empty_slots);
    return v;
}
```

初值分別是 `empty_slots = CAP`、`full_slots = 0`。三個生產者、三個消費者，各處理 100000 個：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread s3_bounded.c -o s3_ok && ./s3_ok
sum = 15000150000 (expected 15000150000)
```

semaphore 只管「有沒有空位」，不管「哪一格」。兩個生產者可能同時拿到空位，所以 `tail` 仍然要由 mutex 保護。計數與互斥是兩件不同的事。

### 順序錯了就卡死

看 `WRONG_ORDER` 那段：先拿 mutex 再等空位。

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DWRONG_ORDER s3_bounded.c -o s3_bad
$ timeout 5 ./s3_bad; echo "exit=$?"
exit=124
```

`timeout` 回傳 124 表示時間到被強制結束，也就是卡死了：

```text
producer                              consumer
lock(m)
sem_wait(empty_slots) → 滿了，睡著     sem_wait(full_slots) → 有東西，通過
（抱著 m 睡）                          lock(m) → 等 producer 放開
                                       永遠到不了 sem_post(empty_slots)
```

對照 Ch 7：`pthread_cond_wait` 會替你放開 mutex 再睡；`sem_wait` 不知道你手上有鎖，不會放。所以規則是：**先等資源，再拿鎖；不要抱著鎖等 semaphore。**

`sem_post` 不會等待，放在鎖內或鎖外都不會造成這個死結。

## 底層機制：它是怎麼運作的？

先用學過的東西做一個，看清楚語意：

```c
typedef struct {
    pthread_mutex_t m;
    pthread_cond_t  cv;
    unsigned        value;                     // 被 m 保護
} mysem_t;

void mysem_wait(mysem_t *s) {
    pthread_mutex_lock(&s->m);
    while (s->value == 0) pthread_cond_wait(&s->cv, &s->m);
    s->value--;
    pthread_mutex_unlock(&s->m);
}

void mysem_post(mysem_t *s) {
    pthread_mutex_lock(&s->m);
    s->value++;
    pthread_cond_signal(&s->cv);               // 只多了一個名額，叫一個就夠
    pthread_mutex_unlock(&s->m);
}
```

用兩個 `mysem_t` 讓兩個 thread 輪流各加 20000 次，結果正確：

```text
$ ./s6_mysem
turns = 40000
```

這就是 Ch 7 的標準寫法：計數是條件，cv 是等候區。semaphore 等於「把條件固定為 `value > 0` 的 condvar」。這裡 `mysem_post` 用 signal 就夠，因為所有等待者的條件相同，而一次 post 最多讓一個人前進。

glibc 的真正實作不用 mutex，而是直接用 atomic 操作加 futex：

```text
sem_wait:  value > 0 ?  ──是──> 原子地減 1，返回（不進 kernel）
                │
                否
                ↓
           登記自己在等 → 請 kernel 睡 → 醒來重試

sem_post:  原子地加 1 → 有人登記在等？ ──是──> 請 kernel 叫醒一個
                                       └─否──> 返回（不進 kernel）
```

沒人等的時候兩邊都不進 kernel，這和 mutex 的快速路徑是同一個想法。atomic 在 [Ch 26](./26-atomics-cas.md)，futex 在 [Ch 33](./33-futex.md)。

### `sem_wait` 會被 signal handler 打斷

這裡的 signal 是 Unix 信號（`SIGUSR1` 之類），和 condvar 的 signal 無關。測試程式讓一個 thread 停在 `sem_wait`，再用 `pthread_kill` 對它送 `SIGUSR1`，handler 什麼都不做，也沒有人 post：

```c
int r = sem_wait(&s);
if (r == -1) printf("sem_wait: %s\n", strerror(errno));
else puts("sem_wait: got it");
```

```text
$ ./s5          # sigaction 沒有設 SA_RESTART
sem_wait: Interrupted system call
$ ./s5r         # 設了 SA_RESTART
sem_wait: got it
```

第一種情況 `sem_wait` 帶著 `EINTR` 返回，**你並沒有拿到名額**。不檢查回傳值就往下走，限流就破功了。所以要寫成：

```c
while (sem_wait(&s) == -1 && errno == EINTR) { }
```

函式庫無法控制別人怎麼裝 handler，因此不要假設有 `SA_RESTART`。相對地，`pthread_mutex_lock` 依 POSIX 規定不會回傳 `EINTR`。

## 與 mutex 的差別：沒有持有者

初值 1 的 semaphore（binary semaphore）看起來就是鎖。差別在於 mutex 知道**誰**鎖的，semaphore 不知道：

```c
static void *worker(void *arg) {
    sem_wait(&s);
    pthread_mutex_lock(&stat);
    if (++inside > peak) peak = inside;
    pthread_mutex_unlock(&stat);
    usleep(20 * 1000);                         // 在臨界區裡待一下
    pthread_mutex_lock(&stat);
    inside--;
    pthread_mutex_unlock(&stat);
    sem_post(&s);
    return arg;
}

static int run(int extra_post) {
    pthread_t t[4];
    sem_init(&s, 0, 1);
    peak = 0;
    if (extra_post) sem_post(&s);              // 模擬錯誤處理路徑上多 post 了一次
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    sem_destroy(&s);
    return peak;
}
```

```text
$ ./s4_noowner
normal     : max threads inside = 1
extra post : max threads inside = 2
```

某條錯誤處理路徑多 post 一次，計數就變成 2，從此「鎖」允許兩個人同時進去，而且沒有任何錯誤訊息。換成 errorcheck mutex，第二次 unlock 會得到 `EPERM`。

沒有持有者還帶來其他後果：

- 無法偵測「自己鎖自己」，只會卡住。
- 無法做 priority inheritance（[Ch 11](./11-deadlock-liveness.md)），因為不知道該提升誰的優先權。
- 除錯時看不出是誰沒還。

反過來說，**需要由另一個 thread 釋放**時，沒有持有者就是優點。mutex 規定誰鎖誰解，semaphore 可以 A 等、B 放，這正是通知的用法。

## 對比與取捨

| | mutex | condvar | semaphore |
|---|---|---|---|
| 本質 | 一把有主人的鎖 | 沒有記憶的等候區 | 會記住的計數器 |
| 誰可以釋放 | 只有持有者 | 任何人都能 signal | 任何人都能 post |
| 沒人等時通知 | 不適用 | 消失 | 記成 +1 |
| 能表達的條件 | 有沒有人在裡面 | 任意條件 | 只有「數量 > 0」 |
| 可在 signal handler 中呼叫 | 否 | 否 | `sem_post` 可以 |
| 適用 | 保護共享資料 | 等複雜條件 | 限流、資源池、一次性通知 |

選擇方式：

1. 要保護資料的一致性 → mutex。
2. 條件是「剩餘數量」，而且除此之外沒別的條件 → semaphore。
3. 條件牽涉多個變數，例如「有東西**或**已關閉」 → mutex + condvar。

第三點是 semaphore 在 bounded buffer 上的弱點：要加「關閉佇列並叫醒所有人」時，計數表達不出「已關閉」，得靠多次 post 之類的技巧。[練習 A](./practice-a-bounded-buffer.md) 因此選用 condvar。

## 踩雷集錦

1. **「初值 1 的 semaphore 就是 mutex」**：互斥效果相同，但沒有持有者檢查，多 post 一次就靜默失效。保護資料請用 mutex。
2. **「`sem_wait` 返回就代表拿到了」**：可能是 `EINTR`。一定要檢查回傳值。
3. **「抱著 mutex 去 `sem_wait` 沒關係」**：它不會幫你放鎖，上面實際跑出了死結。
4. **「用 `sem_getvalue` 檢查大於 0 再 `sem_wait` 就不會卡」**：檢查完的下一刻，別人可能就拿走了。這是 check-then-act 競爭（[Ch 4](./04-race-condition.md)）。要不等就用 `sem_trywait`。
5. **「錯誤代碼看回傳值」**：`sem_*` 回傳 -1，原因在 `errno`；拿去套 `pthread_*` 的檢查方式會印出錯的訊息。

## 進階：再往深一層

**在 signal handler 裡通知。** `sem_post` 是 POSIX 列出的 async-signal-safe 函式，也就是可以安全地在 handler 裡呼叫；mutex 與 condvar 的函式都不是。若要在收到 `SIGINT` 時叫醒某個 thread，handler 裡 `sem_post`、該 thread 等在 `sem_wait` 是可行的做法。

**跨 process。** 把 `sem_t` 放在共享記憶體並令 `pshared` 為 1，或用 `sem_open` 建立具名 semaphore，就能在 process 之間使用。要小心：持有名額的 process 若當掉，名額不會自動歸還。

**平台差異。** 就我所知，macOS 不支援未具名的 `sem_init`（只有 `sem_open`）。需要跨平台時，C++20 的 `std::counting_semaphore`（[Ch 17](./17-cpp20-sync-primitives.md)）較可靠。

**公平性。** 上面的 `mysem_t` 與 glibc 都不保證先等的先拿到。需要嚴格順序就得自己排隊，想法類似 [Ch 32](./32-ticket-mcs-lock.md) 的 ticket lock。

## 動手練習

1. 把 `s2_limit.c` 的 `LIMIT` 改成 5，先算出 `elapsed` 應該是多少再執行。
2. 把 worker 的編號（0 到 11）當參數傳進去，讓編號是 3 的倍數的 worker 沒有 `sem_post` 就 `return`。用本章的不變量算算看為什麼一定有人卡住，再用 `timeout 5` 執行確認。
3. 用兩個 semaphore 讓兩個 thread 嚴格交替印出 `ping`、`pong` 各 5 次。初值各該是多少？

## 本章重點整理

- semaphore 是會記住的計數器：通過 `wait` 的次數不會超過初值加上 `post` 的次數。
- 初值決定用途：0 是通知，N 是限流。
- 它只管數量；「哪一格」這類資料仍然要由 mutex 保護，而且要先等資源再拿鎖。
- 它沒有持有者，所以能跨 thread 釋放，也因此多 post 一次不會有人發現。

## 自我檢核

- [ ] 不看筆記，用 mutex 與 condvar 寫出 `wait` 與 `post`
- [ ] 面試官問「binary semaphore 和 mutex 差在哪」，你能舉出一個會出事的具體例子
- [ ] 能說明 bounded buffer 為什麼需要兩個 semaphore 外加一把鎖，少一個會怎樣
- [ ] 想一個你工作中需要限流的地方，說明名額在哪些錯誤路徑上可能漏還

## 延伸閱讀

### 論文

- **[Cooperating Sequential Processes（EWD123）](https://www.cs.utexas.edu/~EWD/transcriptions/EWD01xx/EWD123.html)** — Edsger W. Dijkstra（1965）
  - **核心貢獻**：從沒有任何同步原語開始，一步步推到 semaphore 為什麼有必要
  - **讀哪裡**：先讀前半討論兩個 process 互斥的多次失敗嘗試，再讀引入 semaphore 的部分
  - **和本章的關聯**：P 與 V 的出處，也包含 bounded buffer

### 部落格 / 技術文章

- **[Real-world Concurrency](https://queue.acm.org/detail.cfm?id=1454462)** — Bryan Cantrill、Jeff Bonwick（ACM Queue，2008）
  - **讀哪裡**：「Don't use a semaphore where a mutex would suffice」那一條
  - **為什麼值得讀**：兩位作者長年開發 Solaris kernel，從除錯與優先權繼承的角度說明「沒有持有者」的代價

### 官方文件

- **[sem_overview(7)](https://man7.org/linux/man-pages/man7/sem_overview.7.html)** 與 **[sem_wait(3)](https://man7.org/linux/man-pages/man3/sem_wait.3.html)**
  - **讀哪裡**：前者的具名與未具名兩節；後者的 ERRORS 與範例程式
  - **注意**：`sem_wait(3)` 的範例示範了在 signal handler 中呼叫 `sem_post`

### 書籍

- **[《The Little Book of Semaphores》](https://greenteapress.com/wp/semaphores/)** — Allen B. Downey（Green Tea Press，可免費下載）
  - **讀哪幾章**：第 3 章的基本模式（signaling、rendezvous、barrier），再挑第 4 章的經典問題自己先解
  - **這本書的定位**：同步問題的題庫，適合準備面試；讀完本章即可開始

到這裡，保護資料的工具都是「一次只進一個」。如果大部分人只是讀，不改，讓他們一起進去應該更快，但下一章的量測結果可能和你想的不同。

→ [Ch 9 讀寫鎖](./09-rwlock.md)
