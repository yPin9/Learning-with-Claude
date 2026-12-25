# Ch 10 — Barrier、once 與 thread-local storage

> **目標**：會用三個較小但常用的工具：讓大家等齊的 barrier、只做一次的 once、每個 thread 各有一份的 thread-local storage；並理解「可重複使用的 barrier」為什麼難寫。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。

## 為什麼需要這個？

mutex、condvar、semaphore 已經足以做出任何同步。但有三種需求出現得太頻繁，每次重寫又容易寫錯：

1. **分階段計算**：全部的人做完第一階段，才能開始第二階段。
2. **延遲初始化**：第一個用到的人負責建立，而且只建立一次。
3. **根本不想共享**：每個 thread 有自己的一份，就不需要同步。

前兩個是把「mutex + condvar + 條件」包好的現成零件。第三個方向完全不同：它消除共享本身，往往是三者中效果最好的。

## 先建立直覺

```text
barrier：登山隊在集合點等齊             once：第一個到的人開燈

 A ───────►│                           A ─► 燈沒開 ─► 去開 ─┐
 B ──►│    │  人到齊                    B ─► 有人在開 ─► 等 ─┤─► 大家都看到燈亮
 C ─────►│ │  才一起出發                C ─► 已經亮了 ───────┘
           ▼
thread-local：每人一本自己的筆記本，同一個名字、不同內容，不必搶
```

## Barrier：等齊再走

**prefix sum**（前綴和）是第 i 格等於前 i 格的總和。看起來每一格都依賴前一格，但可以分三階段平行化：

1. 每個 thread 算自己那一塊的總和。
2. 一個 thread 算出每一塊的起始值。
3. 每個 thread 從起始值開始，填完自己那一塊。

第 2 階段必須等第 1 階段**全部**做完，第 3 階段必須等第 2 階段做完：

```c
// b1_phases.c：平行 prefix sum，三個階段之間必須等齊
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define T 4
#define N 4000000

static int  in[N];
static long out[N];
static long block_sum[T];             // 階段 1 各寫自己那格，階段 2 由一人讀
static long offset[T];                // 階段 2 由一人寫，階段 3 大家讀
static pthread_barrier_t bar;

static void sync_point(void) {
#ifndef NO_BARRIER
    pthread_barrier_wait(&bar);
#endif
}

static void *worker(void *arg) {
    int id = (int)(size_t)arg;
    int lo = (int)((long)N * id / T), hi = (int)((long)N * (id + 1) / T);

    long s = 0;                                      // 階段 1：各算各的區塊和
    for (int i = lo; i < hi; i++) s += in[i];
    block_sum[id] = s;

    sync_point();
    if (id == 0)                                     // 階段 2：一個人算每塊的起點
        for (int k = 1; k < T; k++) offset[k] = offset[k - 1] + block_sum[k - 1];
    sync_point();

    s = offset[id];                                  // 階段 3：從正確的起點累加
    for (int i = lo; i < hi; i++) { s += in[i]; out[i] = s; }
    return NULL;
}

int main(void) {
    pthread_t t[T];
    for (int i = 0; i < N; i++) in[i] = i % 7;
    pthread_barrier_init(&bar, NULL, T);
    for (int i = 0; i < T; i++) pthread_create(&t[i], NULL, worker, (void *)(size_t)i);
    for (int i = 0; i < T; i++) pthread_join(t[i], NULL);

    long s = 0;                                      // 用單執行緒的答案核對
    int bad = 0;
    for (int i = 0; i < N; i++) { s += in[i]; bad += (out[i] != s); }
    printf("wrong elements: %d / %d\n", bad, N);
}
```

```text
$ ./b1_ok
wrong elements: 0 / 4000000
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DNO_BARRIER b1_phases.c -o b1_bad && ./b1_bad
wrong elements: 2000000 / 4000000
```

拿掉 barrier 後，這次有一半的答案是錯的（數字每次可能不同）：第 2 階段用到了還沒算好的區塊和。

`pthread_barrier_init` 的第三個參數是**每一輪要等幾個人**。第 `T` 個呼叫 `pthread_barrier_wait` 的 thread 到達時，全部一起放行，barrier 自動回到初始狀態，可以馬上用於下一輪。

注意 `block_sum` 與 `offset` 都沒有鎖。barrier 除了等齊之外也保證可見性：到達 barrier 之前的寫入，通過 barrier 之後大家都看得到。所以「階段內各寫各的格子、跨階段才互相讀」這種寫法不構成 data race。

第 2 階段只要一個人做。上面用 `id == 0` 決定，也可以用回傳值：每一輪剛好有一個 thread 會得到 `PTHREAD_BARRIER_SERIAL_THREAD`，其他人得到 0。

```c
int r = pthread_barrier_wait(&bar);
if (r == PTHREAD_BARRIER_SERIAL_THREAD) { /* 每輪恰好一個人進來 */ }
else if (r != 0) { /* 真正的錯誤 */ }
```

別把「非 0」一律當錯誤，這個特殊值就不是 0。

### 為什麼不每個階段重新建立 thread？

用 `pthread_join` 也能等齊：每個階段建一批 thread，join 完再建下一批。這樣正確也好懂，代價是每個階段都付一次建立 thread 的成本。階段很長時差別不大；階段很短、次數很多時，barrier 才划算。

## 底層機制：可重複使用的 barrier 為什麼難寫

自己用 mutex 與 condvar 寫一個。第一個版本數人頭，數到 `T` 就歸零並叫醒大家：

```c
typedef struct {
    pthread_mutex_t m;
    pthread_cond_t  cv;
    int             waiting;            // 這一輪已經到了幾個
    unsigned        gen;                // 第幾輪
} mybar_t;

static void mybar_wait(mybar_t *b) {
    pthread_mutex_lock(&b->m);
#ifdef NAIVE
    b->waiting++;
    if (b->waiting == T) {              // 最後一個到：歸零並叫醒大家
        b->waiting = 0;
        pthread_cond_broadcast(&b->cv);
    } else {
        while (b->waiting != 0)         // 錯：等「歸零」，但下一輪的人可能已經加上去了
            pthread_cond_wait(&b->cv, &b->m);
    }
#else
    unsigned my_gen = b->gen;           // 記住自己屬於哪一輪
    if (++b->waiting == T) {
        b->waiting = 0;
        b->gen++;                       // 換輪：這個條件一旦成立就不會再變回去
        pthread_cond_broadcast(&b->cv);
    } else {
        while (b->gen == my_gen)
            pthread_cond_wait(&b->cv, &b->m);
    }
#endif
    pthread_mutex_unlock(&b->m);
}
```

4 個 thread 連續過 100000 輪：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DNAIVE b2_mybarrier.c -o b2_bad
$ timeout 3 ./b2_bad; echo "exit=$?"
exit=124
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread b2_mybarrier.c -o b2_ok && ./b2_ok
all 100000 rounds done
```

`NAIVE` 版卡死。只過一輪時它是對的，錯在**重複使用**：

```text
第 1 輪：A B C 在等 waiting != 0
D 到 → waiting = 0 → broadcast → D 返回
D 跑得快，立刻進第 2 輪 → waiting = 1 → 睡
A 醒來，重查條件：waiting 是 1，不是 0 → 以為第 1 輪還沒完，繼續睡
B、C 同理 → 四個人全睡著，沒有第五個人來
```

問題在於它等待的條件「`waiting == 0`」只**短暫**成立，等待者還沒來得及看就被改回去了。Ch 7 說過 `while` 要重查條件，這裡的教訓是下一步：**重查的條件，一旦成立就必須對這個等待者保持成立。**

修法是加入 `gen`（generation，第幾輪）。每個人進來時記下自己屬於哪一輪，等到「輪數變了」為止。`gen` 只會往前走，所以對第 1 輪的人來說，條件成立後不會再變回不成立。

glibc 的 barrier 用同樣的想法，只是換成計數：`in` 記錄總共有多少人進來過，`current_round` 記錄目前已完成到第幾個人。自己的序號不大於 `current_round` 就可以走。它也直接用 atomic 與 futex，不需要 mutex。

## Once：只做一次

延遲初始化最直覺的寫法是「沒有就建立」。這是 [Ch 4](./04-race-condition.md) 的 check-then-act：

```c
// o1_once.c：延遲初始化，「檢查再做」會做好幾次
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define T 8

static int *config;                     // 被延遲建立的共享物件
static atomic_int init_calls;           // 只用來計數
static pthread_barrier_t start;
static pthread_once_t once = PTHREAD_ONCE_INIT;

static void init_config(void) {
    init_calls++;
    usleep(1000);                       // 假裝在讀設定檔
    config = malloc(sizeof *config);
    *config = 42;
}

static int get_config(void) {
#ifdef NAIVE
    if (config == NULL) init_config();  // 錯：data race，而且會重複初始化
#else
    pthread_once(&once, init_config);   // 只有一個人執行，其他人等它做完
#endif
    return *config;
}

static void *worker(void *arg) {
    pthread_barrier_wait(&start);       // 同時起跑
    return get_config() == 42 ? arg : NULL;
}

int main(void) {
    pthread_t t[T];
    pthread_barrier_init(&start, NULL, T);
    for (int i = 0; i < T; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < T; i++) pthread_join(t[i], NULL);
    printf("init_config() ran %d time(s)\n", init_calls);
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DNAIVE o1_once.c -o o1_bad && ./o1_bad
init_config() ran 7 time(s)
$ ./o1_bad
init_config() ran 8 time(s)
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread o1_once.c -o o1_ok && ./o1_ok
init_config() ran 1 time(s)
```

8 個 thread 有 7、8 個各做了一次初始化。輕則漏記憶體，重則有人拿著舊的 `config`，改了別人看不到的那份。`NAIVE` 還有第二個問題：`config` 指標與它指向的內容都沒有同步，另一個 thread 可能看到指標已設定、內容卻還沒寫好。

`pthread_once` 保證三件事：

1. `init_config` 只執行一次。
2. 其他同時呼叫的人會**等它做完**才返回，不會拿到半成品。
3. 初始化裡的寫入，所有從 `pthread_once` 返回的人都看得到。

已經做完之後，每次呼叫只是檢查一個旗標，成本很低。

它的限制是初始化函式沒有參數，也沒有回傳值。初始化可能失敗時，得把錯誤存進另一個變數，而且失敗後 once 不會重試。需要重試或參數時，直接用 mutex 寫：

```c
pthread_mutex_lock(&m);
if (!config) config = try_load(path);   // 失敗就維持 NULL，下次再試
int *c = config;
pthread_mutex_unlock(&m);
```

> **「先檢查一次，沒有再上鎖」可以嗎？** 這叫 double-checked locking。鎖外的那次檢查是 data race，必須用正確 memory order 的 atomic 才能寫對，留到 [Ch 28](./28-memory-orders.md)。在那之前用 `pthread_once`。

## Thread-local storage：不共享就不用同步

`_Thread_local` 宣告的變數，每個 thread 各有一份獨立的副本。你早就用過一個：`errno`。如果它是普通全域變數，A 的錯誤碼會被 B 蓋掉。

C 有兩套機制：

| | `_Thread_local`（C11） | `pthread_key_t` |
|---|---|---|
| 用法 | 像普通變數 | `pthread_getspecific` / `setspecific` |
| 存什麼 | 任何型別，初值須為常數 | 一個 `void *`，初值 NULL |
| thread 結束時 | 空間回收，**不會呼叫任何清理函式** | 對非 NULL 的值呼叫 destructor |
| 數量 | 編譯期決定 | 執行期建立；glibc 上限為 1024 個 key |

```c
// t1_tls.c：_Thread_local 與 pthread_key 的生命週期
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static _Thread_local int tl_counter = 100;      // 每個 thread 一份，各自從 100 開始
static pthread_key_t buf_key;                   // 每個 thread 一個 void*，附解構函式
static pthread_barrier_t bar;                   // 只為了讓輸出順序固定

static void free_buf(void *p) {
    printf("  destructor: free \"%s\"\n", (char *)p);
    free(p);
}

static char *my_buf(void) {                     // 第一次用到才配置
    char *p = pthread_getspecific(buf_key);
    if (!p) {
        p = calloc(1, 32);
        pthread_setspecific(buf_key, p);
    }
    return p;
}

static void *worker(void *arg) {
    int id = (int)(size_t)arg;
    for (int i = 0; i < id; i++) tl_counter++;
    snprintf(my_buf(), 32, "buffer of T%d", id);
    for (int turn = 1; turn <= 2; turn++) {
        if (turn == id)
            printf("T%d: tl_counter=%d at %p, buf=\"%s\"\n",
                   id, tl_counter, (void *)&tl_counter, my_buf());
        pthread_barrier_wait(&bar);
    }
    return NULL;                                // 離開時自動呼叫 free_buf
}

int main(void) {
    pthread_t t[2];
    pthread_key_create(&buf_key, free_buf);
    pthread_barrier_init(&bar, NULL, 2);
    for (size_t i = 0; i < 2; i++) pthread_create(&t[i], NULL, worker, (void *)(i + 1));
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    printf("main: tl_counter=%d\n", tl_counter);
    pthread_key_delete(buf_key);
}
```

```text
$ ./t1_tls
T1: tl_counter=101 at 0x7542cd3ff63c, buf="buffer of T1"
T2: tl_counter=102 at 0x7542ccbfe63c, buf="buffer of T2"
  destructor: free "buffer of T1"
  destructor: free "buffer of T2"
main: tl_counter=100
```

同一個名字 `tl_counter`，兩個不同的位址，`main` 的那份維持 100。兩個 thread 結束時，各自的 buffer 由 destructor 釋放。

### 底層：編譯器怎麼找到「我的那一份」

x86-64 Linux 上，每個 thread 有自己的 `fs` 暫存器值，指向屬於自己的一塊資料（thread control block）。kernel 在 context switch 時會跟著切換它。主程式中的 thread-local 變數，位在離這個位址固定距離的地方：

```text
        T1 的 fs ─┐                       T2 的 fs ─┐
                  ▼                                 ▼
 ... [tl_counter][TCB]            ... [tl_counter][TCB]
        101                               102

 讀 tl_counter ＝ 讀「fs 減去一個編譯/連結時已知的距離」
```

所以主程式裡存取 thread-local 變數和存取一般變數差不多快。在動態載入的共享函式庫裡，距離無法事先知道，可能要多一次函式呼叫。

### 最有價值的用法：各算各的，最後合併

[Ch 6](./06-mutex.md) 的 `batched` 版本就是這個想法：每個 thread 累加到自己的區域變數，最後才上鎖合併一次。區域變數做得到時不需要 `_Thread_local`；後者用在「跨很多層函式呼叫，但又不想傳參數」的時候。

## 對比與取捨

| 需求 | 工具 | 替代方案 | 何時改用替代方案 |
|---|---|---|---|
| 固定人數、反覆等齊 | `pthread_barrier_t` | 每階段 create/join | 階段很少或很長 |
| 等 N 件事做完，只用一次 | mutex + condvar 倒數計數 | C++20 `latch`（[Ch 17](./17-cpp20-sync-primitives.md)） | 用 C++ 時 |
| 只初始化一次 | `pthread_once` | 在 `main` 建立 thread 之前就初始化 | 能提早做就提早做，最不會錯 |
| 每個 thread 一份 | `_Thread_local` | 區域變數，或以參數傳入 context | 函式庫想避免隱藏狀態時 |

## 踩雷集錦

1. **「barrier 的人數就是 thread 總數，少一個也沒差」**：少一個就永遠等不齊。任何 thread 提早 `return`，其他人就會卡死。錯誤處理時尤其要注意。
2. **「`pthread_barrier_wait` 回傳非 0 就是錯」**：每輪恰有一人會得到 `PTHREAD_BARRIER_SERIAL_THREAD`。
3. **「在 once 的初始化函式裡再呼叫同一個 once」**：自己等自己完成，會死結。
4. **「`_Thread_local` 指標在 thread 結束時會自動 free」**：回收的是指標本身，指到的 heap 記憶體會漏掉。需要清理就用 `pthread_key_create` 的 destructor。
5. **「把 thread-local 變數的位址傳給別人沒關係」**：語法上可以，但那個 thread 結束後位址就失效，變成 dangling pointer。
6. **「thread-local 在 thread pool 裡等於每個工作一份」**：不是，是每個 **worker** 一份。前一個工作留下的值，下一個工作看得到。這也是資安上的資訊洩漏來源，工作開始時要重設。

## 進階：再往深一層

**destructor 只在 thread 結束時執行。** `main` 用 `return` 或 `exit()` 結束整個 process 時，仍在執行的 thread 與 main 自己的 key destructor 不會被呼叫。依賴它來寫檔或送出資料會漏掉最後一批。

**destructor 的順序沒有保證，還可能重跑。** 若某個 destructor 又用 `pthread_setspecific` 放回非 NULL 的值，系統會再跑一輪，次數至少到 `PTHREAD_DESTRUCTOR_ITERATIONS`（glibc 為 4）。所以 destructor 裡不要再使用其他 key 的資料。

**barrier 不會讓慢的人變快。** 每一輪的時間取決於最慢的那個 thread。工作切得不平均時，其他人都在空等。這時該改善的是工作分配，final project 的 [work-stealing](./final-project-work-stealing-scheduler.md) 就是為此而生。

**C11 的對應物。** `<threads.h>` 有 `call_once`、`tss_create`，概念相同；C23 起 `thread_local` 成為關鍵字。

## 動手練習

1. 把 `b1_phases.c` 的第一個 `sync_point()` 留著、只拿掉第二個，預測哪一塊一定不會錯，再多跑幾次確認（有時會剛好全對）。
2. 在 `b2_mybarrier.c` 加上回傳值，讓每輪恰好一個 thread 得到 1。你會把它放在哪一個分支？
3. 把 `t1_tls.c` 的 destructor 改成 `NULL`，用 `gcc -fsanitize=address` 編譯執行，看看有沒有回報洩漏。

## 本章重點整理

- barrier 讓固定人數等齊再一起走，並保證跨階段的可見性。
- 可重複使用的 barrier 要用輪數（generation）：等待的條件一旦成立，就不能再對等待者變回不成立。
- `pthread_once` 不只保證做一次，也保證其他人等到做完、看到完整結果。
- thread-local 用「不共享」取代「同步」；`_Thread_local` 沒有清理函式，`pthread_key` 有。

## 自我檢核

- [ ] 不看筆記，畫出沒有 generation 的 barrier 在第二輪卡死的過程
- [ ] 有人用 `if (!inited) { init(); inited = 1; }` 做延遲初始化，你能說出兩個不同的問題
- [ ] 能說明 `errno` 為什麼不會被別的 thread 蓋掉，以及底層靠什麼找到自己的那份
- [ ] 想一個你寫過的全域變數，它適合改成 thread-local 嗎？會多出什麼風險？

## 延伸閱讀

### 部落格 / 技術文章

- **[All about thread-local storage](https://maskray.me/blog/2021-02-14-all-about-thread-local-storage)** — MaskRay（個人部落格，2021，之後持續更新）
  - **這篇說什麼**：編譯器、linker、libc 如何合作實作 TLS，包含本章略過的四種存取模型
  - **讀哪裡**：先讀「TLS variants」與「Thread-specific data keys」；「Models」需要懂 ELF 重定位
  - **為什麼值得讀**：作者是 LLVM 的 linker（lld）維護者，內容對照實際的實作

### 官方文件

- **[pthread_barrier_wait(3p)](https://man7.org/linux/man-pages/man3/pthread_barrier_wait.3p.html)** 與 **[pthread_once(3p)](https://man7.org/linux/man-pages/man3/pthread_once.3p.html)**
  - **讀哪裡**：兩者的 DESCRIPTION 與 RATIONALE；前者解釋了為什麼要有 serial thread 這個回傳值
- **[pthread_key_create(3)](https://man7.org/linux/man-pages/man3/pthread_key_create.3.html)**
  - **讀哪裡**：談 destructor 重複執行的段落與範例；學完本章即可讀

### 原始碼

- **[glibc 2.35 `nptl/pthread_barrier_wait.c`](https://raw.githubusercontent.com/bminor/glibc/glibc-2.35/nptl/pthread_barrier_wait.c)**
  - **讀哪裡**：檔案開頭的長註解，說明 `IN`、`CURRENT_ROUND`、`OUT` 三個計數器
  - **和本章的關聯**：正式版的 generation 想法。`OUT` 解決的是「別人還在離開時能不能銷毀」；程式碼本身等讀完 Part 4 再看

工具都齊了。用得越多，越常遇到另一類問題：沒有資料錯誤，但程式不動了。

→ [Ch 11 Deadlock 與其他活性問題](./11-deadlock-liveness.md)
