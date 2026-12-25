# Ch 2 — Process 與 thread

> **目標**：能說出一條 thread 到底是什麼、它和 process 差在哪裡、哪些東西共用、哪些各自擁有，並且能在 `/proc` 與 `strace` 裡親眼看到證據。

> **環境**：WSL2 Ubuntu 22.04、kernel 6.18.58.1、glibc 2.35、gcc 11.4.0、x86-64。`/proc` 與 `clone` 旗標是 Linux 特有的，macOS 與 Windows 不適用。

## 為什麼需要這個？

早期的 Unix 只有 process。想同時做兩件事，就 `fork` 出第二個 process。它們彼此隔離，一個當掉不會拖累另一個，很安全。

問題出在合作。假設要寫一個影片播放器，下載、解碼、播放同時進行。用三個 process 的話，解碼好的畫面要從一個 process 搬到另一個：透過 pipe 複製，或設定共享記憶體。隔離原本是優點，這時候變成障礙。

大家想要的是「多個執行流程，但共用同一份資料」。這就是 thread。

共用帶來方便，也帶來這門課剩下四十幾章要處理的所有麻煩。所以第一步要弄清楚：**到底共用了什麼？**

## 先建立直覺

把 process 想成一間公寓，thread 是住在裡面的人：

```text
        Process A（公寓 A）                    Process B（公寓 B）
┌────────────────────────────────┐    ┌────────────────────────────────┐
│  共用空間：廚房、客廳、冰箱    │    │  共用空間                      │
│  （程式碼、全域變數、heap、    │    │                                │
│    開啟的檔案）                │    │                                │
│                                │    │                                │
│  ┌────────┐      ┌────────┐    │    │  ┌────────┐                    │
│  │ 人 1   │      │ 人 2   │    │    │  │ 人 1   │                    │
│  │ 自己的 │      │ 自己的 │    │    │  │        │                    │
│  │ 書桌   │      │ 書桌   │    │    │  │        │                    │
│  │(stack) │      │(stack) │    │    │  └────────┘                    │
│  └────────┘      └────────┘    │    │                                │
└────────────────────────────────┘    └────────────────────────────────┘
            兩間公寓之間有牆，看不到對方的冰箱
```

- 同一間公寓的人開同一個冰箱：方便，但會搶。
- 每個人有自己的書桌（stack），放手邊正在做的事。
- 不同公寓之間有牆。要合作得透過正式管道，例如 pipe 或 socket。

比喻的限制在這裡：書桌之間**沒有隔板**。室友不該動你的桌子，但沒有任何東西阻止他。本章後面會示範。

一個 process 至少有一條 thread。你以前寫的每支 C 程式都有，就是跑 `main` 的那條，叫主執行緒（main thread）。

## 親眼看到「共用」

同一支程式裡，先用 `fork` 生一個子 process 去改變數，再用 thread 去改同樣的變數：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

static int global = 1;

static void *worker(void *arg) {
    int *p = arg;
    global = 100;
    *p = 100;
    printf("  thread：pid=%d tid=%d\n", getpid(), gettid());
    return NULL;
}

int main(void) {
    int local = 1;
    printf("main   ：pid=%d tid=%d\n", getpid(), gettid());
    fflush(stdout);              /* fork 會連 stdio 緩衝區一起複製，先清空 */

    pid_t pid = fork();
    if (pid == 0) {              /* 子 process */
        global = 100;
        local = 100;
        printf("  child ：pid=%d tid=%d\n", getpid(), gettid());
        return 0;
    }
    waitpid(pid, NULL, 0);
    printf("fork 之後  ：global=%d local=%d\n", global, local);

    pthread_t t;
    pthread_create(&t, NULL, worker, &local);
    pthread_join(t, NULL);
    printf("thread 之後：global=%d local=%d\n", global, local);
    return 0;
}
```

```text
main   ：pid=244189 tid=244189
  child ：pid=244190 tid=244190
fork 之後  ：global=1 local=1
  thread：pid=244189 tid=244191
thread 之後：global=100 local=100
```

- 子 process 改成 100，父 process 看到的還是 1。它改的是**自己那份副本**。
- thread 改成 100，main 立刻看到 100。它們動的是**同一塊記憶體**，連 main 的區域變數都改得到，因為我們把位址交給了它。

也注意編號。`pid` 是 process 的編號，`tid` 是 thread 的編號。子 process 拿到新的 pid；thread 的 pid 和 main 相同，只有 tid 不同。主執行緒的 tid 恰好等於 pid。

## 共用與各自擁有：完整清單

| 所有 thread 共用（屬於 process） | 每條 thread 自己一份 |
|---|---|
| 程式碼 | 程式計數器（現在執行到哪一行） |
| 全域變數、`static` 變數 | 暫存器的內容 |
| heap（`malloc` 來的記憶體） | stack（區域變數、函式呼叫紀錄） |
| 開啟的檔案（file descriptor） | tid |
| 目前工作目錄、使用者身分 | `errno` |
| 訊號（signal）的處理函式 | 訊號遮罩（要擋掉哪些訊號） |
| pid | CPU 親和性（可以在哪些 CPU 上跑，見 [Ch 5](./05-scheduling-context-switch.md)） |

不用死背，記住一個判斷原則：**「描述現在執行到哪裡」的東西各自一份，「描述這支程式有什麼資源」的東西共用。**

### 共用的不只是記憶體

檔案也是。一條 thread 關掉檔案，其他人就不能用了：

```c
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static void *closer(void *arg) { close(*(int *)arg); return NULL; }

int main(void) {
    int fd = open("/etc/hostname", O_RDONLY);
    char c;
    pthread_t t;
    pthread_create(&t, NULL, closer, &fd);
    pthread_join(t, NULL);
    if (read(fd, &c, 1) == -1)
        printf("read: %s\n", strerror(errno));
    return 0;
}
```

```text
read: Bad file descriptor
```

更糟的情況是：fd 被關掉後，另一條 thread 剛好 `open` 了別的檔案，拿到同一個號碼。這時 `read` 會成功，讀到的卻是別人的檔案。

### 一人犯錯，全家陪葬

```c
#include <pthread.h>
#include <stdio.h>

static void *bad(void *arg) {
    (void)arg;
    volatile int *p = NULL;
    *p = 1;                          /* 只有這條執行緒做錯事 */
    return NULL;
}

int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, bad, NULL);
    pthread_join(t, NULL);
    printf("main 還活著嗎？\n");
    return 0;
}
```

```text
Segmentation fault (core dumped)
結束碼 139
```

main 那行沒有印出來。segmentation fault 結束的是**整個 process**。瀏覽器願意花更多記憶體，讓不同網站跑在不同 process，主要的理由就是這道牆：當掉只壞一個分頁，被入侵也比較難波及其他網站。

## 在 `/proc` 裡看見 thread

`/proc` 是 kernel 提供的虛擬檔案系統，用讀檔的方式讓你看到系統內部的狀態。每個 process 有一個 `/proc/<pid>/`，裡面的 `task/` 子目錄，一條 thread 一個資料夾。

下面的程式開兩條有名字的 thread，再請 shell 去看自己：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static void *worker(void *arg) {
    pthread_setname_np(pthread_self(), arg);   /* 名稱上限 15 字元 */
    sleep(3);
    return NULL;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, NULL, worker, "downloader");
    pthread_create(&b, NULL, worker, "decoder");
    usleep(100 * 1000);                        /* 等名稱設好，示範用 */

    char cmd[256];
    snprintf(cmd, sizeof cmd,
             "ls /proc/%d/task; grep -H . /proc/%d/task/*/comm; ps -L -o pid,tid,nlwp,comm -p %d; grep -E 'Threads|Tgid' /proc/%d/status",
             getpid(), getpid(), getpid(), getpid());
    if (system(cmd) != 0) return 1;

    pthread_join(a, NULL);
    pthread_join(b, NULL);
    return 0;
}
```

```text
244202
244203
244204
/proc/244202/task/244202/comm:tasks
/proc/244202/task/244203/comm:downloader
/proc/244202/task/244204/comm:decoder
    PID     TID NLWP COMMAND
 244202  244202    3 tasks
 244202  244203    3 downloader
 244202  244204    3 decoder
Tgid:	244202
Threads:	3
```

三條 thread、三個 tid、同一個 pid。`NLWP` 是 number of light-weight processes，也就是 thread 數量。

替 thread 取名字是很划算的習慣。正式環境出事時，`top -H` 裡看到 `decoder` 吃滿 CPU，遠比看到三個一樣的名字有用。

## 底層機制：kernel 眼中只有 task

Linux kernel **沒有**兩套獨立的「process」和「thread」。它只有一種東西叫 **task**，對應的資料結構是 `task_struct`。每個 task 是一個可以被排上 CPU 的執行流程。

差別在於 task 之間共用多少東西。task_struct 裡放的多半是指標，指向記憶體配置、檔案表等等：

```text
  fork：另外做一份                      pthread_create：指向同一份

  task 100         task 101             task 100         task 101
  ┌───────┐        ┌───────┐            ┌───────┐        ┌───────┐
  │ mm  ──┼─▶記憶體 │ mm  ──┼─▶記憶體'   │ mm  ──┼─┐      │ mm  ──┼─┐
  │ files─┼─▶檔案表 │ files─┼─▶檔案表'   │ files─┼─┼─┐    │ files─┼─┼─┐
  │ tgid  │        │ tgid  │            │ tgid  │ │ │    │ tgid  │ │ │
  │ = 100 │        │ = 101 │            │ = 100 │ │ │    │ = 100 │ │ │
  └───────┘        └───────┘            └───────┘ │ │    └───────┘ │ │
                                                  ▼ ▼              ▼ ▼
                                                同一份記憶體、同一張檔案表
```

kernel 和使用者空間的用詞不同，第一次看會很困惑，這張表值得留著：

| 使用者空間叫它 | kernel 內部叫它 | 取得方式 |
|---|---|---|
| pid（process ID） | tgid（thread group ID） | `getpid()` |
| tid（thread ID） | pid | `gettid()` |

也就是說，`getpid()` 回傳的其實是「這一群 task 的組長編號」。

### clone：用旗標決定共用什麼

建立 task 的系統呼叫是 `clone`（以及較新的 `clone3`），共用什麼由旗標逐項指定。用 `strace` 攔下兩種做法實際傳的旗標。先看 `fork()`：

```text
clone(child_stack=NULL, flags=CLONE_CHILD_CLEARTID|CLONE_CHILD_SETTID|SIGCHLD, child_tidptr=0x77a97fc4fa10) = 244251
```

再看 `pthread_create()`（輸出折行整理過）：

```text
mmap(NULL, 8392704, PROT_NONE, MAP_PRIVATE|MAP_ANONYMOUS|MAP_STACK, -1, 0) = 0x7b3aa15ff000
mprotect(0x7b3aa1600000, 8388608, PROT_READ|PROT_WRITE) = 0
clone3({flags=CLONE_VM|CLONE_FS|CLONE_FILES|CLONE_SIGHAND|CLONE_THREAD|CLONE_SYSVSEM
              |CLONE_SETTLS|CLONE_PARENT_SETTID|CLONE_CHILD_CLEARTID,
        ..., stack=0x7b3aa15ff000, stack_size=0x7fff00, tls=0x7b3aa1dff640}, 88) = 244238
```

`fork` 沒有任何「共用」旗標。`pthread_create` 則是一整串：

| 旗標 | 效果 |
|---|---|
| `CLONE_VM` | 共用同一份記憶體。**最關鍵的一個** |
| `CLONE_FILES` | 共用檔案表 |
| `CLONE_FS` | 共用工作目錄、umask |
| `CLONE_SIGHAND` | 共用訊號處理函式 |
| `CLONE_THREAD` | 加入同一個 thread group，所以 `getpid()` 相同 |
| `CLONE_SYSVSEM` | 共用 System V semaphore 的復原紀錄 |
| `CLONE_SETTLS` | 設定這條 thread 的專屬資料區，見 [Ch 10](./10-barrier-once-tls.md) |
| `CLONE_PARENT_SETTID`、`CLONE_CHILD_CLEARTID` | 寫入與清除 tid，`pthread_join` 靠它，見 [Ch 3](./03-first-pthread.md) |

所以 `fork` 和 `pthread_create` 在 Linux 上是同一個機制的兩組設定。

### 自己動手：切換 CLONE_VM

直接呼叫 `clone`，只改一個旗標，觀察子 task 的寫入會不會被看見：

```c
#define _GNU_SOURCE
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

#define STACK_SIZE (64 * 1024)          /* 64 KiB，子 task 只改一個變數，夠用 */
static int global;

static int child(void *arg) { (void)arg; global = 42; return 0; }

static void try_clone(const char *name, int flags) {
    char *stack = malloc(STACK_SIZE);
    if (!stack) exit(1);
    global = 0;
    /* stack 往低位址長，所以傳入最高位址；SIGCHLD 讓 waitpid 等得到它 */
    pid_t pid = clone(child, stack + STACK_SIZE, flags | SIGCHLD, NULL);
    if (pid == -1) { perror("clone"); exit(1); }
    waitpid(pid, NULL, 0);
    printf("%-10s global=%d\n", name, global);
    free(stack);
}

int main(void) {
    try_clone("0", 0);
    try_clone("CLONE_VM", CLONE_VM);
    return 0;
}
```

```text
0          global=0
CLONE_VM   global=42
```

一個旗標之差，「另一個 process」就變成了「共用記憶體的夥伴」。這是教學實驗，正式程式請用 `pthread_create`，它還替你處理了 glibc 內部的許多狀態。

## 每條 thread 的 stack

區域變數放在 stack 上，每條 thread 有自己的一塊。印出位址看看它們在哪（用 `setarch -R` 固定位址，方便對照）：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

static int global;

static void *worker(void *arg) {
    int local = 0;
    pthread_attr_t attr;
    void *base;
    size_t size, guard;
    pthread_getattr_np(pthread_self(), &attr);
    pthread_attr_getstack(&attr, &base, &size);
    pthread_attr_getguardsize(&attr, &guard);
    printf("%-6s &local=%p  stack=[%p, %p)  size=%zu KiB  guard=%zu\n",
           (char *)arg, (void *)&local, base, (void *)((char *)base + size),
           size / 1024, guard);
    pthread_attr_destroy(&attr);
    return NULL;
}

int main(void) {
    pthread_t a, b;
    int *heap = malloc(sizeof *heap);
    printf("&global=%p  heap=%p\n", (void *)&global, (void *)heap);
    worker("main");
    pthread_create(&a, NULL, worker, "A");
    pthread_create(&b, NULL, worker, "B");
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    free(heap);
    return 0;
}
```

```text
&global=0x555555558014  heap=0x5555555592a0
main   &local=0x7fffffffe004  stack=[0x7fffff7ff000, 0x7ffffffff000)  size=8192 KiB  guard=0
A      &local=0x7ffff7bfede4  stack=[0x7ffff7400000, 0x7ffff7c00000)  size=8192 KiB  guard=4096
B      &local=0x7ffff73fdde4  stack=[0x7ffff6bff000, 0x7ffff73ff000)  size=8192 KiB  guard=4096
```

畫成圖（由高位址往低位址）：

```text
0x7ffffffff000 ┌────────────────┐
               │ main 的 stack  │  kernel 建立，需要時往下長
               └────────────────┘
                      ...            共享函式庫等
0x7ffff7c00000 ┌────────────────┐
               │ A 的 stack     │  8 MiB，glibc 用 mmap 配置
0x7ffff7400000 ├────────────────┤
               │ guard（4 KiB） │  碰到就 segfault
0x7ffff73ff000 ├────────────────┤
               │ B 的 stack     │  8 MiB
0x7ffff6bff000 ├────────────────┤
               │ guard（4 KiB） │
               └────────────────┘
                      ...
0x5555555592a0   heap                所有 thread 共用
0x555555558014   全域變數            所有 thread 共用
```

`8192 KiB` 從哪來？glibc 用 `ulimit -s` 的值當預設，多數發行版設為 8192。前面 `strace` 看到的 `mmap(NULL, 8392704, ...)` 就是 8388608（8 MiB）+ 4096（guard page）。

**guard page** 是一頁不准存取的記憶體，放在 stack 尾端當警戒線。拿一個 16 MiB 的區域陣列來撞它：

```c
#include <pthread.h>
#include <stdio.h>

static void *worker(void *arg) {
    (void)arg;
    volatile char big[16 * 1024 * 1024];        /* 16 MiB，超過預設的 8 MiB stack */
    for (size_t i = 0; i < sizeof big; i += 4096) big[i] = 1;   /* 每頁碰一下 */
    printf("%d\n", big[4096]);
    return NULL;
}

int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, worker, NULL);
    pthread_join(t, NULL);
    printf("main 活得好好的\n");         /* 永遠到不了這裡 */
    return 0;
}
```

```text
Segmentation fault (core dumped)
```

大陣列請放 heap，或用 `pthread_attr_setstacksize` 調大。

### 8 MiB 乘以一千條，不會爆嗎？

開 1000 條只會呼叫 `pause()`（一直睡到收到訊號）的 thread，在建立前後各把 `/proc/self/status` 裡的三個欄位印出來：

```text
建立前
  VmSize:	    2784 kB
  VmRSS:	    1492 kB
  Threads:	1
1000 個執行緒
  VmSize:	 8199048 kB
  VmRSS:	    9836 kB
  Threads:	1001
```

`VmSize` 是保留的位址範圍，漲了約 8 GB。`VmRSS` 是真正占用的實體記憶體，只漲了約 8 MB，平均一條 8 KB 左右。Linux 在你真正碰到某一頁時才配置實體記憶體，沒碰過的 stack 不花錢（這裡不含 kernel 替每條 thread 準備的內部結構）。

### stack 是「自己的」，不是「私密的」

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static void *worker(void *arg) {
    int secret = 7;
    *(int **)arg = &secret;          /* 把自己 stack 上的位址交出去 */
    sleep(1);
    printf("worker 的 secret = %d\n", secret);
    return NULL;
}

int main(void) {
    int *volatile p = NULL;
    pthread_t t;
    pthread_create(&t, NULL, worker, (void *)&p);
    usleep(100 * 1000);              /* 示範用的粗糙等待 */
    *p = 99;                         /* main 改別人 stack 上的變數 */
    pthread_join(t, NULL);
    return 0;
}
```

用 `-O0` 編譯執行：

```text
worker 的 secret = 99
```

所有 stack 都在同一個位址空間裡，拿到位址就能改。這支程式本身有 data race（[Ch 4](./04-race-condition.md) 會定義），只用來證明「沒有隔板」。

## 建立的代價

建立一條 thread 只要準備 stack 和 task_struct。`fork` 還得複製整張 page table（記錄「虛擬位址對應到哪塊實體記憶體」的表）。記憶體內容本身不會立刻複製，父子先共用，等有人寫入才複製那一頁，這叫 copy-on-write。

所以可以預期：process 用的記憶體越多，`fork` 越慢；thread 則不受影響。量量看：

```c
#define _GNU_SOURCE
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define N 100

static double now_us(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e6 + ts.tv_nsec / 1e3;
}
static void *nop(void *arg) { return arg; }

int main(int argc, char **argv) {
    size_t mb = argc > 1 ? strtoul(argv[1], NULL, 10) : 0;
    char *mem = malloc(mb * 1024 * 1024 + 1);
    if (!mem) return 1;
    madvise(mem, mb * 1024 * 1024 + 1, MADV_NOHUGEPAGE);   /* 用 4 KiB 小頁 */
    memset(mem, 1, mb * 1024 * 1024 + 1);      /* 真的用到，page table 才會長大 */

    double t0 = now_us();
    for (int i = 0; i < N; i++) {
        pthread_t t;
        pthread_create(&t, NULL, nop, NULL);
        pthread_join(t, NULL);
    }
    double t1 = now_us();
    for (int i = 0; i < N; i++) {
        pid_t p = fork();
        if (p == 0) _exit(0);
        waitpid(p, NULL, 0);
    }
    double t2 = now_us();
    printf("%zu MiB：pthread_create+join %.1f us，fork+wait %.1f us\n",
           mb, (t1 - t0) / N, (t2 - t1) / N);
    free(mem);
    return 0;
}
```

用 `taskset` 固定在一顆 CPU，各跑 6 到 7 次取中位數：

| process 已使用的記憶體 | 建立＋等待一條 thread | `fork`＋等待一個 process |
|---|---|---|
| 幾乎沒有 | 25 µs | 168 µs |
| 100 MiB | 26 µs | 7.5 ms |
| 1000 MiB | 31 µs | 64 ms |

（WSL2 虛擬機，實體機通常會更快；機器同時有其他工作，個別樣本的差距可達兩倍以上。）

thread 幾乎不變，`fork` 從 0.17 毫秒一路漲到 64 毫秒。我們刻意關掉大分頁（huge page）讓差異明顯；開著時 page table 小得多，`fork` 不會這麼慘。

兩點實務含意：第一，25 微秒雖快，但也不是免費，工作小於這個量級就不值得開一條 thread，這是 thread pool（[練習 B](./practice-b-thread-pool.md)）存在的理由。第二，大型 process 要執行外部程式時，優先考慮 `posix_spawn`，它可以避開複製 page table。

## 對比與取捨

| | 多 process | 多 thread |
|---|---|---|
| 交換資料 | 要 pipe、socket 或共享記憶體 | 直接讀寫同一個變數 |
| 隔離 | 強，一個當掉不影響其他 | 無，一條當掉全部結束 |
| 主要風險 | 溝通複雜、記憶體用量較高 | race condition、deadlock |
| 建立成本 | 較高，隨記憶體用量成長 | 較低，大致固定 |
| 典型例子 | Chrome 的網站隔離、PostgreSQL 的連線 | 瀏覽器分頁內部、MySQL 的連線 |

PostgreSQL 與 MySQL 做的是同一件事，選擇卻相反，兩者都很成功。這是取捨，不是對錯。我們的建議：需要隔離不信任或容易當掉的工作時用 process；需要頻繁共用大量資料時用 thread。

## 踩雷集錦

1. **「thread 有自己的記憶體」**：只有 stack 和暫存器是各自一份，而且 stack 仍然可以被別人改到。
2. **「區域變數一定安全」**：把它的位址交給別的 thread，它就是共用變數。`static` 區域變數更不用說，全部共用一份。
3. **「thread 當掉，其他人還能撐著」**：segmentation fault 結束整個 process。
4. **「多執行緒程式裡 `fork` 會複製所有 thread」**：不會。子 process 裡只剩下呼叫 `fork` 的那一條。如果別條 thread 當時正握著鎖，那把鎖在子 process 裡永遠不會被解開。安全的做法是 `fork` 後立刻 `exec`。
5. **「VmSize 很大代表吃很多記憶體」**：那是保留的位址範圍。看實際用量要看 RSS。

## 進階：再往深一層

**1:1、N:1 與 M:N。** 本章講的是 1:1 模型：一條 pthread 對應一個 kernel task。歷史上有過其他選擇：

| 模型 | 做法 | 優點 | 問題 |
|---|---|---|---|
| N:1 | 多條 thread 全在使用者空間切換，kernel 只看到一個 task | 切換極快 | 一條卡在系統呼叫，全部跟著卡；用不到多核心 |
| 1:1 | 每條 thread 是一個 kernel task | 簡潔，能用滿多核心 | 建立與切換要經過 kernel |
| M:N | M 條使用者 thread 對應 N 個 task | 理論上兼得 | 兩層排程器互相干擾，實作複雜 |

2002 年前後，Linux 有兩個新執行緒函式庫競爭：由 IBM 等開發者推動的 NGPT 採 M:N，Red Hat 的 NPTL 採 1:1。NPTL 勝出，成為今天 glibc 的實作。它的思路是把 kernel 的 task 做得夠便宜，就不需要第二層。

M:N 沒有消失。Go 的 goroutine 就是這一類，由語言的執行環境負責排程，而不是函式庫。這條路線的近親 coroutine 會在 [Ch 42](./42-coroutine-async.md) 出現。

在 NPTL 之前，Linux 用的是 LinuxThreads，它的每條 thread 都有不同的 pid，不符合 POSIX。kernel 為此加入 thread group，才有了今天「pid 是 tgid」的對應關係。

## 動手練習

1. 執行 `tasks` 時，在另一個終端機用 `top -H -p <pid>` 觀察，找到 `downloader` 與 `decoder`。
2. 把 `share.c` 的 `local` 改成 `static int`，先預測輸出，再驗證。
3. 把 `overflow.c` 改用 `pthread_attr_setstacksize` 給 32 MiB 的 stack，確認它能正常結束。
4. 用 `ls /proc/<pid>/task | wc -l` 看看你的瀏覽器或編輯器有幾條 thread，再用 `cat /proc/<pid>/task/*/comm | sort | uniq -c` 看它們的名字。
5. 在 `clone_vm.c` 加上一個檔案：子 task 關掉 fd，父 task 再去讀。比較有無 `CLONE_FILES` 的差別。

## 本章重點整理

- thread 是共用位址空間、檔案等資源的執行流程；各自擁有的是暫存器、stack、tid、`errno`。
- Linux kernel 只有 task。`fork` 與 `pthread_create` 是同一個 `clone` 機制的不同旗標組合。
- 使用者空間的 pid 是 kernel 的 tgid，tid 才是 kernel 的 pid。
- 共用帶來方便，代價是沒有隔離：一條 thread 能改壞、也能弄垮所有人。

## 自我檢核

- [ ] 不看表格，說出三樣共用的與三樣各自擁有的東西，並解釋判斷原則
- [ ] 面試官問「Linux 的 process 和 thread 差在哪」，能從 `clone` 旗標回答
- [ ] 能解釋為什麼 1000 條 thread 的 VmSize 高達 8 GB，實際卻只用了幾 MB
- [ ] 有人說「我的變數是區域變數，所以執行緒安全」，你會追問什麼？
- [ ] 想一個你用過的軟體，判斷它該用多 process 還是多 thread，並說出理由

## 延伸閱讀

### 官方文件

- **[clone(2)](https://man7.org/linux/man-pages/man2/clone.2.html)** — Linux man-pages
  - **讀哪裡**：「The flags mask」一節，對照本章的旗標表。`CLONE_THREAD` 那段說明了 thread group 的完整規則。
  - **前提**：讀完本章即可，namespace 相關的旗標可以跳過。
- **[pthreads(7)](https://man7.org/linux/man-pages/man7/pthreads.7.html)** — Linux man-pages
  - **讀哪裡**：開頭列出所有共用與各自擁有的屬性，是本章清單的依據；「Linux implementations of POSIX threads」一節講 LinuxThreads 與 NPTL。

### 論文

- **[The Native POSIX Thread Library for Linux](https://www.akkadia.org/drepper/nptl-design.pdf)** — Ulrich Drepper、Ingo Molnar（Red Hat，2005 年版）
  - **核心貢獻**：NPTL 的設計文件，說明為什麼捨棄 M:N、選擇 1:1，以及 kernel 為此加了哪些功能。
  - **讀哪裡**：討論 1:1 與 M:N 取捨的段落；訊號處理的細節可以先跳過。
  - **和本章的關聯**：旗標表裡的 `CLONE_THREAD`、`CLONE_CHILD_CLEARTID` 在這裡能看到設計動機。

### 部落格

- **[Launching Linux threads and processes with clone](https://eli.thegreenplace.net/2018/launching-linux-threads-and-processes-with-clone/)** — Eli Bendersky（2018）
  - **這篇說什麼**：同樣用切換 `CLONE_VM` 的方式說明，並量測 process 與 thread 的建立成本如何隨記憶體用量變化。
  - **為什麼值得讀**：可以和本章的數字互相對照，它跑在實體機上，不是 WSL2。

### 書籍

- **《Operating Systems: Three Easy Pieces》第 26 章 [Concurrency: An Introduction](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-intro.pdf)** — Remzi 與 Andrea Arpaci-Dusseau（線上免費）
  - **讀哪裡**：整章，前半是 thread 的位址空間配置圖，後半預告 Ch 4 的主題。

看過 thread 的內部構造，接下來該親手寫了。

→ [Ch 3 第一個 pthread](./03-first-pthread.md)
