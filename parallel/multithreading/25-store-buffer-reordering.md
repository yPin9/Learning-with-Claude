# Ch 25 — Store buffer 與重排

> **目標**：親手在 x86 上跑出「任何交錯都解釋不了」的結果，知道它來自 store buffer，並能分辨哪些重排是編譯器做的、哪些是 CPU 做的。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G（8 核 16 緒）。本章的次數每次執行都會不同。

## 為什麼需要這個？

到目前為止，我們分析並行程式的方法是「列出所有交錯」：把兩個 thread 的步驟像洗牌一樣混在一起，每一種洗法都檢查一遍。這個方法背後藏著一個假設：**每個 thread 的步驟按照程式順序發生，而且一發生，大家立刻看得到**。Lamport 在 1979 年把這種執行方式定義為 **sequential consistency（循序一致性，SC）**。

問題是真實的 CPU 不提供 SC。寫入一條別人持有的 cache line，要先等對方失效（[Ch 24](./24-cache-coherence.md) 量過，單程就要幾十 ns）。如果每次 store 都停下來等，CPU 大部分時間都在發呆。所以硬體在核心與 cache 之間放了一個佇列，store 先進佇列，核心繼續往下跑。這個佇列叫 **store buffer**。

單一 thread 感覺不到它存在。兩個 thread 互相觀察時，它就露餡了。

## 先建立直覺

想像兩個人各有一個寄件匣。你把「我舉手了」的信放進寄件匣，然後立刻抬頭看對方有沒有舉手。信還沒寄到，對方也做了同樣的事。結果兩個人都認為「對方沒舉手」。

```text
        Thread 0                         Thread 1
   X = 1   → 放進寄件匣             Y = 1   → 放進寄件匣
   r1 = Y  → 看到 0                 r2 = X  → 看到 0
   （稍後）信寄出，X 變成 1         （稍後）信寄出，Y 變成 1
```

這個比喻有一個限制：信件可能亂序到達，但 x86 的 store buffer 是**先進先出**的，信一定照順序寄出。

## 核心實驗：store buffering

這支四行的小程式叫 **SB（store buffering）**，是最有名的 **litmus test**，也就是用來試探 memory model 的極小並行程式（[Ch 30](./30-litmus-herd7.md) 會系統性地介紹）。

```text
初始 X = Y = 0
  Thread 0        Thread 1
  X = 1           Y = 1
  r1 = Y          r2 = X
問：最後可能 r1 == 0 且 r2 == 0 嗎？
```

先用交錯法推理。如果 `r1 == 0`，那麼「讀 Y」發生在「Y = 1」之前。把順序串起來：

```text
X=1  →  r1=Y(0)  →  Y=1  →  r2=X   所以 r2 必定讀到 1
```

反過來也一樣。六種交錯全部列出來，沒有任何一種給出 `0, 0`：

| 交錯順序 | r1 | r2 |
|---|---|---|
| X=1, r1=Y, Y=1, r2=X | 0 | 1 |
| X=1, Y=1, r1=Y, r2=X | 1 | 1 |
| X=1, Y=1, r2=X, r1=Y | 1 | 1 |
| Y=1, X=1, r1=Y, r2=X | 1 | 1 |
| Y=1, X=1, r2=X, r1=Y | 1 | 1 |
| Y=1, r2=X, X=1, r1=Y | 1 | 0 |

現在讓 CPU 回答。下面的程式跑兩百萬輪，每輪由 main 清零、發令、等兩個 worker 做完再統計。`go` 與 `done` 上的 acquire/release 是為了讓每一輪乾淨地分開，先當成「正確的發令槍」使用，[Ch 28](./28-memory-orders.md) 會完整解釋；這不影響現在的理解。`X`、`Y` 用 relaxed atomic，意思是「讀寫不可分割，但不要求任何順序」，在 x86 上就是普通的 `mov`。

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>

#ifndef FENCE
#define FENCE 0                       /* 0 只擋編譯器  1 mfence */
#endif
#define ROUNDS 2000000

static _Alignas(64) atomic_int X;     /* 各佔一條 cache line */
static _Alignas(64) atomic_int Y;
static _Alignas(64) int r1;
static _Alignas(64) int r2;
static _Alignas(64) atomic_int go;    /* 目前開到第幾輪 */
static _Alignas(64) atomic_int done;  /* 這輪有幾個 worker 做完 */

static inline void barrier_between(void) {
#if FENCE
    __asm__ volatile("mfence" ::: "memory");
#else
    __asm__ volatile("" ::: "memory");            /* 不產生指令，只擋編譯器 */
#endif
}

static void pin(int cpu) {
    cpu_set_t s;
    CPU_ZERO(&s);
    CPU_SET(cpu, &s);
    pthread_setaffinity_np(pthread_self(), sizeof s, &s);
}

static void wait_round(int i) {
    while (atomic_load_explicit(&go, memory_order_acquire) != i)
        ;
}

static void *thread0(void *p) {
    (void)p;
    pin(2);
    for (int i = 1; i <= ROUNDS; i++) {
        wait_round(i);
        atomic_store_explicit(&X, 1, memory_order_relaxed);
        barrier_between();
        r1 = atomic_load_explicit(&Y, memory_order_relaxed);
        atomic_fetch_add_explicit(&done, 1, memory_order_release);
    }
    return NULL;
}

static void *thread1(void *p) {
    (void)p;
    pin(4);
    for (int i = 1; i <= ROUNDS; i++) {
        wait_round(i);
        atomic_store_explicit(&Y, 1, memory_order_relaxed);
        barrier_between();
        r2 = atomic_load_explicit(&X, memory_order_relaxed);
        atomic_fetch_add_explicit(&done, 1, memory_order_release);
    }
    return NULL;
}

int main(void) {
    pthread_t a, b;
    long count[2][2] = {{0}};
    pin(6);
    pthread_create(&a, NULL, thread0, NULL);
    pthread_create(&b, NULL, thread1, NULL);
    for (int i = 1; i <= ROUNDS; i++) {
        atomic_store_explicit(&X, 0, memory_order_relaxed);
        atomic_store_explicit(&Y, 0, memory_order_relaxed);
        atomic_store_explicit(&done, 0, memory_order_relaxed);
        atomic_store_explicit(&go, i, memory_order_release);      /* 開跑 */
        while (atomic_load_explicit(&done, memory_order_acquire) != 2)
            ;
        count[r1][r2]++;
    }
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    for (int i = 0; i < 2; i++)
        for (int j = 0; j < 2; j++)
            printf("r1=%d r2=%d : %ld\n", i, j, count[i][j]);
    return 0;
}
```

幾個設計決策：

- **每個變數各佔一條 cache line**（`_Alignas(64)`），避免它們互相拖累而改變時序。
- **綁到 CPU 2、4、6**，本機上這三個編號屬於不同實體核心，兩個 worker 才會真的同時跑。
- **`__asm__ volatile("" ::: "memory")`** 是一段空的組語，告訴編譯器「記憶體可能被改過，不准把讀寫搬過這裡」。它不產生任何指令。這樣如果還看得到 `0, 0`，就不能怪編譯器。

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread sb.c -o sb
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DFENCE=1 sb.c -o sb_mfence
./sb
./sb_mfence
```

`./sb` 的真實輸出：

```text
r1=0 r2=0 : 4955
r1=0 r2=1 : 993073
r1=1 r2=0 : 999973
r1=1 r2=1 : 1999
```

兩百萬輪裡出現 4955 次「不可能」的結果。再跑兩次是 5857 與 5927 次。確認一下編譯器真的照順序輸出了指令：

```bash
objdump -d --no-show-raw-insn sb | sed -n '/<thread0>:/,/ret/p'
```

```text
    14a2:	movl   $0x1,0x2d14(%rip)        # 41c0 <X>
    14ac:	mov    0x2cce(%rip),%eax        # 4180 <Y>
    14b2:	mov    %eax,0x2c88(%rip)        # 4140 <r1>
```

（節錄。）store 在前、load 在後，機器碼的順序和 C 一致。所以重排是 CPU 做的。

`./sb_mfence` 的輸出：

```text
r1=0 r2=0 : 0
r1=0 r2=1 : 116729
r1=1 r2=0 : 113520
r1=1 r2=1 : 1769751
```

三次執行共六百萬輪，`0, 0` 一次都沒有。跑不出來不等於證明，但這次有 AMD 手冊背書：手冊第 2 冊 7.2 節用同一個例子說明，兩邊的 store 與 load 之間都放 `MFENCE` 時，兩個 load 不可能都讀到 0。

## 底層機制：它是怎麼運作的？

### x86-TSO 抽象機器

CPU 內部非常複雜，但程式設計者看得到的行為可以用一台小機器描述。Sewell 等人把它整理成 **x86-TSO**（Total Store Order）：

```text
   ┌────────────┐            ┌────────────┐
   │ HW thread 0│            │ HW thread 1│
   └─┬───▲────▲─┘            └─┬───▲────▲─┘
 store│   │load│load       store│   │load│load
      ▼   │    │                ▼   │    │
   ┌──────┴─┐  │             ┌──────┴─┐  │
   │ store  │  │             │ store  │  │      每個 HW thread 一個
   │ buffer │  │             │ buffer │  │      先進先出（FIFO）
   │ (FIFO) │  │             │ (FIFO) │  │
   └──────┬─┘  │             └──────┬─┘  │
          ▼    │                    ▼    │
   ┌───────────┴─────────────────────────┴──┐
   │  共享記憶體（含所有 cache，彼此 coherent）│
   └────────────────────────────────────────┘
```

規則有四條：

1. **store** 進入自己的 store buffer 尾端，指令就算完成。
2. buffer 頭端的 store 會在某個不確定的時刻寫進共享記憶體。
3. **load** 先查自己的 store buffer，有同位址的 store 就取最新那筆（這叫 **store forwarding**），沒有才讀共享記憶體。
4. **`mfence`** 要等自己的 store buffer 清空才能繼續；帶 **`lock`** 前綴的指令也有同樣效果，並且整個讀改寫期間獨佔記憶體。

真實晶片會更激進地亂序與猜測執行，再於猜錯時撤銷。x86-TSO 說的是：不管內部怎麼做，**看得到的結果**不會超出這台小機器。

### 用抽象機器走一遍 SB

```text
時間  Thread 0           buffer 0   共享記憶體   buffer 1   Thread 1
 │    X = 1              [X=1]      X=0 Y=0      []
 │                       [X=1]      X=0 Y=0      [Y=1]      Y = 1
 │    r1 = Y → 0         [X=1]      X=0 Y=0      [Y=1]
 │                       [X=1]      X=0 Y=0      [Y=1]      r2 = X → 0
 │    （buffer 排空）    []         X=1 Y=0      [Y=1]
 ▼                       []         X=1 Y=1      []         （buffer 排空）
```

從別的核心看，Thread 0 的「讀 Y」早於「寫 X」生效，所以我們說 store 與後面的 load 被**重排**了。這只是描述方式：load 沒有真的跳到前面，是 store 晚了才被看見。

加上 `mfence` 之後，「讀 Y」要等 `X=1` 進到共享記憶體。兩邊都這樣做，先完成排空的那一方必定會被後讀的那一方看見。

### x86 允許與禁止的重排

| 先 → 後（不同位址） | x86 會重排嗎 | 理由 |
|---|---|---|
| load → load | 不會 | 猜測執行若被發現會撤銷重做 |
| load → store | 不會 | store 在前面的 load 完成後才提交 |
| store → store | 不會 | store buffer 是 FIFO |
| **store → load** | **會** | store 還在 buffer，load 已經讀完 |

這張表適用於一般可快取記憶體上的普通讀寫。非暫存（non-temporal）store、write-combining 記憶體、字串指令有例外，一般應用程式碼不會碰到。

用 MP（message passing，先寫資料再設旗標）可以驗證「store → store 不重排、load → load 不重排」。把 SB 的 worker 換成這樣，其餘框架相同：

```c
/* writer */                                          /* reader */
atomic_store_explicit(&data, 1, memory_order_relaxed);    r1 = atomic_load_explicit(&ready, memory_order_relaxed);
cbarrier();                                               cbarrier();
atomic_store_explicit(&ready, 1, memory_order_relaxed);   r2 = atomic_load_explicit(&data, memory_order_relaxed);
```

`cbarrier()` 就是前面那段空組語。兩百萬輪的結果：

```text
ready=0 data=0 : 774715
ready=0 data=1 : 258330
ready=1 data=0 : 0
ready=1 data=1 : 966955
```

「看到旗標卻看不到資料」是 0 次。在 ARM 上這個結果是允許出現的，[Ch 29](./29-fences-x86-arm.md) 會談。

### Coherence 不是 consistency

一個流傳很廣的說法是「因為各核心的 cache 不一致，所以需要 memory barrier」。這是錯的。

| | Coherence（一致性協定） | Consistency（記憶體模型） |
|---|---|---|
| 管什麼 | **單一位址** | **多個位址之間**的順序 |
| 保證 | 所有核心對同一位址的寫入順序有共識 | 規定不同位址的讀寫能被看成什麼順序 |
| 誰負責 | 硬體的 MESI/MOESI，永遠開著 | ISA 規格，加上你寫的 fence |
| SB 的 0,0 | 沒有違反 | x86-TSO 允許 |

SB 出現 `0, 0` 的當下，所有 cache 完全 coherent：X 在每個 cache 裡都是 0，大家看法一致。新值還躺在 store buffer 裡，**還沒進到 cache**，MESI 根本不知道有這件事。所以 `mfence` 不是「刷新 cache」，它是「等我自己的 store buffer 排空」。資料也不需要寫回 DRAM，進到自己的 L1 就足夠了，之後 coherence 會處理。

## 編譯器也會重排

CPU 還沒機會動手，編譯器可能已經把順序改掉了。這是兩件獨立的事：

```text
C 原始碼 ──編譯器重排──► 機器碼 ──CPU 重排──► 其他核心看到的順序
          擋法：compiler barrier          擋法：mfence / lock 指令
          或 atomic + memory order        或 atomic + memory order
```

```c
int a, b, flag;

void two_stores(void) {
    a = b + 1;
    flag = 1;
}

void two_stores_barrier(void) {
    a = b + 1;
    __asm__ volatile("" ::: "memory");
    flag = 1;
}
```

```bash
gcc -std=c11 -O2 -S -masm=intel creorder.c -o -
```

```text
two_stores:
	endbr64
	mov	DWORD PTR flag[rip], 1
	mov	eax, DWORD PTR b[rip]
	add	eax, 1
	mov	DWORD PTR a[rip], eax
	ret
two_stores_barrier:
	endbr64
	mov	eax, DWORD PTR b[rip]
	add	eax, 1
	mov	DWORD PTR a[rip], eax
	mov	DWORD PTR flag[rip], 1
	ret
```

（省略 assembler 指示行。）第一個函式裡 gcc 11 把 `flag = 1` 提到最前面。對單一 thread 沒有差別，對等著 `flag` 的另一個 thread 就是災難。注意 x86 保證 store 不重排也救不了你，因為機器碼本身的順序就已經反了。

編譯器能做的不只是調換順序，它還可以刪掉讀取：

```c
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static int stop;                      /* 刻意不用 atomic：data race */

static void *worker(void *p) {
    (void)p;
    while (!stop)
        ;
    puts("worker 看到 stop，離開");
    return NULL;
}

int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, worker, NULL);
    sleep(1);
    stop = 1;
    puts("main 已設 stop = 1");
    pthread_join(t, NULL);
    return 0;
}
```

用 `-O0` 與 `-O2` 各編一份，再以 `timeout 3` 執行：

```text
$ timeout 3 ./spin0; echo rc=$?
main 已設 stop = 1
worker 看到 stop，離開
rc=0
$ timeout 3 ./spin2; echo rc=$?
main 已設 stop = 1
rc=124
```

`rc=124` 表示被 `timeout` 砍掉，程式永遠停不下來。看 `-O2` 的迴圈：

```text
    1254:	mov    0x2dba(%rip),%eax        # 4014 <stop>
    125a:	test   %eax,%eax
    125c:	jne    1260 <worker+0x10>
    125e:	jmp    125e <worker+0xe>
```

`stop` 只讀一次，之後 `jmp` 跳到自己。編譯器的推理完全合法：`stop` 不是 atomic，如果別的 thread 同時改它就是 data race，屬於 undefined behavior，所以可以假設沒人改（[Ch 27](./27-memory-model.md)）。這裡沒有任何 CPU 或 cache 的責任。

## 真實情境：Peterson 鎖為什麼壞掉

SB 不是玩具。凡是「先宣告我要進去，再檢查對方有沒有要進去」的協定，都是 SB。Peterson 演算法是教科書上只用讀寫就做到互斥的例子：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>

#ifndef ORDER
#define ORDER memory_order_seq_cst
#endif
#define N 5000000L

static _Alignas(64) atomic_int want[2];
static _Alignas(64) atomic_int turn;
static _Alignas(64) atomic_long counter;

static void lock(int me) {
    int other = 1 - me;
    atomic_store_explicit(&want[me], 1, ORDER);
    atomic_store_explicit(&turn, other, ORDER);
    while (atomic_load_explicit(&want[other], memory_order_seq_cst) &&
           atomic_load_explicit(&turn, memory_order_seq_cst) == other)
        ;
}

static void unlock(int me) {
    atomic_store_explicit(&want[me], 0, memory_order_release);
}

static void *worker(void *p) {
    int me = (int)(long)p;
    cpu_set_t s;
    CPU_ZERO(&s);
    CPU_SET(2 + 2 * me, &s);
    pthread_setaffinity_np(pthread_self(), sizeof s, &s);
    for (long i = 0; i < N; i++) {
        lock(me);
        /* 刻意拆成讀、寫兩步：互斥一旦失效就會掉更新 */
        long v = atomic_load_explicit(&counter, memory_order_relaxed);
        atomic_store_explicit(&counter, v + 1, memory_order_relaxed);
        unlock(me);
    }
    return NULL;
}

int main(void) {
    pthread_t t[2];
    for (long i = 0; i < 2; i++) pthread_create(&t[i], NULL, worker, (void *)i);
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    printf("counter = %ld，預期 %ld，少了 %ld\n", atomic_load(&counter), 2 * N,
           2 * N - atomic_load(&counter));
    return 0;
}
```

`ORDER` 預設是 `seq_cst`，也可以在編譯時換成 `release`：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread peterson.c -o pet_sc
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DORDER=memory_order_release peterson.c -o pet_rel
```

```text
$ ./pet_sc
counter = 10000000，預期 10000000，少了 0
$ ./pet_rel
counter = 9996340，預期 10000000，少了 3660
```

`pet_rel` 再跑兩次分別少了 1178 與 4618。交錯圖和 SB 一模一樣：

```text
   Thread 0                               Thread 1
   want[0] = 1   ┐                        want[1] = 1   ┐
   turn = 1      ┴─ 還在 store buffer     turn = 0      ┴─ 還在 store buffer
   讀 want[1] → 0，進入！                 讀 want[0] → 0，進入！
   ───────────── 兩個 thread 同時在臨界區 ─────────────
```

在 x86 上，`release` store 編成普通 `mov`，不會等 store buffer 排空；`seq_cst` store 編成 `xchg`，會等。一字之差，決定鎖有沒有用。

## 對比與取捨

| 手段 | 擋編譯器 | 擋 x86 的 store→load | 可攜 | 何時用 |
|---|---|---|---|---|
| `asm volatile("" ::: "memory")` | 是 | 否 | 限 GCC/Clang | 量測、底層程式碼 |
| `volatile` | 只限 volatile 彼此之間 | 否 | 語意不適合 | MMIO，不要拿來同步 |
| `mfence` | 是（需 `"memory"`） | 是 | 限 x86 | 示範、手寫組語 |
| `lock` 前綴指令 | 是（透過 atomic） | 是 | 限 x86 | 編譯器常用它取代 `mfence` |
| `seq_cst` atomic | 是 | 是 | 是 | **預設選擇** |
| mutex | 是 | 不需要去想 | 是 | 一般應用程式 |

為什麼 x86 不乾脆禁止 store→load 重排？因為代價落在每一個 store 上，而絕大多數 store 沒有人在旁邊看。硬體選擇讓常見情況快，把少數需要順序的地方交給你標記。

## 踩雷集錦

1. **「x86 是強模型，不會重排」**：會，就是 store→load 這一種。它剛好打爆 Dekker、Peterson 這類協定。
2. **「fence 會把 cache 刷回記憶體」**：不會。`mfence` 等的是 store buffer 排空到 coherent 的 cache。刷 cache line 是 `clflush` 之類的指令，用途不同。
3. **「MESI 保證一致，所以不需要 fence」**：MESI 管單一位址；SB 牽涉兩個位址。
4. **「只在其中一邊加 mfence 就好」**：不行。另一邊的 store 仍可能留在 buffer。本章練習 2 讓你親手驗證。
5. **「跑了一萬次都沒出現，所以沒問題」**：上面的比例約 0.25%，換一種時序可能低很多。用同步框架對齊起跑，才看得到。
6. **「加個 `usleep` 或 `printf` 就好了」**：那會改變時序讓症狀變少，沒有建立任何保證。

## 進階：再往深一層

**Store forwarding 讓「大家看到同一順序」有例外。** AMD 手冊 7.2 節有這個例子：

```text
  Processor 0         Processor 1
  A = 1               B = 1
  r1 = A              r3 = B
  r2 = B              r4 = A
允許：r1 = 1, r2 = 0, r3 = 1, r4 = 0
```

處理器 0 認為 A 先於 B，處理器 1 認為 B 先於 A。原因是每個處理器都從自己的 buffer 提早看到自己的 store。x86-TSO 保證的是「**其他**處理器看到的 store 順序一致」，自己看自己的 store 可以比較早。

**store buffer 滿了會怎樣？** 核心就得停下來等。所以連續大量 store 到不在 cache 裡的位址，仍會被記憶體速度拖住；store buffer 吸收的是短暫的突發，不是持續的流量。

**超執行緒呢？** 兩個 SMT 手足共用 L1，但邏輯上各有自己的 store buffer 區段。x86-TSO 的單位是硬體執行緒，所以同一顆實體核上的兩個 thread 也可能觀察到 SB。

## 動手練習

1. 把 `sb.c` 的 `barrier_between()` 改成 `atomic_thread_fence(memory_order_seq_cst)`，用 `objdump` 看 gcc 產生什麼指令，再確認 `0, 0` 是否消失。
2. 只讓 `thread0` 用 `mfence`，`thread1` 維持 compiler barrier。先預測會不會出現 `0, 0`，再跑。
3. 把 worker 綁到 CPU 0 與 1（本機的 SMT 手足；用 `lscpu -e` 查你的機器），比較 `0, 0` 的頻率。
4. 把 `spin.c` 的 `stop` 改成 `atomic_int`，重新用 `-O2` 編譯，確認迴圈裡每次都讀記憶體。

練習 2 的參考：會出現。我們以 30 萬輪測了三次，得到 7、2、3 次（框架略有不同，見 Ch 29 的 membarrier 範例）。herd7 也判定為允許。

## 本章重點整理

- Store buffer 讓 store 晚一點才被別人看見，因此 x86 上 store 後面的 load 可能「先」生效。
- x86-TSO 等於每個硬體執行緒一個 FIFO store buffer，加上一份 coherent 的共享記憶體。
- Coherence 管單一位址，consistency 管多個位址之間的順序；SB 的 `0, 0` 不違反 coherence。
- 編譯器重排與 CPU 重排是兩層，compiler barrier 擋不住第二層。

## 自我檢核

- [ ] 不看筆記，能否畫出 SB 出現 `0, 0` 時兩個 store buffer 的內容？
- [ ] 有人說「是 cache 還沒同步」，你會怎麼糾正他？
- [ ] 能否說明 x86 保證 store→store 不重排，為什麼 `two_stores` 仍然會出錯？
- [ ] 看到「設定我的旗標，再檢查對方的旗標」時，你會立刻想到什麼風險？

## 延伸閱讀

### 論文

- **[x86-TSO: A Rigorous and Usable Programmer's Model for x86 Multiprocessors](https://www.cl.cam.ac.uk/~mom22/cacm10.pdf)** — Sewell、Sarkar、Owens、Zappa Nardelli、Myreen，CACM（2010）
  - **核心貢獻**：指出當時廠商文件含糊甚至與硬體不符，並給出可用抽象機器說明的精確模型。
  - **讀哪裡**：開頭的 SB 範例與抽象機器那一節；形式化數學可以跳過。
  - **和本章的關聯**：本章的四條規則就是它的口語版。前提是看得懂 `mov` 與 `mfence`。

### 文章

- **[Memory Reordering Caught in the Act](https://preshing.com/20120515/memory-reordering-caught-in-the-act/)** — Jeff Preshing（2012）
  - **這篇說什麼**：用隨機延遲與 semaphore 重現同一個 SB 實驗，做法與本章的發令槍不同。
  - **為什麼值得讀**：比較兩種框架，可以體會「時序對齊」對重現率的影響。整篇都值得看。
- **[Hardware Memory Models](https://research.swtch.com/hwmm)** — Russ Cox（2021）
  - **讀哪裡**：從 sequential consistency 到 x86-TSO 的部分；ARM/POWER 段落留到 Ch 29。
  - **能學到什麼**：廠商文件多年來如何修正，以及各種 litmus test 的圖解。

### 官方文件

- **[AMD64 Architecture Programmer's Manual, Volume 2](https://www.scs.stanford.edu/~zyedidia/docs/x86/amd-manual.pdf)**
  - **讀哪裡**：7.2 節「Multiprocessor Memory Access Ordering」（以 3.38 版的節號為準），只有幾頁，全是小例子。
  - **注意**：Intel 的對應內容在 SDM 第 3 冊的 Memory Ordering 一節，節號隨版本變動。

知道重排從哪裡來之後，我們需要能同時做到「不可分割」與「有順序」的工具。下一章先處理前者。

→ [Ch 26 Atomic 操作與 CAS](./26-atomics-cas.md)
