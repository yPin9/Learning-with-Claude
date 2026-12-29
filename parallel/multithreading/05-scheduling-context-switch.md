# Ch 5 — 排程與 context switch

> **目標**：能說出 kernel 根據什麼決定「下一個輪到誰」、執行緒在什麼情況下會離開 CPU，並且親手量出切換一次的代價，知道執行緒開太多會怎樣。

> **環境**：WSL2、kernel 6.18.58.1-microsoft-standard-WSL2（排程器為 EEVDF、`CONFIG_HZ=250`）、gcc 11.4.0、AMD Ryzen 7 5700G 8 核 16 緒。WSL2 是虛擬機，本章的時間數字會比實體機大，文中會說明。

## 為什麼需要這個？

[Ch 4](./04-race-condition.md) 一直在說「執行緒被切在中間」，但沒說是誰切的、什麼時候切。這一章補上。

最早的電腦一次跑一支程式，跑完才換下一支。程式等磁碟時，昂貴的 CPU 就閒著。後來的作業系統改成「等 I/O 時換別人上」，再後來加上定時器：就算你不等任何東西，時間到了也得讓位。這樣一來，一支寫壞的無窮迴圈就不會霸占整台機器。

對寫多執行緒程式的人，這帶來兩個必須接受的事實：

1. 你的執行緒可能在**任何兩條指令之間**被換下去。
2. 換人不是免費的。

## 先建立直覺

把 CPU 核心想成診間，執行緒是病人，排程器是護理師：

```text
         候診區（run queue）                       診間（CPU）
   ┌─────────────────────────┐                 ┌──────────────┐
   │  B    C    D            │ ── 叫號 ──────▶ │      A       │
   │ （準備好了，等著輪到）  │                 │  （執行中）  │
   └─────────────────────────┘                 └──────┬───────┘
          ▲            ▲                              │
          │            └──── 時間到，請先出來 ────────┤  非自願
          │                                           │
          │           ┌──────────────────┐            │
          └─ 報告好了 ┤ 去驗血（睡眠）   │ ◀──────────┘  自願
                      │ 等磁碟、等鎖     │   「我要等報告」
                      └──────────────────┘
```

離開診間有兩種原因：

- **自願**：病人說「我得先去驗血」。執行緒呼叫 `read`、`sleep`、等鎖，反正也沒事做，主動讓出。
- **非自願**：護理師說「時間到了，讓別人看一下」。執行緒還想繼續算，但被請出來。

每次換人，醫生都要收起上一份病歷、翻開下一份。這就是 **context switch**（情境切換）。

比喻的限制：診間不只一間（我們有 16 個），而且每間有**自己的**候診區。kernel 會視情況把病人移到比較空的那一區，這叫 load balancing（負載平衡）。

## 執行緒的三種狀態

| 狀態 | 意思 | `ps` 顯示 |
|---|---|---|
| 執行中 | 正在某個 CPU 上跑 | `R` |
| 可執行（runnable） | 準備好了，在排隊 | `R` |
| 睡眠 | 在等某件事（I/O、鎖、時間），不排隊 | `S` 或 `D` |

`ps` 把前兩種都顯示成 `R`，分不出來。`S` 可以被訊號叫醒，`D` 不行，通常是在等磁碟。

睡眠中的執行緒**完全不占 CPU**。一千條都在睡的執行緒，對排程器幾乎沒有負擔。真正造成競爭的是可執行的那些。

## 親眼看到自願與非自願

`getrusage` 可以查出一條執行緒被換下來幾次、各是哪一種。`sleeper` 睡 1000 次，`burner` 埋頭苦算：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <unistd.h>

static void report(const char *name) {
    struct rusage u;
    getrusage(RUSAGE_THREAD, &u);          /* 只算目前這條執行緒 */
    printf("%-8s 自願=%5ld  非自願=%5ld\n", name, u.ru_nvcsw, u.ru_nivcsw);
}

static void *sleeper(void *arg) {
    for (int i = 0; i < 1000; i++) usleep(100);     /* 每次睡都主動讓出 CPU */
    report(arg);
    return NULL;
}

static void *burner(void *arg) {
    volatile uint64_t x = 0;                        /* volatile：不讓迴圈被刪掉 */
    for (long i = 0; i < 500000000; i++) x = x + 1;
    report(arg);
    return NULL;
}

int main(void) {
    pthread_t s, b1, b2;
    pthread_create(&s, NULL, sleeper, "sleeper");
    pthread_join(s, NULL);
    pthread_create(&b1, NULL, burner, "burner1");
    pthread_create(&b2, NULL, burner, "burner2");
    pthread_join(b1, NULL);
    pthread_join(b2, NULL);
    return 0;
}
```

先把整支程式限制在一顆 CPU 上，兩個 burner 必須搶。`taskset -c 4` 的意思是「只准用 CPU 4」：

```bash
taskset -c 4 ./vol
```

```text
sleeper  自願= 1000  非自願=    0
burner1  自願=    0  非自願=   83
burner2  自願=    0  非自願=   83
```

睡 1000 次，恰好 1000 次自願切換。兩個 burner 從不讓位，全是被迫的，而且次數一樣多：輪流上場。

不限制 CPU 再跑一次，burner 各占一顆，幾乎不必輪流：

```text
sleeper  自願= 1000  非自願=    0
burner1  自願=    0  非自願=    3
burner2  自願=    0  非自願=    9
```

剩下的個位數，是系統裡其他程式偶爾要用那顆 CPU。

> 不改程式碼也查得到：`grep ctxt /proc/<pid>/status` 會顯示 `voluntary_ctxt_switches` 與 `nonvoluntary_ctxt_switches`。這是診斷效能問題的好起點：自願很多代表常在等待（I/O 或鎖），非自願很多代表 CPU 不夠分。

## 底層機制一：下一個輪到誰？

### 從 CFS 到 EEVDF

Linux 從 2.6.23（2007 年）到 6.5 用的是 **CFS**（Completely Fair Scheduler）。想法很優雅：記錄每條執行緒已經用了多少 CPU 時間，永遠挑用得**最少**的那條。

CFS 的弱點在於，它只管「總量公平」，不管「誰比較急」。播音樂的執行緒用不了多少 CPU，但每次都要很快輪到，否則聲音會斷。CFS 靠一堆經驗法則補救，越補越難懂。

6.6 起，kernel 換成 **EEVDF**（Earliest Eligible Virtual Deadline First）。名字很長，但拆開就是演算法本身：

1. **Eligible（有資格）**：先算每條執行緒「應得的」與「實際拿到的」CPU 時間之差，叫 **lag**。lag ≥ 0 表示系統沒虧待別人、你也沒超支，有資格上場。用超過的人先等著。
2. **Virtual Deadline（虛擬期限）**：每條執行緒要求一段時間片（slice）。要求越短，期限就越早。
3. **Earliest First**：在有資格的人裡，挑期限最早的。

用一個例子走一遍。三條執行緒，權重相同：

| 執行緒 | 應得 | 實得 | lag | 有資格？ | 時間片 | 虛擬期限 |
|---|---|---|---|---|---|---|
| 影片編碼 | 10 ms | 12 ms | -2 | 否 | 3 ms | （不考慮） |
| 音樂播放 | 10 ms | 9 ms | +1 | 是 | 1 ms | **較早** |
| 編譯 | 10 ms | 9 ms | +1 | 是 | 3 ms | 較晚 |

選中的是音樂播放。它沒有拿到更多 CPU 總量，只是把同樣的份額切成更小塊、更早拿到。（數字為示意；實際計算用依權重換算過的「虛擬時間」。）

想看你的執行緒目前的時間片，不需要 root：

```bash
grep -E 'slice|load.weight' /proc/self/sched
```

```text
se.load.weight                               :              1048576
se.slice                                     :              2800000
```

`se.slice` 的單位是奈秒，這台是 2.8 ms。這個預設值會隨 kernel 版本與 CPU 數量改變。

### 時間到了，誰來通知？

一個執行緒在跑純計算時，kernel 沒有在執行，它怎麼知道時間到了？靠硬體**定時器中斷**：

```text
你的執行緒                    kernel
   │ add
   │ mov
   │ cmp   ◀── 定時器中斷（每 1/250 秒 = 4 ms 一次）
   ┊            │ 這條的時間片用完了嗎？有別人在等嗎？
   ┊            │ 是 → 選下一條 → context switch
   ┊            ▼
   ┊       （別的執行緒在跑）
   ┊
   │ jne   ◀── 輪回來，從下一條指令接著跑，毫無所覺
   ▼
```

`CONFIG_HZ=250` 表示這台每秒 250 次中斷，間隔 4 ms。所以雖然時間片是 2.8 ms，要到下一次中斷才會被檢查，實際輪替的粒度是 4 ms 左右。稍後的實驗會量到這個數字。

這也回答了 Ch 4 的問題：中斷可以落在任何兩條指令之間，你的程式碼沒有「安全的位置」。

### nice：調整份額

nice 值從 -20 到 19，數字越大越「客氣」，分到的 CPU 越少。預設 0，一般使用者只能往上調。kernel 會把它換算成權重：

| nice | `se.load.weight` | 相對於 nice 0 |
|---|---|---|
| 0 | 1048576 | 1 |
| 5 | 343040 | 約 0.33 |
| 19 | 15360 | 約 0.015 |

每差一級，權重約差 1.25 倍。1.25 的 5 次方約等於 3.05，和表中 1048576 / 343040 ≈ 3.06 對得上。

驗證一下。兩條執行緒綁在同一顆 CPU，一條 nice 0、一條 nice 5，跑 3 秒：

```c
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

static atomic_int stop = 0;

struct job { int nice_val; double cpu_ms; };

static void *worker(void *arg) {
    struct job *j = arg;
    /* Linux 的 nice 是每條執行緒各自的（POSIX 規定是整個 process） */
    if (setpriority(PRIO_PROCESS, gettid(), j->nice_val) != 0) perror("setpriority");
    volatile uint64_t x = 0;
    while (!stop) x = x + 1;
    struct timespec ts;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts);     /* 這條執行緒真正用掉的 CPU 時間 */
    j->cpu_ms = ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
    return NULL;
}

int main(void) {
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(3, &set);
    sched_setaffinity(0, sizeof set, &set);          /* 之後建立的執行緒會繼承 */

    struct job a = {0, 0}, b = {5, 0};
    pthread_t ta, tb;
    pthread_create(&ta, NULL, worker, &a);
    pthread_create(&tb, NULL, worker, &b);
    sleep(3);
    stop = 1;
    pthread_join(ta, NULL);
    pthread_join(tb, NULL);
    printf("nice 0：%.0f ms，nice 5：%.0f ms，比例 %.2f\n", a.cpu_ms, b.cpu_ms, a.cpu_ms / b.cpu_ms);
    return 0;
}
```

```text
nice 0：2260 ms，nice 5：741 ms，比例 3.05
```

nice 只在**有人搶**的時候才有意義。CPU 閒著時，nice 19 的執行緒照樣能用滿整顆。

## 底層機制二：context switch 做了什麼？

```text
執行緒 A 在跑
   │
   │ 1. 進入 kernel（系統呼叫或中斷）
   │ 2. 把 A 的暫存器存進 A 的 kernel 資料結構
   │ 3. 排程器選出 B
   │ 4. 若 A、B 屬於不同 process：切換位址空間（換 page table）
   │ 5. 載入 B 的暫存器與 stack 指標
   │ 6. 返回使用者空間
   ▼
執行緒 B 從上次停下的地方繼續
```

代價分成兩種：

- **直接成本**：上面六步本身的時間。
- **間接成本**：B 上場後，cache 裡裝的是 A 的資料。B 要重新把自己的資料從記憶體搬進來，開頭會跑得特別慢。這筆帳不會出現在「切換」的帳單上，卻可能更貴。

同一個 process 的兩條執行緒互換，第 4 步可以省略。常聽到「thread 切換比 process 便宜」，就是指這個。到底差多少，量了才知道。

## 量測：一次切換要多久？

經典做法是**打乒乓**：兩條執行緒綁在同一顆 CPU，用兩條 pipe 互傳一個 byte。A 送出後 `read` 睡著，kernel 只能換 B 上場；B 回傳後睡著，又換回 A。每一趟來回恰好兩次切換。

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define ROUNDS 20000

static int ab[2], ba[2];                   /* 兩條 pipe：A→B 與 B→A */

static void pin(int cpu) {
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    if (sched_setaffinity(0, sizeof set, &set) != 0) {   /* 0 = 呼叫者自己這條 */
        perror("sched_setaffinity");
        exit(1);
    }
}

static void pong(int cpu) {
    char c;
    pin(cpu);
    for (int i = 0; i < ROUNDS; i++)
        if (read(ab[0], &c, 1) != 1 || write(ba[1], &c, 1) != 1) exit(1);
}

static void *pong_thread(void *arg) { pong(*(int *)arg); return NULL; }

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "用法: %s thread|process <CPU a> <CPU b>\n", argv[0]);
        return 1;
    }
    int cpu_a = atoi(argv[2]), cpu_b = atoi(argv[3]);
    int use_thread = strcmp(argv[1], "thread") == 0;
    char c = 'x';
    pthread_t t;
    pid_t pid = -1;

    if (pipe(ab) != 0 || pipe(ba) != 0) return 1;
    if (use_thread) {
        pthread_create(&t, NULL, pong_thread, &cpu_b);
    } else if ((pid = fork()) == 0) {
        pong(cpu_b);
        _exit(0);
    }
    pin(cpu_a);

    struct timespec s, e;
    clock_gettime(CLOCK_MONOTONIC, &s);
    for (int i = 0; i < ROUNDS; i++)
        if (write(ab[1], &c, 1) != 1 || read(ba[0], &c, 1) != 1) return 1;
    clock_gettime(CLOCK_MONOTONIC, &e);

    if (use_thread) pthread_join(t, NULL);
    else waitpid(pid, NULL, 0);

    double ns = (e.tv_sec - s.tv_sec) * 1e9 + (e.tv_nsec - s.tv_nsec);
    printf("%.0f\n", ns / ROUNDS);         /* 一趟來回的 ns */
    return 0;
}
```

一趟來回包含兩次 `write`、兩次 `read` 和兩次切換。要扣掉 pipe 本身的成本，再寫一支對照程式：同一條執行緒自己寫、自己讀，完全不切換。

```c
/* pipecost.c 的主迴圈：寫一個 byte 再讀回來，執行一百萬次取平均 */
for (int i = 0; i < ROUNDS; i++)
    if (write(p[1], &c, 1) != 1 || read(p[0], &c, 1) != 1) return 1;
```

（完整程式就是把 `pingpong.c` 的計時骨架搬來，只留一條 pipe、拿掉第二條執行緒。）

編譯後這樣跑，CPU 0、1 是同一個實體核心，0、2 是不同核心：

```bash
./pingpong thread 0 0      # 兩條執行緒，同一顆 CPU
./pingpong process 0 0     # 兩個 process，同一顆 CPU
./pingpong thread 0 1      # 同一核心的兩個硬體執行緒
./pingpong thread 0 2      # 不同核心
taskset -c 0 ./pipecost    # 對照組：不切換
```

每次量測挑當時空閒的 CPU，各取 6 到 7 次的中位數：

| 設定 | 一趟來回 |
|---|---|
| 對照組：一次 write + read，不切換 | 1.70 µs |
| thread，同一顆 CPU | 7.34 µs |
| process，同一顆 CPU | 8.34 µs |
| thread，同核心的兩個硬體執行緒 | 71 µs |
| thread，不同核心 | 70 µs |

來算帳。一趟來回有兩組 write + read，剩下的是兩次切換：

```text
thread ：(7.34 − 2 × 1.70) / 2 ≈ 2.0 µs
process：(8.34 − 2 × 1.70) / 2 ≈ 2.5 µs
```

- **一次切換約 2 微秒**（含睡下與喚醒的處理）。這是 WSL2 的數字，實體機的公開量測多在 1 到 2 微秒。拿這段時間做 [Ch 1](./01-why-concurrency.md) 的 xorshift 計算，可以跑一千多步。
- **process 只貴了約 0.5 微秒**。換位址空間確實有代價，但在這個測試裡不是主角。別為了「thread 切換比較便宜」這個理由選擇 thread，真正的理由是共用資料方便。
- 這裡的兩條執行緒幾乎沒有自己的資料，所以量到的只有**直接成本**。處理大量資料的程式還要加上 cache 變冷的損失。

最後兩列最反直覺：放在**不同** CPU 上反而慢了將近 10 倍。因為這時量到的已經不是切換，而是「叫醒一顆睡著的 CPU」。對方在等待時，它那顆 CPU 沒別的事做，會進入省電的閒置狀態，叫醒它要跨 CPU 發通知。在虛擬機裡，這個過程可能還要經過 hypervisor，我們推測這是 70 微秒的主要來源，沒有進一步拆解；實體機上的差距應該小得多。

## Affinity：把執行緒固定在某些 CPU

**CPU affinity**（親和性）是一條執行緒「允許在哪些 CPU 上跑」的名單。預設是全部。設定方式有三種：

| 方式 | 用在 |
|---|---|
| `taskset -c 0,2 ./prog` | 不改程式，從外面限制 |
| `sched_setaffinity(tid, ...)` | 程式內，Linux 專屬，`0` 代表自己 |
| `pthread_setaffinity_np(t, ...)` | 程式內，以 `pthread_t` 指定；`np` 表示 non-portable |

新執行緒會**繼承**建立者的名單，所以 `taskset` 對整支程式有效。

釘住（pin）的好處是 cache 裡的資料不必跟著搬家，量測結果也比較穩定。壞處是你綁死了排程器的手：你選的 CPU 正忙時，就算隔壁空著，執行緒也只能等。

我們的建議：**做量測時釘，正式程式預設不要釘**，除非你有數據證明它有幫助。綁定時也要看 [Ch 0](./00-environment-setup.md) 的 `lscpu -e`，CPU 0 和 1 是同一個實體核心，把兩條計算型執行緒綁在它們上面，是在互搶運算單元。

## Oversubscription：執行緒開太多

可執行的執行緒數超過 CPU 數，叫 **oversubscription**（超額訂閱）。它一定慢嗎？

實驗：總工作量固定（16 億步純計算），平均分給 n 條執行緒，看完成時間。核心部分如下，計算函式就是 [Ch 1](./01-why-concurrency.md) 的 `burn`：

```c
#define TOTAL 1600000000ULL               /* 總工作量固定，平均分給所有執行緒 */

static uint64_t steps;                    /* = TOTAL / n，建立執行緒前設定好 */

static void *worker(void *arg) {
    uint64_t x = 88172645463325252ULL;
    for (uint64_t i = 0; i < steps; i++) { x ^= x << 13; x ^= x >> 7; x ^= x << 17; }
    *(uint64_t *)arg = x;
    return NULL;
}
```

1 到 8 條時綁在不同實體核心，16 條以上不限制。各取 6 到 7 次的中位數：

| 執行緒數 | 完成時間 | 非自願切換（整個 process） |
|---|---|---|
| 1 | 2482 ms | 11 |
| 4 | 673 ms | 5 |
| 8 | 329 ms | 9 |
| 16 | 256 ms | 130 |
| 32 | 237 ms | 535 |
| 64 | 220 ms | 664 |
| 256 | 249 ms | 641 |
| 1024 | 269 ms | 538 |

結果可能和你聽過的不一樣：**純計算、互不相干的工作，開到 1024 條也沒有崩潰**。過了 CPU 數之後，曲線大致是平的，不再有明顯收穫。

算一下就懂：664 次切換，每次 2 微秒，總共約 1.3 毫秒，分攤在 16 顆 CPU 上，相對於 220 毫秒幾乎看不見。時間片是毫秒級，切換是微秒級，差了三個數量級。

32 與 64 條比 16 條還快一點，不要解讀成「多開有好處」。我們的機器上還有其他程式在跑，排程器依執行緒數分配份額，你派出的人越多，從別人那裡搶到的 CPU 就越多。

那為什麼大家都說不要開太多執行緒？因為真實的工作很少這麼單純：每條執行緒要占記憶體、會互相擠掉 cache，更重要的是，它們會**互相等待**。

### 真正的災難：空轉等待遇上超額訂閱

如果執行緒之間要互相等待，情況完全不同。下面兩條執行緒輪流交棒，等待方式是不停地檢查變數（空轉，spin）：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static atomic_int turn = 0;               /* 0 輪到 A，1 輪到 B */
static int rounds, use_yield;

static void play(int me) {
    for (int i = 0; i < rounds; i++) {
        while (turn != me)                /* 空轉等待，不睡覺 */
            if (use_yield) sched_yield();
        turn = !me;
    }
}

static void *b_side(void *arg) { (void)arg; play(1); return NULL; }

int main(int argc, char **argv) {
    rounds = argc > 1 ? atoi(argv[1]) : 100;
    use_yield = argc > 2;
    pthread_t t;
    struct timespec s, e;
    clock_gettime(CLOCK_MONOTONIC, &s);
    pthread_create(&t, NULL, b_side, NULL);
    play(0);
    pthread_join(t, NULL);
    clock_gettime(CLOCK_MONOTONIC, &e);
    double us = (e.tv_sec - s.tv_sec) * 1e6 + (e.tv_nsec - s.tv_nsec) / 1e3;
    printf("每次交棒 %.3f us\n", us / (2.0 * rounds));
    return 0;
}
```

各取 6 到 7 次的中位數：

| 設定 | 指令 | 每次交棒 |
|---|---|---|
| 兩個不同核心 | `taskset -c 6,8 ./spin 1000000` | 0.043 µs |
| 同核心的兩個硬體執行緒 | `taskset -c 6,7 ./spin 1000000` | 0.044 µs |
| **同一顆 CPU** | `taskset -c 6 ./spin 50` | **3958 µs** |
| 同一顆 CPU，加 `sched_yield` | `taskset -c 6 ./spin 50000 y` | 1.8 µs |

同一支程式，從 0.043 微秒變成 3958 微秒，慢了約九萬倍。

```text
一顆 CPU 上的空轉：
  A 交棒給 B，然後開始空轉等 B 交回來
  │
  │  但 B 沒有 CPU 可以用，因為 A 正占著它空轉
  │  kernel 看 A 很忙，不知道它在做白工
  │  ......約 4 ms......
  ▼
  定時器中斷，時間片用完，B 才終於上場
```

3958 微秒恰好接近 4 毫秒，就是前面說的 250 Hz 中斷間隔。每交棒一次，就浪費一整個時間片。

`sched_yield` 主動讓出 CPU，把代價降回一次切換的量級，1.8 微秒和前面算出的 2 微秒互相印證。

執行緒數超過 CPU 數時，正式程式裡的空轉鎖就會遇到同樣的事：握著鎖的人被換下去，其他人在 CPU 上空轉等他。這是 [Ch 31](./31-spinlock.md) 的核心問題。結論先記住：**可能要等很久的話，就該睡著等，不要空轉。**

## 對比與取捨

| 等待方式 | 等待期間占用 CPU | 醒來的延遲 | 適合 |
|---|---|---|---|
| 空轉 | 占滿一顆 | 極低，前提是對方正在別顆 CPU 上跑 | 等待極短，且執行緒數不超過 CPU 數 |
| 睡眠（pipe、鎖、futex） | 不占 | 微秒級 | 絕大多數情況 |
| 空轉一下再睡 | 短暫 | 介於兩者之間 | 很多鎖的實作，見 [Ch 34](./34-glibc-mutex-condvar.md) |

該開幾條執行緒？

- **計算型**：從 CPU 數開始試（`sysconf(_SC_NPROCESSORS_ONLN)`），再試實體核心數，量了再決定。
- **等待型**（網路、磁碟）：可以遠多於 CPU 數，因為大多數時間都在睡。上限通常由記憶體與管理成本決定。
- **混合型**：把兩種分開，各用自己的 thread pool。

## 踩雷集錦

1. **「執行緒越多越快」**：計算型工作超過 CPU 數之後就沒有收穫。有互相等待時，甚至會慢上好幾個數量級。
2. **「context switch 很貴，所以要不計代價避免」**：一次是微秒級。每秒切換幾千次，占比不到百分之幾。先量，再決定要不要在意。
3. **「用 `sleep` 或 `sched_yield` 來安排執行順序」**：排程器沒有承諾會照你想的順序。`sched_yield` 只是「我願意讓」，它可能馬上又選中你。要順序就用同步工具。
4. **「單核心機器或釘在一顆 CPU 上，就沒有 race」**：非自願切換可以落在任何兩條指令之間。Ch 4 已經實測過會錯。
5. **「nice 19 的程式一定很慢」**：沒人搶的時候，它照樣用滿 CPU。

## 進階：再往深一層

**即時排程政策。** 本章談的都是一般執行緒（`SCHED_OTHER`）。Linux 還有 `SCHED_FIFO` 與 `SCHED_RR`，優先順序高過所有一般執行緒，只要它們想跑，一般執行緒就得讓開。它們用在音訊、工業控制等場合，需要特殊權限。這也帶來新的問題：高優先的執行緒在等一把被低優先者握住的鎖，叫 priority inversion，見 [Ch 11](./11-deadlock-liveness.md)。

**kernel 內部的搶占模式。** 本章說「使用者程式的任何兩條指令之間都能被切換」，這點不受 kernel 設定影響。kernel 自己的程式碼能不能被中途切走，則由搶占模式決定。這台是：

```text
(none) voluntary full lazy
```

括號標出目前的選擇（讀取 `/sys/kernel/debug/sched/preempt`，需要 root）。none 代表 kernel 執行到一半時不會被強制換下，偏向吞吐量；full 偏向低延遲。

**用 perf 看切換。** 用 Ch 0 的 `mtperf` 映像可以數出一支程式引發的切換：

```bash
docker run --rm --privileged mtperf perf stat -e context-switches,cpu-migrations sleep 0.2
```

記得加 `--privileged`，否則會顯示 0。`cpu-migrations` 是被搬到另一顆 CPU 的次數。

## 動手練習

1. 對你的瀏覽器執行 `grep ctxt /proc/<pid>/task/*/status`，找出自願切換最多的執行緒，配合 `comm` 猜它在做什麼。
2. 把 `vol.c` 的兩個 burner 分別設成 nice 0 與 nice 10，釘在同一顆 CPU。先用權重約 1.25 的 10 次方預測 CPU 時間的比例，再驗證。
3. 把 `spin.c` 的執行緒數改成 32 條輪流交棒，在沒有 `taskset` 的情況下跑，觀察超過 16 條之後的變化。先把 `rounds` 設小一點。
4. 執行 `grep slice /proc/self/sched`，查你機器的時間片。再用 `zcat /proc/config.gz | grep CONFIG_HZ=` 查中斷頻率，預測 `spin.c` 釘在一顆 CPU 時的交棒時間。

## 本章重點整理

- 執行緒離開 CPU 分自願（要等待）與非自願（時間到）；從兩者的比例可以判斷瓶頸在哪。
- EEVDF 從「沒有超支」的執行緒裡挑虛擬期限最早的；定時器中斷讓 kernel 有機會收回 CPU。
- 切換有直接成本（微秒級）與間接成本（cache 變冷），後者取決於工作內容。
- 純計算的超額訂閱大多只是沒收穫；加上空轉等待，就會慢上幾個數量級。

## 自我檢核

- [ ] 不看筆記，畫出執行緒在「執行中、可執行、睡眠」之間轉換的圖，並標出觸發原因
- [ ] 能用自己的話解釋 eligible 與 deadline 各解決什麼問題
- [ ] 線上服務的非自願切換突然飆高，你會先懷疑什麼？自願切換飆高呢？
- [ ] 能說明乒乓測試為什麼要釘在同一顆 CPU，以及為什麼要扣掉 pipe 成本
- [ ] 同事想把 thread pool 開到 200 條來加速影像壓縮，你會怎麼回？

## 延伸閱讀

### 論文

- **[Quantifying The Cost of Context Switch](https://www.cs.rochester.edu/~kshen/papers/expcs2007.pdf)** — Chuanpeng Li、Chen Ding、Kai Shen，ExpCS 2007
  - **核心貢獻**：把切換成本拆成直接與間接兩部分，量出間接成本如何隨資料量變化。
  - **讀哪裡**：第 2 節的量測方法和本章的乒乓測試相同；接著看資料量超過 L2 cache 後的那張圖。
  - **注意**：硬體是 2007 年的，看趨勢，不要引用絕對數字。

### 官方文件

- **[EEVDF Scheduler](https://docs.kernel.org/scheduler/sched-eevdf.html)** — Linux kernel 文件
  - **讀哪裡**：整篇只有幾段，是 lag 與 virtual deadline 的官方說法，也說明睡眠的執行緒怎麼處理 lag。
- **[sched(7)](https://man7.org/linux/man-pages/man7/sched.7.html)** — Linux man-pages
  - **讀哪裡**：「The nice value」一節，說明每級約 1.25 倍，以及 Linux 的 nice 為什麼是每條執行緒各自的。
  - **注意**：這一頁描述預設排程器時寫的是 CFS，6.6 之後已改為 EEVDF。

### 部落格 / 技術文章

- **[An EEVDF CPU scheduler for Linux](https://lwn.net/Articles/925371/)** — Jonathan Corbet（LWN.net，2023）
  - **這篇說什麼**：用文字例子一步步推導 lag、eligible time 與 deadline，並交代 CFS 的不足。
  - **為什麼值得讀**：想弄懂本章那張三列的表格背後怎麼算，從這篇開始。
- **[Measuring context switching and memory overheads for Linux threads](https://eli.thegreenplace.net/2018/measuring-context-switching-and-memory-overheads-for-linux-threads/)** — Eli Bendersky（2018）
  - **讀哪裡**：前半的切換量測。作者在實體機上得到單次約 1.2–1.5 微秒，可以和本章的虛擬機數字對照。

Part 0 到此結束。你知道執行緒是什麼、怎麼開、為什麼會錯、什麼時候會被切換。下一步是動手修好它。

→ [Ch 6 Mutex 與 critical section](./06-mutex.md)
