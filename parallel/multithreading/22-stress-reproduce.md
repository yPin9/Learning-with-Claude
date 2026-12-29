# Ch 22 — 壓力測試與穩定重現

> **目標**：把「一千次才出現一次」的 race 變成「每次都出現」，算得出測幾次才有意義，最後留下一個不靠運氣的回歸測試。

> **環境**：gcc 11.4，WSL2 Ubuntu 22.04，Ryzen 7 5700G（8 核 16 緒）。rr 5.7.0 在 [Ch 0](./00-environment-setup.md) 的 `mtlab` 容器內執行，並加 `--privileged`。

## 為什麼需要這個？

使用者回報：「一張票賣給了兩個人。」你在自己電腦跑一百次，全部正常。

[Ch 19](./19-thread-sanitizer.md) 的 TSan 也幫不上忙。看這段核心邏輯：

```c
if (read_stock() > 0) {     /* check：函式裡有拿鎖 */
    take_one();             /* act  ：函式裡也有拿鎖 */
}
```

每次存取都有鎖，所以**沒有 data race**。但兩個人可能都檢查到「還有 1 張」，再先後扣掉。這是 race condition（[Ch 4](./04-race-condition.md) 區分過兩者），叫 **check-then-act**：依據已經過期的答案動手。

工具看不出邏輯錯誤，只能讓錯誤真的發生。問題是怎麼讓它常常發生。

## 先建立直覺

把每次執行想成過馬路。危險路段就是檢查與動手之間那一小段：

```text
買家 A   檢查 ├─窗口─┤ 動手
買家 B            檢查 ├─窗口─┤ 動手
                  ▲
          B 的檢查要剛好落在 A 的窗口內，才會出事
```

窗口可能只有幾十奈秒，對方剛好在這時檢查的機率就很低。提高命中率有三個方向：

1. **把窗口撐寬**：在中間插入延遲。
2. **讓雙方同時抵達**：用 barrier 對齊起跑（[Ch 10](./10-barrier-once-tls.md)）。
3. **攪亂排程**：綁核心、塞滿 CPU、換一個排程器。

比喻的限制：真的排程不是均勻隨機的。有些交錯在你的機器上可能**永遠**不會自然出現，換一台卻天天發生。

## 放大競爭窗口

```c
#define _DEFAULT_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_barrier_t start;
static int stock, sold;
static enum { NONE, YIELD, SLEEP, RANDOM } mode;

/* 窗口放大器：放在「你懷疑會出事」的兩步之間 */
static void race_point(unsigned *seed)
{
    switch (mode) {
    case NONE:   break;
    case YIELD:  sched_yield(); break;
    case SLEEP:  usleep(100); break;
    case RANDOM: if (rand_r(seed) % 2) usleep(rand_r(seed) % 100); break;
    }
}

static int read_stock(void)
{
    pthread_mutex_lock(&m);
    int v = stock;
    pthread_mutex_unlock(&m);
    return v;
}

static void take_one(void)
{
    pthread_mutex_lock(&m);
    stock--;
    sold++;
    pthread_mutex_unlock(&m);
}

static void *buyer(void *arg)
{
    unsigned seed = (unsigned)(size_t)arg;
    pthread_barrier_wait(&start);
    if (read_stock() > 0) {          /* check */
        race_point(&seed);           /* 答案在這裡可能已經過期 */
        take_one();                  /* act */
    }
    return NULL;
}

int main(int argc, char **argv)
{
    int trials = argc > 1 ? atoi(argv[1]) : 1000;
    const char *s = argc > 2 ? argv[2] : "none";
    int bad = 0;

    mode = !strcmp(s, "yield") ? YIELD : !strcmp(s, "sleep") ? SLEEP
         : !strcmp(s, "random") ? RANDOM : NONE;
    pthread_barrier_init(&start, NULL, 2);
    for (int i = 0; i < trials; i++) {
        pthread_t a, b;
        stock = 1;
        sold = 0;
        pthread_create(&a, NULL, buyer, (void *)(size_t)(2 * i + 1));
        pthread_create(&b, NULL, buyer, (void *)(size_t)(2 * i + 2));
        pthread_join(a, NULL);
        pthread_join(b, NULL);
        bad += sold > 1;             /* 一張票賣了兩次 */
    }
    printf("%-6s 超賣 %d / %d\n", s, bad, trials);
    return bad != 0;
}
```

`race_point` 是這章的主角：正式版什麼都不做，測試時才延遲。每次試驗都重新建立兩個 thread，用 barrier 對齊起跑。各跑 3 輪，每輪 2000 次：

| 模式 | 超賣次數（3 輪） | 大約比例 |
|---|---|---|
| `none` | 4、2、4 | 0.2% |
| `yield` | 266、701、1212 | 13–61%，很不穩定 |
| `random` | 971、972、968 | 49% |
| `sleep` | 1937、1956、1956 | 97% |

（你的數字會不同。）同一個 bug，從千分之二變成幾乎每次。幾個觀察：

- **`sleep` 最有效**，因為 100 微秒比原本的窗口長好幾個數量級。但它只試一種交錯：「兩人都檢查完才動手」。
- **`random` 命中率較低，涵蓋的交錯較多**。不確定 bug 長什麼樣子時用它，並印出 seed。
- **`yield` 的效果不可預測**。`sched_yield` 只是請排程器考慮換人；核心有空時，往往馬上又輪回自己。

### 注入點放在哪裡

放在「讀了共享狀態」和「依它行動」之間，以及放開一把鎖、還沒拿下一把的中間。放在 critical section **裡面**通常沒用，因為別人本來就進不來；例外是找 deadlock，要放在兩次 lock 之間，像 [Ch 21](./21-gdb-multithread.md) 的 `bank.c`。

## 底層機制：是誰決定交錯？

兩個 thread 要出事，必須真的重疊，或在窗口中間被換下來：

```text
多核心：   core 1  A檢查──窗口──A動手
           core 2     B檢查──窗口──B動手        靠兩顆核心真的同時跑

單核心：   core 1  A檢查 ║ B檢查  B動手 ║ A動手
                         ▲              ▲
                   context switch 剛好落在窗口裡
```

單核心時，沒有延遲的程式要靠計時器中斷剛好打在那幾十奈秒上（[Ch 5](./05-scheduling-context-switch.md)），非常罕見。但只要窗口裡有一個會讓出 CPU 的動作，換人就幾乎是必然的。用 `taskset` 把程式綁在一顆 CPU 上實測：

```text
$ taskset -c 3 ./ticket 2000 none      （每種模式的 3 輪結果合併列出）
none   超賣 0、0、0 / 2000
yield  超賣 2000、1997、1999 / 2000
random 超賣 985、974、993 / 2000
sleep  超賣 1950、1956、1986 / 2000
```

`yield` 從不穩定變成接近 100%：只有一顆核心時，讓出就等於換對方跑。而 `none` 變成 0。所以：

- **只在單核心環境測試，會讓真正的並行 bug 消失**。小型 CI 機器或限制 1 CPU 的容器就是這種環境。
- 綁單核心加上 `yield` 注入，是便宜又穩定的重現組合。

### Oversubscription：讓 thread 比核心多

讓可執行的 thread 遠多於核心，排程器就得一直換人，換人點也更可能落在窗口裡。`burn.c` 開 n 個只燒 CPU 的 thread：

```c
/* 製造 oversubscription：開 n 個只燒 CPU 的 thread，s 秒後結束 */
#include <pthread.h>
#include <stdlib.h>
#include <unistd.h>

static void *burn(void *arg)
{
    volatile unsigned long *x = arg;
    for (;;)
        ++*x;
    return NULL;
}

int main(int argc, char **argv)
{
    int n = argc > 1 ? atoi(argv[1]) : 16;
    int s = argc > 2 ? atoi(argv[2]) : 5;
    unsigned long *slots = calloc((size_t)n, 64);   /* 每人一條 64-byte cache line */
    for (int i = 0; i < n; i++) {
        pthread_t t;
        pthread_create(&t, NULL, burn, (char *)slots + (size_t)i * 64);
    }
    sleep((unsigned)s);
    return 0;                       /* 結束 process 就會帶走所有 thread */
}
```

```text
$ ./burn 32 9 &  ./ticket 2000 none     （3 輪）
none   超賣 12 / 2000
none   超賣 0 / 2000
none   超賣 0 / 2000
```

老實說，這次**沒有穩定的效果**。這個窗口太短，換人很少剛好落在裡面，而且兩個買家可能根本沒同時在跑。oversubscription 對「假設某件事很快做完」的 bug 比較有用，對奈秒級窗口則不如直接注入延遲。別因為聽說有效就照做，先量。

### TSan 版本身就是放大器

```text
$ setarch -R ./ticket_t 2000 none       （-fsanitize=thread 編譯，3 輪）
none   超賣 167 / 2000
none   超賣 161 / 2000
none   超賣 188 / 2000
```

TSan 沒有輸出任何報告，因為真的沒有 data race。但插樁讓每一步變慢，窗口變寬，命中率從 0.2% 升到 8% 左右。所以 TSan 版的測試也要**檢查結果**，別只看有沒有報告。

LLVM 在 2026 年加入 adaptive delay：`TSAN_OPTIONS=enable_adaptive_delay=1` 會在 atomic、mutex 等同步點自動注入延遲，等於內建的 `race_point`。本課的 gcc 11、clang 14、clang 18 都沒有這個選項（**未實測**，依 LLVM 官方文件）。

## 要跑幾次才夠？

假設每次試驗獨立，出錯機率是 p。連跑 N 次都沒看到的機率是 (1−p)^N。

- p = 0.2%（上面的 `none`）：跑 100 次都沒事的機率是 0.998^100 ≈ 82%。「我跑了一百次都正常」幾乎沒有資訊。
- 想有 95% 的把握至少看到一次：N ≈ 3/p = 1500 次。

反過來用：跑 N 次都沒事時，95% 信心下只能說 **p 小於約 3/N**。這叫 rule of three，來自 ln(0.05) ≈ −3。跑一萬次全過，p 仍可能高達萬分之三。若一天執行一百萬次，那就是每天三百次。

前提是「獨立且條件相同」。同一台機器、同樣負載跑一百萬次，不能代表另一種 CPU。實際比例也會漂：同一支 `none`，另外跑 3 輪各 20000 次，得到 8、8、2 次。

所以壓力測試的價值不是證明沒有 bug，而是：**先確認它抓得到已知的 bug，再拿它檢查修正**。修正前 97% 失敗、修正後 2000 次全過，這個對比才有說服力。

## 從「常常出現」到「每次出現」

延遲終究是賭時間。知道確切的壞交錯之後，可以用 semaphore 把順序**排死**：

```c
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int stock = 1, sold;
static sem_t checked, may_act;           /* 只有測試版才有的兩道閘門 */

#ifdef FORCE
#define HOOK_AFTER_CHECK() do { sem_post(&checked); sem_wait(&may_act); } while (0)
#else
#define HOOK_AFTER_CHECK() ((void)0)
#endif

static void *buyer(void *arg)
{
    (void)arg;
#ifdef FIXED
    pthread_mutex_lock(&m);              /* 檢查和動作放進同一個 critical section */
    int ok = stock > 0;
    if (ok) {
        stock--;
        sold++;
    }
    pthread_mutex_unlock(&m);
    HOOK_AFTER_CHECK();
#else
    pthread_mutex_lock(&m);
    int ok = stock > 0;
    pthread_mutex_unlock(&m);
    HOOK_AFTER_CHECK();
    if (ok) {
        pthread_mutex_lock(&m);
        stock--;
        sold++;
        pthread_mutex_unlock(&m);
    }
#endif
    return NULL;
}

int main(void)
{
    pthread_t a, b;
    sem_init(&checked, 0, 0);
    sem_init(&may_act, 0, 0);
    pthread_create(&a, NULL, buyer, NULL);
    pthread_create(&b, NULL, buyer, NULL);
#ifdef FORCE
    sem_wait(&checked);                  /* 等兩個人都檢查完…… */
    sem_wait(&checked);
    sem_post(&may_act);                  /* ……才放行任何一個人動手 */
    sem_post(&may_act);
#endif
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("sold=%d stock=%d\n", sold, stock);
    return sold > 1;
}
```

| 編譯選項 | 200 次執行的結果 |
|---|---|
| 無（自然執行） | 超賣 0 次 |
| `-DFORCE` | 超賣 **200** 次，`sold=2 stock=-1` |
| `-DFORCE -DFIXED` | 超賣 0 次 |

這才是該留在專案裡的回歸測試：沒有 `sleep`，不怕機器快慢，每次都走同一條路。注意 hook 不能放在鎖裡面，否則第二個人進不來，測試自己就會卡死。

修正版的做法是把檢查和動作放進**同一個** critical section。`FIXED` 版仍然經過 hook，證明在同樣的壓迫下也不會錯。

## rr：錄下來，重播一百次

rr 記錄一次執行中所有不確定的因素（system call 的結果、訊號、thread 切換的時間點），之後可以一模一樣地重播，還能在 gdb 裡**倒著走**。抓到一次，就等於永遠抓到了。

它的做法是把所有 thread 排在**一顆核心**上輪流跑，並用 CPU 的效能計數器記錄「跑了幾個條件分支之後切換」。這帶來兩個後果：需要硬體計數器；而且**記錄時的交錯和平常不同**。

用一個「假設它很快做完」的 bug 來看：

```c
#include <pthread.h>
#include <stdio.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int config_loaded;                /* 由 m 保護，沒有 data race */

static void *loader(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&m);
    config_loaded = 1;
    pthread_mutex_unlock(&m);
    return NULL;
}

int main(void)
{
    pthread_t t;
    pthread_create(&t, NULL, loader, NULL);
    for (int i = 0; i < 200; i++)        /* 「印完 200 行，它一定載入好了吧」 */
        printf("banner %d\n", i), fflush(stdout);
    pthread_mutex_lock(&m);
    int ok = config_loaded;
    pthread_mutex_unlock(&m);
    pthread_join(t, NULL);
    fprintf(stderr, ok ? "ok\n" : "BUG: 設定還沒載入就開始用\n");
    return !ok;
}
```

`config_loaded` 有鎖保護，沒有 data race；錯在 main 沒有等待，而是猜時間。

| 執行方式 | `early` 出錯 | `ticket 1 none` 超賣 | `ticket 1 yield` 超賣 |
|---|---|---|---|
| 直接執行 | 每 500 次有 169、55、60 次 | 見前面的表 | 見前面的表 |
| `rr record` | 60 / 60 | 0 / 40 | 36 / 40 |
| `rr record --chaos` | 49 / 60 | 0 / 40 | 40 / 40 |

**chaos mode**（`--chaos`）會隨機調整 thread 的優先順序與執行時間片，把某些 thread 刻意餓一陣子。這張表的結論要小心讀：

- `early` 在 rr 下變成必現，靠的是單核心，不是 chaos。main 沒讓出 CPU，loader 就沒機會跑。chaos 有時反而讓 loader 先跑，錯得比較少。
- 窗口只有奈秒級的 `none`，兩種模式都沒抓到。**rr 不會自己找到所有 race**；先用注入提高機率，再讓 rr 錄。

常見用法是一直錄到失敗為止，再重播那一次：

```bash
# 容器：docker run --rm -it --privileged -v "$PWD":/work mtlab
for i in $(seq 100); do rr record --chaos ./ce > /dev/null || break; done
rr replay          # 進入 gdb，重播剛才失敗的那次
```

重播時可以倒退。停在印出 BUG 的那行，問「`config_loaded` 是什麼時候變的」（為了好讀，這次用 `-O0`；節錄）：

```text
(rr) break early.c:26
(rr) continue
Breakpoint 1, main () at early.c:26
(rr) print ok
$1 = 0
(rr) watch -l config_loaded
(rr) reverse-continue
Thread 2 hit Hardware watchpoint 2: -location config_loaded
Old value = 1
New value = 0
loader (arg=0x0) at early.c:11
11	    config_loaded = 1;
(rr) info threads
  1    Thread 26.26 (ce0) 0x00007ccc7c677b71 in __futex_abstimed_wait_common64
* 2    Thread 26.27 (ce0) loader (arg=0x0) at early.c:11
```

時間往回走，所以「舊值 1、新值 0」是反過來的。寫入發生時，Thread 1（main）已經睡在 `pthread_join` 裡，也就是它早就讀完設定了。凶手、時間、當時大家在做什麼，一次問清楚。

### 在這台 AMD 機器上的實際狀況

每次執行 rr 5.7.0 都會先警告：

```text
On Zen CPUs, rr will not work reliably unless you disable the hardware SpecLockMap optimization.
For instructions on how to do this, see https://github.com/rr-debugger/rr/wiki/Zen
```

這個 CPU 功能會讓計數器在有 lock 類指令時數得不準，而 rr 靠計數器決定在哪裡切換。實測符合警告：

| 每個 trace 錄一次、重播一次，各 10 組 | 重播成功 |
|---|---|
| `early` | 10 / 10 |
| `ticket 100 none` | 10 / 10 |
| `ticket 1000 none` | **4 / 10** |

失敗時 rr 直接中止，訊息長這樣：

```text
ticks mismatch for 'SYSCALL: clone'; expected 70804, got 70802
```

（tick 就是它數的條件分支。）只差 2 個，rr 就知道重播已經不是同一次執行，寧可停下來。錄得越長、鎖操作越多，越容易踩到。

依 rr 的 wiki，解法是以 root 執行 `scripts/zen_workaround.py` 修改 CPU 的 MSR（控制暫存器），重開機或休眠後要重做。這會改變整台機器的設定，本課**沒有套用，也未實測**在 WSL2 的虛擬機裡是否允許。所以這台機器上：把 rr 當成「試試看，重播成功就賺到」。要當主力工具，請用 rr wiki 列出的支援環境。

## 對比與取捨

| 方法 | 命中率 | 能重播嗎 | 適合 |
|---|---|---|---|
| 原樣跑很多次 | 低 | 不能 | 估計自然發生率 |
| sleep / random 注入 | 高 | 不能，但常常再出現 | 已有懷疑的位置 |
| 單核心 + `yield` | 高 | 大致可以 | check-then-act 類 |
| 用 semaphore 排死 | 100% | 可以 | 已知交錯，做回歸測試 |
| rr（可靠的硬體上） | 不一定 | **可以，還能倒退** | 抓到一次就要查到底 |
| Model checking（[Ch 23](./23-model-checking.md)） | 範圍內全部 | 可以 | 小型核心演算法 |

為什麼不一開始就用 semaphore 排死？因為你要先知道壞的交錯長什麼樣子。順序是：注入找到它，gdb 或 rr 看懂它，最後排死它。

## 踩雷集錦

1. **「加 log 之後就不會發生，所以修好了」**：`printf` 內部有鎖又慢，會改變時序。這種一觀察就消失的 bug 俗稱 **heisenbug**。消失不等於修好。
2. **用 `sleep` 修 race**：把窗口移走，不是關掉。負載一高就回來。`sleep` 只能用來**製造** race。
3. **測試裡用 `sleep(1)` 等別的 thread「應該做完了」**：這就是 `early.c`。用條件變數或 join 等真正的事件。
4. **每次試驗只建立 thread、不對齊起跑**：建立 thread 要花數十微秒，第一個常常早就跑完。用 barrier。
5. **注入點留在正式版**：用編譯開關或環境變數控制，並確認預設是關的。
6. **CI 失敗就按重跑**：偶發失敗是最便宜的線索。先存下 seed、log 與 core，再重跑。

## 進階：再往深一層

- **PCT（Probabilistic Concurrency Testing）**：給每個 thread 隨機優先順序，再隨機挑幾個點降低優先順序。論文證明：n 個 thread、k 步、深度 d 的 bug，每次執行至少有 1/(n·k^(d−1)) 的機率命中。**深度**是觸發 bug 所需的順序限制數。多數常見的 bug 深度很小，所以隨機測試在實務上意外地有效。
- **受控排程**：CHESS 之類的工具攔截所有同步呼叫，自己決定下一步誰跑，系統化地試遍少量切換的交錯。這是壓力測試和 [Ch 23](./23-model-checking.md) 之間的橋。
- **用工具注入**：不想改 code，可以用 `LD_PRELOAD` 包住 `pthread_mutex_unlock`，放鎖後隨機睡一下。這等於在每個「放開鎖之後」都放了 `race_point`。
- **資安觀點**：攻擊者做的事一模一樣，只是目的相反。他們也在想辦法撐寬窗口。見 [Ch 43](./43-concurrency-vulnerabilities.md)。
- **面試常問**：「怎麼測試多執行緒程式？」別只回答「跑很多次」。講三層：TSan 抓 data race、注入與壓力測試抓邏輯 race、對核心演算法做論證或 model checking。

## 動手練習

1. 把 `ticket.c` 的 barrier 拿掉，重跑 `none` 與 `sleep`。先預測哪一個受影響較大。
2. 修好 `ticket.c`，讓四種模式都是 0。確認你的修正沒有把 `race_point` 一起移到窗口外，那樣測試會失去意義。
3. 某測試每 5000 次失敗 1 次。要有 95% 把握確認修正有效，至少要連續通過幾次？寫下你的假設。

## 本章重點整理

- 重現 race 靠三件事：撐寬窗口、對齊起跑、攪亂排程。每種手法都要量過才知道有沒有用。
- 跑 N 次沒事，只能說出錯率大約小於 3/N；測試要先證明抓得到已知的 bug。
- 找到壞交錯後，用同步原語排死它，留下不靠時間的回歸測試。

## 自我檢核

- [ ] 為什麼 TSan 對 `ticket.c` 一聲不吭？用 data race 與 race condition 的定義回答
- [ ] 綁單核心時，`none` 變成 0 而 `yield` 變成接近 100%，解釋兩者的原因
- [ ] 同事說「我跑一千次都過」，你會怎麼解讀這個數字？
- [ ] 想一個你遇過的偶發測試失敗，窗口可能在哪裡？你會把注入點放在哪？

## 延伸閱讀

### 論文

- **[Finding and Reproducing Heisenbugs in Concurrent Programs](https://www.usenix.org/legacy/event/osdi08/tech/full_papers/musuvathi/musuvathi_html/index.html)** — Musuvathi 等人（OSDI 2008）
  - **核心貢獻**：CHESS，接管排程並系統化探索交錯
  - **讀哪裡**：前面說明動機與整體架構的部分；讀完本章就看得懂
- **[A Randomized Scheduler with Probabilistic Guarantees of Finding Bugs](https://people.cs.rutgers.edu/~sn349/papers/asplos2010.pdf)** — Burckhardt、Kothari、Musuvathi、Nagarakatte（ASPLOS 2010）
  - **和本章的關聯**：PCT 的原始論文。先讀 bug depth 的例子，再看機率下界
- **[Engineering Record And Replay For Deployability](https://arxiv.org/abs/1705.05937)** — O'Callahan 等人（USENIX ATC 2017 論文的延伸報告）
  - **讀哪裡**：rr 的設計一節，說明為什麼要單核心與計數器

### 部落格與文件

- **[Introducing rr Chaos Mode](https://robert.ocallahan.org/2016/02/introducing-rr-chaos-mode.html)** — Robert O'Callahan（rr 作者，2016）
  - **為什麼值得讀**：記錄作者試過哪些失敗的策略，才找到有效的優先順序做法
- **[rr wiki：Zen](https://github.com/rr-debugger/rr/wiki/Zen)** — AMD 使用者必讀，列出驗證過的 CPU 與每種解法的副作用

機率再高，也只是「看過很多交錯」。對一小段關鍵程式，我們可以要求更多：每一種交錯都看過。

→ [Ch 23 Model checking：窮舉所有交錯](./23-model-checking.md)
