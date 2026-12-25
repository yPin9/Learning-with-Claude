# Ch 19 — ThreadSanitizer 的用法與原理

> **目標**：逐行讀懂 TSan 的報告，知道它靠什麼判斷「這是 data race」，並說得出它什麼時候會漏報、什麼時候會冤枉你。

> **環境**：gcc 11.4（libtsan.so.0）、clang 14，WSL2 Ubuntu 22.04，x86-64。標明「容器」的段落用 [Ch 0](./00-environment-setup.md) 建的 `mtlab` 映像（gcc 13.3、clang 18.1.3）。

## 為什麼需要這個？

[Ch 4](./04-race-condition.md) 的教訓是：race 不一定每次發作。看這支程式，兩個 thread 各加 1000 次，沒有鎖：

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

struct stats {
    long hits;      /* 兩個 thread 都會改，沒有鎖 */
    long misses;
};

static void record_hit(struct stats *s)
{
    s->hits++;
}

static void *worker(void *arg)
{
    struct stats *s = arg;
    for (int i = 0; i < 1000; i++)
        record_hit(s);
    return NULL;
}

int main(void)
{
    struct stats *s = calloc(1, sizeof *s);
    pthread_t a, b;

    pthread_create(&a, NULL, worker, s);
    pthread_create(&b, NULL, worker, s);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("hits = %ld (預期 2000)\n", s->hits);
    free(s);
    return 0;
}
```

用一般的 `-O1` 編譯，連跑三次：

```text
hits = 2000 (預期 2000)
hits = 2000 (預期 2000)
hits = 2000 (預期 2000)
```

答案全對，bug 卻真的在。每個 thread 只加 1000 次，常常在另一個 thread 建立好之前就做完了，兩邊根本沒重疊到。

早期的人怎麼找這種 bug？讀 code、加 log、跑一整晚的壓力測試。這些方法都在等「錯誤結果」出現。TSan（ThreadSanitizer）換了一個問題：**不問結果對不對，問兩次存取之間有沒有同步關係**。所以就算這次結果是 2000，它照樣抓得到。

## 先建立直覺

想像兩個人改同一份紙本文件，彼此只能透過「交接簽名」知道對方做過什麼。稽核員不看文件最後的內容，只看簽名紀錄：

```text
T1:  改文件 ──► 簽名交出 ┐
                         └──► T2: 簽名收下 ──► 改文件      有箭頭：沒問題

T1:  改文件
T2:  改文件                                               沒箭頭：data race
```

這支箭頭叫 **happens-before**（先行發生）。這一章用下面四條規則就夠了，正式定義在 [Ch 27](./27-memory-model.md)：

1. 同一個 thread 裡，先執行的在後執行的之前。
2. `pthread_mutex_unlock(&m)` 在**之後**拿到同一把 `m` 的 `lock` 之前。
3. `pthread_create` 在新 thread 的第一行之前；thread 的最後一行在 `pthread_join` 返回之前。
4. 箭頭可以接力：A 在 B 前、B 在 C 前，則 A 在 C 前。

兩次存取碰同一塊記憶體、至少一次是寫入、至少一次不是 atomic，而且兩個方向都找不到箭頭，就是 data race。

這個比喻有一個限制：箭頭代表「保證的順序」，不代表「牆上時鐘的先後」。T1 早一秒寫完，不等於有箭頭。

## 逐行讀一份報告

編譯時加 `-fsanitize=thread`，**編譯和連結都要加**。執行時用 `setarch -R` 關掉位址隨機化：

```bash
gcc -std=c11 -Wall -Wextra -Og -g -pthread -fsanitize=thread stats.c -o stats
setarch -R ./stats
echo "exit=$?"
```

```text
==================
WARNING: ThreadSanitizer: data race (pid=309802)
  Read of size 8 at 0x7b0400000000 by thread T2:
    #0 record_hit /home/ypp/mtlab/part3/ch19/stats.c:12 (stats+0x12a3)
    #1 worker /home/ypp/mtlab/part3/ch19/stats.c:19 (stats+0x12e7)

  Previous write of size 8 at 0x7b0400000000 by thread T1:
    #0 record_hit /home/ypp/mtlab/part3/ch19/stats.c:12 (stats+0x12ae)
    #1 worker /home/ypp/mtlab/part3/ch19/stats.c:19 (stats+0x12e7)

  Location is heap block of size 16 at 0x7b0400000000 allocated by main thread:
    #0 calloc ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:672 (libtsan.so.0+0x31edc)
    #1 main /home/ypp/mtlab/part3/ch19/stats.c:25 (stats+0x133a)

  Thread T2 (tid=309805, running) created by main thread at:
    #0 pthread_create ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:969 (libtsan.so.0+0x605b8)
    #1 main /home/ypp/mtlab/part3/ch19/stats.c:29 (stats+0x1374)

  Thread T1 (tid=309804, finished) created by main thread at:
    #0 pthread_create ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:969 (libtsan.so.0+0x605b8)
    #1 main /home/ypp/mtlab/part3/ch19/stats.c:28 (stats+0x135c)

SUMMARY: ThreadSanitizer: data race /home/ypp/mtlab/part3/ch19/stats.c:12 in record_hit
==================
ThreadSanitizer: reported 1 warnings
hits = 2000 (預期 2000)
exit=66
```

位址、pid、哪個 thread 先被抓到，你的都會不同。固定的是結構，依這個順序讀：

| 段落 | 它在說什麼 | 你要問的問題 |
|---|---|---|
| `Read of size 8 ... by thread T2` | **現在**這次存取：讀 8 bytes | 是哪個變數？`long` 剛好 8 bytes |
| `Previous write ... by thread T1` | 之前那次衝突的存取，沒有箭頭接到現在 | 這兩行本來打算靠哪把鎖保護？ |
| `(mutexes: write M0)`（這份沒有） | 存取當時手上的鎖 | 兩邊有共同的鎖嗎？這份報告兩邊都沒鎖 |
| `Location is heap block of size 16` | 這塊記憶體是誰、在哪裡配置的 | 找出物件；全域變數會直接寫名字 |
| `Thread T2 ... created by` | 兩個 thread 在哪一行出生 | 它們是哪個角色？ |
| `SUMMARY` | 一行版，給 log 搜尋用 | |

三個細節：

- `T1 (finished)`：T1 早就結束了，race 仍然被抓到。「結束」不是箭頭，`pthread_join` 才是，而且只對呼叫 join 的 thread 有效。
- 只報了 1 次，不是 1000 次。相同堆疊的報告會去重複。
- 程式**沒有停下來**，照樣印出結果，只是 exit code 變成 66（TSan 的預設值）。

### 最佳化會改掉報告的行號

同一支程式改用 `-O1`，gcc 11.4 的報告變成這樣：

```text
  Read of size 8 at 0x7b0400000000 by thread T2:
    #0 worker /home/ypp/mtlab/part3/ch19/stats.c:18 (stats+0x12a7)
```

`record_hit` 不見了，行號指向 `for` 那行。gcc 把函式 inline，又把累加搬出迴圈：先讀一次、在暫存器加 1000 次、最後寫一次。報告說的是**編譯後**的存取。clang 14 在 `-O1` 仍然指到 `record_hit` 第 12 行。讀到對不上的行號時，換成 `-Og` 再跑一次。

### 不用 setarch 會怎樣

```text
FATAL: ThreadSanitizer: unexpected memory mapping 0x56b8fbd26000-0x56b8fbd27000
```

在這台機器直接跑 8 次，8 次都這樣。這不是你的 bug：新 kernel 的位址隨機化位移較大，把程式放到這版 TSan 沒預留的位址範圍。`setarch -R` 只關掉這一個 process 的隨機化。細節見 [Ch 0](./00-environment-setup.md)。

## 底層機制：它是怎麼運作的？

TSan 由兩部分組成：編譯器插入的呼叫，以及執行期函式庫。

### 第一步：編譯器在每次存取前插入通報

反組譯 `record_hit`（`objdump -d stats`，節錄，省略進出函式的樣板）：

```asm
call   1130 <__tsan_func_entry@plt>
mov    %rbx,%rdi                      ; 參數：要存取的位址
call   10f0 <__tsan_read8@plt>        ; 「我要讀這裡 8 bytes」
mov    (%rbx),%rbp                    ; 真正的讀
mov    %rbx,%rdi
call   1140 <__tsan_write8@plt>       ; 「我要寫這裡 8 bytes」
add    $0x1,%rbp
mov    %rbp,(%rbx)                    ; 真正的寫
call   1150 <__tsan_func_exit@plt>
```

一行 `s->hits++` 多出四次函式呼叫。`func_entry/exit` 用來記錄呼叫堆疊，報告裡的 `#0 #1` 就是這樣來的。`pthread_mutex_lock`、`malloc`、`memcpy` 等函式庫函式則由 TSan 攔截（interceptor），換成會先記錄再呼叫原版的版本。

### 第二步：用 vector clock 記住「誰知道誰做到哪裡」

每個 thread 帶一個陣列 `C`，`C[u]` 代表「我知道 thread u 做到第幾段」。這就是 **vector clock**（向量時鐘）。規則只有三條：

- `unlock(m)`：把自己的 `C` 存進鎖 `L[m]`，再把自己那格加 1，開始新的一段。
- `lock(m)`：把 `L[m]` 併進自己的 `C`，每格取較大值。這就是箭頭。
- 存取 `x`：檢查以前每次衝突的存取。如果它發生在 thread u 的第 e 段，而 `C[u] < e`，代表我對那一刻一無所知，報 race。

（真正的 TSan 還處理 create/join、atomic、條件變數等，都是同一套「存出去、併進來」。）把它寫成 Python：

```python
#!/usr/bin/env python3
"""迷你 happens-before race 偵測器：重播一串事件，找出沒有箭頭的衝突存取。"""

def join(a, b):
    return [max(x, y) for x, y in zip(a, b)]

def detect(events, nthreads):
    # 每個 thread 自己那一格從 1 開始；0 代表「我對他一無所知」
    C = [[1 if i == t else 0 for i in range(nthreads)] for t in range(nthreads)]
    L = {}           # 每把鎖記住「上次放開時，放開者知道什麼」
    seen = {}        # 每個變數的歷史存取：(thread, 當時的 epoch, 讀或寫)
    for step, (t, op, obj) in enumerate(events):
        if op == "lock":
            C[t] = join(C[t], L.get(obj, [0] * nthreads))
        elif op == "unlock":
            L[obj] = C[t][:]
            C[t][t] += 1                     # 之後的事件屬於新的一段
        elif op in ("read", "write"):
            for u, epoch, prev in seen.get(obj, []):
                conflict = u != t and "write" in (op, prev)
                if conflict and epoch > C[t][u]:   # 我還不知道 u 的那一刻
                    print(f"  RACE: step {step} T{t} {op} {obj} "
                          f"<-> T{u} {prev}@{epoch}，但 C{t}={C[t]}")
            seen.setdefault(obj, []).append((t, C[t][t], op))
        print(f"  {step}: T{t} {op:6} {obj:4}  C{t}={C[t]}")

T0, T1 = 0, 1
print("[1] 都在鎖內")
detect([(T0, "lock", "m"), (T0, "write", "x"), (T0, "unlock", "m"),
        (T1, "lock", "m"), (T1, "write", "x"), (T1, "unlock", "m")], 2)
print("[2] 都在鎖外，鎖剛好補了一支箭頭")
detect([(T0, "write", "x"), (T0, "lock", "m"), (T0, "unlock", "m"),
        (T1, "lock", "m"), (T1, "unlock", "m"), (T1, "write", "x")], 2)
print("[3] 同一支程式，另一種交錯")
detect([(T1, "lock", "m"), (T1, "unlock", "m"), (T1, "write", "x"),
        (T0, "write", "x"), (T0, "lock", "m"), (T0, "unlock", "m")], 2)
```

```text
[1] 都在鎖內
  0: T0 lock   m     C0=[1, 0]
  1: T0 write  x     C0=[1, 0]
  2: T0 unlock m     C0=[2, 0]
  3: T1 lock   m     C1=[1, 1]
  4: T1 write  x     C1=[1, 1]
  5: T1 unlock m     C1=[1, 2]
[2] 都在鎖外，鎖剛好補了一支箭頭
  0: T0 write  x     C0=[1, 0]
  1: T0 lock   m     C0=[1, 0]
  2: T0 unlock m     C0=[2, 0]
  3: T1 lock   m     C1=[1, 1]
  4: T1 unlock m     C1=[1, 2]
  5: T1 write  x     C1=[1, 2]
[3] 同一支程式，另一種交錯
  0: T1 lock   m     C1=[0, 1]
  1: T1 unlock m     C1=[0, 2]
  2: T1 write  x     C1=[0, 2]
  RACE: step 3 T0 write x <-> T1 write@2，但 C0=[1, 0]
  3: T0 write  x     C0=[1, 0]
  4: T0 lock   m     C0=[1, 1]
  5: T0 unlock m     C0=[2, 1]
```

看 [1] 的 step 3：T1 拿到鎖後，`C1[0]` 從 0 變 1，也就是「我知道 T0 的第 1 段」。T0 的寫入正好在第 1 段，所以安全。

[2] 和 [3] 是同一支有 bug 的程式，只差交錯不同，一次沒報、一次報了。這是本章最重要的一個限制，後面會用真的 TSan 重現。

### 第三步：把歷史存進 shadow memory

我們的 Python 版把每次存取都留著，真的程式會把記憶體吃光。TSan 用 **shadow memory**（影子記憶體）：應用程式每 8 bytes，對應固定位置的一小組格子，每格記一次存取。

```text
應用程式記憶體        shadow：直接用位址換算，不用查表
┌──────────┐        ┌────────┬────────┬────────┬────────┐
│ 8 bytes  │ ─────► │ 存取 1 │ 存取 2 │ 存取 3 │ 存取 4 │
└──────────┘        └────────┴────────┴────────┴────────┘
                     每格：哪個 thread、第幾段（epoch）、
                          碰了 8 bytes 裡的哪幾個、讀或寫
```

- 每格不存整個 vector clock，只存「誰、第幾段」兩個數字。檢查時拿自己的 `C[誰]` 來比，一次比較就夠。這個省空間的想法和 FastTrack 論文的 epoch 相同。
- 四格滿了怎麼辦？丟掉一格。先挑可以取代的，沒有就選一格犧牲，所以**歷史會被忘掉**，這也是漏報的來源。
- gcc 11 的 runtime 每格 64 bits，8 bytes 配 32 bytes 的 shadow。gcc 13 和新版 LLVM 改寫後每格 32 bits，配 16 bytes（查自 `tsan_defs.h` 與 `tsan_shadow.h`）。
- 舊存取的呼叫堆疊另外放在每個 thread 的環形紀錄裡，它也會被覆蓋。

堆疊被覆蓋時，報告會變成這樣（把紀錄調到最小，再讓 thread 多做一千萬次函式呼叫）：

```text
  Previous write of size 4 at 0x555555558020 by thread T1:
    [failed to restore the stack]
```

race 還是真的，只是找不回案發現場。用 `TSAN_OPTIONS=history_size=7`（gcc 11 的最大值）可以加大紀錄，但不保證夠：這個例子調到 7 仍然救不回來。

### 開銷

4 個 thread 各自反覆走訪 8 MiB 的陣列，`-O1`，每種跑 5 次取中位數：

| | 時間中位數（範圍） | 最大 RSS |
|---|---|---|
| 一般版 | 134 ms（92–207） | 33 MiB |
| TSan | 1038 ms（693–1403） | 175 MiB |

大約慢 8 倍，記憶體 5 倍。量測時機器上還有其他工作，範圍很寬，當成量級就好。clang 官方文件寫的是慢 5–15 倍、記憶體 5–10 倍。所以 TSan 版拿來跑測試，**不會**放上正式環境。

## 它也抓 deadlock 的可能

兩把鎖、兩種順序。`main` 建立 `t1`、join 完才建立 `t2`，所以這次絕對不會卡住（節錄，兩個函式的行號 7–25）：

```c
static void *t1(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&A);
    pthread_mutex_lock(&B);
    pthread_mutex_unlock(&B);
    pthread_mutex_unlock(&A);
    return NULL;
}

static void *t2(void *arg)
{
    (void)arg;
    pthread_mutex_lock(&B);
    pthread_mutex_lock(&A);
    pthread_mutex_unlock(&A);
    pthread_mutex_unlock(&B);
    return NULL;
}
```

```text
WARNING: ThreadSanitizer: lock-order-inversion (potential deadlock) (pid=242051)
  Cycle in lock order graph: M0 (0x555555558080) => M1 (0x555555558040) => M0

  Mutex M1 acquired here while holding mutex M0 in thread T1:
    #1 t1 /home/ypp/mtlab/part3/ch19/abba.c:11 (abba+0x12ed)

  Mutex M0 acquired here while holding mutex M1 in thread T2:
    #1 t2 /home/ypp/mtlab/part3/ch19/abba.c:21 (abba+0x129a)
（省略 interceptor 的 #0 與 thread 建立位置）
跑完了，沒有卡住
```

TSan 記錄「拿著 A 時又拿了 B」，畫成 A→B 的圖，圖上出現環就警告。概念在 [Ch 11](./11-deadlock-liveness.md)。加上 `TSAN_OPTIONS=second_deadlock_stack=1`，它會連第一把鎖在哪裡拿的也印出來。

## 漏報：沒報不等於沒有

TSan 只看**這次執行真的發生的事**。這支程式的 `data` 完全沒有保護：

```c
#define _DEFAULT_SOURCE   /* usleep */
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int data;         /* 沒有任何鎖保護 */
static int log_lines;    /* 由 m 保護 */

static void log_once(void)
{
    pthread_mutex_lock(&m);
    log_lines++;
    pthread_mutex_unlock(&m);
}

static void *first(void *arg)
{
    (void)arg;
    data = 1;            /* 寫在鎖外面 */
    log_once();
    return NULL;
}

static void *second(void *arg)
{
#ifdef SWAP
    (void)arg;
    data = 2;            /* 先寫再碰鎖：兩個 write 之間沒有箭頭 */
    log_once();
#else
    usleep(100 * 1000);  /* 讓 first 幾乎一定先跑完 */
    log_once();
    data = 2;            /* 也寫在鎖外面 */
    (void)arg;
#endif
    return NULL;
}

int main(void)
{
    pthread_t a, b;
    pthread_create(&a, NULL, first, NULL);
    pthread_create(&b, NULL, second, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("data=%d log_lines=%d\n", data, log_lines);
    return 0;
}
```

```text
$ setarch -R ./hidden; echo "exit=$?"       （連跑 3 次都一樣）
data=2 log_lines=2
exit=0
```

加上 `-DSWAP`，讓 `second` 先寫再碰鎖：

```text
SUMMARY: ThreadSanitizer: data race /home/ypp/mtlab/part3/ch19/hidden.c:29 in second
```

第一種跑法就是 vc.py 的 [2]：兩次寫入都在鎖外，但 `log_once` 的 `m` 湊巧補了一支箭頭。換一種交錯，箭頭就沒了。寫 log、`malloc` 裡的鎖都可能這樣遮住你的 bug。

漏報的來源整理：

1. **這條路徑沒跑到**。沒執行的 code，TSan 一無所知。
2. **這次的交錯湊巧有箭頭**，如上。
3. **shadow 格子不夠**，舊存取被擠掉。
4. **沒有被插樁的 code**：沒加 `-fsanitize=thread` 的函式庫、inline assembly 裡的存取都看不見。
5. **race 不是 data race**：每次存取都有鎖，但「先檢查再動手」分成兩段。TSan 不管這種邏輯錯誤，見 [Ch 22](./22-stress-reproduce.md)。

## 誤報：它也會冤枉你

報告多數是真的，先假設自己錯。但有兩類已知的例外。

### atomic_thread_fence

fence 是一種獨立的排序指令，[Ch 29](./29-fences-x86-arm.md) 會教。這裡先知道結論：下面的 `USE_FENCE` 寫法依 C11 是正確的（節錄；`main` 建立並 join 這兩個 thread）。

```c
static int payload;
static atomic_int ready;

static void *producer(void *arg)
{
    (void)arg;
    payload = 42;
#ifdef USE_FENCE
    atomic_thread_fence(memory_order_release);
    atomic_store_explicit(&ready, 1, memory_order_relaxed);
#else
    atomic_store_explicit(&ready, 1, memory_order_release);
#endif
    return NULL;
}

static void *consumer(void *arg)
{
    (void)arg;
#ifdef USE_FENCE
    while (atomic_load_explicit(&ready, memory_order_relaxed) == 0)
        ;
    atomic_thread_fence(memory_order_acquire);
#else
    while (atomic_load_explicit(&ready, memory_order_acquire) == 0)
        ;
#endif
    printf("payload = %d\n", payload);
    return NULL;
}

```

```text
（一般版：release / acquire 放在 atomic 操作上）
payload = 42

（-DUSE_FENCE）
WARNING: ThreadSanitizer: data race (pid=241837)
  Read of size 4 at 0x555555558018 by thread T1:
    #0 consumer /home/ypp/mtlab/part3/ch19/fence.c:32 (fence_f+0x135c)
  Previous write of size 4 at 0x555555558018 by thread T2:
    #0 producer /home/ypp/mtlab/part3/ch19/fence.c:11 (fence_f+0x12e6)
（以下省略）
```

TSan 不支援獨立的 fence，看不到它建立的箭頭。gcc 11、gcc 13、clang 14、clang 18 實測都會誤報。GCC 文件也明說：TSan 不支援 `std::atomic_thread_fence`，可能誤報，並提供 `-Wtsan` 警告。

這個警告有個陷阱。C++ 用 gcc-12 編譯時預設會看到它；但 C 的 `atomic_thread_fence` 是系統標頭裡的 macro，我們的 gcc 11 和 12 預設**什麼都不說**，加 `-Wsystem-headers` 才出現：

```text
fence.c:13:5: warning: ‘atomic_thread_fence’ is not supported with ‘-fsanitize=thread’ [-Wtsan]
```

clang 曾在 2026 年 1 月合併類似的警告，幾天後又撤回，所以別指望它提醒你。實務做法是把順序放在 atomic 操作本身，像上面的一般版。

### CAS 的失敗順序比成功順序強

C++17 起，`compare_exchange` 的失敗順序可以比成功順序強，例如成功用 `relaxed`、失敗用 `acquire`（術語見 [Ch 28](./28-memory-orders.md)）。gcc 11 的 TSan 不理會較強的失敗順序，於是把正確的程式報成 data race。我們用一支只靠 CAS 失敗路徑取得指標的程式測試：

| 建置 | 10 次執行中有報告的次數 |
|---|---|
| gcc 11.4，成功 `relaxed`、失敗 `acquire` | 10 |
| gcc 11.4，兩者都用 `acquire` | 0 |
| gcc 13.3（`mtlab` 容器），成功 `relaxed`、失敗 `acquire` | 0 |

遇到時換新版編譯器確認，或把成功順序提高到至少和失敗順序一樣強。[Ch 37](./37-treiber-stack-aba.md) 之後的 lock-free 程式會碰到這種寫法。

### 沒有插樁的同步

假設第三方函式庫用 `xchg` 組合語言指令自己做了一把鎖 `lib_lock` / `lib_unlock`，而且沒用 TSan 編譯。我們的程式這樣用它（節錄，兩個 thread 各呼叫 1000 次；沒定義 `ANNOTATE` 時兩個 `HB_` 是空的）：

```c
#if defined(__SANITIZE_THREAD__) && defined(ANNOTATE)
#include <sanitizer/tsan_interface.h>
#define HB_ACQUIRE(p) __tsan_acquire(p)
#define HB_RELEASE(p) __tsan_release(p)
#else
#define HB_ACQUIRE(p) ((void)(p))
#define HB_RELEASE(p) ((void)(p))
#endif

static int l;
static long counter;

static void bump_counter(void)
{
    lib_lock(&l);
    HB_ACQUIRE(&l);          /* 告訴 TSan：這裡接上前一個 release */
    counter++;
    HB_RELEASE(&l);          /* 要在真的放開鎖之前標 */
    lib_unlock(&l);
}
```

沒註記的版本，`counter` 有鎖保護，TSan 仍然報 `data race ... in bump_counter`，因為它看不見 `xchg`。修法依優先順序：

1. **把函式庫也用 TSan 編譯**，並改用 atomic 而不是 inline assembly。
2. **加註記**，告訴 TSan 箭頭在哪。用 `-DANNOTATE` 編譯後 exit code 是 0。這等於你向它保證，保證錯了就會遮住真的 bug。
3. **suppression**（壓制），見下一節。

## Suppression 與常用選項

把規則寫進檔案，每行是 `類型:樣式`，樣式比對函式名、檔名或模組名：

```text
race:bump_counter
```

```bash
TSAN_OPTIONS="suppressions=tsan.supp print_suppressions=1" setarch -R ./uselib
```

```text
ThreadSanitizer: Matched 1 suppressions (pid=242094):
1 race:bump_counter
counter = 2000
```

壓制不是修好。每一行都要用 `#` 註明原因與 issue 編號，並保留 `print_suppressions=1`，才看得出哪些已經用不到。樣式寫得越寬，遮住的真 bug 越多。

| `TSAN_OPTIONS` | 作用 | 什麼時候用 |
|---|---|---|
| `halt_on_error=1` | 第一個錯誤就停 | 找第一個原因；後面的報告常是連鎖反應 |
| `exitcode=77` | 改掉預設的 66 | 讓 CI 分辨「測試失敗」與「有 race」 |
| `log_path=/tmp/tsan` | 寫到 `/tmp/tsan.<pid>` | 被測程式會吃掉 stderr |
| `history_size=7` | 記更多歷史 | 出現 `failed to restore the stack` |
| `second_deadlock_stack=1` | deadlock 報告多印一組堆疊 | 追鎖順序 |

多個選項用空白或冒號隔開。

## 放進 CI

```yaml
# 未實測：GitHub Actions 設定，請依你的專案調整
tsan:
  runs-on: ubuntu-24.04
  steps:
    - uses: actions/checkout@v4
    - run: cmake -B build -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_C_FLAGS="-fsanitize=thread -g" -DCMAKE_CXX_FLAGS="-fsanitize=thread -g"
    - run: cmake --build build
    - run: setarch -R ctest --test-dir build --repeat until-fail:5 --output-on-failure
      env:
        TSAN_OPTIONS: "halt_on_error=1 suppressions=tsan.supp"
```

四個重點：獨立一個 job，不和 ASan 混用（兩者不能同時開）；重跑幾次，讓交錯有變化；測試逾時放寬到平常的 10 倍左右；**有報告就讓 build 失敗**。只印警告的 TSan，一個月後不會有人看。

## 對比與取捨

| 方法 | 抓什麼 | 代價 | 弱點 |
|---|---|---|---|
| 跑很多次看結果 | 有外顯症狀的 bug | 時間 | 抓到也不知道在哪一行 |
| TSan | data race、鎖順序 | 重新編譯；慢數倍 | 只看跑過的路徑與交錯 |
| Helgrind / DRD（[Ch 20](./20-helgrind-static-analysis.md)） | 同上，加 API 誤用 | 不用重新編譯；更慢 | 不懂 C11 atomic |
| 靜態分析（[Ch 20](./20-helgrind-static-analysis.md)） | 忘記拿鎖 | 寫註解 | 只查鎖的規矩 |
| Model checking（[Ch 23](./23-model-checking.md)） | 小程式的所有交錯 | 狀態爆炸 | 程式要很小 |

為什麼不把每種交錯都推導出來，順便解決漏報？因為那需要猜測「另一種交錯下程式會走哪條路」，容易猜錯而製造誤報。TSan 選擇只報這次執行中確實沒有箭頭的存取，換來報告大多可信。

## 踩雷集錦

1. **「TSan 乾淨，所以沒有 race」**：它只保證這次執行、它看得到的部分沒抓到。要搭配能走到各條路徑的測試。
2. **「結果是對的，這份報告是誤報」**：本章第一個例子的結果就是對的。結果正確不能證明有同步。
3. **「加個 `sleep` 就不報了，修好了」**：TSan 不把 sleep 當箭頭。報告不見多半是別的鎖湊巧補了一支，如 `hidden.c`。
4. **「加 `volatile` 就好」**：`volatile` 不建立 happens-before，TSan 照報，它也真的是 data race。用 atomic 或鎖。
5. **「只有一個檔案加 `-fsanitize=thread` 就夠」**：沒加的部分會同時造成漏報和誤報。整個程式都要加。
6. **在 gdb 裡跑 TSan 版**：gdb 預設已關掉位址隨機化，在本機剛好省了 `setarch`；但 clang 文件提醒，有些環境關掉反而讓 shadow 配置失敗，遇到時用 `set disable-randomization off`。

## 進階：再往深一層

- **`__attribute__((no_sanitize("thread")))`**：讓單一函式的一般存取不檢查。先確定你真的懂它為什麼安全，並寫註解。
- **atomic 不會被報成 data race，但用錯 memory order 會間接被抓到**：把 `ready` 的 release 改成 relaxed，箭頭消失，TSan 會報 `payload`。它在 x86 上抓得到 x86 硬體本身不會表現出來的錯，這對 [Ch 28](./28-memory-orders.md) 很有用。
- **新版會主動攪動排程**：LLVM 在 2026 年加入 adaptive delay（`TSAN_OPTIONS=enable_adaptive_delay=1`），在同步點注入延遲。本課的 clang 18 還沒有這個選項，見 [Ch 22](./22-stress-reproduce.md)。
- **面試常問**：「TSan 和 lockset 演算法差在哪？」提示：`hidden.c` 用 lockset 一定抓得到，但 lockset 會冤枉用 create/join 交接的正確程式。下一章動手比。

## 動手練習

1. 把 `stats.c` 的 `hits++` 用 mutex 保護，確認 exit code 變 0。再只保護其中一個 thread，讀報告中的 `mutexes:` 欄位。
2. 在 `vc.py` 加上 `create` 與 `join` 事件：create 時子 thread 併入父的 `C`，join 時父併入子的。驗證「main 寫、create、子寫、join、main 讀」不會報。
3. 把 `fence.c` 一般版的 `memory_order_release` 改成 `memory_order_relaxed`，**先預測** TSan 報不報，再執行。

## 本章重點整理

- TSan 不看結果，看兩次衝突存取之間有沒有 happens-before 箭頭。
- 編譯器插入通報，vector clock 算箭頭，shadow memory 存最近幾次存取。
- 報告多數可信，但 fence 與沒插樁的同步會誤報；沒報告則只代表這次沒看到。

## 自我檢核

- [ ] 蓋上書，畫出 lock/unlock 時 vector clock 怎麼變，並說明為什麼 `hidden.c` 這次沒被抓到
- [ ] 同事說「TSan 報了，但結果都對，忽略吧」，你怎麼回答？
- [ ] 能說出兩種漏報與兩種誤報，各舉一個具體情境
- [ ] 你手上的專案若要加 TSan，哪些相依函式庫會是問題？

## 延伸閱讀

### 論文

- **[ThreadSanitizer – data race detection in practice](https://research.google.com/pubs/archive/35604.pdf)** — Konstantin Serebryany、Timur Iskhodzhanov（WBIA 2009）
  - **讀哪裡**：前半的演算法與報告說明。這是**第一代**，建立在 Valgrind 上，並混用 lockset；現在編譯器內建的是重寫過的第二代之後，細節不同
  - **和本章的關聯**：看作者為什麼從混合式走向純 happens-before
- **[FastTrack: Efficient and Precise Dynamic Race Detection](https://www.cs.williams.edu/~freund/papers/fasttrack-7-2016.pdf)** — Cormac Flanagan、Stephen Freund（PLDI 2009）
  - **核心貢獻**：多數存取用一個 epoch 就能取代整個 vector clock
  - **讀哪裡**：前面介紹 vector clock 與 epoch 的部分；證明可跳過。先跑懂 `vc.py` 再讀

### 官方文件

- **[Clang：ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html)** — 讀 Limitations 與 suppression 兩段；補充本章沒列的平台支援與屬性
- **[ThreadSanitizerAlgorithm](https://github.com/google/sanitizers/wiki/ThreadSanitizerAlgorithm)** — TSan 團隊的 wiki。讀 shadow word 的欄位與替換規則；描述的是 64-bit 格子的版本
- **[GCC 12 Warning Options](https://gcc.gnu.org/onlinedocs/gcc-12.4.0/gcc/Warning-Options.html)** — 搜尋 `-Wtsan`，就是 fence 限制的官方說明

TSan 要重新編譯，而且只看這次的交錯。下一章看不用重新編譯的工具，以及完全不用執行的工具。

→ [Ch 20 Helgrind、DRD 與靜態 thread safety analysis](./20-helgrind-static-analysis.md)
