# Ch 34 — 剖析 glibc 的 mutex 與 condvar

> **目標**：能對照原始碼說出 `pthread_mutex_lock` 的快慢路徑、三個狀態的意義，以及 condvar 為什麼要把等待者分成兩群；並理解一個潛伏多年的遺失喚醒 bug 怎麼發生。

> **環境**：glibc 2.35（Ubuntu 22.04 套件 `2.35-0ubuntu3.20`），x86-64。原始碼連結都指向官方 git 的 `glibc-2.35` tag。內部欄位與演算法**隨版本改變**，2.41 的 condvar 已經不同，會特別標明。

## 為什麼需要這個？

你已經有 futex（[Ch 33](./33-futex.md)），也知道 mutex 和 condvar 該有什麼行為（[Ch 6](./06-mutex.md)、[Ch 7](./07-condition-variable.md)）。中間的實作要看原始碼，有三個實際理由：

- **看懂現場**：`gdb` 或 `strace` 裡出現 `futex(..., 2, NULL)` 和 `__lll_lock_wait`，你會知道那代表什麼。
- **判斷成本**：哪些操作不進 kernel、哪些會，直接影響你怎麼設計臨界區。
- **體會難度**：mutex 的核心不到二十行；condvar 的規格看起來差不多，實作卻用了數百行註解來論證，而且還是錯過一次。

歷史上，Linux 最早的 LinuxThreads 用 signal 來叫醒 thread，又慢又不符合 POSIX。2003 年前後的 NPTL 改用 futex，就是今天 glibc 裡的這套程式。condvar 在 2.25（2017）整個重寫，換成本章要看的雙群組設計。

## 先建立直覺

**mutex** 像一間只有一個位置的廁所，門牌有三種狀態：`0` 沒人、`1` 有人、`2` 有人而且外面可能有人在睡。出來的人只看門牌：是 `1` 就直接走，是 `2` 才需要喊人。第三種狀態存在的唯一目的，是**讓沒人等的時候不必喊**（喊人是 syscall）。

**condvar** 像分批登船。先到的人坐進「可登船區」（G1），後到的人先在「候補區」（G2）。廣播（signal）只叫得到登船區的人；登船區叫完了，才把候補區整批升級。這樣後到的人就不會搶走先到者的廣播。

```text
mutex：   0 ──lock──→ 1 ──有人要等──→ 2 ──unlock──→ 0 + 叫醒一個
condvar： 新 waiter → [ G2 候補 ] ──G1 清空後整批升級──→ [ G1 可被 signal ] → 醒
```

## Mutex：從 low-level lock 開始

glibc 內部最底層的鎖叫 low-level lock（`lll_`），狀態就是一個 `int`。下面節錄自 [`sysdeps/nptl/lowlevellock.h`](https://sourceware.org/git/?p=glibc.git;a=blob;f=sysdeps/nptl/lowlevellock.h;hb=glibc-2.35) 與 [`nptl/lowlevellock.c`](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/lowlevellock.c;hb=glibc-2.35)，省略 private 分支與探針：

```c
/* 上鎖：快路徑，0 → 1 */
if (atomic_compare_and_exchange_bool_acq (__futex, 1, 0))   /* 回傳非 0 表示失敗 */
  __lll_lock_wait (__futex, private);

/* 慢路徑 */
void __lll_lock_wait (int *futex, int private)
{
  if (atomic_load_relaxed (futex) == 2)
    goto futex;
  while (atomic_exchange_acquire (futex, 2) != 0)
    {
    futex:
      futex_wait ((unsigned int *) futex, 2, private);      /* *futex == 2 才睡 */
    }
}

/* 解鎖 */
int __oldval = atomic_exchange_rel (__futex, 0);
if (__oldval > 1)
  __lll_lock_wake (__futex, __private);                     /* 叫醒一個 */
```

這就是 Drepper 論文裡的 mutex3。逐點拆解：

- **快路徑只有一個 CAS**，解鎖只有一個 exchange。沒有競爭時就是兩個 atomic 指令。
- **睡之前必須把狀態改成 2**。`exchange(2)` 一次做兩件事：如果舊值是 0，我順便拿到了鎖；否則我留下了「有人在等」的記號。
- **從慢路徑拿到鎖的人，狀態會留在 2**，即使已經沒有別人在等。原因是我無從得知還有沒有人在睡；留 1 的話，解鎖時就不會叫醒他，他會永遠睡下去。留 2 最多是多一次沒叫到人的 syscall。這是用一點浪費換取正確性。
- **解鎖是先放開、再叫醒**。中間別人可以插隊搶走鎖，被叫醒的人只好再睡。所以 glibc 的一般 mutex **不公平**，但換來較高的吞吐量：鎖不會空等一個還沒醒來的人。

為什麼解鎖巨集要在 exchange **之前**先算好 `private`？因為 exchange 之後，別的 thread 可能立刻拿到鎖、解鎖、然後 `free` 掉整個 mutex。那一刻起就不能再讀 mutex 的任何欄位。原始碼註解明確寫了這一點，[Final Project](./final-project-work-stealing-scheduler.md) 會遇到一模一樣的問題。

### 親眼看到 0、1、2

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
// 只為觀察而偷看內部欄位：不可攜，而且這樣讀本身就是 data race，正式程式不可這樣寫
static void peek(const char *when) {
    printf("%-22s lock=%d owner=%d nusers=%u\n", when,
           m.__data.__lock, m.__data.__owner, m.__data.__nusers);
}
static void *other(void *arg) {
    (void)arg;
    pthread_mutex_lock(&m);
    peek("other 拿到鎖");
    pthread_mutex_unlock(&m);
    return NULL;
}
int main(void) {
    printf("main 的 tid=%d，sizeof(pthread_mutex_t)=%zu\n", gettid(), sizeof m);
    peek("初始");
    pthread_mutex_lock(&m);
    peek("main 拿到鎖");
    pthread_t t;
    pthread_create(&t, NULL, other, NULL);
    usleep(50 * 1000);
    peek("other 正在等");
    pthread_mutex_unlock(&m);
    pthread_join(t, NULL);
    peek("全部放開");
}
```

```text
main 的 tid=1383526，sizeof(pthread_mutex_t)=40
初始                 lock=0 owner=0 nusers=0
main 拿到鎖         lock=1 owner=1383526 nusers=1
other 正在等        lock=2 owner=1383526 nusers=1
other 拿到鎖        lock=2 owner=1383527 nusers=1
全部放開           lock=0 owner=0 nusers=0
```

第四行證實了剛才的推論：`other` 拿到鎖時已經沒有人在等，`lock` 仍是 2。

`__owner` 記的是持有者的 tid。在 `gdb` 裡 `print m.__data.__owner`，再對照 `info threads` 的 LWP，就能找出是誰拿著鎖，這是 [Ch 21](./21-gdb-multithread.md) 查 deadlock 的關鍵一步。

## `pthread_mutex_lock` 的四種類型

[`nptl/pthread_mutex_lock.c`](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/pthread_mutex_lock.c;hb=glibc-2.35) 依 mutex 的類型分流：

| 類型 | 上鎖時多做什麼 | 自己重複上鎖 |
|---|---|---|
| `PTHREAD_MUTEX_NORMAL`（預設，內部叫 `TIMED_NP`） | 無 | deadlock |
| `PTHREAD_MUTEX_RECURSIVE` | 先比對 `__owner`，是自己就把 `__count` 加一 | 成功，要解同樣次數 |
| `PTHREAD_MUTEX_ERRORCHECK` | 先比對 `__owner` | 回傳 `EDEADLK` |
| `PTHREAD_MUTEX_ADAPTIVE_NP` | 先自旋一陣子才睡 | deadlock |

robust 與 PI 走另一個函式 `__pthread_mutex_lock_full`，因為它們的 futex word 存的是 tid。

普通類型還有一個小最佳化：如果整個 process 只有一個 thread，`lll_mutex_lock_optimized` 直接用普通寫入把 0 改成 1，連 atomic 指令都省掉。所以**在單執行緒程式裡量到的 mutex 成本，會比多執行緒程式低**，做 benchmark 時要先建立一個 thread 再量。

### 自適應自旋

一般類型 CAS 失敗後就準備睡了。睡與醒各要一次 syscall 加 context switch（[Ch 5](./05-scheduling-context-switch.md)），如果臨界區只有幾十奈秒，等一下反而划算。adaptive 類型就是先賭一把：

```c
int cnt = 0;
int max_cnt = MIN (max_adaptive_count (), mutex->__data.__spins * 2 + 10);
do
  {
    if (cnt++ >= max_cnt)
      {
        LLL_MUTEX_LOCK (mutex);          /* 放棄自旋，走一般路徑 */
        break;
      }
    atomic_spin_nop ();                  /* x86 上是 pause */
  }
while (LLL_MUTEX_READ_LOCK (mutex) != 0 || LLL_MUTEX_TRYLOCK (mutex) != 0);
mutex->__data.__spins += (cnt - mutex->__data.__spins) / 8;
```

（節錄自 2.35，縮排略調。）

- 迴圈條件先讀、讀到 0 才 trylock，就是 [Ch 31](./31-spinlock.md) 的 TTAS。
- `__spins` 是過去自旋次數的移動平均，每次只往新值靠近 1/8。上次很快就等到，這次就少轉一點；「自適應」指的是這個。
- 上限由 tunable `glibc.pthread.mutex_spin_count` 控制，預設 100。

使用方式是 GNU 擴充，不可攜：

```c
#define _GNU_SOURCE
pthread_mutex_t m = PTHREAD_ADAPTIVE_MUTEX_INITIALIZER_NP;
```

它真的比較快嗎？用 Ch 31 的 `lockbench`（臨界區只有一次加法，每個 thread 一顆實體核心，中位數，單位百萬次／秒）：

| 執行緒數 | 普通 | adaptive |
|---|---|---|
| 1 | 12.6 | 14.8 |
| 2 | 16.1 | 17.0 |
| 4 | 13.2 | 9.6 |
| 8 | 9.8 | 7.0 |

2 個 thread 時差不多，4 個以上反而更慢：自旋的人變多，又回到 Ch 31「等待者干擾持鎖者」的問題。這只是一種負載，臨界區較長或兩三個 thread 競爭時結果可能相反。結論是**不要預設 adaptive 比較快，用你的負載量**。

## Condvar：為什麼一個計數器不夠？

[練習 D](./practice-d-futex-mutex-condvar.md) 會做一個只有一個計數器的 condvar：`wait` 記下計數器的值、放開 mutex、睡在那個值上；`signal` 把計數器加一並叫醒一個。它短小、好用，也是 glibc 舊版與許多其他函式庫的近親。但它守不住一條規則。

POSIX 要求 `signal` 至少解除一個「**呼叫當下已經被阻塞**」的 thread。看這個交錯：

```text
W1（先到）              S                      W2（後到）
讀 seq=5，睡
                       seq = 6
                       （被搶占）
                                              讀 seq=6，睡在同一個 futex 上
                       futex_wake(1) ─────→   若 kernel 叫醒的是 W2
仍在睡
```

W2 在 signal 之後才到，不該拿走這次喚醒。實務上 kernel 大致先到先醒，通常會選中 W1；但 futex 的介面不保證順序，real-time 優先權也會改變它。如果 W1 和 W2 等的是不同條件，W2 醒來發現不關它的事又睡回去，W1 的喚醒就消失了。

另外，32 位元計數器有 ABA 風險（Ch 33 的「進階」提過）。glibc 2.25 重寫 condvar，目標就是同時解決這兩件事。

### 兩個群組

[`nptl/pthread_cond_wait.c`](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/pthread_cond_wait.c;hb=glibc-2.35) 有一段很長的設計註解，這裡是濃縮版。

每個 waiter 進來時，從 64 位元的 `__wseq` 領一個遞增的**位置**，這個位置就是先後順序的依據。既然 kernel 不保證先到先醒，glibc 就把 waiter 分成兩群，各用一個獨立的 futex word：

- **G1**：比較早到的一群，**只有它收得到 signal**。成員固定，不再加入新人。
- **G2**：新來的 waiter 一律進這裡，此時收不到 signal。

signal 的流程（[`nptl/pthread_cond_signal.c`](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/pthread_cond_signal.c;hb=glibc-2.35)）：

```text
沒有 waiter？ → 直接返回（不進 kernel）
取得 condvar 內部的鎖
G1 還有沒被 signal 的人？
   有 → 用 G1
   沒有 → 關閉 G1，等它的人離開 futex，把 G2 升級成新的 G1，舊 G1 的位置當新的 G2
          （G2 也是空的就放棄）
G1 的可用 signal 數加一，剩餘人數減一
釋放內部鎖，futex_wake(G1, 1)
```

因為 W2 屬於 G2，睡在**另一個** futex word 上，前面圖中的錯誤就不可能發生。

記憶體只有兩個 slot，G1 和 G2 輪流使用，不能動態配置更多，因為 condvar 可能放在 process 間共享的記憶體裡。`struct __pthread_cond_s` 的欄位如下（[`thread-shared-types.h`](https://sourceware.org/git/?p=glibc.git;a=blob;f=sysdeps/nptl/bits/thread-shared-types.h;hb=glibc-2.35)）：

| 欄位 | 意義 |
|---|---|
| `__wseq` | 下一個 waiter 的位置；最低位元表示哪個 slot 目前是 G2 |
| `__g1_start` | G1 從哪個位置開始；最低位元同樣是 G2 的 slot |
| `__g_signals[2]` | 各群可用的 signal 數（×2），最低位元是「已關閉」；**這是 waiter 睡的 futex word** |
| `__g_size[2]` | 各群還沒被 signal 的人數 |
| `__g_refs[2]` | 各群有多少人正在使用 futex，切換群組前要等它歸零 |
| `__wrefs` | waiter 總數（×8）加旗標，`pthread_cond_destroy` 靠它等人離開 |
| `__g1_orig_size` | G1 的初始人數；最低兩位元是內部鎖 |

### 親眼看到群組切換

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t c = PTHREAD_COND_INITIALIZER;
static int tickets;

static void peek(const char *when) {        // 同樣只供觀察，欄位是 glibc 2.35 的
    unsigned long long ws = c.__data.__wseq.__value64, g1 = c.__data.__g1_start.__value64;
    unsigned g2 = ws & 1;
    printf("%-20s 下一個位置=%llu G2=slot%u G1起點=%llu | G1剩餘size=%u G1可用signal=%u | waiter數=%u\n",
           when, ws >> 1, g2, g1 >> 1, c.__data.__g_size[g2 ^ 1],
           c.__data.__g_signals[g2 ^ 1] >> 1, c.__data.__wrefs >> 3);
}
static void *waiter(void *arg) {
    (void)arg;
    pthread_mutex_lock(&m);
    while (tickets == 0) pthread_cond_wait(&c, &m);
    tickets--;
    pthread_mutex_unlock(&m);
    return NULL;
}
static void give(void) {
    pthread_mutex_lock(&m); tickets++; pthread_mutex_unlock(&m);
    pthread_cond_signal(&c);
    usleep(50 * 1000);
}
int main(void) {
    pthread_t t[5];
    peek("初始");
    for (int i = 0; i < 3; i++) { pthread_create(&t[i], NULL, waiter, NULL); usleep(20 * 1000); }
    peek("3 個在等");
    give(); peek("第 1 次 signal");
    for (int i = 3; i < 5; i++) { pthread_create(&t[i], NULL, waiter, NULL); usleep(20 * 1000); }
    peek("又來 2 個");
    give(); peek("第 2 次 signal");
    give(); peek("第 3 次 signal");
    give(); peek("第 4 次 signal");
    give(); peek("第 5 次 signal");
    for (int i = 0; i < 5; i++) pthread_join(t[i], NULL);
}
```

```text
初始               下一個位置=0 G2=slot0 G1起點=0 | G1剩餘size=0 G1可用signal=0 | waiter數=0
3 個在等          下一個位置=3 G2=slot0 G1起點=0 | G1剩餘size=0 G1可用signal=0 | waiter數=3
第 1 次 signal     下一個位置=3 G2=slot1 G1起點=0 | G1剩餘size=2 G1可用signal=0 | waiter數=2
又來 2 個         下一個位置=5 G2=slot1 G1起點=0 | G1剩餘size=2 G1可用signal=0 | waiter數=4
第 2 次 signal     下一個位置=5 G2=slot1 G1起點=0 | G1剩餘size=1 G1可用signal=0 | waiter數=3
第 3 次 signal     下一個位置=5 G2=slot1 G1起點=0 | G1剩餘size=0 G1可用signal=0 | waiter數=2
第 4 次 signal     下一個位置=5 G2=slot0 G1起點=3 | G1剩餘size=1 G1可用signal=0 | waiter數=1
第 5 次 signal     下一個位置=5 G2=slot0 G1起點=3 | G1剩餘size=0 G1可用signal=0 | waiter數=0
```

跟著讀一遍：

- 前 3 個 waiter 領到位置 0、1、2，都在 G2（slot0）。G1 是空的。
- 第 1 次 signal 發現 G1 空了，切換：slot0 變成 G1，G2 換到 slot1。三個人扣掉被叫的一個，剩 2。
- 又來的兩個領到位置 3、4，進 slot1。此時 G1 的剩餘人數**沒有**增加。
- 第 2、3 次 signal 都給了 slot0 的老客人。第 4 次才再度切換，G1 起點變成 3。

「可用 signal」總是 0，是因為我等了 50 ms 才印，signal 早就被醒來的人領走了。

### 其他值得知道的行為

- **沒人在等時 signal 不進 kernel**：開頭就檢查 `__wrefs`。
- **broadcast 不再 requeue**：2.25 之前的實作會把等待者直接移到 mutex 的 futex 上，避免驚群。新版直接全部叫醒，讓他們去搶 mutex。網路上「glibc broadcast 用 requeue」的說法已經過時。
- **醒來後用 `__pthread_mutex_cond_lock` 重新上鎖**：它一律把 mutex 設成 2，理由和前面一樣：別的 waiter 可能正在等同一把鎖。

## 案例：遺失喚醒 bug 25847

2020 年 4 月，Qin Li 在 [Bug 25847](https://sourceware.org/bugzilla/show_bug.cgi?id=25847) 回報：.NET Core 的程式偶爾卡死，追到最後是 `pthread_cond_signal` 沒有叫醒任何該醒的人。回報者提到重現程式大約要跑 15–20 分鐘。

### 怎麼發生的

waiter 領 signal 時，只是對 `__g_signals[自己的 slot]` 做 CAS 減一。slot 只有兩個，會輪流重複使用。於是可能發生：

```text
1. 老 waiter A 屬於某一代 G1（slot 0），被 signal 了，但還沒來得及去領就被搶占。
2. 別的 thread 繼續 wait / signal，群組切換了兩次，slot 0 又成為「新一代」G1。
3. A 醒來，在 slot 0 看到一個可用的 signal，把它領走。那其實是給新一代 waiter 的。
```

設計者知道這件事，原始碼稱為 **stealing（偷 signal）**。A 領走後會檢查 `__g1_start`，發現自己的位置早就過期，於是「保守地補一個 signal 回去」並叫醒一個人。註解的說法是：就算補錯了，頂多造成一次假喚醒。

bug 就在這句話。補回去的 signal 可能是**多餘的**，因為 A 其實沒有偷到現任 G1 的。多出來的 signal 讓該群的某個 waiter 提早醒來離開，但 `__g_size` 沒有跟著減少。於是這一群的帳目是「還有 1 個人沒被 signal」，實際上人都走光了。下一次 `pthread_cond_signal` 看到 G1 還有人，就把 signal 投給這個空的群組，而真正在等的人在 G2 裡，**永遠收不到**。

```text
              __g_size[G1]=1（帳上還有人）      實際：G1 沒人
signal() ───→ 投進 G1，叫醒 0 個               G2 裡的 W 繼續睡   ← lost wakeup
```

### 修復過程

| 時間 | 事件 |
|---|---|
| 2020-04 | 回報 |
| 2020-10 | Malte Skarupke 用 TLA+ 模型檢查找到最短的重現路徑（見延伸閱讀） |
| 2020–2021 | Ubuntu 在自己的套件加上一行的緩解：懷疑偷錯時改成 `broadcast`，叫醒所有人 |
| 2025-01 | 上游修好，列在 **glibc 2.41** 的 NEWS；作法是重新設計 signal 的計數方式，拿掉補 signal 的程式碼與 `__g_refs` 的等待 |
| 之後 | 上游移植回 2.38、2.39、2.40 的 release 分支。維護者在 2026-03 的留言表示，2.37 以前的分支沒有移植 |

本課的 Ubuntu 22.04 是 2.35，那我們有沒有這個 bug？不要只看版本號，看你手上的二進位檔。官方 2.35 的原始碼在 `wait` 主流程補 signal 之後只有一個 `futex_wake`；而 Ubuntu 的 `libc.so.6` 反組譯出來是：

```bash
objdump -d /lib/x86_64-linux-gnu/libc.so.6 --no-show-raw-insn \
  | awk '/<pthread_cond_wait@@GLIBC_2.3.2>:/{p=1} p&&/^$/{exit} p' | grep -B3 broadcast
```

```text
   938cf:	cmp    $0xfffffffffffff000,%rax
   938d5:	ja     93a9b <pthread_cond_wait@@GLIBC_2.3.2+0x34b>
   938db:	mov    %rbp,%rdi
   938de:	call   92d10 <pthread_cond_broadcast@@GLIBC_2.3.2>
```

多了一個 `pthread_cond_broadcast` 呼叫，和 Ubuntu 的一行緩解相符。這是我從反組譯推論的，不是從套件變更紀錄讀到的（`mtlab` 容器裡 Ubuntu 24.04 的 2.39 也看得到同樣的呼叫）。我沒有在本機重現這個 bug。

### 能學到什麼

1. **「頂多是假喚醒」要連同所有帳目一起檢查**。單看喚醒次數沒錯，錯的是人數統計。invariant（[Ch 12](./12-invariants.md)）應該是「`__g_size` 等於這群中實際還在等的人數」，補 signal 的那一刻它就破了。
2. **壓力測試跑幾分鐘通過不算證明**。模型檢查（[Ch 23](./23-model-checking.md)）窮舉小規模的交錯，反而直接找到。
3. **升級有風險**：修復改變了結構內容的意義。有些程式把 condvar 存在檔案映射裡跨版本使用，因此維護者對移植回舊版很謹慎。

應用程式該做的防護：每次修改條件後該 signal 就 signal，不要假設「少叫一次沒關係」；卡死的代價很高時，使用帶期限的等待並在逾時後重查條件，把永久 hang 變成一次延遲。

## 對比與取捨

| 實作 | mutex | condvar | 取捨 |
|---|---|---|---|
| glibc 2.35 | 三態 futex，不公平，可選 adaptive | 雙群組 | 語意嚴謹，結構大（mutex 40 bytes、condvar 48 bytes），複雜 |
| 練習 D 的版本 | 三態 futex | 單一計數器 | 各 4 bytes，容易論證；有前述的理論缺陷 |
| WebKit `WTF::Lock` | 1 byte，等待佇列放在全域表（parking lot） | 同樣靠 parking lot | 鎖極小，適合每個物件一把 |
| Linux kernel `mutex` | 記錄 owner，持鎖者正在執行時自旋 | wait queue | 能得知持鎖者是否在 CPU 上，user space 做不到 |

最後一列點出 adaptive mutex 的先天限制：glibc 不知道持鎖者是在執行還是被搶占，只能猜次數。

## 踩雷集錦

1. **「mutex 很慢，因為要進 kernel」**：無競爭時完全不進 kernel。慢的是競爭，不是 mutex。
2. **「解鎖後，等最久的人會拿到鎖」**：普通 mutex 不公平，剛解鎖的 thread 常常馬上又搶到。需要公平就自己排隊（[Ch 32](./32-ticket-mcs-lock.md)）。
3. **「解鎖後就能立刻釋放 mutex 的記憶體」**：POSIX 允許在「確定沒有人會再用」時銷毀，glibc 也為此特別安排讀取順序。但如果別的 thread 還可能呼叫 `lock`，那是你的生命週期 bug。
4. **「可以讀 `__data.__lock` 判斷鎖的狀態」**：只能在除錯時看。欄位沒有相容性承諾，而且讀到的瞬間就過期了。
5. **「我的 glibc 是 2.35，所以一定有 / 沒有某個 bug」**：發行版會自行加 patch。要看套件版本與變更紀錄，必要時看反組譯。
6. **「把 recursive mutex 拿來和 condvar 用沒問題」**：`wait` 只會解鎖一次。外層還鎖著的話，沒有人能改條件，必然卡死。

## 進階：再往深一層

- **2.41 的新設計**：仍然有兩群，但 `__g_signals` 不再歸零，而是隨 `__g1_start` 持續遞增。waiter 看得出自己領的是哪一代，過期就直接離開，不需要「補回去」。對照 [2.41 的 `pthread_cond_wait.c`](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/pthread_cond_wait.c;hb=glibc-2.41)，很適合當閱讀練習。
- **Lock elision**：程式碼裡的 `ELISION` 分支利用 Intel TSX 交易記憶體，嘗試不真的上鎖。因為硬體漏洞與可靠性問題，許多處理器已停用 TSX；AMD 沒有實作它。讀原始碼時可以跳過。
- **`pthread_cond_t` 的跨程序共享**：需要同時把 mutex 和 condvar 設為 `PTHREAD_PROCESS_SHARED`。`__wrefs` 的最低位元記錄這件事，決定 futex 呼叫要不要加 private flag。

## 動手練習

1. 在 `mutexpeek.c` 中讓兩個 thread 同時等，觀察它們依序拿到鎖時 `lock` 的值，並解釋最後一個人解鎖時多做了什麼。
2. 把 `condpeek.c` 的一次 `signal` 換成 `broadcast`，先預測 `G1起點` 會變成多少，再執行。
3. 用 `gdb` 中斷一個卡在 `pthread_mutex_lock` 的程式，印出 `m.__data.__owner`，找到對應的 thread。
4. 用上面的 `objdump` 指令檢查你自己機器的 glibc，說明你看到了什麼、能推論到什麼程度。

## 本章重點整理

- glibc 的普通 mutex 是三態 futex：0 沒鎖、1 鎖住、2 鎖住且可能有人在睡；從慢路徑拿到鎖時一律留下 2。
- 快路徑各一個 atomic 指令，不公平但吞吐量高；adaptive 類型先自旋，次數依歷史平均調整。
- condvar 用位置編號加上兩個群組，保證後到的 waiter 拿不走先到者的 signal。
- bug 25847 是補償「偷 signal」時弄壞了人數統計，導致 signal 投進空的群組；上游在 2.41 修復，並移植到 2.38–2.40 分支。

## 自我檢核

- [ ] 不看筆記，能寫出三態 mutex 的 lock 與 unlock，並說明為什麼拿到鎖後要留下 2
- [ ] 面試官問「`pthread_mutex_lock` 會不會進 kernel」，你能給出有條件的完整回答
- [ ] 能畫出單一計數器 condvar 讓後到者搶走喚醒的交錯
- [ ] 能用一兩句話說明 25847 破壞了哪個 invariant
- [ ] 能判斷什麼時候**不**該用 adaptive mutex

## 延伸閱讀

### 論文

- **[Futexes Are Tricky](https://www.akkadia.org/drepper/futex.pdf)** — Ulrich Drepper
  - **讀哪裡**：第 4–6 節，從 mutex 到 mutex3 的演進；第 8 節說明 requeue 為什麼能減少驚群
  - **和本章的關聯**：`__lll_lock_wait` 就是 mutex3。論文沒有講 condvar，作者說那超出該文範圍

### 部落格 / 技術文章

- **[Using TLA+ in the Real World to Understand a Glibc Bug](https://probablydance.com/2020/10/31/using-tla-in-the-real-world-to-understand-a-glibc-bug/)** — Malte Skarupke（2020）
  - **這篇說什麼**：把 glibc 的 condvar 寫成 TLA+ 模型，找出 25847 的最短重現步驟
  - **讀哪裡**：「Detailed Walkthrough」的表格逐步對照本章的圖；TLA+ 語法可以略過
  - **為什麼值得讀**：作者就是後來上游修復的主要貢獻者
- **[Locking in WebKit](https://webkit.org/blog/6161/locking-in-webkit/)** — Filip Pizlo（WebKit blog，2016）
  - **讀哪裡**：先讀 parking lot 的介紹，再看公平性與自旋次數的實驗
  - **和本章的關聯**：同樣的問題、不同的取捨，可以對照 glibc 為什麼這樣選

### 一手紀錄與原始碼

- **[Bug 25847](https://sourceware.org/bugzilla/show_bug.cgi?id=25847)** — glibc Bugzilla
  - **讀哪裡**：第一則描述給出完整的交錯；最後十多則是移植回舊版的討論
- **[`pthread_cond_wait.c`（2.35）](https://sourceware.org/git/?p=glibc.git;a=blob;f=nptl/pthread_cond_wait.c;hb=glibc-2.35)**
  - **讀哪裡**：`__pthread_cond_wait_common` 上方的長註解，從 “This condvar implementation guarantees” 開始；先讀完它再看程式碼
  - **前提**：[Ch 28](./28-memory-orders.md) 的 acquire/release

看完別人的實作，換你自己寫一份，並用測試證明少了哪一行就會壞。

→ [練習 D：用 futex 寫出 mutex 與 condvar](./practice-d-futex-mutex-condvar.md)
