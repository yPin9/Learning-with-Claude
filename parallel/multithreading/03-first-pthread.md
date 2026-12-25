# Ch 3 — 第一個 pthread

> **目標**：能自己寫出「開執行緒、傳資料進去、把結果拿回來、正確收尾」的完整程式，並且知道 `pthread_create` 與 `pthread_join` 在 kernel 裡各做了什麼。

> **環境**：gcc 11.4.0、glibc 2.35、WSL2 Ubuntu 22.04、x86-64。所有範例都用 `gcc -std=c11 -Wall -Wextra -O2 -g -pthread` 編譯。

## 為什麼需要這個？

1990 年代初，各家 Unix 都有自己的執行緒 API，名稱和行為各不相同，寫一次程式只能在一家的機器上跑。1995 年 POSIX 把它們統一成一套標準介面，就是 **pthreads**（POSIX threads）。Linux、macOS、BSD 都支援它。

後來 C++ 有了 `std::thread`（[Ch 13](./13-cpp-thread-jthread.md)），在 Linux 上底層通常還是 pthread。我們先學這一層，因為它把每個細節都攤在你面前：參數怎麼傳、結果怎麼拿、錯誤怎麼回報、資源誰來收。這些問題換了語言也不會消失，只是被包起來。

## 先建立直覺

把 main 想成工頭，執行緒是臨時雇的工人：

```text
 工頭 main                             工人 thread
    │
    │ pthread_create ────────────────▶ ● 出生，拿到一張工單（arg）
    │                                  │
    │ 繼續做自己的事                   │ 做工單上的事
    │                                  │
    │ pthread_join（在門口等）         │
    │ ......                           │
    │ ......           ◀────────────── ● return 結果，下班
    │ 拿到結果，把工人的位置清掉
    ▼
```

三個動作對應三個責任：

- **create**：雇人，並把工單交到他手上。工單在他看完之前不能撕掉。
- **join**：等他下班、拿結果、清掉他的位置。
- **detach**：不等了。他下班時自己清位置，但你也拿不到結果。

每個工人**必須**被 join 或 detach 其中一種，而且只能一次。兩種都沒做，他的位置會一直占著。

這個比喻有一個限制：真實的工人雇了就會開工，執行緒則要等 OS 排程器安排 CPU 給它。`pthread_create` 返回時，新執行緒可能還沒跑，也可能已經跑完了。

> 如果還不清楚執行緒之間共用哪些東西，先回看 [Ch 2 — Process 與 thread](./02-process-vs-thread.md)。

## 核心 API：四個函式

```c
int  pthread_create(pthread_t *thread, const pthread_attr_t *attr,
                    void *(*start_routine)(void *), void *arg);
int  pthread_join(pthread_t thread, void **retval);
int  pthread_detach(pthread_t thread);
void pthread_exit(void *retval);
```

`pthread_create` 的四個參數逐一看：

| 參數 | 意思 | 常見填法 |
|---|---|---|
| `thread` | 輸出：新執行緒的代號寫到這裡 | `&t` |
| `attr` | 屬性，例如 stack 大小 | `NULL`，用預設值 |
| `start_routine` | 新執行緒從哪個函式開始跑 | `worker` |
| `arg` | 傳給那個函式的唯一一個參數 | 指向資料的指標 |

第三個參數的型別看起來嚇人，拆開讀：`void *(*start_routine)(void *)` 是「一個函式指標，該函式吃一個 `void *`、回傳一個 `void *`」。

為什麼是 `void *`？因為 C 沒有泛型。函式庫不知道你想傳什麼，所以約定只傳一個「不帶型別的位址」，兩端自己負責轉回正確型別。好處是什麼都能傳，壞處是**轉錯了編譯器不會提醒你**。

### 執行順序不由你決定

先看一個小實驗。main 開三條執行緒，大家各印一個字：

```c
#include <pthread.h>
#include <stdio.h>

static void *worker(void *arg) {
    printf("%s ", (char *)arg);
    return NULL;
}

int main(void) {
    pthread_t a, b, c;
    pthread_create(&a, NULL, worker, "A");
    pthread_create(&b, NULL, worker, "B");
    pthread_create(&c, NULL, worker, "C");
    printf("main ");
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    pthread_join(c, NULL);
    printf("\n");
    return 0;
}
```

先猜輸出是什麼。然後跑 300 次，統計每種順序出現幾次：

```bash
for i in $(seq 300); do ./order; done | sort | uniq -c | sort -rn
```

```text
    248 A B main C 
     20 A main C B 
      8 B main C A 
      6 B C main A 
      5 A main B C 
      3 main C B A 
      3 B A main C 
      2 main C A B 
      2 A C B main 
      1 B main A C 
      1 B C A main 
      1 A B C main
```

你的分布會不同。重點有兩個：同一支程式出現了 12 種順序；其中一種占了八成以上。第二點更危險，因為你跑幾次就會以為「它就是這個順序」。

**唯一的保證是**：`pthread_join(a, NULL)` 返回時，A 一定已經結束。

## 傳資料進去、拿結果回來

真實情境：把一百萬個數字分給 4 條執行緒加總。每條執行緒需要知道「資料在哪、我負責哪一段」，也要有地方放答案。做法是**一條執行緒一份 struct**：

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct range { const int *data; size_t begin, end; long sum; };

static void *sum_range(void *arg) {
    struct range *r = arg;           /* void * 轉回原本的型別 */
    long s = 0;
    for (size_t i = r->begin; i < r->end; i++) s += r->data[i];
    r->sum = s;                      /* 結果寫回自己那一份 struct */
    return NULL;
}

int main(void) {
    enum { N = 1000000, T = 4 };
    int *data = malloc(N * sizeof *data);
    if (!data) return 1;
    for (int i = 0; i < N; i++) data[i] = i + 1;

    pthread_t t[T];
    struct range r[T];               /* 活到所有 join 完成之後 */
    for (int i = 0; i < T; i++) {
        r[i] = (struct range){ data, (size_t)N / T * i,
                               i == T - 1 ? N : (size_t)N / T * (i + 1), 0 };
        int err = pthread_create(&t[i], NULL, sum_range, &r[i]);
        if (err != 0) {
            fprintf(stderr, "pthread_create: %s\n", strerror(err));
            return 1;
        }
    }
    long total = 0;
    for (int i = 0; i < T; i++) {
        pthread_join(t[i], NULL);
        printf("[%zu, %zu) = %ld\n", r[i].begin, r[i].end, r[i].sum);
        total += r[i].sum;
    }
    printf("total = %ld\n", total);
    free(data);
    return 0;
}
```

```text
[0, 250000) = 31250125000
[250000, 500000) = 93750125000
[500000, 750000) = 156250125000
[750000, 1000000) = 218750125000
total = 500000500000
```

驗算：1 加到 1000000 是 1000000 × 1000001 ÷ 2 = 500000500000，正確。用 TSan 跑（`setarch -R`，見 [Ch 0](./00-environment-setup.md)）也沒有報告。

三個設計決定值得記住：

1. **`r` 是陣列，每人一格**。四條執行緒各寫各的 `sum`，沒有人碰同一格，所以不需要鎖。
2. **main 在 join 之後才讀 `r[i].sum`**。join 不只是「等」，它還保證執行緒做過的所有寫入，main 都看得到。
3. **`err` 有檢查**。建立執行緒真的會失敗，後面會示範。

最後一段用 `i == T - 1 ? N : ...`，是為了 N 不能整除 T 時，剩下的零頭由最後一條執行緒收走。

### 用回傳值拿結果

另一種做法是靠 `return`，由 `pthread_join` 的第二個參數接住：

```c
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static void *by_heap(void *arg) {
    long *result = malloc(sizeof *result);
    if (result) *result = *(long *)arg * 2;
    return result;                       /* 由呼叫 join 的人負責 free */
}

static void *by_int(void *arg) {
    intptr_t n = (intptr_t)arg;          /* 指標裡裝的其實是整數 */
    return (void *)(n * 2);
}

int main(void) {
    pthread_t t;
    void *ret;
    long input = 21;

    pthread_create(&t, NULL, by_heap, &input);
    pthread_join(t, &ret);
    if (ret) printf("heap：%ld\n", *(long *)ret);
    free(ret);

    pthread_create(&t, NULL, by_int, (void *)(intptr_t)50);
    pthread_join(t, &ret);
    printf("int ：%ld\n", (long)(intptr_t)ret);
    return 0;
}
```

```text
heap：42
int ：100
```

`pthread_join` 要的是 `void **`，因為它要把一個 `void *` 寫進你的變數，所以你得給它那個變數的位址。

`by_int` 把整數直接塞進指標，不必配置記憶體。這是常見慣例，不過整數與指標互轉的結果由各平台自己定義；在 Linux x86-64 上用 `intptr_t` 來回轉沒有問題。

## 坑一：傳迴圈變數的位址

這大概是每個人都踩過的第一個執行緒 bug。想讓四條執行緒各印自己的編號：

```c
#include <pthread.h>
#include <stdio.h>

static void *worker(void *arg) {
    int id = *(int *)arg;
    printf("我是 %d 號\n", id);
    return NULL;
}

int main(void) {
    pthread_t t[4];
    for (int i = 0; i < 4; i++)
        pthread_create(&t[i], NULL, worker, &i);    /* 錯：大家拿到同一個位址 */
    for (int i = 0; i < 4; i++)
        pthread_join(t[i], NULL);
    return 0;
}
```

編譯沒有任何警告。跑五次，每行是一次執行：

```text
我是 4 號 我是 4 號 我是 4 號 我是 4 號 
我是 4 號 我是 4 號 我是 4 號 我是 4 號 
我是 3 號 我是 4 號 我是 4 號 我是 4 號 
我是 4 號 我是 4 號 我是 4 號 我是 4 號 
我是 1 號 我是 4 號 我是 4 號 我是 4 號 
```

號碼應該是 0 到 3，結果冒出根本不存在的 4 號。原因是大家手上是**同一張工單的地址**，而工頭還在改那張工單：

```text
 時間   main                        工人 0                 i 的值
  │    i = 0
  │    create(工人 0, &i)                                    0
  │    i++                                                   1
  │    create(工人 1, &i)                                    1
  │    i++                         （終於被排上 CPU）        2
  │                                id = *(&i) → 讀到 2 ✗
  ▼    ...
```

工人 0 拿到的不是「0」，是「i 住在哪裡」。等他去看時，i 早就變了。

機器忙不忙會改變分布。另一個時段跑 200 次，最多的是 1、2、3、4 各一次（59 次），全部 4 號的有 32 次，沒有一次是正確的 0、1、2、3。用 TSan 檢查，它會明確指出來：

```text
WARNING: ThreadSanitizer: data race (pid=310136)
  Write of size 4 at 0x7fffffffe04c by main thread:
    #0 main /home/ypp/mtlab/part0/loopbug.c:12 (loopbug_ts+0x11fb)

  Previous read of size 4 at 0x7fffffffe04c by thread T1:
    #0 worker /home/ypp/mtlab/part0/loopbug.c:5 (loopbug_ts+0x1369)

  Location is stack of main thread.
```

第 12 行的 `i++` 和第 5 行的讀取在搶同一格。

### 修法：每人一張自己的工單

```c
#include <pthread.h>
#include <stdio.h>

static void *worker(void *arg) {
    int id = *(int *)arg;
    printf("我是 %d 號\n", id);
    return NULL;
}

int main(void) {
    pthread_t t[4];
    int ids[4];                       /* 每條執行緒一格，活到 join 之後 */
    for (int i = 0; i < 4; i++) {
        ids[i] = i;
        pthread_create(&t[i], NULL, worker, &ids[i]);
    }
    for (int i = 0; i < 4; i++)
        pthread_join(t[i], NULL);
    return 0;
}
```

跑 200 次，每次都恰好是 0、1、2、3 各一次（印出的先後仍然不固定），TSan 也沒有報告。

三種修法怎麼選：

| 修法 | 適合 | 注意 |
|---|---|---|
| 陣列，每人一格 | 執行緒數量已知，而且會 join | 陣列必須活到 join 之後 |
| `malloc` 一份，由執行緒 `free` | 執行緒數量不定，或會 detach | 建立失敗時要由建立者 `free` |
| `(void *)(intptr_t)i` | 只傳一個整數 | 傳的是值，不是位址 |

有人會想在 `pthread_create` 後面加 `usleep(1000)`「讓它先讀完」。別這樣做。它把必然發生的 bug 變成偶爾發生的 bug，後者更難抓。

## 坑二：回傳自己 stack 上的位址

```c
static void *worker(void *arg) {
    long result = *(long *)arg * 2;
    return &result;                      /* 錯：回傳自己 stack 上的位址 */
}
```

這次編譯器會提醒你：

```text
dangling.c:6:12: warning: function returns address of local variable [-Wreturn-local-addr]
    6 |     return &result;                      /* 錯：回傳自己 stack 上的位址 */
      |            ^~~~~~~
```

忽略警告、在 main 裡讀它，我們這裡的結果是 `Segmentation fault`（結束碼 139）。

`result` 住在工人自己的 stack 上，工人下班後那塊地就不屬於他了。這是未定義行為（undefined behavior，語言標準不保證任何結果）：有時當掉，有時讀到垃圾，最壞的情況是讀到「看起來正確」的舊值。

## 底層機制：create 和 join 在做什麼？

用 `strace` 看 Ch 0 的 `hello`，只留關鍵的系統呼叫：

```bash
strace -f -e trace=clone3,futex,exit,exit_group ./hello
```

```text
clone3({flags=CLONE_VM|CLONE_FS|CLONE_FILES|CLONE_SIGHAND|CLONE_THREAD|CLONE_SYSVSEM|CLONE_SETTLS|CLONE_PARENT_SETTID|CLONE_CHILD_CLEARTID, child_tid=0x7a82827ff910, parent_tid=0x7a82827ff910, exit_signal=0, stack=0x7a8281fff000, stack_size=0x7fff00, tls=0x7a82827ff640} ...) = 994811
[pid 994808] futex(0x7a82827ff910, FUTEX_WAIT_BITSET|FUTEX_CLOCK_REALTIME, 994811, NULL, FUTEX_BITSET_MATCH_ANY <unfinished ...>
[pid 994811] exit(0)                    = ?
[pid 994808] <... futex resumed>)       = 0
```

（輸出略作整理與截短；`994808` 是 main，`994811` 是新執行緒。）

**create** 分兩步：

1. glibc 準備一塊 stack，並在它的頂端放一個管理用的結構，記錄 tid、回傳值、是否 detached 等。`pthread_t` 在 Linux 上就是這個結構的位址。
2. 呼叫 `clone3`，請 kernel 建立一條共用記憶體的新執行流。這些旗標在 [Ch 2](./02-process-vs-thread.md) 拆過。

**join** 的關鍵在 `child_tid` 這個位址，注意它和 futex 等待的位址**完全相同**：

```text
   管理結構裡的 tid 欄位（位址 0x7a82827ff910）
   ┌────────┐
   │ 994811 │ ◀── 執行緒活著時，這裡是它的 tid
   └────────┘
        │
        │ main：futex(位址, WAIT, 994811)
        │   「如果這格還是 994811，就讓我睡著」
        │
        │ 執行緒結束。因為設了 CLONE_CHILD_CLEARTID，kernel 會：
        ▼   1. 把這格清成 0
   ┌────────┐
   │   0    │  2. 叫醒所有睡在這個位址上的人
   └────────┘
        │
        ▼ main 醒來，看到 0，確定它真的結束了
```

所以 join **不是**一直輪詢，main 在等待時沒有占用 CPU。`futex` 是 kernel 提供的「睡在某個記憶體位址上」的機制，現在知道它負責睡與叫醒就夠了，[Ch 33](./33-futex.md) 會完整拆解。

如果 join 時執行緒早就結束，那格已經是 0，main 不會進 kernel 睡覺，直接返回。順序怎樣都不會出錯。

join 醒來後還要做最後一件事：把那條執行緒的 stack 與管理結構回收。這就是「清掉他的位置」。

## detach：不等了

```text
                       pthread_create
                             │
                             ▼
                        ┌──────────┐   pthread_detach   ┌──────────┐
                        │ joinable │ ─────────────────▶ │ detached │
                        └────┬─────┘                    └────┬─────┘
                執行緒結束   │                               │ 執行緒結束
                             ▼                               ▼
                   資源還留著，等人來收               資源自動回收
                             │ pthread_join
                             ▼
                          資源回收
```

detach 之後，main 結束了會怎樣？

```c
#define _GNU_SOURCE          /* 為了 usleep 的宣告 */
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static void *worker(void *arg) {
    (void)arg;
    usleep(50 * 1000);
    printf("背景工作完成\n");
    return NULL;
}

int main(int argc, char **argv) {
    pthread_t t;
    pthread_create(&t, NULL, worker, NULL);
    pthread_detach(t);
    printf("main 要離開了\n");
    if (argc > 1 && strcmp(argv[1], "exit") == 0)
        pthread_exit(NULL);      /* 只結束 main 這條執行緒 */
    return 0;                    /* 結束整個 process */
}
```

```bash
./detach          # main 用 return 離開
./detach exit     # main 用 pthread_exit 離開
```

```text
main 要離開了

main 要離開了
背景工作完成
```

第一次執行，背景工作**沒有做完**。main `return` 等於呼叫 `exit()`，整個 process 結束，所有執行緒一起消失，不管有沒有 detach。detach 的意思是「我不等它」，不是「它可以活得比 process 久」。

用 `pthread_exit` 則只結束 main 自己，process 會等到最後一條執行緒離開。

（`-std=c11` 會隱藏 `usleep` 這類非 ISO C 的函式，所以第一行要定義 `_GNU_SOURCE`，否則會看到 implicit declaration 警告。）

## 忘了 join 會怎樣？

有兩種後果，看 main 有沒有先走。

**後果一：工作根本沒做。** 把 `hello.c` 的 join 刪掉，跑 200 次，只有 2 次印出「我是新的執行緒」，結束碼全部是 0。程式安靜地少做了事，還回報成功。

**後果二：資源洩漏。** 長時間執行的程式一直開執行緒而不回收，位置會越積越多。我們用迴圈開 5000 條會立刻 `return` 的執行緒，比較有無 join，數字取自 `/proc/self/status`：

| | VmSize（保留的位址空間） | VmRSS（真正用到的記憶體） |
|---|---|---|
| 開始時 | 2784 kB | 1488 kB |
| 5000 條，全部 join | 10980 kB | 1688 kB |
| 5000 條，都沒 join | 40984104 kB（約 39 GiB） | 43080 kB |

39 GiB 的由來：每條執行緒預設保留 8 MiB 的 stack，8 MiB × 5000 ≈ 39 GiB。執行緒早就結束了，位置還占著。

保留不等於真的用掉，所以機器沒有馬上垮。但上限終究存在，用 `ulimit -v 1000000` 把位址空間限制在約 1 GB，再跑同一支程式：

```text
第 121 個失敗：Resource temporarily unavailable
```

TSan 也會抓這種洩漏，報告標題是 `WARNING: ThreadSanitizer: thread leak`。

## 坑三：錯誤碼不走 errno

一般的系統呼叫失敗時回傳 -1，原因放在 `errno`。pthread 函式**不是這樣**，它們直接把錯誤碼當回傳值：

```c
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

static void *worker(void *arg) { return arg; }

int main(void) {
    pthread_attr_t attr;
    pthread_t t;
    int err;

    pthread_attr_init(&attr);
    err = pthread_attr_setstacksize(&attr, (size_t)1 << 47);   /* 128 TiB，超過使用者位址空間 */
    printf("setstacksize：回傳 %d\n", err);

    errno = 0;
    err = pthread_create(&t, &attr, worker, NULL);
    printf("create：回傳 %d (%s)\n", err, strerror(err));
    pthread_attr_destroy(&attr);

    errno = 0;
    err = pthread_join(pthread_self(), NULL);
    printf("join 自己：回傳 %d (%s)，errno=%d\n", err, strerror(err), errno);
    if (err != 0) perror("perror 說");
    return 0;
}
```

```text
setstacksize：回傳 0
create：回傳 11 (Resource temporarily unavailable)
join 自己：回傳 35 (Resource deadlock avoided)，errno=0
perror 說: Success
```

看最後兩行。join 自己會永遠等不到，glibc 發現後回傳 35（`EDEADLK`），但 `errno` 還是 0，於是 `perror` 印出「Success」。半夜看到「錯誤：Success」的 log，會讓人懷疑人生。

所以**這兩種寫法都是錯的**：

```c
if (pthread_create(&t, NULL, worker, NULL) == -1) ...   /* 永遠不會成立 */
if (pthread_create(&t, NULL, worker, NULL) != 0) perror("create");  /* 訊息是錯的 */
```

正確寫法是把回傳值存起來，交給 `strerror`：

```c
int err = pthread_create(&t, NULL, worker, NULL);
if (err != 0)
    fprintf(stderr, "pthread_create: %s\n", strerror(err));
```

為什麼這樣設計？`errno` 原本是一個全域變數，多條執行緒共用就會互相覆蓋。pthreads 選擇直接回傳錯誤碼，避開這件事。現在的 `errno` 已經是每條執行緒各一份（[Ch 10](./10-barrier-once-tls.md) 會講這種機制），但 API 的約定留了下來。

## 對比與取捨

| 需求 | 建議 | 原因 |
|---|---|---|
| 需要結果，或需要知道何時做完 | join | 唯一能可靠得知「它結束了」的內建方式 |
| 做完就算、不關心結果 | detach | 資源自動回收 |
| 結果是多個欄位 | 寫回參數 struct | 不必 `malloc`，所有權清楚 |
| 結果大小不定 | 執行緒內 `malloc`，由 join 端 `free` | 要在註解寫明誰負責釋放 |

拿不定主意就用 join。detach 看起來省事，代價是你失去了「等它完成」的能力，程式要乾淨地結束會變得很麻煩。

## 踩雷集錦

1. **「create 返回時，執行緒已經在跑了」**：不一定。它可能還沒開始，也可能已經結束。需要「等它準備好」時，要用同步工具（Part 1）。
2. **「傳 `&i` 就是傳 i 的值」**：傳的是地址，內容隨時會變。每條執行緒要有自己的一份。
3. **「用 `perror` 印 pthread 的錯誤」**：會印出不相干的訊息，甚至是 `Success`。用 `strerror(回傳值)`。
4. **「detach 之後就能在背景一直跑」**：main 一 `return`，全部一起結束。
5. **「多 join 一次比較保險」**：對已經 join 過或已 detach 的執行緒再 join，是未定義行為。那個 `pthread_t` 指向的結構可能已經被回收，甚至給了別人。

## 進階：再往深一層

伺服器常見的寫法是「一個請求一條執行緒，做完自己消失」。這時陣列不適用，改用 `malloc` 加上所有權轉移，並用屬性讓執行緒一出生就是 detached：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct request { int id; char body[32]; };
static atomic_int served = 0;             /* atomic：多條執行緒同時加也不會算錯，見 Ch 4 */

static void *handle(void *arg) {
    struct request *req = arg;            /* 所有權交到這條執行緒手上 */
    if (strlen(req->body) > 0) served++;
    free(req);                            /* 用完由它負責釋放 */
    return NULL;
}

int main(void) {
    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);   /* 一出生就是 detached */

    for (int i = 0; i < 100; i++) {
        struct request *req = malloc(sizeof *req);
        if (!req) return 1;
        req->id = i;
        snprintf(req->body, sizeof req->body, "GET /%d", i);

        pthread_t t;
        int err = pthread_create(&t, &attr, handle, req);
        if (err != 0) {
            fprintf(stderr, "pthread_create: %s\n", strerror(err));
            free(req);                    /* 沒交出去，責任還在我身上 */
        }
    }
    pthread_attr_destroy(&attr);
    pthread_exit(NULL);                   /* main 先走，讓其他執行緒跑完 */
}
```

用 AddressSanitizer（記憶體錯誤偵測器，`-fsanitize=address`）跑過，沒有洩漏，結束碼 0。

重點是「所有權」：`req` 在任何時刻都恰好有一個負責人。create 成功，責任移到執行緒；失敗，責任留在 main。漏掉失敗那條路徑，是真實專案裡常見的洩漏。

一個實測到的怪事：這支程式用 gcc 11 的 TSan 編譯後**不會結束**，會一直掛著，要用 `timeout -s KILL` 才能停掉。換成「main 等 `served` 到 100 再 `return`」就正常。我們推測和 TSan 自己的背景執行緒有關，沒有深究。要用 TSan 測的程式，避免讓 main 用 `pthread_exit` 離開。

另外，一個請求一條執行緒的設計有明顯的上限：請求一多，執行緒數就失控。正規做法是 thread pool，會在[練習 B](./practice-b-thread-pool.md) 實作。

## 動手練習

1. 把 `sum_range` 改成找最大值，再改成同時回傳最大值與它的位置。你選 struct 還是回傳值？為什麼？
2. 在 `loopbug.c` 的 `pthread_create` 後面加 `usleep(1000)`，跑 1000 次。它看起來修好了嗎？再用 TSan 跑一次。
3. 把 `T` 改成 3，印出每段的範圍，確認零頭有被加到。
4. 寫一支程式一直建立執行緒、不 join 也不讓它們結束（呼叫 `pause()`），看你的系統在第幾條失敗。請先用 `ulimit -v` 設上限，避免拖垮機器。

## 本章重點整理

- 每條執行緒都必須被 join 或 detach 恰好一次；main `return` 會結束所有執行緒。
- 傳給執行緒的資料必須**各有一份**，而且活得比使用它的時間久。
- join 靠 futex 睡在一個 tid 欄位上，由 kernel 在執行緒結束時清零並叫醒。
- pthread 函式直接回傳錯誤碼，用 `strerror(err)`，不要看 `errno`。

## 自我檢核

- [ ] 不看筆記，寫出「開 N 條執行緒、各算一段、收集結果」的完整骨架
- [ ] 能畫出傳 `&i` 為什麼會讀到錯的值，並說出兩種修法各自的適用時機
- [ ] 被問到「join 是不是在 busy-wait」時，能說出 kernel 做了哪兩件事
- [ ] 能解釋為什麼 log 裡會出現「錯誤：Success」
- [ ] 看到一段 detach 的 code，能指出它在 main 結束時會發生什麼

## 延伸閱讀

### 官方文件

- **[pthread_create(3)](https://man7.org/linux/man-pages/man3/pthread_create.3.html)** — Linux man-pages
  - **讀哪裡**：DESCRIPTION 列出執行緒結束的四種方式；ERRORS 列出 `EAGAIN` 的各種成因；EXAMPLES 有一支完整程式。
  - **前提**：讀完本章即可。
- **[pthreads(7)](https://man7.org/linux/man-pages/man7/pthreads.7.html)** — Linux man-pages
  - **讀哪裡**：「Pthreads function return values」一節，是本章「不走 errno」的出處。
  - **學到什麼**：還有一份執行緒之間共用與各自擁有的屬性清單，可和 Ch 2 對照。

### 書籍

- **《Operating Systems: Three Easy Pieces》第 27 章 [Interlude: Thread API](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-api.pdf)** — Remzi 與 Andrea Arpaci-Dusseau（線上免費）
  - **讀哪裡**：前兩節講 create 與 join，篇幅很短。後面的 lock 與 condition variable 等讀到 Ch 6、7 再看。
  - **學到什麼**：同一組 API 的另一種講法，也示範了回傳 stack 位址的錯誤。
- **《The Linux Programming Interface》** — Michael Kerrisk（No Starch Press，2010）
  - **讀哪裡**：第 29 章「Threads: Introduction」。
  - **注意**：書出版超過十年，但這組 API 沒有變，內容仍然適用。

這一章我們小心地讓每條執行緒只碰自己的資料。下一章故意不這麼做，看看共用一個變數會壞到什麼程度。

→ [Ch 4 Race condition](./04-race-condition.md)
