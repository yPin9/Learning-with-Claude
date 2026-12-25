# Ch 21 — 用 gdb 看 deadlock 與 core dump

> **目標**：程式卡住時，五分鐘內說出「誰拿著哪把鎖、誰在等誰」，現場不能停留時會留下 core dump；單步除錯時知道其他 thread 正在做什麼。

> **環境**：gdb 12.1、glibc 2.35（已裝 `libc6-dbg`）、gcc 11.4，WSL2 Ubuntu 22.04，x86-64。標明「容器」的段落用 [Ch 0](./00-environment-setup.md) 的 `mtlab` 映像（gdb 15.1）。

## 為什麼需要這個？

凌晨三點，服務不回應。CPU 使用率 0%，log 停在十分鐘前。

- 重開？症狀消失，原因也跟著消失。
- 加 log 再等下次？[Ch 4](./04-race-condition.md) 說過，多一行 `printf` 就可能改變時序。
- 用 TSan 重跑？你不知道怎麼重現。

這時候最有價值的東西就是**那個還卡著的 process**。它的每個 thread 停在哪、每把鎖被誰拿著，全都還在記憶體裡。gdb 能在不重新執行的情況下把它們讀出來。

## 先建立直覺

單執行緒除錯像看一個人的行程；多執行緒除錯像走進一間凍結的辦公室，所有人停在半空中：

```text
  teller-ab：左手抓著 alice 的鑰匙，右手伸向 bob 的鑰匙
  teller-ba：左手抓著 bob 的鑰匙，右手伸向 alice 的鑰匙
  main     ：坐在門口等這兩個人下班
```

查 deadlock 就是問每個人兩個問題：**你在等什麼？你等的東西在誰手上？** 沿著答案走，走回原點就是環。

> Deadlock 的四個條件見 [Ch 11](./11-deadlock-liveness.md)。本章處理「已經發生了，怎麼看」。

## 案發現場

兩個櫃員同時轉帳，方向相反：

```c
#define _GNU_SOURCE              /* pthread_setname_np 是 GNU 擴充 */
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

struct account {
    pthread_mutex_t lock;
    long balance;
};

static struct account alice = { PTHREAD_MUTEX_INITIALIZER, 100 };
static struct account bob   = { PTHREAD_MUTEX_INITIALIZER, 100 };

struct job { struct account *from, *to; long amount; const char *name; };

static void transfer(struct account *from, struct account *to, long amount)
{
    pthread_mutex_lock(&from->lock);
    usleep(100 * 1000);          /* 放大窗口，讓 deadlock 幾乎必定發生 */
    pthread_mutex_lock(&to->lock);
    from->balance -= amount;
    to->balance += amount;
    pthread_mutex_unlock(&to->lock);
    pthread_mutex_unlock(&from->lock);
}

static void *teller(void *arg)
{
    struct job *j = arg;
    pthread_setname_np(pthread_self(), j->name);
    transfer(j->from, j->to, j->amount);
    return NULL;
}

int main(void)
{
    pthread_t t1, t2;
    struct job a = { &alice, &bob, 10, "teller-ab" };
    struct job b = { &bob, &alice, 20, "teller-ba" };

    pthread_create(&t1, NULL, teller, &a);
    pthread_create(&t2, NULL, teller, &b);
    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    printf("alice=%ld bob=%ld\n", alice.balance, bob.balance);
    return 0;
}
```

`usleep` 在兩次 lock 之間把窗口撐開到 100 ms，讓 deadlock 每次都發生。`pthread_setname_np` 幫 thread 取名字，這一行在除錯時的回報非常高。名字上限是 15 個字元。

```text
$ gcc -std=c11 -Wall -Wextra -O0 -g -pthread bank.c -o bank
$ timeout 2 ./bank; echo "exit=$?"
exit=124
```

124 是 `timeout` 自己的 exit code，表示時間到、程式被它結束掉。

### 不用除錯器，先看一眼

`/proc` 裡每個 thread 有一個目錄，`wchan` 是它在 kernel 裡睡在哪個函式。這不需要任何特殊權限：

```bash
for t in /proc/$(pgrep -x bank)/task/*; do echo "$(cat $t/comm) $(cat $t/wchan)"; done
```

```text
bank futex_do_wait
teller-ab futex_do_wait
teller-ba futex_do_wait
```

全部睡在 futex，也就是 mutex、條件變數、join 共用的 kernel 等待機制（[Ch 33](./33-futex.md)）。CPU 0% 又全員 futex，值得懷疑 deadlock。但如果 thread 是正常地在等工作，看起來也一模一樣，所以要往下看堆疊。

## 走進現場：thread apply all bt

### 附加到執行中的 process

```bash
gdb -p $(pgrep -x bank)
```

在這台 Ubuntu 上，一般使用者會被拒絕：

```text
Could not attach to process.  If your uid matches the uid of the target
process, check the setting of /proc/sys/kernel/yama/ptrace_scope, or try
again as the root user.  For more details, see /etc/sysctl.d/10-ptrace.conf
```

`ptrace_scope` 是 1，表示只能附加到自己的子 process。這是安全設計：否則任何一支被入侵的程式，都能讀走你其他程式記憶體裡的密碼。有三條路：

1. `sudo gdb -p PID`。
2. 一開始就在 gdb 裡執行，卡住時按 `Ctrl-C`。
3. 在容器裡，啟動時加 `--cap-add=SYS_PTRACE`（本章在容器內實測可以附加）。

下面用第 2 種：

```text
$ gdb ./bank
(gdb) run
^C
Thread 1 "bank" received signal SIGINT, Interrupt.
(gdb) info threads
  Id   Target Id                                      Frame 
* 1    Thread 0x7ffff7fad740 (LWP 680309) "bank"      __futex_abstimed_wait_common64 (...)
  2    Thread 0x7ffff7bff640 (LWP 681250) "teller-ab" futex_wait (... <bob>) at ../sysdeps/nptl/futex-internal.h:146
  3    Thread 0x7ffff73fe640 (LWP 681253) "teller-ba" futex_wait (... <alice>) at ../sysdeps/nptl/futex-internal.h:146
```

（`(...)` 是我們截短的參數。）三種編號不要搞混：

| 編號 | 例子 | 誰在用 |
|---|---|---|
| gdb 的 thread 編號 | `2` | 只在這次 gdb 裡有意義，用於 `thread 2` |
| `pthread_t` | `0x7ffff7bff640` | pthread API |
| **LWP**（kernel 的 thread id，TID） | `681250` | kernel、`/proc`、`top -H`，以及 mutex 的 `__owner` |

### 印出所有堆疊

`thread apply all <指令>` 對每個 thread 執行同一個指令。`bt` 是 backtrace，由內到外列出呼叫堆疊：

```text
(gdb) thread apply all bt

Thread 3 (Thread 0x7ffff73fe640 (LWP 681253) "teller-ba"):
#0  futex_wait (private=0, expected=2, futex_word=0x555555558020 <alice>) at ../sysdeps/nptl/futex-internal.h:146
#1  __GI___lll_lock_wait (futex=futex@entry=0x555555558020 <alice>, private=0) at ./nptl/lowlevellock.c:49
#2  0x00007ffff7c97f22 in lll_mutex_lock_optimized (mutex=0x555555558020 <alice>) at ./nptl/pthread_mutex_lock.c:48
#3  ___pthread_mutex_lock (mutex=0x555555558020 <alice>) at ./nptl/pthread_mutex_lock.c:93
#4  0x0000555555555283 in transfer (from=0x555555558060 <bob>, to=0x555555558020 <alice>, amount=20) at bank.c:20
#5  0x000055555555531f in teller (arg=0x7fffffffe010) at bank.c:31
#6  0x00007ffff7c949e3 in start_thread (arg=<optimized out>) at ./nptl/pthread_create.c:442
#7  0x00007ffff7d26760 in clone3 () at ../sysdeps/unix/sysv/linux/x86_64/clone3.S:81

Thread 2 (Thread 0x7ffff7bff640 (LWP 681250) "teller-ab"):
#0  futex_wait (private=0, expected=2, futex_word=0x555555558060 <bob>) at ../sysdeps/nptl/futex-internal.h:146
（#1–#2 同上）
#3  ___pthread_mutex_lock (mutex=0x555555558060 <bob>) at ./nptl/pthread_mutex_lock.c:93
#4  0x0000555555555283 in transfer (from=0x555555558020 <alice>, to=0x555555558060 <bob>, amount=10) at bank.c:20
#5  0x000055555555531f in teller (arg=0x7fffffffdff0) at bank.c:31
（#6–#7 同上）

Thread 1 (Thread 0x7ffff7fad740 (LWP 680309) "bank"):
（#0–#2 是 futex 等待）
#3  0x00007ffff7c96544 in __pthread_clockjoin_ex (threadid=140737349940800, ...) at ./nptl/pthread_join_common.c:105
#4  0x00005555555553e6 in main () at bank.c:43
```

由上往下找**第一個屬於你自己 code 的 frame**。兩個櫃員都是 #4，`bank.c:20`，也就是第二次 `pthread_mutex_lock`。`#3` 直接寫出在等哪把鎖：Thread 2 等 `<bob>`，Thread 3 等 `<alice>`。

堆疊最內層的函式名，幾乎能直接分類：

| 看到 | 代表 |
|---|---|
| `pthread_mutex_lock` → `lll_lock_wait` | 在等鎖，去查誰是 owner |
| `pthread_cond_wait` | 在等通知，去查條件現在成不成立、還有誰會通知 |
| `pthread_join` / `__pthread_clockjoin_ex` | 在等別的 thread 結束，去看那個 thread |
| `read`、`recv`、`poll` | 在等外部輸入，多半不是 deadlock |
| 你自己的函式，CPU 100% | 忙等、livelock 或無窮迴圈 |

## 找出 mutex 的擁有者

「在等什麼」有了，還差「在誰手上」。`pthread_mutex_t` 是 union，內部欄位在 `__data`：

```text
(gdb) p alice.lock.__data
$1 = {__lock = 2, __count = 0, __owner = 681250, __nusers = 1, __kind = 0, __spins = 0, __elision = 0, __list = {__prev = 0x0, __next = 0x0}}
(gdb) p bob.lock.__data
$2 = {__lock = 2, __count = 0, __owner = 681253, __nusers = 1, __kind = 0, __spins = 0, __elision = 0, __list = {__prev = 0x0, __next = 0x0}}
```

- `__owner`：拿著鎖的 thread 的 **LWP**。0 表示沒人拿。
- `__lock`：0 沒鎖、1 鎖住且沒人等、2 鎖住且**可能**有人等。
- `__kind`：mutex 種類，0 是預設的 normal。

拼起來：

```text
teller-ba (681253) ──等──► alice.lock ──owner──► teller-ab (681250)
       ▲                                              │
       └──────────owner──── bob.lock ◄────等──────────┘
```

環成立，案子破了。

**注意**：`__data` 是 glibc 的內部欄位，不是 POSIX 介面，別的 libc 或版本可能不同。除錯時看可以，程式裡**不要**讀它。欄位的細節在 [Ch 34](./34-glibc-mutex-condvar.md)。

## 底層機制：gdb 怎麼看到這些？

```text
gdb ──ptrace──► kernel ──► 停住目標的每個 thread，讀暫存器與記憶體
 │
 ├─ 執行檔的 DWARF（-g 產生）：位址 ↔ 行號、變數位置、型別
 ├─ libc6-dbg 的符號            ：glibc 內部函式的名字與參數
 └─ libthread_db                ：把 LWP 對應到 pthread_t
```

- **ptrace** 是 Linux 讓一個 process 控制另一個的 system call。gdb 要對每個 thread 各別附加。
- **backtrace 是推算出來的**。gdb 從暫存器的目前位置出發，依除錯資訊一層層算出呼叫者。堆疊被寫壞時，結果可能是垃圾。
- **thread 不是同一瞬間停下的**。gdb 送出停止要求，各 thread 在極短但不為零的時間差內停住。deadlock 不受影響，因為大家本來就不動；看執行中的程式時，各 thread 的狀態可能對不太上。

用 `-O2` 編譯會怎樣？同樣的 deadlock，實測堆疊變成：

```text
#3  ___pthread_mutex_lock (mutex=mutex@entry=0x555555558020 <bob>) at ./nptl/pthread_mutex_lock.c:93
#4  0x0000555555555387 in transfer (amount=10, to=0x555555558020 <bob>, from=0x555555558060 <alice>) at bank.c:20
#5  teller (arg=0x7fffffffdff0) at bank.c:31
```

`transfer` 被 inline 了，仍然看得懂。正式版用 `-O2 -g` 很划算：`-g` 只在檔案裡加除錯資訊，gcc 的設計目標是不影響產生的機器碼。看不到的變數會顯示 `<optimized out>`。

## Core dump：把現場打包帶走

正式環境通常不能讓你慢慢看。**core dump** 是 process 某一刻的記憶體與暫存器存成的檔案，之後可以在別處用 gdb 開。

### 從活著的 process 存一份

在 gdb 裡 `generate-core-file core.bank`；或用附在 gdb 裡的 `gcore PID`，存完後 process 繼續跑（同樣受 `ptrace_scope` 限制，容器內實測成功）。打開它：

```text
$ gdb ./bank core.bank
Core was generated by `/home/ypp/mtlab/part3/ch21/bank'.
Program terminated with signal SIGINT, Interrupt.
(gdb) thread 2
[Switching to thread 2 (Thread 0x7ffff7bff640 (LWP 681250))]
(gdb) frame function transfer
#4  0x0000555555555283 in transfer (from=0x555555558020 <alice>, to=0x555555558060 <bob>, amount=10) at bank.c:20
20	    pthread_mutex_lock(&to->lock);
(gdb) p to->lock.__data.__owner
$2 = 681253
```

`bt`、`info threads`、`p` 全都能用。不能用的是 `next`、`continue`：這是照片，不是活人。這份 core 也**沒有保存 thread 名字**，`info threads` 只剩 LWP。

### 當掉時自動產生

程式被 `SIGSEGV`、`SIGABRT` 等訊號殺死時，kernel 依兩個設定決定要不要留 core：

```bash
ulimit -c                             # 大小上限，0 表示不存
cat /proc/sys/kernel/core_pattern     # 存去哪裡
```

本機的結果是 `0` 和 `|/wsl-capture-crash %t %E %p %s`。開頭的 `|` 表示把 core 用 pipe 餵給一支程式。依 `core(5)`，走 pipe 時不受 `ulimit -c` 的大小限制，所以上限是 0 也照樣產生。WSL 把它放在 Windows 端：

```text
%LOCALAPPDATA%\Temp\wsl-crashes\wsl-crash-1798162149-2136-_home_ypp_mtlab_part3_pc_h7-6.dmp
```

檔名最後的 6 是訊號編號（`SIGABRT`），內容就是普通的 core，gdb 直接能開。其他發行版常見的是 `systemd-coredump`（用 `coredumpctl gdb` 開）或 Ubuntu 的 apport。純檔名樣式如 `core.%p` 則會存在工作目錄，這時才需要 `ulimit -c unlimited`。

core 裡有記憶體的完整內容，包括密碼、金鑰與使用者資料。**把它當機密檔案處理**，不要貼到公開的 issue。

還有一個前提：開 core 時要用**同一次建置**的執行檔。重新編譯過，行號就會對錯地方。

## 自動找環

三個 thread 用眼睛看就好，三百個就不行了。gdb 內建 Python，可以把剛才的推理寫成程式：

```python
# 用法：gdb -batch -x lockgraph.py ./bank core
import gdb

waits = {}                                   # 等待者 LWP -> (鎖, 擁有者 LWP)
names = {}
for th in gdb.selected_inferior().threads():
    th.switch()
    lwp = th.ptid[1]
    names[lwp] = th.name or "(core 沒存名字)"
    f = gdb.newest_frame()
    while f is not None:
        if f.name() and f.name().endswith("pthread_mutex_lock"):
            m = f.read_var("mutex")          # 需要 glibc 的除錯符號
            waits[lwp] = (m, int(m["__data"]["__owner"]))
            break
        f = f.older()

for lwp, (m, owner) in waits.items():
    print(f"{names[lwp]} (LWP {lwp}) 等 {m.format_string(symbols=True)}，"
          f"擁有者是 {names.get(owner, '?')} (LWP {owner})")

for start in waits:                          # 沿著「我等誰」一直走
    path, cur = [], start
    while cur in waits and cur not in path:
        path.append(cur)
        cur = waits[cur][1]
    if cur == start:
        print("環：" + " -> ".join(str(x) for x in path + [start]))
        break
else:
    print("沒有找到 mutex 等待環")
```

```text
$ gdb -q -batch -ex run -x lockgraph.py ./bank      （等它卡住後，從另一個終端送 SIGINT；節錄最後三行）
teller-ba (LWP 998688) 等 0x555555558020 <alice>，擁有者是 teller-ab (LWP 998687)
teller-ab (LWP 998687) 等 0x555555558060 <bob>，擁有者是 teller-ba (LWP 998688)
環：998688 -> 998687 -> 998688
```

對 `core.bank` 執行也得到同樣的環。限制：它只認得 mutex。環裡有條件變數或 join 時，要自己接上那一段。

## 單步除錯：其他 thread 在做什麼？

前面都是「已經停住」的情況。下 breakpoint 單步走時，會遇到另一個問題：你按 `next`，其他人也跟著動嗎？

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <unistd.h>

static atomic_long beats;            /* 背景 thread 一直加 */
static atomic_int stop;

static void *heartbeat(void *arg)
{
    (void)arg;
    while (!atomic_load(&stop))
        atomic_fetch_add(&beats, 1);
    return NULL;
}

static void *stepper(void *arg)
{
    int x = 0;
    sleep(1);
    x += 1;                          /* breakpoint 下在這行 */
    x += 2;
    x += 3;
    *(int *)arg = x;
    return NULL;
}

int main(void)
{
    pthread_t h, s;
    int result = 0;
    pthread_create(&h, NULL, heartbeat, NULL);
    pthread_create(&s, NULL, stepper, &result);
    pthread_join(s, NULL);
    atomic_store(&stop, 1);
    pthread_join(h, NULL);
    printf("result=%d\n", result);
    return 0;
}
```

在第 21 行下 breakpoint，走一步，看背景計數器 `beats`：

```text
Thread 3 "two" hit Breakpoint 1, stepper (arg=0x7fffffffe018) at two.c:21
21	    x += 1;                          /* breakpoint 下在這行 */
(gdb) show scheduler-locking
Mode for locking scheduler during execution is "replay".
(gdb) p beats
$1 = 290706847
(gdb) next
22	    x += 2;
(gdb) p beats
$2 = 291442474
```

你只走了一行，背景 thread 跑了七十多萬次。預設模式下，任何一個 thread 停住會讓全部停住（**all-stop**），但放行時也是**全部放行**。

```text
(gdb) set scheduler-locking on
(gdb) p beats
$3 = 291442474
(gdb) next
23	    x += 3;
(gdb) p beats
$4 = 291442474
```

| `scheduler-locking` | 行為 |
|---|---|
| `off` | 放行時所有 thread 都能跑 |
| `on` | 只有目前的 thread 能跑 |
| `step` | 單步時像 `on`，`continue` 時像 `off` |
| `replay`（預設） | 平常像 `off`，重播紀錄時像 `on` |

日常用 `step` 最順手。`on` 可以拿來**手動排出一種交錯**：停住 A，切到 B 走幾步，再切回 A。這是確認「如果剛好在這裡被打斷」的可靠方法。

代價是你可能自己造成 deadlock。在 `on` 之下切到 `main` 對 `pthread_join` 按 `next`，它等的 thread 被你凍住了，gdb 就停在那裡不動（實測用 `timeout` 結束，exit 124）。按 `Ctrl-C` 再 `set scheduler-locking off`。

### Non-stop：只停一個，其他照跑

如果背景 thread 要維持心跳，全部停住會讓連線逾時。**non-stop** 模式只停碰到 breakpoint 的那個：

```text
(gdb) set pagination off
(gdb) set non-stop on                 # 要在 run 之前設定
(gdb) break two.c:21
(gdb) run &                           # & 表示不等它停就把提示字元還給你
Thread 3 "two" hit Breakpoint 1, stepper (arg=0x7fffffffe048) at two.c:21
(gdb) info threads
* 1    Thread 0x7ffff7fad740 (LWP 999916) "two" (running)
  2    Thread 0x7ffff7bff640 (LWP 999919) "two" (running)
  3    Thread 0x7ffff73fe640 (LWP 999920) "two" stepper (arg=0x7fffffffe048) at two.c:21
(gdb) thread 3
(gdb) p beats
$1 = 1117564079
(gdb) p beats                         # 隔一秒再看
$2 = 1462757061
```

兩次 `p` 之間沒有放行任何東西，數字自己在長。對 `(running)` 的 thread 不能 `bt`；要先 `interrupt -a` 停住全部。

## 對比與取捨

| 方法 | 適合 | 缺點 |
|---|---|---|
| `/proc/PID/task/*/wchan` | 第一眼判斷，不影響程式 | 只知道睡在 kernel 哪裡 |
| 附加 gdb | 現場還在、可以暫停服務 | 附加期間整個 process 停住；要權限 |
| core dump | 要盡快恢復服務、事後分析 | 只有一瞬間；檔案大、含機密 |
| TSan / Helgrind | 開發期，bug 還沒發生就抓 | 要能重跑 |
| `scheduler-locking` 手排交錯 | 驗證一個具體的懷疑 | 手動，只適合少數步驟 |

一般流程：先存一份 core，再附加上去看。看錯了還有備份。

## 踩雷集錦

1. **只看 thread 1 的 `bt`**：`main` 幾乎永遠在 `pthread_join`。沒加 `thread apply all`，等於只問了門口那個人。
2. **「所有 thread 都在 futex，所以是 deadlock」**：閒置的 thread pool 也長這樣，它們在 `pthread_cond_wait` 等工作。要找到環，或找到「條件已成立卻沒人叫醒」。
3. **把 `__owner` 拿去和 gdb 的 thread 編號比**：它是 LWP。
4. **`__owner` 是 0 卻有人在等**：可能正好在交接。對活的 process 多看幾次；如果一直如此，懷疑鎖被 `memset` 或釋放過。
5. **擁有者的 LWP 不在 `info threads` 裡**：拿鎖的 thread 已經結束，忘了解鎖。這不是環，但一樣永遠等不到。
6. **在 breakpoint 停很久再繼續，bug 就不見了**：你改變了時序。改用 core、log，或 [Ch 22](./22-stress-reproduce.md) 的方法。

## 進階：再往深一層

- **一行收集現場**：下面這行適合寫進維運手冊。輸出存檔後，任何人都能慢慢看。

```bash
sudo gdb -p "$PID" -batch -ex 'set pagination off' -ex 'info threads' -ex 'thread apply all bt full' > hang.txt
```

  `bt full` 會多印每層的區域變數。這行在本機需要 sudo，**未以 sudo 實測**；同樣的指令去掉 sudo 與 `full`，在容器內實測可用。
- **`thread apply all -s bt`**：`-s` 讓出錯的 thread 不中斷整個指令。`thread find teller` 可以用名字找 thread。
- **watchpoint 找「誰改了這個變數」**：`watch -l var` 使用硬體除錯暫存器，任何 thread 寫入都會停。數量很少，x86 只有 4 個。
- **面試常問**：「正式環境的服務卡住了，你怎麼做？」一個好答案的順序是：確認是卡住還是忙碌（CPU）、存 core 或堆疊、恢復服務、找等待環、說明怎麼預防同類問題（固定鎖順序）。

## 動手練習

1. 把 `bank.c` 改成固定順序拿鎖，確認 `timeout 2 ./bank` 會印出 `alice=110 bob=90`。先自己算一次為什麼是這個數字。
2. 讓一個 thread 拿了鎖就 `return`，main 再去 lock 同一把。用 gdb 找出 `__owner`，確認它不在 `info threads` 裡。
3. 用 `scheduler-locking on`，手動把 [Ch 4](./04-race-condition.md) 的 `counter++` 排出「兩個 thread 都加了，結果只加 1」的交錯。提示：用 `stepi` 一次走一條機器指令。

## 本章重點整理

- 卡住的 process 是最好的證據：先 `thread apply all bt`，再看 `__owner`，把等待關係連成環。
- core dump 保存某一刻的全部記憶體，要搭配同一次建置的執行檔，並當成機密處理。
- gdb 預設一放行就全部放行；用 `scheduler-locking` 或 non-stop 控制其他 thread。

## 自我檢核

- [ ] 蓋上書，說出從「服務沒回應」到「指出環上兩把鎖」的每個指令
- [ ] 為什麼看到全部 thread 都在 futex 等待，還不能下結論？
- [ ] 解釋 all-stop 與 non-stop 各自會怎麼影響一個有心跳機制的程式
- [ ] 你的正式環境現在能產生 core dump 嗎？存在哪裡、誰讀得到？

## 延伸閱讀

### 官方文件

- **[GDB 手冊：All-Stop Mode](https://sourceware.org/gdb/current/onlinedocs/gdb.html/All_002dStop-Mode.html)** 與 **[Non-Stop Mode](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Non_002dStop-Mode.html)**
  - **讀哪裡**：前者的 `scheduler-locking` 各模式說明；後者的範例與背景執行指令
- **[GDB 手冊：Threads In Python](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Threads-In-Python.html)**
  - **和本章的關聯**：`lockgraph.py` 用到的 `ptid`、`switch` 等介面。要擴充腳本時當字典查
- **[core(5)](https://man7.org/linux/man-pages/man5/core.5.html)**
  - **讀哪裡**：「Naming of core dump files」與「Piping core dumps to a program」，解釋 `%t %E %p %s` 各是什麼
- **[Yama](https://www.kernel.org/doc/html/latest/admin-guide/LSM/Yama.html)**
  - **讀哪裡**：`ptrace_scope` 0 到 3 的意義。改設定前先讀，它是安全邊界

### 書籍

- **《Operating Systems: Three Easy Pieces》[Common Concurrency Problems](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-bugs.pdf)**（Remzi 與 Andrea Arpaci-Dusseau）
  - **讀哪裡**：deadlock 的四個條件與預防；看完現場之後，用它想怎麼避免下一次

有現場可看是運氣好。更常見的是一千次才出現一次，而且你沒看到。下一章談怎麼把它逼出來。

→ [Ch 22 壓力測試與穩定重現](./22-stress-reproduce.md)
