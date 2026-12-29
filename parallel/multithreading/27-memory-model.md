# Ch 27 — C11/C++11 memory model

> **目標**：能用 sequenced-before、synchronizes-with、happens-before 三個關係，判斷一段並行程式有沒有 data race，以及某個讀取保證能看到什麼。

> **版本**：標準條文以 C23 草案 N3220 的 5.1.2.5 節與 C++ 工作草案的 [intro.races] 為準。C11/C++11 之後有幾處修訂，會在文中標明。範例以 gcc 11.4.0 在 x86-64 上執行。

## 為什麼需要這個？

2011 年以前，C 與 C++ 標準裡沒有 thread。語言定義的是一台單執行緒的抽象機器，pthreads 是「外掛的函式庫」。於是出現一個漏洞：編譯器可以做任何單執行緒下看不出來的最佳化，包括把別的 thread 需要的順序打亂，而且完全合法。Hans Boehm 在 2005 年的論文〈Threads Cannot Be Implemented as a Library〉指出，這無法靠函式庫補救，必須由語言本身規定。

同時，每種 CPU 的規則又不一樣：[Ch 25](./25-store-buffer-reordering.md) 的 x86-TSO 只放鬆一種順序，ARM 放鬆更多。要是每寫一段程式都得查 CPU 手冊，就沒有可攜的並行程式可言。

**Memory model（記憶體模型）** 是語言、編譯器與硬體之間的合約：

```text
   你：    用 mutex 或 atomic 標出 thread 之間的同步，不留 data race
   編譯器：在合約允許內最佳化，並對每種 CPU 產生足夠的 fence
   結果：  同一份原始碼在 x86 與 ARM 都有一樣的保證
```

## 先建立直覺

不要想「時間」，想「通知」。

你寫好一份文件放在桌上，然後打電話告訴同事「寫好了」。同事接到電話後去看，一定看得到完整文件。關鍵不是幾點幾分寫的，而是**有一通電話把兩件事串起來**。如果同事沒接到電話、自己晃過來看，不管他多晚來，合約都不保證他看到什麼。

```text
  你                          同事
  寫文件
    │ 先寫完才打電話
    ▼
  打電話 ───────電話────────► 接電話
                                │ 接完才去看
                                ▼
                              看文件   ← 保證完整
```

直向的兩段是「同一個人做事的先後」，橫向那段是「跨人的通知」。接起來就是一條因果鏈。這個比喻的限制是：電話必須真的接通。atomic 旗標也一樣，讀到**新值**才算接到通知，讀到舊值則什麼都沒建立。

## 三個關係

### 1. Sequenced-before：同一個 thread 內的先後

同一個 thread 裡，前一個完整運算式的求值 **sequenced before** 下一個完整運算式。粗略地說，就是分號隔開的程式順序。注意它描述的是抽象機器，不是機器碼順序；編譯器仍可搬動指令，只要合約看不出來。

並非所有子運算式都有順序：`f() + g()` 兩個呼叫誰先誰後沒有規定。

### 2. Synchronizes-with：跨 thread 的通知

由特定的函式庫操作建立。常見來源：

| 這一邊（release 端） | 那一邊（acquire 端） |
|---|---|
| `pthread_mutex_unlock(&m)` | 之後取得同一個 `m` 的 `pthread_mutex_lock` |
| 建立 thread（`pthread_create`） | 新 thread 的開頭 |
| thread 結束 | 對它的 `pthread_join` 返回 |
| `x.store(v, release)` | **讀到該值**的 `x.load(acquire)` |

mutex 那列是許多人忽略的重點：鎖不只提供互斥，也提供「前一個持有者寫的東西，你都看得到」。

### 3. Happens-before：把兩者接起來

A **happens before** B，如果：

- A sequenced before B，或
- A synchronizes with B，或
- 存在 X，使得 A happens before X 且 X happens before B（遞移性）。

（這是目前 C++ 草案的簡潔版本。C++11 到 C++23 以及 C23 的條文還夾著為 `memory_order_consume` 設計的例外，C++26 把 consume 廢棄後才化簡成這樣，見 [Ch 28](./28-memory-orders.md)。不使用 consume 時兩者相同。）

## 核心範例：發布一份設定

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

#ifndef STORE_ORDER
#define STORE_ORDER memory_order_release
#endif

struct config { int port; int timeout_ms; };

static struct config cfg;             /* 普通資料，不是 atomic */
static atomic_int ready;

static void *producer(void *p) {
    (void)p;
    cfg.port = 8080;                                            /* A1 */
    cfg.timeout_ms = 250;                                       /* A2 */
    atomic_store_explicit(&ready, 1, STORE_ORDER);              /* A3 */
    return NULL;
}

static void *consumer(void *p) {
    (void)p;
    while (!atomic_load_explicit(&ready, memory_order_acquire)) /* B1 */
        ;
    printf("port=%d timeout=%d\n", cfg.port, cfg.timeout_ms);   /* B2 */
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

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread publish.c -o publish && ./publish
```

```text
port=8080 timeout=250
```

`cfg` 是普通 struct，沒有任何 atomic，為什麼這樣讀是安全的？畫出 happens-before 圖：

```text
   producer                                consumer
   A1: cfg.port = 8080
        │ sb
        ▼
   A2: cfg.timeout_ms = 250
        │ sb
        ▼
   A3: store(ready,1,release) ───sw────►  B1: load(ready,acquire) 讀到 1
                                               │ sb
                                               ▼
                                          B2: 讀 cfg.port, cfg.timeout_ms

   sb = sequenced-before    sw = synchronizes-with
   A1 ─sb→ A2 ─sb→ A3 ─sw→ B1 ─sb→ B2   所以 A1、A2 都 happens before B2
```

B1 如果讀到 0，就沒有 sw 那條邊。所以 consumer 必須等到讀到 1 才能碰 `cfg`，迴圈就是在做這件事。

### 拿掉 release 會怎樣？

把 A3 換成 `relaxed`：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DSTORE_ORDER=memory_order_relaxed publish.c -o publish_rlx
```

我們跑了 500 次，輸出**全部正確**。測試告訴你沒問題，但圖告訴你有問題：sw 那條邊不見了，A1、A2 與 B2 之間沒有任何路徑。改用 ThreadSanitizer 檢查（為什麼需要 `setarch -R` 見 [Ch 0](./00-environment-setup.md)，TSan 原理見 [Ch 19](./19-thread-sanitizer.md)）：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=thread \
    -DSTORE_ORDER=memory_order_relaxed publish.c -o publish_rlx_tsan
setarch -R ./publish_rlx_tsan
```

```text
WARNING: ThreadSanitizer: data race (pid=828994)
  Read of size 4 at 0x555555558024 by thread T1:
    #0 consumer /home/ypp/mtlab/part4/ch27/publish.c:26 (publish_rlx_tsan+0x140c)

  Previous write of size 4 at 0x555555558024 by thread T2:
    #0 producer /home/ypp/mtlab/part4/ch27/publish.c:17 (publish_rlx_tsan+0x13a3)
...
ThreadSanitizer: reported 2 warnings
```

（節錄，兩個警告分別對應兩個欄位。）原本的 release 版本在 TSan 下沒有任何警告。TSan 能在 x86 上抓到這個錯，是因為它檢查的正是 happens-before 圖，不是硬體有沒有真的重排。

## Data race 的精確定義

兩個動作 **conflict（衝突）**：碰同一個 memory location，而且至少一個是寫入。

一次執行含有 **data race**，若有兩個衝突的動作同時滿足：

1. 可能並行（一般就是在不同 thread），
2. 至少一個不是 atomic 操作，
3. 兩者之間沒有 happens-before 關係。

只要發生，整支程式的行為就是 **undefined behavior（UB）**。

```text
                    兩個存取碰同一位置？
                       │是
                    至少一個寫？ ──否──► 安全（大家都只讀）
                       │是
                    兩個都是 atomic？ ──是──► 不是 data race
                       │否                    （仍可能有 race condition）
                    有 happens-before？ ──是──► 安全
                       │否
                       ▼
                    data race，UB
```

和 [Ch 4](./04-race-condition.md) 對照：`counters.c`（[Ch 26](./26-atomics-cas.md)）裡「atomic load 再 atomic store」沒有 data race，卻是 race condition，答案照樣錯。兩個概念互不包含。

「memory location」也有精確意義：不同的 struct 成員、不同的陣列元素是不同位置，兩個 thread 各寫各的不算 race。例外是**相鄰的 bit-field** 算同一個位置，分別寫入會是 data race。

### 為什麼是 UB，而不是「讀到舊值或新值」？

很多人希望標準寫「最多讀到舊值」。但那等於禁止大量普通最佳化。看這兩個函式：

```c
int g;                                 /* 普通變數 */
atomic_int ag;

int read_twice(void)        { int a = g; int b = g; return a == b; }
int read_twice_atomic(void) {
    int a = atomic_load_explicit(&ag, memory_order_relaxed);
    int b = atomic_load_explicit(&ag, memory_order_relaxed);
    return a == b;
}
```

`gcc -O2` 的結果：

```text
read_twice:
	mov	eax, 1
	ret
read_twice_atomic:
	mov	edx, DWORD PTR ag[rip]
	mov	eax, DWORD PTR ag[rip]
	cmp	edx, eax
	sete	al
	movzx	eax, al
	ret
```

第一個函式完全不讀記憶體，直接回傳 1。編譯器有權假設普通變數不會被別人偷改。反過來，編譯器也可能**多讀一次**：先檢查 `if (i < n)`，之後再重新從記憶體載入 `i` 去查表。如果 `i` 被別的 thread 改了，邊界檢查就白做了，跳到哪裡都有可能。所以「良性 data race」在 C/C++ 裡不存在，只有「還沒出事的 data race」。

## 底層機制：讀取到底能看到哪個值？

### Modification order：每個 atomic 變數一條時間線

對**單一** atomic 物件的所有寫入，存在一個所有 thread 都同意的總順序，叫 **modification order**。即使全部用 relaxed 也成立。它對應硬體的 cache coherence。

由此得到四條 coherence 規則（A happens before B，對同一個 atomic 變數）：

| 規則 | 內容 |
|---|---|
| write-write | A 寫、B 寫：A 在 modification order 中較早 |
| read-read | A 讀到某值，B 不能讀到更舊的值 |
| read-write | A 讀到的值，必定早於 B 寫的值 |
| write-read | A 寫入後，B 不能讀到比 A 更舊的值 |

一句話：**對同一個變數，視線不會倒退**。寫個程式檢查 read-read：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

#define N 20000000

static _Alignas(64) atomic_int x;

static void *writer(void *p) {
    (void)p;
    for (int i = 1; i <= N; i++)
        atomic_store_explicit(&x, i, memory_order_relaxed);
    return NULL;
}

static void *reader(void *p) {
    long backwards = 0, changes = 0;
    int prev = 0;
    while (prev < N) {
        int now = atomic_load_explicit(&x, memory_order_relaxed);
        if (now < prev) backwards++;
        if (now != prev) changes++;
        prev = now;
    }
    printf("reader %ld: 看到 %ld 次變化，倒退 %ld 次\n", (long)p, changes, backwards);
    return NULL;
}

int main(void) {
    pthread_t w, r[2];
    for (long i = 0; i < 2; i++) pthread_create(&r[i], NULL, reader, (void *)i);
    pthread_create(&w, NULL, writer, NULL);
    pthread_join(w, NULL);
    for (int i = 0; i < 2; i++) pthread_join(r[i], NULL);
    return 0;
}
```

```text
reader 1: 看到 150371 次變化，倒退 0 次
reader 0: 看到 3 次變化，倒退 0 次
```

兩個 reader 各自跳過大量中間值，看到的次數也天差地遠，但從不倒退。編譯器同樣受這條規則約束，不能把同一變數的兩個 relaxed load 對調。

**不同變數**之間則沒有共同的順序。兩個 thread 可以對「x 先變還是 y 先變」有不同看法，標準的註解明白寫出這一點。

```text
 x 的 modification order：  0 ──► 1 ──► 2 ──► 3
 y 的 modification order：  0 ──► 7 ──► 9
                            └─ 兩條線之間沒有預設的對齊方式，
                               要靠 synchronizes-with 把它們釘在一起
```

### 普通變數的讀取

對普通變數，若沒有 data race，讀取一定得到「happens before 它的最後一次寫入」。標準稱為 **visible side effect**。這就是 `cfg.port` 必定是 8080 的正式理由。

### Happens-before 會遞移

通知可以轉手。T2 從沒碰過 `s1`，照樣能安全讀 `payload`：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

static int payload;                    /* 普通變數 */
static atomic_int s1, s2;

static void *t0(void *p) {
    (void)p;
    payload = 42;
    atomic_store_explicit(&s1, 1, memory_order_release);
    return NULL;
}
static void *t1(void *p) {
    (void)p;
    while (!atomic_load_explicit(&s1, memory_order_acquire))
        ;
    atomic_store_explicit(&s2, 1, memory_order_release);     /* 沒碰 payload */
    return NULL;
}
static void *t2(void *p) {
    (void)p;
    while (!atomic_load_explicit(&s2, memory_order_acquire))
        ;
    printf("payload = %d\n", payload);                       /* 從沒讀過 s1 */
    return NULL;
}

int main(void) {
    void *(*fn[3])(void *) = {t0, t1, t2};
    pthread_t t[3];
    for (int i = 0; i < 3; i++) pthread_create(&t[i], NULL, fn[i], NULL);
    for (int i = 0; i < 3; i++) pthread_join(t[i], NULL);
    return 0;
}
```

```text
T0: payload=42 ─sb→ store(s1,rel)
                         │ sw
                         ▼
T1:                 load(s1,acq) ─sb→ store(s2,rel)
                                           │ sw
                                           ▼
T2:                                   load(s2,acq) ─sb→ 讀 payload = 42
```

以 `-fsanitize=thread` 編譯執行，輸出 `payload = 42`，沒有警告。

## DRF-SC：讓大多數人不用讀完標準

整個模型最重要的承諾叫 **DRF-SC**（data-race-free implies sequential consistency）：

> 如果程式沒有 data race，而且同步只使用 mutex 與 `seq_cst` atomic，那麼它的行為就像 sequential consistency：所有 thread 的操作存在一個總交錯順序。

這表示 Part 1 一直使用的「列交錯」推理是合法的，**前提是你遵守條件**。也就是說：

```text
          守住條件                             違反條件
 沒有 data race                       有 data race → UB，什麼都不保證
 + 只用 mutex / seq_cst    ──►        用了較弱的 order → 必須用
 = 可以用交錯法思考                   happens-before 圖推理（Ch 28）
```

判斷有沒有 data race 時，標準的美妙之處在於你只要考慮 SC 的執行：如果所有交錯都沒有 race，你就不需要想 store buffer 或編譯器。

[Ch 25](./25-store-buffer-reordering.md) 的 SB 改用預設的 `atomic_store` / `atomic_load`，`0, 0` 就會被語言禁止，在任何 CPU 上都一樣。這不是因為硬體變乖，而是編譯器有義務產生足夠的指令。

## 對比與取捨

| 模型 | 誰遵守 | 對不同位址的順序 | data race |
|---|---|---|---|
| Sequential consistency | 理想模型 | 全部保持 | 不特別處理 |
| x86-TSO | x86 CPU | 只放鬆 store→load | 硬體沒有這個概念 |
| Armv8 | ARM CPU | 大多可放鬆 | 硬體沒有這個概念 |
| C/C++ | 編譯器加硬體 | 由 memory order 決定 | **UB** |
| Java | JVM | 由 volatile/synchronized 決定 | 有定義但很弱的行為 |

Java 為什麼不選 UB？因為它要在執行不可信任的程式碼時維持型別安全，不能允許「什麼都可能發生」。C/C++ 選擇把最佳化空間留給編譯器，把責任交給程式設計者。

## 踩雷集錦

1. **「A 在時間上早於 B，所以 B 看得到 A」**：牆上時鐘不建立 happens-before。`sleep(1)` 之後再讀普通變數，仍是 data race。
2. **「A happens before B，所以 A 真的先執行」**：也不對。若沒有人觀察得到，編譯器可以交換它們。這個關係規定的是「必須看起來如此」。
3. **「用了 acquire load 就同步了」**：要**讀到 release 寫入的值**才算。讀到舊值時沒有任何邊。
4. **「int 的讀寫在 x86 是 atomic，所以不用 `atomic_int`」**：硬體上不會撕裂，但編譯器不知道你的意圖。[Ch 25](./25-store-buffer-reordering.md) 的 `spin.c` 就是這樣卡死的。
5. **「`volatile` 可以同步 thread」**：C/C++ 的 `volatile` 不建立 synchronizes-with，也不消除 data race。它用於 MMIO 與 signal handler。Java 與 C# 的 `volatile` 是另一回事。
6. **「測試通過就沒有 data race」**：relaxed 版跑 500 次都正確。要用 TSan 加上畫圖論證。

## 進階：再往深一層

**Strongly happens-before。** C++20 起還有一個更強的關係，用來約束 `seq_cst` 的總順序。原因是研究者發現，原先的條文要求 seq_cst 總順序與所有 happens-before 一致，而 POWER 上既有的編譯方式做不到（混用 acquire/release 與 seq_cst 時）。委員會選擇放寬條文（P0668）。實務上的教訓：**不要在同一個變數上混用 seq_cst 與較弱的 order**，除非你願意讀那篇論文。

**標準不是演算法，是約束。** 模型的寫法是：列出所有候選執行，每個候選指定「每個讀取讀到哪個寫入」，再用規則剔除不合法的。剩下的都允許發生。[Ch 30](./30-litmus-herd7.md) 的 herd7 就是把這件事自動化。

**實作 mutex 的人也適用。** mutex 的 lock 是 acquire、unlock 是 release。所以臨界區外的操作可以被搬**進**臨界區，臨界區內的不能搬**出**去。這叫 roach motel 原則：進得去，出不來。

## 動手練習

1. 把 `publish.c` 的 `ready` 改成普通 `int`，用 `-O2` 編譯並以 `timeout 3` 執行。先畫圖，指出有幾組 data race，再用 TSan 核對。
2. 把 `chain.c` 裡 T1 的 store 改成 relaxed，畫出少了哪條邊，再用 TSan 驗證 `payload` 是否被回報。
3. 寫一個用 mutex 保護計數器的程式，畫出三次加鎖之間的 happens-before 圖，標出每條邊是 sb 還是 sw。

## 本章重點整理

- Happens-before 由「同 thread 的先後」與「跨 thread 的通知」串接而成，與牆上時間無關。
- 兩個衝突存取，至少一個非 atomic，又沒有 happens-before，就是 data race，也就是 UB。
- 每個 atomic 變數有自己的 modification order；不同變數之間沒有預設的共同順序。
- 沒有 data race，且只用 mutex 與 seq_cst，就能放心用交錯法思考（DRF-SC）。

## 自我檢核

- [ ] 不看筆記，能否畫出 publish 範例的 happens-before 圖，並說出拿掉 release 後少了什麼？
- [ ] 如果同事說「這個 race 是良性的，最多讀到舊值」，你會用哪個例子反駁？
- [ ] 能否舉出一個沒有 data race、卻有 race condition 的程式？
- [ ] 你最近寫的程式裡，哪些共享變數的保護能明確指出 synchronizes-with 的兩端？

## 延伸閱讀

### 論文

- **[How to miscompile programs with "benign" data races](https://www.usenix.org/legacy/event/hotpar11/tech/final_files/Boehm.pdf)** — Hans-J. Boehm，HotPar（2011）
  - **核心貢獻**：逐一展示各種「看起來無害」的 race 如何被合法的編譯轉換弄壞。
  - **讀哪裡**：整篇都短，重點是各個程式片段；不需要形式化背景。
  - **和本章的關聯**：本章「為什麼是 UB」一節的完整版。
- **[Mathematizing C++ Concurrency](https://user.it.uu.se/~tjawe125/publications/batty11mathematizing.pdf)** — Batty、Owens、Sarkar、Sewell、Weber，POPL（2011）
  - **核心貢獻**：把標準草案形式化，過程中找出並協助修正條文問題，並證明 x86 編譯方式正確。
  - **讀哪裡**：前兩節的範例與關係圖；定理證明可跳過。前提是讀懂本章的三個關係。

### 文章

- **[The Synchronizes-With Relation](https://preshing.com/20130823/the-synchronizes-with-relation/)** — Jeff Preshing（2013）
  - **讀哪裡**：整篇；特別看他強調「執行期真的讀到值」才成立的段落。
- **[Programming Language Memory Models](https://research.swtch.com/plmm)** — Russ Cox（2021）
  - **能學到什麼**：Java、C++、Rust、Go、JavaScript 為何做出不同選擇，以及 DRF-SC 的來歷。
  - **前提**：先讀他的硬體篇或本課 Ch 25。

### 官方文件

- **[C++ 工作草案 [intro.races]](https://eel.is/c++draft/intro.races)**
  - **讀哪裡**：第 2 段 conflict、第 4 段 modification order、第 7 段 happens before、第 17 段 data race。段落編號會隨草案更新而變動。
- **[P0668R5: Revising the C++ memory model](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2018/p0668r5.html)**
  - **讀哪裡**：開頭到 POWER 範例；屬於進階選讀，建議讀完 Ch 28 再回來。

規則有了，接著要學怎麼用最少的約束達成需要的邊，並看清楚每一種 memory order 少給了什麼。

→ [Ch 28 acquire/release、relaxed 與 seq_cst](./28-memory-orders.md)
