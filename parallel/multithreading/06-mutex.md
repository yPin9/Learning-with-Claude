# Ch 6 — Mutex 與 critical section

> **目標**：能用 mutex 正確保護共享資料，知道它除了互斥還保證什麼、臨界區該切多大、有哪些類型，以及沒人搶的時候一次上鎖要花多少時間。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、AMD Ryzen 7 5700G（8 核 16 緒）。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。race 與時間的結果每次不同，你的數字會不一樣。

## 為什麼需要這個？

[Ch 4](./04-race-condition.md) 看過 `counter++` 被拆成讀、加、寫三步，兩個 thread 交錯就會少算。問題不在加法，而在於**別人可以在你做到一半時插進來**。

早期的一種做法是只用一般的讀寫來協調，例如 1960 年代的 Dekker 演算法與 1981 年的 Peterson 演算法。它們能證明互斥可以做到，但只適合固定的少數 thread，而且等待時要不停地檢查變數。在今天的 CPU 與編譯器上，照課本直接寫還會因為重排而失效（[Ch 25](./25-store-buffer-reordering.md)）。另一種做法是關閉中斷，讓別人沒有機會插進來，但只有 kernel 能這樣做，而且多核心時關掉自己的中斷擋不住別的核心。

mutex（mutual exclusion，互斥鎖）把這件事包成兩個函式：進去前 lock，出來時 unlock。拿不到就睡，不浪費 CPU。

## 先建立直覺

想像只有一把鑰匙的房間：

```text
             ┌───────────────┐
 T1 ─ lock ─►│   房間裡：     │─ unlock ─► 鑰匙掛回去
             │   共享資料     │
 T2 ─ lock ──┤（門鎖著，睡）  │
 T3 ─ lock ──┤（門鎖著，睡）  │
             └───────────────┘
```

- 房間裡的那段程式碼叫 **critical section**（臨界區）。
- 鑰匙只有一把，所以同一時間最多一個人在裡面。
- **鎖鎖住的不是資料，而是「拿鎖」這個動作。** 如果有人不拿鑰匙、直接從窗戶進去，mutex 完全不會阻止他。C 編譯器也不會提醒你。

最後一點最重要：mutex 是一種**約定**。所有碰這份資料的程式都遵守，它才有用。所以宣告共享變數時，一定要註明它由哪把鎖保護。

## 最小範例

```c
// m1_counter.c：同一段累加，差別只在有沒有上鎖
#include <pthread.h>
#include <stdio.h>

#define THREADS 4
#define ITERS   1000000

static long counter;                                   // 被 m 保護
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

static void *work(void *arg) {
    int use_lock = *(int *)arg;
    for (int i = 0; i < ITERS; i++) {
        if (use_lock) pthread_mutex_lock(&m);
        counter++;                                     // critical section 就這一行
        if (use_lock) pthread_mutex_unlock(&m);
    }
    return NULL;
}

static long run(int use_lock) {
    pthread_t t[THREADS];
    counter = 0;
    for (int i = 0; i < THREADS; i++) pthread_create(&t[i], NULL, work, &use_lock);
    for (int i = 0; i < THREADS; i++) pthread_join(t[i], NULL);
    return counter;
}

int main(void) {
    printf("expected : %d\n", THREADS * ITERS);
    printf("no lock  : %ld\n", run(0));
    printf("mutex    : %ld\n", run(1));
}
```

```text
$ ./m1_counter
expected : 4000000
no lock  : 3756964
mutex    : 4000000
$ ./m1_counter
expected : 4000000
no lock  : 3098483
mutex    : 4000000
```

沒上鎖的版本每次少算的量不同，有鎖的版本永遠正確。

`PTHREAD_MUTEX_INITIALIZER` 用於靜態變數。放在 `malloc` 出來的結構裡時，改用 `pthread_mutex_init(&m, NULL)`，用完呼叫 `pthread_mutex_destroy`。

`pthread_mutex_lock` 會回傳錯誤碼。對預設類型的 mutex，正確使用時它不會失敗，所以本課的範例為了版面省略檢查；正式程式建議包一層巨集檢查。

> 後面的範例第二行多半有 `#define _GNU_SOURCE`。因為 `-std=c11` 只開放標準 C 的宣告，`usleep`、`clock_gettime` 這類 POSIX 或 Linux 函式要靠它才看得到。

## 不只互斥：mutex 還保證「看得到」

很多人以為只有「同時寫」才需要鎖。下面只有一個人寫、一個人讀，而且只寫一次：

```c
// m2_visibility.c：互斥之外，mutex 還保證「看得到」
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static int stop;
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

static int should_stop(void) {
#ifdef USE_LOCK
    pthread_mutex_lock(&m);
    int s = stop;
    pthread_mutex_unlock(&m);
    return s;
#else
    return stop;                   // data race：undefined behavior
#endif
}

static void *worker(void *arg) {
    (void)arg;
    while (!should_stop()) { }
    puts("worker: saw stop");
    return NULL;
}

int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);   // 逐行輸出，被 timeout 砍掉前的訊息才看得到
    pthread_t t;
    pthread_create(&t, NULL, worker, NULL);
    usleep(100 * 1000);            // 讓 worker 先跑起來
    pthread_mutex_lock(&m);
    stop = 1;
    pthread_mutex_unlock(&m);
    puts("main  : stop = 1");
    pthread_join(t, NULL);
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread m2_visibility.c -o m2_bad
$ timeout 2 ./m2_bad; echo "exit=$?"
main  : stop = 1
exit=124
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DUSE_LOCK m2_visibility.c -o m2_ok && ./m2_ok
main  : stop = 1
worker: saw stop
```

沒有鎖的版本永遠不停（124 是 `timeout` 時間到的回傳值）。`objdump -d m2_bad` 看 `worker`，原因就在眼前：

```asm
mov    0x2dbe(%rip),%eax        # 4068 <stop>   只讀一次
test   %eax,%eax
jne    12b0 <worker+0x10>
jmp    12ae <worker+0xe>        # 跳到自己：無窮迴圈
```

編譯器看到迴圈裡沒有人改 `stop`，又沒有任何同步，就假設它不會變，於是把讀取移到迴圈外。這是合法的：C 標準規定未同步的衝突存取是 data race，屬於 undefined behavior，編譯器不必考慮這種情況。用 `-O0` 編譯時它會停，這正是最危險的地方：debug 版正常，release 版卡死。

mutex 的保證是：

> 某個 thread unlock 之前的所有寫入，下一個 lock **同一把** mutex 的 thread 都看得到。

```text
 T1：x = 1; y = 2; unlock(m) ─────┐
                                   │ 之前的寫入全部可見
                                   ▼
 T2：                          lock(m); 讀 x、y → 1、2
```

這個關係的正式名稱是 happens-before，[Ch 27](./27-memory-model.md) 會完整說明。現在要記住的是：**讀的人也要拿鎖**，而且必須是同一把。

## 臨界區要多大？

太小會切斷不該切斷的操作（[Ch 12](./12-invariants.md) 專門討論），太大則讓大家排隊。先看太大的代價。每筆資料要先做一段不碰共享資料的計算，再把結果加進 `total`，三種寫法：

```c
static void *too_big(void *arg) {
    uint64_t seed = (uintptr_t)arg;
    for (int i = 0; i < ITEMS; i++) {
        pthread_mutex_lock(&m);
        total += compute(seed + i);        // 計算也包在鎖裡
        pthread_mutex_unlock(&m);
    }
    return NULL;
}

static void *per_item(void *arg) {
    uint64_t seed = (uintptr_t)arg;
    for (int i = 0; i < ITEMS; i++) {
        uint64_t r = compute(seed + i);    // 先在鎖外算好
        pthread_mutex_lock(&m);
        total += r;
        pthread_mutex_unlock(&m);
    }
    return NULL;
}

static void *batched(void *arg) {
    uint64_t seed = (uintptr_t)arg, local = 0;
    for (int i = 0; i < ITEMS; i++) local += compute(seed + i);
    pthread_mutex_lock(&m);                // 整個 thread 只鎖一次
    total += local;
    pthread_mutex_unlock(&m);
    return NULL;
}
```

`compute()` 是 200 次乘加的迴圈，8 個 thread 各處理 200000 筆。5 次的中位數：

| 寫法 | 上鎖次數 | 時間 |
|---|---|---|
| `too_big`：計算也在鎖裡 | 1600000 | 793 ms |
| `per_item`：只有累加在鎖裡 | 1600000 | 177 ms |
| `batched`：各自累加，最後合併 | 8 | 129 ms |

（量測時機器上有其他工作在跑，請看相對大小。）

- `too_big` 等於把平行程式變回單執行緒：同時間只有一個人在算。
- `per_item` 上鎖次數相同，只是把計算搬出去，就快了四倍以上。
- `batched` 幾乎沒有共享。這是最值得記住的手法：**先在自己的區域變數做完，最後再合併。**

臨界區裡該避免的事：磁碟與網路 I/O、`malloc` 大量記憶體、`printf`、`sleep`、呼叫你不熟悉的 callback。它們的共同點是你無法掌握要花多久。

## 底層機制：上鎖時發生什麼事？

mutex 在記憶體裡的核心是一個整數，概念上有三種值：

```text
 0：沒人持有
 1：有人持有，沒有人在等
 2：有人持有，而且可能有人在睡

 lock：   用一個原子指令把 0 換成 1
            成功 → 直接進臨界區                    ← 快速路徑，不進 kernel
            失敗 → 標成 2，請 kernel 讓我睡（futex） ← 慢速路徑
 unlock： 原子地換回 0
            原本是 1 → 結束                         ← 快速路徑
            原本是 2 → 請 kernel 叫醒一個（futex）
```

關鍵的設計是：**沒人搶的時候完全不進 kernel**。早期的鎖每次都要 system call，貴得多。「失敗才找 kernel」的機制叫 futex，[Ch 33](./33-futex.md) 會從頭講，[練習 D](./practice-d-futex-mutex-condvar.md) 會自己寫一個。

可以用 `strace` 數出來。這支程式總共上鎖 2000 萬次，參數是 thread 數：

```c
static void *work(void *arg) {
    for (long i = 0; i < total / n; i++) {
        pthread_mutex_lock(&m);
        pthread_mutex_unlock(&m);
    }
    return arg;
}
```

```bash
strace -f -c -e trace=futex ./m6_futex 1
strace -f -c -e trace=futex ./m6_futex 8
```

```text
% time     seconds  usecs/call     calls    errors syscall
100.00    0.036225       36225         1           futex      ← 1 個 thread
100.00    1.416700        1019      1389       414 futex      ← 8 個 thread
```

（兩次執行的輸出合併，箭頭是我加的。）一個 thread 時，2000 萬次 lock 與 unlock 只有 1 次 futex 呼叫，而且 `main` 裡的 `pthread_join` 也會用到 futex，所以它多半不是來自鎖。8 個 thread 互搶時才開始出現一千多次。`strace` 會拖慢 system call，因此這裡的時間欄不能當成效能數字。

## 沒人搶的時候，鎖有多貴？

總共做 400 萬次 `counter++`，由 n 個 thread 平分。5 次的中位數，數字是「總時間 ÷ 總次數」：

| 方式 | thread 數 | 每次操作 |
|---|---|---|
| 不同步 | 1 | 2.0 ns |
| atomic 加法 | 1 | 5.5 ns |
| mutex | 1 | 12.8 ns |
| mutex | 2 | 16.8 ns |
| mutex | 4 | 17.2 ns |
| mutex | 8 | 24.5 ns |
| mutex | 16 | 32.1 ns |

量測方式是把 `m1_counter.c` 的迴圈用 `clock_gettime(CLOCK_MONOTONIC)` 包起來；不同步的版本加了編譯器屏障，避免整個迴圈被併成一次加法。機器當時有其他負載，單次結果的差距可達兩倍（另一批量測中，單一 thread 的 mutex 中位數是 22 ns），所以只看趨勢：

1. **沒人搶時，一對 lock/unlock 約十幾到二十幾 ns。** 若臨界區外的工作是微秒等級，這個成本可以忽略。「鎖很慢」多半是誤解。
2. **加 thread 沒有變快。** 若能平行，16 個 thread 時每次操作的平均時間應該大幅縮短，兩批量測都沒有發生。因為全部的工作都在鎖裡，加人只是多了交接成本。

慢的不是鎖，是**搶**。解法是縮短臨界區、減少上鎖次數，或把一把鎖拆成多把（[Ch 41](./41-scalable-design.md)）。交接為什麼貴，要等 [Ch 24](./24-cache-coherence.md) 講 cache 才能完整解釋。

## Mutex 的類型

「同一個 thread 對已經持有的鎖再 lock 一次」會怎樣？「不是持有者的人 unlock」呢？依類型而定：

```c
// m4_types.c：同一個錯誤，三種 mutex 的反應
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

static const char *err(int e) { return e ? strerror(e) : "0 (ok)"; }

static void init(pthread_mutex_t *m, int type) {
    pthread_mutexattr_t a;
    pthread_mutexattr_init(&a);
    pthread_mutexattr_settype(&a, type);
    pthread_mutex_init(m, &a);
    pthread_mutexattr_destroy(&a);
}

static void *unlock_by_other(void *arg) {
    printf("  unlock by non-owner : %s\n", err(pthread_mutex_unlock(arg)));
    return NULL;
}

static void probe(const char *name, int type) {
    pthread_mutex_t m;
    pthread_t t;
    init(&m, type);
    printf("%s\n", name);
    pthread_mutex_lock(&m);
    int e = pthread_mutex_lock(&m);              // 同一個 thread 再鎖一次
    printf("  relock by owner     : %s\n", err(e));
    if (e == 0) pthread_mutex_unlock(&m);        // recursive：鎖幾次就要解幾次
    pthread_create(&t, NULL, unlock_by_other, &m);
    pthread_join(t, NULL);
    pthread_mutex_unlock(&m);
    pthread_mutex_destroy(&m);
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);            // 不緩衝，卡死前的輸出才看得到
    probe("ERRORCHECK", PTHREAD_MUTEX_ERRORCHECK);
    probe("RECURSIVE", PTHREAD_MUTEX_RECURSIVE);
    probe("NORMAL", PTHREAD_MUTEX_NORMAL);       // 這裡會永遠卡住
}
```

```text
$ timeout 2 ./m4_types; echo "exit=$?"
ERRORCHECK
  relock by owner     : Resource deadlock avoided
  unlock by non-owner : Operation not permitted
RECURSIVE
  relock by owner     : 0 (ok)
  unlock by non-owner : Operation not permitted
NORMAL
exit=124
```

| 類型 | 自己再鎖一次 | 別人來解鎖 | 適用 |
|---|---|---|---|
| `NORMAL` | 永遠卡住（deadlock） | undefined behavior | 一般情況 |
| `ERRORCHECK` | 回傳 `EDEADLK` | 回傳 `EPERM` | 開發與測試 |
| `RECURSIVE` | 成功，內部計數加 1 | 回傳 `EPERM` | 舊程式碼難以重構時 |
| `DEFAULT` | POSIX 不保證 | POSIX 不保證 | `PTHREAD_MUTEX_INITIALIZER` 就是它 |

glibc 的 `DEFAULT` 等於 `NORMAL`，但別的系統可以不同。

### 為什麼不乾脆都用 recursive？

它看起來最寬容，問題是掩蓋了設計錯誤。考慮這種情況：

```c
void list_remove(list_t *l, node_t *n) {
    pthread_mutex_lock(&l->m);
    n->prev->next = n->next;        // 串列改到一半
    on_removed(n);                  // callback 又呼叫 list_size(l)
    n->next->prev = n->prev;
    pthread_mutex_unlock(&l->m);
}
```

用 `NORMAL` 時，callback 裡的 `list_size` 會當場卡住，你馬上知道有問題。用 `RECURSIVE` 時它順利進去，看到的卻是改到一半的串列。此外，[Ch 7](./07-condition-variable.md) 的 `pthread_cond_wait` 需要真正放開鎖，recursive mutex 若被鎖了兩層，並不會完全放開。

較好的做法是把函式分成兩層：外層負責上鎖，內層以 `_locked` 結尾，註明「呼叫前必須持有 `l->m`」。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| mutex | 可保護任意多行、任意多個變數；等待不耗 CPU | 搶得兇時要睡與喚醒 | 預設選擇 |
| atomic（[Ch 26](./26-atomics-cas.md)） | 快，不會 deadlock | 一次只能保護一個小變數 | 計數器、旗標 |
| spinlock（[Ch 31](./31-spinlock.md)） | 臨界區極短時交接快 | 等待時燒 CPU；持有者被切走時很糟 | kernel、確定很短的區段 |
| rwlock（[Ch 9](./09-rwlock.md)） | 讀者可以同時進入 | 單次操作較貴 | 臨界區長且大多是讀 |
| 不共享（[Ch 10](./10-barrier-once-tls.md)） | 沒有任何同步成本 | 要能切分與合併 | 可以就優先用 |

## 踩雷集錦

1. **「只有寫的人要上鎖，讀一下沒關係」**：讀寫衝突一樣是 data race。`m2_bad` 只有一個寫者，結果是無窮迴圈。
2. **「加 `volatile` 就能取代鎖」**：`volatile` 在 C 裡只限制編譯器省略存取，不提供互斥，也不保證 thread 之間的順序。
3. **「兩個地方都有上鎖，所以安全」**：要是**同一把**鎖。`A` 用 `m1`、`B` 用 `m2` 保護同一個變數，等於沒有保護。
4. **「錯誤路徑提早 `return` 沒關係」**：忘了 unlock，下一個人就永遠等下去。C 常用 `goto out` 集中解鎖；C++ 用 RAII（[Ch 14](./14-lock-guards.md)）。
5. **「複製一個含 mutex 的 struct」**：複製出來的 mutex 是 undefined behavior。結構要用指標傳遞。
6. **「效能不好，先把鎖拿掉」**：先量。沒人搶的鎖只要幾十 ns 以內，瓶頸通常是臨界區太長。

## 進階：再往深一層

**trylock 與 timedlock。** `pthread_mutex_trylock` 拿不到就立刻回傳 `EBUSY`，`pthread_mutex_timedlock` 等到絕對時間為止。適合「拿不到就先做別的事」；用來避開死結時要小心 livelock（[Ch 11](./11-deadlock-liveness.md)）。

**持有者死掉怎麼辦？** thread 沒解鎖就結束，其他人會永遠等待。把 mutex 設成 `PTHREAD_MUTEX_ROBUST` 後，下一個 lock 會得到 `EOWNERDEAD`，讓你有機會修復資料。它主要用於跨 process 的共享記憶體。

**adaptive mutex。** glibc 有非標準的 `PTHREAD_MUTEX_ADAPTIVE_NP`，睡之前先短暫自旋，賭持有者很快就放開。[Ch 34](./34-glibc-mutex-condvar.md) 會看它的實作。

**開發時的習慣。** 可以在 debug 版把 mutex 建成 `ERRORCHECK` 並檢查每個回傳值，讓重複上鎖與錯誤解鎖當場現形。

## 動手練習

1. 把 `m2_visibility.c` 的 `stop` 改成 `volatile int`，看看 `-O2` 下會不會停。它「會停」是否代表程式正確？用 TSan（[Ch 0](./00-environment-setup.md)）跑一次再回答。
2. 把 `m3_granularity.c` 的 `per_item` 改成「每累積 100 筆才上鎖一次」，預測時間會落在哪兩個版本之間。
3. 在 `m4_types.c` 的 `NORMAL` 之前加入一次 `pthread_mutex_trylock`，觀察自己持有時它回傳什麼。

## 本章重點整理

- mutex 保證互斥，也保證 unlock 之前的寫入對下一個 lock 的人可見。
- 它是一種約定：所有存取都要拿同一把鎖，讀取也不例外。
- 沒人搶時只是一兩個原子指令，不進 kernel；慢的是競爭。
- 臨界區要涵蓋整個不可分割的操作，但不要包含與共享資料無關的工作。
- 預設用 normal，測試時用 errorcheck，recursive 通常是設計需要整理的訊號。

## 自我檢核

- [ ] 不看筆記，說明 `m2_bad` 為什麼不會停，而且這不算編譯器的 bug
- [ ] 有人說「鎖太慢所以要改 lock-free」，你會請對方先量哪兩個數字？
- [ ] 能說出 recursive mutex 掩蓋的是哪一類錯誤
- [ ] 看你最近寫的一段程式，標出臨界區中不需要在裡面的工作

## 延伸閱讀

### 部落格 / 技術文章

- **[Locks Aren't Slow; Lock Contention Is](https://preshing.com/20111118/locks-arent-slow-lock-contention-is/)** — Jeff Preshing（個人部落格，2011）
  - **這篇說什麼**：固定上鎖頻率，改變持鎖時間的比例，畫出平行效率如何下降
  - **讀哪裡**：整篇，重點是兩張 benchmark 圖
  - **為什麼值得讀**：用數據支持本章的結論；數字來自當年的 Windows 硬體，看趨勢即可
- **[Basics of Futexes](https://eli.thegreenplace.net/2018/basics-of-futexes/)** — Eli Bendersky（個人部落格，2018）
  - **讀哪裡**：前三節先建立印象；自己寫 mutex 的部分可留到 [Ch 33](./33-futex.md)
  - **和本章的關聯**：把快速與慢速路徑寫成可以執行的程式

### 官方文件

- **[pthread_mutex_lock（POSIX.1-2024）](https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_mutex_lock.html)**
  - **讀哪裡**：DESCRIPTION 中各類型「Relock」與「Unlock When Not Owner」的表格
  - **注意**：表中的 robust 欄位對應本章進階一節，第一次讀可以略過

### 書籍

- **[《Operating Systems: Three Easy Pieces》Locks 章](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-locks.pdf)** — Remzi 與 Andrea Arpaci-Dusseau
  - **讀哪裡**：從關閉中斷、test-and-set 一路讀到 futex 的兩階段鎖
  - **為什麼值得讀**：補上本章略過的歷史演進，也是 Part 5 自己造鎖的預習；有 C 的基礎就能讀

mutex 解決「不要同時進來」。下一章處理另一半：條件還沒成立時，怎麼有效率地等它。

→ [Ch 7 Condition variable](./07-condition-variable.md)
