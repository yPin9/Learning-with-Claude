# Ch 9 — 讀寫鎖

> **目標**：會用 `pthread_rwlock_t`，並能根據臨界區長度與寫入比例判斷它何時比 mutex 快、何時反而更慢；理解 writer starvation 與 glibc 的偏好設定。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、AMD Ryzen 7 5700G（8 核 16 緒）。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。偏好設定一節是 glibc 特有的行為。

## 為什麼需要這個？

[Ch 6](./06-mutex.md) 的 mutex 一次只放一個人進來。但兩個 thread 若都只是**讀**，同時進去並不會壞事：data race 的定義要求至少一方是寫入。設定表、路由表、快取這類資料，可能讀一萬次才寫一次，讓讀者彼此排隊看起來很浪費。

1971 年 Courtois、Heymans、Parnas 把這個問題整理成 readers–writers problem：讀者可以同時進入，寫者必須獨佔。他們同時指出一個難題：讀者與寫者**誰該優先**？論文為兩種選擇各給了一個解法。這個問題今天依然存在，本章後半會親手碰到。

讀寫鎖（rwlock）就是把這個規則包成一個物件。直覺上，讀多寫少時它應該永遠比較快。**這個直覺常常是錯的**，本章的重點就是量給你看。

## 先建立直覺

圖書館的閱覽室：

```text
 讀者：可以很多人一起看            寫者（要換書的館員）：必須清場
 ┌───────────────────┐           ┌───────────────────┐
 │  R1   R2   R3     │           │        W          │
 └───────────────────┘           └───────────────────┘
 門口有一塊「目前人數」的牌子，每個人進出都要親手改它
```

兩個伏筆：

- **那塊牌子。** 讀者之間不用互等，但每個人進出都要改同一塊牌子。如果只進去看一眼，時間大多花在排隊改牌子上。
- **館員何時進得去？** 讀者若川流不息，閱覽室永遠不會空。

相容關係整理如下：

| 已經有人持有 ＼ 想要 | 讀鎖 | 寫鎖 |
|---|---|---|
| 沒有人 | 可以 | 可以 |
| 讀鎖 | 可以（可能受偏好設定影響） | 等 |
| 寫鎖 | 等 | 等 |

## 基本用法

```c
// r0_cache.c：讀多寫少的設定表
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <time.h>

static pthread_rwlock_t rw = PTHREAD_RWLOCK_INITIALIZER;
static int host_id = 1, port = 1;               // 被 rw 保護；不變量：兩者永遠相等

static void *reader(void *arg) {
    long torn = 0;
    for (int i = 0; i < 200000; i++) {
        pthread_rwlock_rdlock(&rw);             // 可以和其他讀者同時進來
        if (host_id != port) torn++;
        pthread_rwlock_unlock(&rw);
    }
    *(long *)arg = torn;
    return NULL;
}

static void *writer(void *arg) {
    for (int i = 0; i < 200; i++) {
        pthread_rwlock_wrlock(&rw);             // 獨佔：此時沒有任何讀者
        host_id++;
        port++;
        pthread_rwlock_unlock(&rw);             // 讀鎖與寫鎖用同一個 unlock
        nanosleep(&(struct timespec){0, 100 * 1000}, NULL);
    }
    return arg;
}

int main(void) {
    pthread_t r[4], w;
    long torn[4], sum = 0;
    pthread_create(&w, NULL, writer, NULL);
    for (int i = 0; i < 4; i++) pthread_create(&r[i], NULL, reader, &torn[i]);
    for (int i = 0; i < 4; i++) { pthread_join(r[i], NULL); sum += torn[i]; }
    pthread_join(w, NULL);
    printf("inconsistent reads = %ld, final = %d/%d\n", sum, host_id, port);
}
```

```text
$ ./r0_cache
inconsistent reads = 0, final = 201/201
```

寫者更新兩個欄位的中途，沒有讀者看得到不一致。用 TSan 執行（`setarch -R`，見 [Ch 0](./00-environment-setup.md)）也沒有回報。

可見性的規則和 mutex 相同：寫者 unlock 之前的寫入，之後拿到讀鎖或寫鎖的人都看得到。

讀鎖裡**不可以寫**任何共享資料，連「順便更新一下命中次數」都不行。此時裡面有很多人，那就是 data race。

## 底層機制：讀鎖也要寫記憶體

讀者進門時要讓寫者知道「裡面還有人」，所以 rwlock 內部必須有一個讀者計數。glibc 把它放在 `__readers` 欄位，低位元放狀態旗標，高位元放讀者數量。原始碼開頭的註解說明了成本：

- 取得讀鎖：對 `__readers` 做一次 atomic 加法。
- 釋放讀鎖：沒有寫者時，做一次 CAS（compare-and-swap，「值沒變才換掉」的原子指令，見 [Ch 26](./26-atomics-cas.md)）。

```text
 mutex 的讀取                    rwlock 的讀取
 ────────────────               ────────────────────────
 atomic：0 → 1                   atomic：__readers += 1
   讀資料                          讀資料（可以和別人重疊）
 atomic：1 → 0                   CAS：   __readers -= 1
```

兩邊都是兩次原子操作，而且**都在修改所有人共用的同一個位置**。同一塊記憶體在某個瞬間只能由一個核心寫入，所以讀者們其實仍然在排隊，只是排的是硬體的隊（細節在 [Ch 24](./24-cache-coherence.md)）。

由此可以預測：

```text
 每次讀取的時間 ≈ [ 改計數：必須輪流 ] + [ 讀資料：可以重疊 ]

 臨界區很短：前者佔大部分 → 沒有東西可以平行 → 沒賺到，還多付狀態管理的成本
 臨界區很長：後者佔大部分 → 真正平行 → 賺很多
```

## 實測：什麼時候真的比較快？

測試程式讓 n 個 thread 反覆「上鎖、讀 `work` 個元素、解鎖」，並以指定比例改做寫入：

```c
static void *worker(void *arg) {
    unsigned rng = (unsigned)(size_t)arg * 2654435761u + 1;   // 各自的亂數種子
    long ops = 0, sum = 0;
    while (!go) { }
    while (!stop) {
        rng = rng * 1103515245u + 12345u;
        int is_write = (int)((rng >> 16) % 1000) < write_permille;
        if (!use_rw) pthread_mutex_lock(&mu);
        else if (is_write) pthread_rwlock_wrlock(&rw);
        else pthread_rwlock_rdlock(&rw);

        if (is_write) table[rng % TABLE]++;
        else for (int i = 0; i < work; i++) sum += table[(rng + i) % TABLE];

        if (use_rw) pthread_rwlock_unlock(&rw);
        else pthread_mutex_unlock(&mu);
        ops++;
    }
    __asm__ volatile("" : : "r"(sum));          // 別讓編譯器刪掉讀取
    return (void *)ops;
}
```

每個設定跑 200 ms、重複 5 次取中位數，數字是每秒百萬次操作（越大越好）。

### 全部是讀，臨界區極短（`work = 1`）

| thread 數 | mutex | rwlock | rwlock ÷ mutex |
|---|---|---|---|
| 1 | 121 | 124 | 1.02 |
| 2 | 44.1 | 27.1 | 0.61 |
| 4 | 45.5 | 19.5 | 0.43 |
| 8 | 32.9 | 15.5 | 0.47 |
| 16 | 28.1 | 13.8 | 0.49 |

**完全沒有寫入，rwlock 在 2 個以上的 thread 時全部比較慢，多半只有 mutex 的一半。** 加到 16 個 thread，rwlock 的總吞吐量只剩 1 個 thread 時的九分之一左右。這就是「大家在搶那塊牌子」。

### 全部是讀，臨界區變長（8 個 thread）

| 每次讀取的元素數 | mutex | rwlock | rwlock ÷ mutex |
|---|---|---|---|
| 10 | 18.6 | 15.6 | 0.84 |
| 100 | 4.40 | 18.3 | 4.2 |
| 1000 | 0.46 | 7.52 | 16.5 |
| 10000 | 0.07 | 0.76 | 10.5 |

讀 10 個元素時 rwlock 還略輸，100 個時就有明顯差距。倍率可以超過 8，是因為 mutex 在激烈競爭時還要額外付出睡眠與喚醒的成本，比「一個人慢慢做」更差。

### 加入寫入（8 個 thread，每次讀 1000 個元素）

寫入比例 0% 量一次，其餘各量三次，列出「rwlock ÷ mutex」的範圍：

| 寫入比例 | rwlock ÷ mutex |
|---|---|
| 0% | 16.5 |
| 0.1% | 5.2 到 6.5 |
| 1% | 2.4 到 2.8 |
| 10% | 0.86 到 0.91 |

優勢掉得比直覺快得多。只混入千分之一的寫入，16 倍就剩 5 到 6 倍；1% 剩不到 3 倍；10% 時已經輸給 mutex。寫者要等裡面所有讀者離開，讀者又要等寫者做完，每次讀寫交替都是一次清場，等待的人還可能要睡著再被叫醒。

> **背景負載足以改變結論。** 上面的數字是在機器大致空閒時量的。同一支程式在 load average 超過 20 時跑，1% 寫入那一列量到的是 0.84 到 1.83，看起來像「優勢完全消失」；而臨界區極短那一組反而接近打平。所以量測前先看 `uptime`，並記下條件。交叉點也會隨 CPU、glibc 版本與存取模式移動，可以帶走的是趨勢：**臨界區夠長、而且寫入非常少，rwlock 才划算。** 要不要用，請以自己的程式量測為準。

## Writer starvation：讀者川流不息

4 個讀者各自「拿讀鎖、忙 100 us、放開、馬上再拿」。寫者晚 50 ms 到，最多等 2 秒：

```c
static void *reader(void *arg) {
    while (!stop) {
        pthread_rwlock_rdlock(&rw);
        busy_us(100);                          // 讀 100 us
        reads++;
        pthread_rwlock_unlock(&rw);
    }
    return arg;
}

static void run(const char *name, int kind) {
    pthread_rwlockattr_t a;
    pthread_rwlockattr_init(&a);
    pthread_rwlockattr_setkind_np(&a, kind);
    pthread_rwlock_init(&rw, &a);
    stop = 0; reads = 0;

    pthread_t t[READERS];
    for (int i = 0; i < READERS; i++) pthread_create(&t[i], NULL, reader, NULL);
    nanosleep(&(struct timespec){0, 50 * 1000 * 1000}, NULL);

    struct timespec s, e, dl;
    clock_gettime(CLOCK_REALTIME, &dl);
    dl.tv_sec += 2;                            // 最多等 2 秒
    clock_gettime(CLOCK_MONOTONIC, &s);
    int r = pthread_rwlock_timedwrlock(&rw, &dl);
    clock_gettime(CLOCK_MONOTONIC, &e);
    if (r == 0) pthread_rwlock_unlock(&rw);
    stop = 1;
    for (int i = 0; i < READERS; i++) pthread_join(t[i], NULL);
    printf("%-28s writer: %-9s after %8.2f ms, reads=%ld\n", name,
           r == ETIMEDOUT ? "TIMED OUT" : "got lock",
           (e.tv_sec - s.tv_sec) * 1e3 + (e.tv_nsec - s.tv_nsec) / 1e6, (long)reads);
    pthread_rwlock_destroy(&rw);
}

int main(void) {
    run("PREFER_READER (default)", PTHREAD_RWLOCK_PREFER_READER_NP);
    run("PREFER_WRITER", PTHREAD_RWLOCK_PREFER_WRITER_NP);
    run("PREFER_WRITER_NONRECURSIVE", PTHREAD_RWLOCK_PREFER_WRITER_NONRECURSIVE_NP);
}
```

```text
$ ./r2_starve
PREFER_READER (default)      writer: TIMED OUT after  2000.08 ms, reads=36039
PREFER_WRITER                writer: TIMED OUT after  2000.16 ms, reads=51590
PREFER_WRITER_NONRECURSIVE   writer: got lock  after     0.34 ms, reads=1608
```

預設設定下，寫者兩秒都進不去。讀者的時間互相重疊，閱覽室從來沒有空過：

```text
 R1 ████  ████  ████  ████
 R2   ████  ████  ████  ████
 R3 ██  ████  ████  ████  ██
 W    等........................（任何時刻都至少有一個讀者）
```

這是 starvation（飢餓）：系統一直在前進，但某個 thread 輪不到。[Ch 11](./11-deadlock-liveness.md) 會把它和 deadlock 等問題放在一起比較。

## glibc 的三種偏好

`pthread_rwlockattr_setkind_np` 可以改變偏好，`_np` 表示 non-portable，只有 glibc 這類實作才有：

| 種類 | 有寫者在等時，新讀者能進來嗎？ | 同一 thread 可以遞迴拿讀鎖嗎？ |
|---|---|---|
| `PTHREAD_RWLOCK_PREFER_READER_NP`（預設） | 可以 | 可以 |
| `PTHREAD_RWLOCK_PREFER_WRITER_NP` | **可以** | 可以 |
| `PTHREAD_RWLOCK_PREFER_WRITER_NONRECURSIVE_NP` | 不可以，要排在寫者後面 | **不可以** |

第二種的名字會誤導人。實測中它和預設一樣讓寫者餓死。man page 說 glibc 會忽略它；2.35 的原始碼註解則顯示，它只影響寫者之間交接時的優先順序，並不會擋下新來的讀者。不論哪種說法，都不要指望它解決 starvation。

### 為什麼不預設寫者優先？

因為 POSIX 允許同一個 thread 持有多個讀鎖。如果有寫者在排隊時就擋住新讀者，會發生這種事：

```text
 T1：rdlock  → 成功
 T2：wrlock  → 等 T1 離開
 T1：rdlock  → 被擋在 T2 後面       （例如外層函式與內層函式各拿一次）

 T1 等 T2，T2 等 T1 → 死結
```

實際執行，第二次 `rdlock` 用 500 ms 的逾時版本避免永遠卡住：

```c
static void recursive_read(const char *name, int kind) {
    pthread_rwlockattr_t a;
    pthread_t t;
    pthread_rwlockattr_init(&a);
    pthread_rwlockattr_setkind_np(&a, kind);
    pthread_rwlock_init(&rw, &a);
    pthread_rwlock_rdlock(&rw);                  // 第一次讀鎖
    pthread_create(&t, NULL, writer, NULL);
    usleep(100 * 1000);                          // 確定寫者已經在排隊
    struct timespec dl = in_500ms();
    int r = pthread_rwlock_timedrdlock(&rw, &dl);    // 同一個 thread 再拿一次
    printf("%-28s second rdlock: %s\n", name, r ? strerror(r) : "ok");
    if (r == 0) pthread_rwlock_unlock(&rw);
    pthread_rwlock_unlock(&rw);
    pthread_join(t, NULL);
    pthread_rwlock_destroy(&rw);
}

int main(void) {
    recursive_read("PREFER_READER (default)", PTHREAD_RWLOCK_PREFER_READER_NP);
    recursive_read("PREFER_WRITER_NONRECURSIVE", PTHREAD_RWLOCK_PREFER_WRITER_NONRECURSIVE_NP);

    pthread_rwlock_init(&rw, NULL);
    pthread_rwlock_rdlock(&rw);
    struct timespec dl = in_500ms();
    int r = pthread_rwlock_timedwrlock(&rw, &dl);    // 想把讀鎖「升級」成寫鎖
    printf("%-28s rdlock -> wrlock: %s\n", "upgrade", r ? strerror(r) : "ok");
}
```

```text
$ ./r3_deadlock
PREFER_READER (default)      second rdlock: ok
PREFER_WRITER_NONRECURSIVE   second rdlock: Connection timed out
upgrade                      rdlock -> wrlock: Connection timed out
```

所以 `NONRECURSIVE` 是你對函式庫的承諾：「我的程式不會重複拿讀鎖。」承諾要自己維持，違反時沒有錯誤訊息，只會偶爾卡死。

## 不能升級

上面輸出的第三行是另一個陷阱：持有讀鎖時直接要寫鎖。寫鎖要等所有讀者離開，而你自己就是其中一個，於是自己等自己。

正確做法是放掉讀鎖、拿寫鎖，然後**重新檢查**：

```c
pthread_rwlock_rdlock(&rw);
int need = (cache == NULL);
pthread_rwlock_unlock(&rw);

if (need) {
    pthread_rwlock_wrlock(&rw);
    if (cache == NULL)              // 中間放過鎖，別人可能已經建好了
        cache = build();
    pthread_rwlock_unlock(&rw);
}
```

少了第二次檢查，就是 [Ch 4](./04-race-condition.md) 的 check-then-act。放鎖之後，先前看到的事實就過期了，[Ch 12](./12-invariants.md) 會把這條規則說得更完整。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| mutex | 成本低、行為單純、可搭配 condvar | 讀者也要排隊 | 預設選擇，尤其是短臨界區 |
| rwlock | 長讀取可以平行 | 短臨界區更慢；有 starvation；不能搭配 `pthread_cond_wait` | 讀取時間長且寫入極少 |
| 拆成多把鎖（[Ch 41](./41-scalable-design.md)） | 讀寫都能擴展 | 跨多個區塊的操作變複雜 | 資料能依 key 切分 |
| 複製後替換指標、RCU（[Ch 39](./39-memory-reclamation.md)） | 讀者幾乎沒有成本 | 舊資料何時釋放很難 | 讀取極頻繁，可以容忍讀到舊版 |

判斷流程：

1. 先用 mutex，並量測它是否真的是瓶頸。
2. 是的話，先縮短臨界區，或把計算移到鎖外。
3. 臨界區無法縮短、而且幾乎全是讀，才試 rwlock，並用真實負載比較。

## 踩雷集錦

1. **「讀多寫少就該用 rwlock」**：還要看臨界區長度。上面 100% 讀、只讀一個元素時，它在多個 thread 時只有 mutex 的一半左右。
2. **「讀鎖沒有成本，因為讀者不互斥」**：每次取得與釋放都要修改共用的計數。
3. **「設定 `PREFER_WRITER_NP` 就不會餓死寫者」**：實測無效，要用 `NONRECURSIVE` 那一種，並保證不遞迴拿讀鎖。
4. **「先拿讀鎖，需要時再升級」**：直接死結。放掉再重拿，並重新檢查。
5. **「在讀鎖裡更新統計數字沒關係」**：同時有多個讀者，這是 data race。要用 atomic 或每個 thread 各自累計（[Ch 10](./10-barrier-once-tls.md)）。

## 進階：再往深一層

**寫者優先也有代價。** 換成 `NONRECURSIVE` 後，寫者若川流不息，就輪到讀者挨餓。真正公平的做法是依到達順序分批，成本更高。沒有免費的選項，只有符合你負載的選項。

**減少搶牌子。** 計數是瓶頸的話，可以讓每個 CPU 或 thread 有自己的計數，讀者只改自己那份，寫者則要逐一檢查全部。讀取變得很便宜，寫入變得很貴。Linux kernel 的 `percpu_rw_semaphore` 就是這種取捨。

**面試常問**：「何時會用 rwlock？」只回答「讀多寫少」通常不夠。補上臨界區長度、寫者飢餓與升級死結，並說明你會先量 mutex。

**C++ 對應。** `std::shared_mutex` 是 C++17 的讀寫鎖，在 Linux 的 libstdc++ 通常以 `pthread_rwlock_t` 實作，所以上面的性質也會跟過去，[Ch 14](./14-lock-guards.md) 會用到它。

## 動手練習

1. 把 `r2_starve.c` 的 `READERS` 改成 1，預測預設設定下寫者能不能進去，再執行並解釋。
2. 在 `r0_cache.c` 的 `reader` 中刻意於讀鎖內對一個全域變數 `hits++`，用 TSan 執行，看它怎麼描述。
3. 把 `r0_cache.c` 改用 mutex，再比較兩者的執行時間。結果符合本章的預測嗎？

## 本章重點整理

- rwlock 讓讀者同時進入、寫者獨佔。
- 讀鎖本身要修改共用計數，所以臨界區很短時沒有好處，甚至更慢。
- 少量寫入就會大幅削弱它的優勢。
- glibc 預設讀者優先，寫者可能餓死；有效的設定只有 `PREFER_WRITER_NONRECURSIVE_NP`，代價是不能遞迴讀。
- 不能把讀鎖升級成寫鎖，要放掉、重拿、重新檢查。

## 自我檢核

- [ ] 不看筆記，解釋為什麼 100% 讀取時 rwlock 仍可能輸給 mutex
- [ ] 同事提議把一個只查一次 hash table 的 mutex 換成 rwlock，你會怎麼回應、會量什麼？
- [ ] 能畫出「寫者優先 + 遞迴讀」的死結過程
- [ ] 能說出放掉讀鎖、改拿寫鎖之後，為什麼一定要重新檢查

## 延伸閱讀

### 論文

- **[Concurrent Control with "Readers" and "Writers"](https://cacm.acm.org/research/concurrent-control-with-readers-and-writers)** — Courtois、Heymans、Parnas，CACM 14(10)（1971）
  - **核心貢獻**：定義 readers–writers 問題，並用 semaphore 給出讀者優先與寫者優先兩種解
  - **讀哪裡**：全文只有兩頁；先看懂 Problem 1 的讀者計數，再看 Problem 2
  - **和本章的關聯**：glibc 的偏好設定就是在這兩個問題之間選擇。需要 [Ch 8](./08-semaphore.md) 的 P 與 V

### 部落格 / 技術文章

- **[Real-world Concurrency](https://queue.acm.org/detail.cfm?id=1454462)** — Bryan Cantrill、Jeff Bonwick（ACM Queue，2008）
  - **讀哪裡**：「Be wary of readers/writer locks」那一條
  - **為什麼值得讀**：作者們指出，除非持鎖時間長，否則它的擴展性不會比單一 mutex 好，並警告遞迴讀的死結，和本章的兩組實驗一致

### 官方文件

- **[pthread_rwlockattr_setkind_np(3)](https://man7.org/linux/man-pages/man3/pthread_rwlockattr_setkind_np.3.html)**
  - **讀哪裡**：三種 kind 的說明；很短，讀完本章即可理解
- **[pthread_rwlock_rdlock（POSIX.1-2024）](https://pubs.opengroup.org/onlinepubs/9799919799/functions/pthread_rwlock_rdlock.html)**
  - **讀哪裡**：DESCRIPTION 中「有寫者在等時，讀者能否取得鎖」由實作決定的段落，以及多次持有讀鎖的規定

### 原始碼

- **[glibc 2.35 `nptl/pthread_rwlock_common.c`](https://raw.githubusercontent.com/bminor/glibc/glibc-2.35/nptl/pthread_rwlock_common.c)**
  - **讀哪裡**：開頭的長註解，尤其是狀態 #1 到 #8 的表格
  - **注意**：程式碼需要 atomic 與 futex 的知識，建議讀完 [Ch 34](./34-glibc-mutex-condvar.md) 再回來

鎖的部分告一段落。下一章是三個較小的工具，其中一個的想法正好相反：與其管理共享，不如不共享。

→ [Ch 10 Barrier、once 與 thread-local storage](./10-barrier-once-tls.md)
