# Ch 29 — Fence，以及 x86 與 ARM 的差異

> **目標**：能把 fence 正確配對，看懂 `dmb`、`ldar`、`stlr`、`ldapr` 各自提供什麼，並說得出為什麼在 x86 上測試通過不能證明 ARM 上正確。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。AArch64 組語由 `aarch64-linux-gnu-gcc` 11.4.0 產生，`ldapr` 由 mtlab 容器內的 clang 18.1.3 產生。**本章沒有在 ARM 硬體上執行任何程式**；ARM 的行為由容器內的 herd7 7.59 依 Arm 架構模型判定。

## 為什麼需要這個？

[Ch 28](./28-memory-orders.md) 把順序掛在 atomic 操作上：「這個 store 是 release」。有時這不合用：

- 要一次約束**好幾個**操作，例如連發十個旗標，前面的資料用一道屏障就夠。
- 順序是**有條件**的，例如引用計數只有最後一個持有者才需要 acquire。
- 你在讀舊程式碼或 kernel，裡面寫的是 `smp_mb()` 這類獨立屏障。

C11/C++11 為此提供 `atomic_thread_fence`。它也更接近硬體：早期的 CPU 只有 fence 指令，沒有「帶順序的 load/store」。

歷史上這裡還有一個坑。許多程式在 x86 上寫成、測試、上線多年，移植到 ARM 後開始隨機當機。原因通常不是 ARM 有 bug，而是原始碼一直是錯的，x86 剛好替它遮著。

## 先建立直覺

Ch 28 的 release store 像「把包裹交給某個快遞員」，順序跟著那件包裹走。Fence 則像「在走廊放一道閘門」：門前的事全部做完，門後的事才開始，不管門後要寄幾件。

```text
release store（綁在一個操作上）        release fence（獨立一道門）

  data1 = ...                           data1 = ...
  data2 = ...                           data2 = ...
  ▼ 不可往下穿過                        ═══ fence(release) ═══  ▼ 不可穿過任何後續 store
  y.store(1, release)                   y.store(1, relaxed)
  z.store(1, relaxed)  ← 可以先生效     z.store(1, relaxed)     ← 同樣受到保護
```

這個比喻的限制：閘門本身不通知任何人。對方仍然必須**讀到門後某個 atomic store 寫的值**，通知才成立。

## 核心概念：fence 的配對規則

標準的規則是：release fence A 與 acquire fence B 同步，若存在 atomic 物件 M 上的操作 X 與 Y，使得

- A sequenced before X，X 寫入 M；
- Y sequenced before B，Y 讀到 X 寫入的值（或 X 所開頭的假想 release sequence 中的值）。

畫成圖：

```text
   producer                                   consumer
   寫 payload
      │ sb
      ▼
   A: fence(release)  ─ ─ ─ ─ sw ─ ─ ─ ─┐
      │ sb                              │
      ▼                                 │
   X: ready.store(1, relaxed) ──rf──► Y: ready.load(relaxed) 讀到 1
                                        │ │ sb
                                        ▼ ▼
                                      B: fence(acquire)
                                          │ sb
                                          ▼
                                      讀 payload

   rf = reads-from，讀到誰寫的值
```

口訣是**「資料、fence、旗標」對「旗標、fence、資料」**，兩邊鏡像。

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

static int payload[4];                 /* 普通資料 */
static atomic_int ready;

static void *producer(void *p) {
    (void)p;
    for (int i = 0; i < 4; i++) payload[i] = i * 10;
    atomic_thread_fence(memory_order_release);                    /* F1 */
    atomic_store_explicit(&ready, 1, memory_order_relaxed);       /* X  */
    return NULL;
}

static void *consumer(void *p) {
    (void)p;
    while (!atomic_load_explicit(&ready, memory_order_relaxed))   /* Y  */
        ;
    atomic_thread_fence(memory_order_acquire);                    /* F2 */
    printf("%d %d %d %d\n", payload[0], payload[1], payload[2], payload[3]);
    return NULL;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&b, NULL, consumer, NULL);
    pthread_create(&a, NULL, producer, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    return 0;
}
```

```text
0 10 20 30
```

`payload` 是普通陣列，靠 A 與 B 的同步取得 happens-before。旗標雖然是 relaxed，但**必須是 atomic**；fence 不能替普通變數消除 data race。

### 可以混搭

| release 端 | acquire 端 | herd7（C11）判定壞結果 |
|---|---|---|
| fence(release) + relaxed store | relaxed load + fence(acquire) | `Never 0 3` |
| fence(release) + relaxed store | acquire load | `Never 0 3` |
| relaxed store **後面**才放 fence(release) | relaxed load + fence(acquire) | `Sometimes 1 3` |

第三列是最常見的錯誤：fence 放在旗標之後。它保護的是「之後的 store」，而旗標已經送出去了。

### 四種 fence

| fence | 語意 | 擋住哪些重排 | 擋 store→load？ |
|---|---|---|---|
| `acquire` | 前面的 load 對後面的讀寫 | load→load、load→store | 否 |
| `release` | 前面的讀寫對後面的 store | load→store、store→store | 否 |
| `acq_rel` | 兩者合併 | 以上三種 | **否** |
| `seq_cst` | 再加入總順序 S | 全部四種 | **是** |

表中以硬體重排的語言描述，是直覺用的近似；正式語意仍是上面的配對規則。SB 的判定可以驗證最後一欄：兩邊放 `fence(acq_rel)` 是 `Sometimes 1 3`，兩邊放 `fence(seq_cst)` 是 `Never 0 3`。

## 底層機制：它是怎麼運作的？

### Compiler barrier 與 CPU fence 是兩層

| 寫法 | 擋編譯器 | 產生 CPU 指令 |
|---|---|---|
| `__asm__ volatile("" ::: "memory")` | 是（GCC/Clang 擴充） | 否 |
| `atomic_signal_fence(order)` | 是 | 否 |
| `atomic_thread_fence(order)` | 是 | 視架構與 order 而定 |

`atomic_signal_fence` 用在 thread 與**同一個 thread 上的** signal handler 之間：同一顆核心看自己的操作永遠照順序，所以只要管住編譯器。拿它做跨 thread 同步是錯的。

把每種 fence 單獨編譯：

| C11 | x86-64（gcc 11） | AArch64（gcc 11） |
|---|---|---|
| `atomic_thread_fence(acquire)` | （無指令） | `dmb ishld` |
| `atomic_thread_fence(release)` | （無指令） | `dmb ish` |
| `atomic_thread_fence(acq_rel)` | （無指令） | `dmb ish` |
| `atomic_thread_fence(seq_cst)` | `lock or QWORD PTR [rsp], 0` | `dmb ish` |
| `atomic_signal_fence(seq_cst)` | （無指令） | （無指令） |

x86 的 `seq_cst` fence 有點意外：gcc 對堆疊頂端做一次「OR 0」。值不變，但 `lock` 前綴會排空 store buffer。clang 14 則產生 `mfence`。在這台機器上，[Ch 28](./28-memory-orders.md) 量到前者約 2.9 ns，後者約 22 ns。

x86 還有 `lfence` 與 `sfence`。對一般記憶體的普通讀寫，它們不提供 x86-TSO 之外的多核順序保證；`sfence` 配合 non-temporal store 使用，`lfence` 主要用於限制指令的猜測執行。寫一般同步程式用不到。

### AArch64 的工具箱

**第一類：獨立屏障 `dmb`（Data Memory Barrier）。** `ish` 指 inner shareable，也就是一般作業系統下互相同步的那群核心。

| 指令 | 約束 |
|---|---|
| `dmb ish` | 前面的讀寫 → 後面的讀寫 |
| `dmb ishld` | 前面的**讀** → 後面的讀寫 |
| `dmb ishst` | 前面的**寫** → 後面的**寫** |

為什麼 release fence 不用較便宜的 `dmb ishst`？因為 release 還要擋「前面的讀」拖到後面，`ishst` 不管讀。

**第二類：帶順序的 load/store。**

| 指令 | 語意 | 起始版本 |
|---|---|---|
| `ldar` | load-acquire（RCsc） | ARMv8.0 |
| `stlr` | store-release | ARMv8.0 |
| `ldapr` | load-acquire（RCpc） | ARMv8.3（FEAT_LRCPC） |

差別在 `stlr` 後面接 load 的情況：

```text
   stlr  [x]                stlr  [x]
   ldar  [y]                ldapr [y]
   ▲ 保持順序               ▲ 可以先生效（不同位址時）
   = 可實作 seq_cst         = 足夠實作 acquire，不足以實作 seq_cst
```

名稱裡的 sc 與 pc 分別是 sequentially consistent 與 processor consistent。herd7 用 SB 驗證：

| AArch64 SB 變體 | Observation |
|---|---|
| `str` / `ldr` | `Sometimes 1 3` |
| `stlr` / `ldapr` | `Sometimes 1 3` |
| `stlr` / `ldar` | `Never 0 3` |
| `str`、`dmb ish`、`ldr` | `Never 0 3` |

所以 gcc 11 把 acquire 編成 `ldar` 是正確但偏強；clang 18 在 `-march=armv8.3-a` 時改用 `ldapr`。

本 repo 的 [ARM 記憶體屏障](../../architecture/arm/19-memory-model-barriers.md) 有 `dsb`、`isb` 與系統層的用法；[RISC-V 記憶體模型](../../architecture/riscv/14-memory-model.md) 可以對照另一個弱模型。

### 相依：不用 fence 也有的順序

ARM 雖弱，仍會尊重某些相依關係。writer 端都用 `dmb ish`，reader 端換不同寫法：

| reader 的「旗標 → 資料」 | herd7 | 說明 |
|---|---|---|
| 沒有任何東西 | `Sometimes 1 3` | 兩個 load 可重排 |
| **位址相依**：用讀到的值計算下一個位址 | `Never 0 3` | 位址還沒算出來，讀不了 |
| **控制相依**：`if (flag)` 之後才讀 | `Sometimes 1 3` | CPU 會猜分支，提前讀 |

最後一列很反直覺：`while (!flag); use(data);` 在 ARM 的機器碼層級也不安全。至於位址相依，在 C/C++ 裡**不要**手動依賴，編譯器可能把相依最佳化掉；這正是 consume 失敗的原因。

## 同一份原始碼，兩種機器碼

```c
#include <stdatomic.h>
int data;
atomic_int flag;

void publish_store(void) {
    data = 1;
    atomic_store_explicit(&flag, 1, memory_order_release);
}
void publish_fence(void) {
    data = 1;
    atomic_thread_fence(memory_order_release);
    atomic_store_explicit(&flag, 1, memory_order_relaxed);
}
int consume_load(void) {
    return atomic_load_explicit(&flag, memory_order_acquire) ? data : -1;
}
int consume_fence(void) {
    if (!atomic_load_explicit(&flag, memory_order_relaxed)) return -1;
    atomic_thread_fence(memory_order_acquire);
    return data;
}
void publish_signal(void) {
    data = 1;
    atomic_signal_fence(memory_order_release);
    atomic_store_explicit(&flag, 1, memory_order_relaxed);
}
```

`gcc -O2` 與 `aarch64-linux-gnu-gcc -O2` 的結果（略去位址計算與 `ret`）：

```text
                 x86-64                         AArch64
publish_store    mov  data, 1                   str  w2, [data]
                 mov  flag, 1                   stlr w2, [flag]

publish_fence    mov  data, 1                   str  w2, [data]
                 mov  flag, 1                   dmb  ish
                                                str  w2, [flag]

publish_signal   mov  data, 1                   str  w2, [data]
                 mov  flag, 1                   str  w2, [flag]     ← 沒有保護
```

x86 三個版本一模一樣，連**錯的** `publish_signal` 也一樣。如果你只在 x86 測試，沒有任何測試分得出它們。AArch64 上錯的版本沒有任何屏障。

## 為什麼 x86 上測不出 ARM 的 bug？

三個層次的原因：

```text
 原始碼少了 release/acquire
        │
        ├─(1) 編譯器：這次剛好沒搬動 → 機器碼順序正確
        ├─(2) x86-TSO：store→store、load→load 本來就不重排
        └─(3) 時序：就算可能發生，也要撞上才看得到
        ▼
 x86 測試全綠                          在 ARM 上三層保護都可能消失
```

用最基本的 MP 實測與模型對照：

| | store、store ／ load、load |
|---|---|
| x86 實跑 200 萬輪（Ch 25） | 壞結果 0 次 |
| herd7，x86-TSO | `Never 0 3` |
| herd7，AArch64 | **`Sometimes 1 3`** |

x86 跑再多次也沒用，因為 (2) 說它**架構上不可能發生**。

那在 x86 上用 QEMU 模擬 ARM 呢？也不可靠。軟體模擬把 ARM 指令翻成 x86 指令來跑，實際順序受 x86 硬體限制，因此觀察不到大部分 ARM 特有的重排。「在 QEMU 下通過」不能當作證據。這是由原理推論，本課沒有實測。

可行的做法：

1. **推理**：畫 happens-before 圖，這是唯一的正式依據。
2. **TSan**：檢查 happens-before 而非硬體行為，所以在 x86 上就抓得到缺少的 acquire/release。
3. **herd7**：對核心協定窮舉（[Ch 30](./30-litmus-herd7.md)）。
4. **真的 ARM 機器**：開發板、Apple silicon 上的 Linux VM 或雲端 ARM 主機，搭配壓力測試。

### TSan 不認得 fence

剛才正確的 `fence_mp.c`，用 `-fsanitize=thread` 編譯執行：

```text
WARNING: ThreadSanitizer: data race (pid=954778)
SUMMARY: ThreadSanitizer: data race /home/ypp/mtlab/part4/ch29/fence_mp.c:21 in consumer
...
ThreadSanitizer: reported 4 warnings
0 10 20 30
```

這是**誤報**。TSan 不為 `atomic_thread_fence` 建模，看不到那條 sw。gcc 11 與 clang 14 都如此。實務上的影響很大：使用 fence 的程式會失去最好用的檢查工具。能把順序寫在操作上，就不要用獨立 fence。

## ARM 有多弱？多副本原子性

IRIW 問的是兩個 reader 能否對兩個獨立寫入的先後意見相反。AArch64 的判定：

| reader 的寫法 | Observation |
|---|---|
| 普通 `ldr` | `Sometimes 1 15` |
| 位址相依 | `Never 0 15` |
| `ldar` | `Never 0 15` |

第一列會發生，是因為 reader **自己**的兩個 load 可以重排。只要擋住這件事，大家的看法就一致。這表示現行 ARMv8 是 **other-multi-copy atomic**：一個寫入一旦被另一個核心看到，所有其他核心也都看得到。早期的 ARMv8 文件允許更弱的行為，後來修訂收緊（見延伸閱讀）。POWER 則沒有這個保證。

## 對比與取捨

| | x86-64 | AArch64 |
|---|---|---|
| store→load 重排 | 會 | 會 |
| store→store、load→load、load→store | 不會 | 會（無相依時） |
| acquire load | 普通 `mov` | `ldar` / `ldapr` |
| release store | 普通 `mov` | `stlr` |
| 忘記 acquire/release 的後果 | 常被遮住，但仍是 bug | 可能真的壞掉 |
| 忘記 seq_cst 的後果（SB） | 會壞 | 會壞 |

| 寫法 | 優點 | 缺點 |
|---|---|---|
| 帶 order 的操作 | 意圖清楚、TSan 支援 | 一次管一個操作 |
| 獨立 fence | 一道管多個、可放在條件分支 | 容易放錯位置、TSan 誤報 |

## 踩雷集錦

1. **「fence 會把資料推送給其他 thread」**：它只排順序。對方要讀到 fence 之後的 atomic store，才有同步。
2. **「只在一邊放 fence 就夠」**：在 x86 上看起來夠，因為另一邊免費。AArch64 上 writer 有 `dmb`、reader 沒有，判定是 `Sometimes`。
3. **「fence(release) 加普通變數旗標也行」**：旗標不是 atomic 就是 data race，UB。
4. **「`release` store 等於 `release` fence 加 relaxed store」**：後者較強，它約束後面**所有** atomic store；前者只約束那一個。用「寫 x、發布 y、再寫 z」測試，問「看到 z 卻看不到 x」：release store 版是 `Sometimes 1 3`，release fence 版是 `Never 0 3`。
5. **「`fence(acq_rel)` 是全屏障」**：不是。它不擋 store→load，要用 `seq_cst`。
6. **「x86 不需要 atomic，因為是強模型」**：編譯器不是強模型。

## 進階：再往深一層

### 不對稱 fence：membarrier

有些協定兩邊頻率差很多：讀者每秒百萬次，回收者每秒一次。SB 要求兩邊都有 fence，讀者很吃虧。Linux 的 `membarrier(2)` 讓少走的一邊請 kernel 代勞，使同一 process 中正在執行的其他 thread 都經過一次記憶體屏障。

以 SB 測試，快的一邊只留 compiler barrier。慢的一邊分別用 `mfence` 與 `membarrier`，各跑 30 萬輪、三次：

| 慢的一邊 | `r1=r2=0` 次數 |
|---|---|
| `mfence` | 7、2、3 |
| `membarrier(PRIVATE_EXPEDITED)` | 0、0、0 |

使用前要先註冊：

```c
syscall(SYS_membarrier, MEMBARRIER_CMD_REGISTER_PRIVATE_EXPEDITED, 0, 0);   /* 啟動時一次 */
/* 慢的一邊：*/
syscall(SYS_membarrier, MEMBARRIER_CMD_PRIVATE_EXPEDITED, 0, 0);
```

（完整框架與 Ch 25 的 `sb.c` 相同，把 `thread1` 的 barrier 換成上面那行，`thread0` 保留空組語；檔頭加 `<linux/membarrier.h>`、`<sys/syscall.h>`、`<unistd.h>`。）這個手法出現在使用者空間的 RCU 與 hazard pointer 實作中，見 [Ch 39](./39-memory-reclamation.md)。

### 引用計數的條件式 fence

```c
if (atomic_fetch_sub_explicit(&o->refs, 1, memory_order_release) == 1) {
    atomic_thread_fence(memory_order_acquire);   /* 只有最後一個付這筆錢 */
    free(o);
}
```

這符合「release 操作對 acquire fence」的配對：fence 之前的 RMW 讀到了別人 release 寫入的值。把 Ch 28 的 `refcount.c` 改成這樣，執行結果仍是 `sum = 10`，但 TSan 如上一節所說會誤報（`reported 4 warnings`）。若把 fence 換成對 `o->refs` 的一次 acquire load，語意同樣足夠，TSan 也不再警告。

## 動手練習

1. 把 `fence_mp.c` 的 F1 移到 X 之後，先畫圖判斷，再與上面表格第三列核對。
2. 安裝 `aarch64-linux-gnu-gcc` 後（或用 mtlab 容器的 `clang --target=aarch64-linux-gnu -ffreestanding -S`），編譯 [Ch 25](./25-store-buffer-reordering.md) 的 `peterson.c` 裡的 `lock()`，比較 seq_cst 與 release 版本。兩者指令相同嗎？那為什麼仍然不該用 release？
3. 為 kernel 風格的 `smp_wmb()`（寫對寫）與 `smp_rmb()`（讀對讀）各找一個最接近的 `dmb`，並說明 C11 為什麼沒有對應的 fence。

練習 2 的提示：gcc 11 對兩種 store 都產生 `stlr`，而檢查用的 load 是 seq_cst 的 `ldar`，所以剛好正確。這是編譯器選擇的巧合，不是語言的保證。

## 本章重點整理

- fence 的同步需要三樣東西：release fence、acquire fence，以及中間那個被讀到的 atomic。
- x86 上只有 seq_cst fence 產生指令；AArch64 上每一種都有對應的 `dmb`。
- `stlr`/`ldar` 足以實作 seq_cst；`ldapr` 較弱，只夠 acquire。
- x86 架構上不可能出現的重排，測再久也測不到。要靠推理、TSan 與 herd7。

## 自我檢核

- [ ] 不看筆記，能否畫出 fence 對 fence 的同步圖，標出 A、X、Y、B？
- [ ] 如果有人說「我們的 lock-free queue 在 x86 線上跑三年了，移植 ARM 沒問題」，你會問什麼？
- [ ] 能否解釋 `if (flag)` 之後讀資料，在 ARM 上為什麼仍可能讀到舊值？
- [ ] 什麼情況下你會選擇獨立 fence，而不是帶 order 的操作？

## 延伸閱讀

### 論文

- **[Simplifying ARM Concurrency: Multicopy-atomic Axiomatic and Operational Models for ARMv8](https://www.cl.cam.ac.uk/~pes20/armv8-mca/armv8-mca-draft.pdf)** — Pulte、Flur、Deacon、French、Sarkar、Sewell，POPL（2018）
  - **核心貢獻**：說明 ARMv8 為何修訂為 multicopy-atomic，並給出兩個等價的形式模型。
  - **讀哪裡**：引言與 litmus 範例；形式模型可跳過。
  - **和本章的關聯**：IRIW 那一節的背景。前提是熟悉 Ch 30 的 litmus 記號。
- **[Memory Barriers: a Hardware View for Software Hackers](http://www.rdrop.com/~paulmck/scalability/paper/whymb.2010.07.23a.pdf)** — Paul E. McKenney（2010）
  - **能學到什麼**：從 MESI、store buffer、invalidate queue 一步步推出讀寫屏障的由來。
  - **注意**：各架構的細節有年代；ARM 部分早於 ARMv8。

### 文章

- **[Acquire and Release Fences Don't Work the Way You'd Expect](https://preshing.com/20131125/acquire-and-release-fences-dont-work-the-way-youd-expect/)** — Jeff Preshing（2013）
  - **讀哪裡**：整篇；專講 release fence 與 release store 的差別，也就是踩雷第 4 條。
- **[Why ordering constraints are never limited to loads or stores](https://www.hboehm.info/c++mm/no_write_fences.html)** — Hans Boehm
  - **能學到什麼**：為什麼 C++ 不提供「只管寫」的 fence，可作為練習 3 的解答。

### 官方文件

- **[C++ 工作草案 [atomics.fences]](https://eel.is/c++draft/atomics.fences)**：第 2 到 4 段就是三種配對規則，只有一頁。
- **[membarrier(2)](https://man7.org/linux/man-pages/man2/membarrier.2.html)**：讀 `PRIVATE_EXPEDITED` 的說明，以及手冊附的範例，它正是把 SB 改成不對稱版本。

本章一直引用 herd7 的判定。下一章把工具交到你手上，讓你自己寫 litmus test 並解讀輸出。

→ [Ch 30 Litmus test 與 herd7](./30-litmus-herd7.md)
