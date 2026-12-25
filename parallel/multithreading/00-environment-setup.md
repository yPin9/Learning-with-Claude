# Ch 0 — 環境搭建與 TSan 初體驗

> **目標**：把整門課要用的工具裝好並確認能動，親手用 ThreadSanitizer 抓到第一個 bug，並且知道它為什麼有時候會用 `FATAL` 迎接你。

> **環境**：本章在 WSL2 的 Ubuntu 22.04.3（kernel 6.18.58.1-microsoft-standard-WSL2）、gcc 11.4.0、clang 14.0.0、glibc 2.35、x86-64（AMD Ryzen 7 5700G）上操作。版本不同時行為會不一樣的地方，文中會標明。

## 為什麼需要這個？

寫一般程式時，「跑一次、看輸出對不對」通常就夠用。多執行緒程式不行。

執行緒（thread）可以先想成「同一支程式裡同時在跑的另一條路」。兩條路同時跑，誰先誰後每次都不同，所以同一支程式今天跑對，明天可能跑錯。早年的工程師主要靠讀 code、加 `printf`、以及祈禱。問題是 `printf` 本身會改變時序，加了之後 bug 常常就消失了。

這門課的做法是：從第一天就把工具備好，讓工具告訴你「這裡有問題」，而不是等它在凌晨三點發作。所以 Ch 0 不只是安裝說明，你會在這一章抓到第一個並行 bug。

## 先建立直覺

我們會用到三個工作環境。把它們想成一間主工作室加兩間專用實驗室：

```text
┌───────────────── WSL2（Ubuntu 22.04）─────────────────┐
│                                                       │
│  主工作室：gcc / clang / gdb / TSan                   │
│  平常寫 code、編譯、執行，九成的時間待在這裡          │
│                                                       │
│   ┌── 映像 mtlab ────────────┐  ┌── 映像 mtperf ───┐  │
│   │ valgrind、rr、herd7、    │  │ perf             │  │
│   │ 較新的 gcc 13 / clang 18 │  │ （看硬體計數器） │  │
│   │ 需要特殊工具時才進來     │  │ 量效能時才進來   │  │
│   └──────────────────────────┘  └──────────────────┘  │
└───────────────────────────────────────────────────────┘
```

為什麼不全部裝在主機？兩個理由。第一，工具版本固定在映像裡，半年後再打開這門課，它還是同一套。第二，做壞了刪掉重建就好，不會弄髒你的系統。

Docker 的「映像（image）」是一份打包好的檔案系統，「容器（container）」是拿這份檔案系統跑起來的程式。這門課你會這樣就夠用了。

## 第一步：編譯並執行一支有執行緒的程式

確認主機的基本工具都在：

```bash
gcc --version | head -1
clang --version | head -1
ldd --version | head -1     # glibc 的版本
```

```text
gcc (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0
Ubuntu clang version 14.0.0-1ubuntu1.1
ldd (Ubuntu GLIBC 2.35-0ubuntu3.20) 2.35
```

缺的話用 `sudo apt install build-essential clang gdb cmake strace` 補上。

然後存成 `hello.c`。現在還看不懂裡面的函式沒關係，[Ch 3](./03-first-pthread.md) 會一行一行拆：

```c
#include <pthread.h>
#include <stdio.h>

static void *worker(void *arg) {
    (void)arg;
    printf("我是新的執行緒\n");
    return NULL;
}

int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, worker, NULL);   /* 開一條新的執行緒去跑 worker */
    pthread_join(t, NULL);                    /* 等它跑完 */
    printf("main 結束\n");
    return 0;
}
```

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread hello.c -o hello
./hello
```

```text
我是新的執行緒
main 結束
```

### 每個旗標在做什麼

| 旗標 | 作用 | 為什麼這門課一定要開 |
|---|---|---|
| `-std=c11` | 使用 C11 標準 | C11 起，語言標準才正式定義多執行緒的行為 |
| `-Wall -Wextra` | 打開大部分警告 | 有些執行緒 bug 編譯器看得出來（Ch 3 會示範） |
| `-O2` | 最佳化 | 並行 bug 常在最佳化後才現形，只用 `-O0` 測會漏掉 |
| `-g` | 附除錯資訊 | 工具才能報出檔名與行號 |
| `-pthread` | 使用 POSIX threads | 見下一節 |

C++ 的章節（Part 2 起）換成 `g++ -std=c++20`，其餘相同。

### `-pthread` 到底做了什麼

別背，直接問 gcc。`-dM -E` 會列出所有預先定義的巨集，我們比較有沒有 `-pthread` 的差別：

```bash
diff <(gcc -dM -E - </dev/null | sort) <(gcc -pthread -dM -E - </dev/null | sort)
gcc -pthread -### hello.c 2>&1 | grep -o -- '-lpthread' | head -1
```

```text
1a2
> #define _REENTRANT 1
-lpthread
```

所以它做兩件事：

1. **編譯時**定義 `_REENTRANT`，告訴標頭檔「這是多執行緒程式」。
2. **連結時**加上 `-lpthread`，連結 pthread 函式庫。

它**不會**替你的變數加上任何保護，也不會讓程式自動變成多執行緒。

你可能會發現不加 `-pthread` 也編得過、跑得動。在 glibc 2.34 之後確實如此：pthread 的實作已經併進 `libc.so.6`，留下的 `libpthread.a` 是個空殼：

```bash
ls -l /usr/lib/x86_64-linux-gnu/libpthread.a     # 只有 8 bytes，就是空的 archive 檔頭
```

```text
-rw-r--r-- 1 root root 8 Dec 21 23:51 /usr/lib/x86_64-linux-gnu/libpthread.a
```

我們還是一律加上 `-pthread`。舊版 glibc（2.33 以前）不加會連結失敗，其他系統也可能需要它。

## 第二步：認識你的 CPU

```bash
nproc
lscpu -e=CPU,CORE | head -5
```

```text
16
CPU CORE
  0    0
  1    0
  2    1
  3    1
```

`nproc` 回答「OS 看到幾個可以跑程式的 CPU」，這裡是 16。但看 `CORE` 那一欄：CPU 0 和 CPU 1 屬於同一個 core 0。

- **實體核心**（core）：真正的一套運算電路。這台有 8 個。
- **邏輯 CPU**（硬體執行緒）：一個核心對外假裝成兩個，讓兩條執行緒共用同一套電路。這個技術叫 SMT，Intel 的商品名是 Hyper-Threading。8 核 × 2 = 16。

```text
core 0                core 1                    core 7
┌───────────────┐     ┌───────────────┐         ┌───────────────┐
│ CPU 0 │ CPU 1 │     │ CPU 2 │ CPU 3 │   ...   │ CPU14 │ CPU15 │
│  共用運算單元 │     │  共用運算單元 │         │  共用運算單元 │
└───────────────┘     └───────────────┘         └───────────────┘
```

記下你自己的這兩個數字。Ch 1 量加速比時會用到，而且你會看到「16 個 CPU」不等於「快 16 倍」。

WSL2 是一台虛擬機，所以這裡看到的是 Windows 分給它的虛擬 CPU。如果你在 `.wslconfig` 限制過 `processors`，數字會比較小。

## 第三步：抓到你的第一個 race

兩條執行緒各把同一個變數加十萬次，存成 `race_first.c`：

```c
#include <pthread.h>
#include <stdio.h>

static long counter = 0;              /* 兩個執行緒共用 */

static void *worker(void *arg) {
    (void)arg;
    for (int i = 0; i < 100000; i++)
        counter++;                    /* 沒有任何保護 */
    return NULL;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, NULL, worker, NULL);
    pthread_create(&b, NULL, worker, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("counter = %ld（預期 200000）\n", counter);
    return 0;
}
```

先照常編譯，跑五次：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread race_first.c -o race_first
for i in 1 2 3 4 5; do ./race_first; done
```

```text
counter = 200000（預期 200000）
counter = 200000（預期 200000）
counter = 200000（預期 200000）
counter = 200000（預期 200000）
counter = 200000（預期 200000）
```

全對，編譯器也沒有警告。看起來沒事？把 `-O2` 換成 `-O0` 再跑八次：

```text
counter = 200000（預期 200000）
counter = 200000（預期 200000）
counter = 159828（預期 200000）
counter = 142741（預期 200000）
counter = 200000（預期 200000）
counter = 200000（預期 200000）
counter = 154721（預期 200000）
counter = 102147（預期 200000）
```

你的數字會不同，每次跑也都不同。程式一直是錯的，`-O2` 那五次剛好沒讓你看到。原因留給 [Ch 4](./04-race-condition.md)。

這種「多條執行緒同時碰同一塊記憶體、至少一方在寫、又沒有協調」的情況，叫 **data race（資料競爭）**。

### 請 ThreadSanitizer 出場

ThreadSanitizer（以下簡稱 TSan）是 gcc 與 clang 內建的 data race 偵測器。加上 `-fsanitize=thread` 重新編譯：

```bash
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=thread race_first.c -o race_tsan
./race_tsan
```

在很多機器上，你會先看到這個：

```text
FATAL: ThreadSanitizer: unexpected memory mapping 0x58518a709000-0x58518a70a000
```

這**不是**你的程式有問題，是 TSan 自己沒能啟動。先用 `setarch -R` 繞過去，下一節解釋原因：

```bash
setarch -R ./race_tsan
```

```text
==================
WARNING: ThreadSanitizer: data race (pid=998297)
  Read of size 8 at 0x555555558018 by thread T2:
    #0 worker /home/ypp/mtlab/part0/race_first.c:8 (race_tsan+0x1352)

  Previous write of size 8 at 0x555555558018 by thread T1:
    #0 worker /home/ypp/mtlab/part0/race_first.c:9 (race_tsan+0x1368)

  Location is global 'counter' of size 8 at 0x555555558018 (race_tsan+0x000000004018)

  Thread T2 (tid=998306, running) created by main thread at:
    #0 pthread_create ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:969 (libtsan.so.0+0x605b8)
    #1 main /home/ypp/mtlab/part0/race_first.c:16 (race_tsan+0x11b5)

  Thread T1 (tid=998305, finished) created by main thread at:
    ...（格式同上，截短）

SUMMARY: ThreadSanitizer: data race /home/ypp/mtlab/part0/race_first.c:8 in worker
==================
ThreadSanitizer: reported 1 warnings
counter = 200000（預期 200000）
```

由上往下讀這份報告，它回答了四個問題：

| 報告中的段落 | 回答的問題 |
|---|---|
| `Read of size 8 ... by thread T2` | 誰、在哪一行、做了什麼存取 |
| `Previous write of size 8 ... by thread T1` | 跟誰的哪一次存取打架 |
| `Location is global 'counter'` | 搶的是哪個變數 |
| `Thread T2 ... created by main thread at` | 這兩條執行緒是誰生的 |

最後一行最值得看：**`counter = 200000`，答案是對的，TSan 還是抓到了**。TSan 不看結果，它看的是「這兩次存取之間有沒有任何協調」。這正是我們需要它的理由。

行號會因為最佳化差個一兩行（迴圈標頭和 `counter++` 被揉在一起），看到第 8 行就往附近找。另外，有報告時 TSan 會讓程式以結束碼 66 離開，放進自動化測試很方便。

## 底層機制：TSan 為什麼會 FATAL？

### 影子記憶體

TSan 要記得「每一塊記憶體最近被誰碰過」。它在編譯時替每次讀寫多插一段檢查，執行時把紀錄寫進一塊額外的區域，叫 **shadow memory（影子記憶體）**。你的程式每碰一個位址，TSan 就去翻對應的影子。

這個翻找發生得極為頻繁，所以必須很快。TSan 選的做法是**固定的算式**：把位址做幾個位元運算，直接得到影子的位址，不查任何表。

```text
  你的變數                        它的影子
  0x5555_5555_8018  ──固定算式──▶ shadow 區裡的某個固定位置
```

代價是：整個位址空間的用途必須事先劃好。gcc 11 的 TSan 在 x86-64 上的規劃（節錄自原始碼 `tsan_platform.h`）是這樣：

```text
0x0100_0000_0000 ─ 0x2000_0000_0000   shadow
0x3000_0000_0000 ─ 0x3400_0000_0000   中繼資料
0x5500_0000_0000 ─ 0x5680_0000_0000   你的執行檔（PIE）必須落在這裡
0x6000_0000_0000 ─ 0x6200_0000_0000   執行軌跡
0x7b00_0000_0000 ─ 0x7c00_0000_0000   heap
0x7e80_0000_0000 ─ 0x8000_0000_0000   共享函式庫與 main 的 stack
```

啟動時，TSan 會檢查程式實際載入的位置。落在規劃外，它就沒辦法算影子，於是印出 `unexpected memory mapping` 並放棄。

### 是誰把程式放到規劃外的？ASLR

**ASLR**（Address Space Layout Randomization，位址空間配置隨機化）是 kernel 的防禦機制：每次執行都把程式、函式庫、stack 放到隨機的位置，讓攻擊者猜不到位址。看三次就懂了：

```bash
for i in 1 2 3; do cat /proc/self/maps | head -1; done
```

```text
57a617d77000-57a617d79000 r--p 00000000 08:50 1864                       /usr/bin/cat
637b45336000-637b45338000 r--p 00000000 08:50 1864                       /usr/bin/cat
642f169c2000-642f169c4000 r--p 00000000 08:50 1864                       /usr/bin/cat
```

`0x57a6...`、`0x637b...`、`0x642f...` 全都超過 TSan 允許的上限 `0x5680...`。你偶爾也會看到落在範圍內的（例如 `0x5573...`），那一次執行檔的位置就剛好合格。

隨機的幅度由 `vm.mmap_rnd_bits` 決定，單位是「幾個 bit 的分頁數」。算一下就知道為什麼會撞：

| `mmap_rnd_bits` | 隨機範圍（4 KiB 分頁） | PIE 從 `0x5555_5555_4000` 起，最遠到 | TSan 上限 `0x5680_0000_0000` |
|---|---|---|---|
| 28 | 2^28 × 2^12 = 1 TiB | 約 `0x5655...` | 放得下 |
| 32（本機的值） | 2^32 × 2^12 = 16 TiB | 約 `0x6555...` | 大多數時候超出 |

從起點到上限約 1.17 TiB，所以 32 bits 時執行檔落在允許範圍的機率大約是 1.17 / 16 ≈ 7%。實際跑 300 次 `./race_tsan`：

```text
fatal=273 segv=24 ok=3
```

91% 是 `FATAL`，和估算吻合。還有 24 次直接 segmentation fault，我們的推測是執行檔僥倖落在範圍內，但共享函式庫沒有；這部分沒有進一步追查。結論很清楚：**不處理的話，一百次只有一次能用**。

### `setarch -R` 做了什麼

`-R` 是 `--addr-no-randomize`：它替接下來要執行的那支程式關掉 ASLR，其他程式不受影響，也不需要 root 權限。關掉後，執行檔固定在 `0x5555_5555_4000`，落在規劃內。同樣條件跑 100 次，`FATAL` 是 0 次。

```text
./race_tsan             → kernel 隨機放置 → 多半落在規劃外 → FATAL
setarch -R ./race_tsan  → kernel 固定放置 → 落在規劃內     → 正常工作
```

**從現在起，這門課所有 TSan 的執行都寫成 `setarch -R ./程式`。**

> 如果你在網路上看到 `sudo sysctl vm.mmap_rnd_bits=28`，那是另一種解法：調降整台機器的隨機幅度。它也有效，但會削弱所有程式的 ASLR，所以我們不用它。

## 第四步：建立兩個 Docker 映像

確認 `docker version` 能同時看到 Client 與 Server。WSL2 上通常是安裝 Docker Desktop，並在設定裡對你的發行版打開 WSL integration。

### mtlab：除錯與驗證工具

建立 `~/mtlab/docker/Dockerfile`：

```dockerfile
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc g++ clang clang-tidy cmake make gdb valgrind rr \
    libclang-rt-18-dev linux-libc-dev strace ltrace git ca-certificates curl \
    opam libgmp-dev pkg-config m4 python3 && rm -rf /var/lib/apt/lists/*
RUN opam init -y --disable-sandboxing --bare && opam switch create default ocaml-system.4.14.1 -y || \
    opam switch create default 4.14.2 -y
RUN opam install -y herdtools7 && ln -s /root/.opam/default/bin/* /usr/local/bin/ || true
# llvm-symbolizer：沒有它，clang 的 TSan 報告只有位址、沒有檔名行號
RUN apt-get update && apt-get install -y --no-install-recommends llvm && rm -rf /var/lib/apt/lists/*
WORKDIR /work
```

`opam` 是 OCaml 語言的套件管理工具。herd7 用 OCaml 寫成，Ubuntu 沒有現成套件，所以在映像裡從原始碼編譯。

```bash
cd ~/mtlab/docker
docker build -t mtlab .
```

我們這裡大約花了 15 分鐘（機器同時在跑別的工作），大部分時間在編譯 OCaml 與 herdtools7。成品約 2.3 GB。

那行結尾的 `|| true` 代表「herd7 裝失敗也繼續」，所以建完一定要驗收：

```bash
docker run --rm mtlab sh -c 'gcc --version | head -1; clang --version | head -1
  valgrind --version; rr --version; herd7 -version'
```

```text
gcc (Ubuntu 13.3.0-6ubuntu2~24.04.2) 13.3.0
Ubuntu clang version 18.1.3 (1ubuntu1)
valgrind-3.22.0
rr version 5.7.0 
7.59, Rev: exported
```

日常用法是把目前目錄掛進容器的 `/work`：

```bash
docker run --rm -v "$PWD":/work mtlab \
  sh -c 'gcc -O0 -g -pthread race_first.c -o /tmp/r && valgrind --tool=helgrind /tmp/r'
```

`--rm` 是跑完就刪掉容器，`-v 主機路徑:容器路徑` 是共用資料夾。容器裡預設是 root，直接把執行檔輸出到 `/work` 會在主機留下 root 擁有的檔案，所以上面輸出到 `/tmp`。

這些工具各自在哪裡登場：Helgrind 在 [Ch 20](./20-helgrind-static-analysis.md)，rr 在 [Ch 22](./22-stress-reproduce.md)，herd7 在 [Ch 30](./30-litmus-herd7.md)。

### mtperf：效能計數器

perf 要搭配 kernel 使用，WSL2 的自訂 kernel 沒有對應的 Ubuntu 套件。我們改在 Ubuntu 24.04 的映像裡裝通用版。`~/mtlab/docker-perf/Dockerfile`：

```dockerfile
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends linux-tools-generic && rm -rf /var/lib/apt/lists/* && ln -sf $(ls -d /usr/lib/linux-tools*/*/perf /usr/lib/linux-tools-*/perf 2>/dev/null | head -1) /usr/local/bin/perf
```

最後的 `ln` 是把真正的 perf 執行檔放到 `PATH` 上，繞過 Ubuntu 那支會檢查 kernel 版本的包裝腳本。

```bash
cd ~/mtlab/docker-perf
docker build -t mtperf .
docker run --rm --privileged mtperf perf stat sleep 0.2
```

```text
 Performance counter stats for 'sleep 0.2':

              1.03 msec task-clock                       #    0.005 CPUs utilized             
                 1      context-switches                 #  973.908 /sec                      
                 0      cpu-migrations                   #    0.000 /sec                      
                56      page-faults                      #   54.539 K/sec                     
           3202986      cycles                           #    3.119 GHz                       
           ...（截短）
```

`--privileged` 讓容器取得較高權限。不加的話，perf 只能看使用者態（事件名稱會變成 `cycles:u`），而且 `context-switches` 會顯示 0，很容易誤導你。

### 哪些硬體計數器在 WSL2 能用

硬體計數器是 CPU 內建的統計電路，例如「執行了幾個指令」「cache 沒命中幾次」。虛擬機不一定看得到全部。以下是用 perf 6.8.12 逐項實測的結果：

| 事件 | 本機 WSL2 |
|---|---|
| `cycles`、`instructions` | 可用 |
| `branches`、`branch-misses` | 可用 |
| `cache-references`、`cache-misses` | 可用 |
| `L1-dcache-loads`、`L1-dcache-load-misses` | 可用 |
| `L1-icache-load-misses`、`dTLB-loads`、`dTLB-load-misses` | 可用 |
| `stalled-cycles-frontend` | 可用 |
| `context-switches`、`cpu-migrations`、`sched:sched_switch` | 可用（kernel 的軟體事件，需 `--privileged`） |
| `LLC-loads`、`LLC-load-misses` | `<not supported>` |
| `stalled-cycles-backend`、`ref-cycles`、`bus-cycles` | `<not supported>` |
| `perf mem`、`perf c2c` | 不可用（`memory events not supported`） |

這張表和 CPU 型號有關，Intel 機器的結果可能不同，請自己跑一次。`perf c2c` 是專門找 false sharing 的工具，它不能用這件事會影響 [Ch 40](./40-false-sharing-contention.md) 的做法。

## 對比與取捨

| 工具 | 怎麼運作 | 優點 | 缺點 |
|---|---|---|---|
| TSan | 編譯時插入檢查 | 報告清楚，官方文件稱約慢 5–15 倍 | 要重新編譯；只看得到**實際執行到**的路徑 |
| Helgrind / DRD | 用 valgrind 模擬執行 | 不必重新編譯 | 慢得多（Ch 20 會量） |
| 加 `printf` | 人眼 | 到處都能用 | 改變時序，bug 可能因此消失 |
| 多跑幾次 | 機率 | 不用工具 | 沒出事不代表沒事 |

我們以 TSan 為第一線工具，不是因為它最強，而是它回饋最快：重編、執行、看報告，幾秒鐘內完成。

## 踩雷集錦

1. **「TSan 噴 FATAL，代表我的程式有 bug」**：不是。`unexpected memory mapping` 是 TSan 啟動失敗，你的 `main` 還沒開始跑。用 `setarch -R`。
2. **「TSan 沒報告，代表程式沒有 race」**：TSan 只能檢查這次執行真的走過的路徑。沒走到的分支，它一無所知。
3. **「結果正確，代表沒有 race」**：上面的 `-O2` 版五次全對，TSan 照樣抓到。
4. **「`-pthread` 讓程式變成執行緒安全」**：它只定義一個巨集加上連結函式庫，不會保護任何變數。
5. **「TSan 可以跟 AddressSanitizer 一起開」**：不行，`-fsanitize=thread` 與 `-fsanitize=address` 互斥，編譯器會直接拒絕。要分成兩次編譯。
6. **「sanitizer 會看到所有存取」**：Ubuntu 的 gcc 在開最佳化時預設啟用 `_FORTIFY_SOURCE`，把 `printf` 換成 `__printf_chk`，sanitizer 沒有攔截它，經由 `printf("%s", …)` 的讀取就可能漏報。我們用「釋放後再印出字串」測試，ASan 預設完全沒報告，加上 `-U_FORTIFY_SOURCE` 才抓到。做 sanitizer 建置時建議一律加這個旗標；[練習 C](./practice-c-bug-hunt.md) 有一題就藏在這裡。

## 進階：再往深一層

**新版 clang 會自己處理 ASLR。** 我們在 `mtlab` 容器裡用同一份 `race_first.c`，各跑 50 次、都不加 `setarch`：

| 編譯器 | `FATAL` 次數 | 成功報告 race |
|---|---|---|
| gcc 13.3（libtsan） | 44 | 2 |
| clang 18.1.3 | 0 | 50 |

clang 18 的 TSan 發現位置不對時，會關掉 ASLR、把自己重新執行一次。gcc 13 的 libtsan 還沒有這個行為。我們的教材統一寫 `setarch -R`，因為它對兩者都有效。

**rr 在 AMD Zen 上會警告。** rr 能錄下一次執行並反覆重播。在這顆 Zen 3 上它錄製與重播我們的小程式都成功，但會印出：

```text
On Zen CPUs, rr will not work reliably unless you disable the hardware SpecLockMap optimization.
```

意思是較複雜的程式可能重播失敗。處理方法到 Ch 22 用到時再說。

## 動手練習

1. 把 `race_first.c` 裡的 `100000` 改成 `10`，用 `-O0` 編譯跑 20 次，看還會不會算錯。再用 TSan 跑一次。哪個方法比較可靠？
2. 故意不加 `setarch -R`，把 `./race_tsan` 跑 20 次，數有幾次 `FATAL`。用上面的算法解釋你的數字。
3. 執行 `lscpu -e`，畫出你自己機器的「core 與 CPU 對應圖」。
4. 在 `mtperf` 裡把計數器表格逐項跑一遍，標出和本章不同的地方。

## 本章重點整理

- 編譯用 `-std=c11 -Wall -Wextra -O2 -g -pthread`；`-pthread` 定義 `_REENTRANT` 並連結函式庫，如此而已。
- TSan 用固定算式把位址對應到 shadow memory，所以程式必須載入到它規劃好的範圍；ASLR 隨機幅度太大時會 `FATAL`，用 `setarch -R` 解決。
- 結果正確不代表沒有 race。TSan 沒報告，也只代表這次執行沒看到。
- 特殊工具放在 `mtlab` 與 `mtperf` 兩個映像；WSL2 上多數核心計數器可用，LLC 與 `perf c2c` 不可用。

## 自我檢核

- [ ] 不看筆記，能向同事解釋 `FATAL: unexpected memory mapping` 是誰造成的、為什麼 `setarch -R` 有效
- [ ] 拿到一份 TSan 報告，能指出是哪個變數、哪兩行、哪兩條執行緒
- [ ] 能說出「16 個 CPU」和「8 個核心」的差別
- [ ] 有人說「我跑了一百次都對，所以沒有 race」，你會怎麼回？
- [ ] 兩個映像都建好，而且 `herd7 -version` 與 `perf stat` 都有輸出

## 延伸閱讀

### 論文

- **[ThreadSanitizer – data race detection in practice](https://research.google/pubs/pub35604/)** — Konstantin Serebryany、Timur Iskhodzhanov，WBIA 2009
  - **核心貢獻**：說明 Google 為什麼要自己做 race 偵測器，以及第一代 TSan 的演算法。
  - **讀哪裡**：先讀 Introduction 了解動機；演算法部分等讀完 Ch 19 再回來。
  - **注意**：這是以 valgrind 為基礎的第一代，現在編譯器內建的是後來重寫的版本，細節不同。

### 官方文件

- **[Clang 文件：ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html)**
  - **讀哪裡**：Usage 與 Limitations 兩節，十分鐘可讀完。
  - **學到什麼**：支援的平台、記憶體與時間的額外開銷，以及「所有程式碼都要用同一個旗標編譯」的理由。不需要前置知識。
- **[gcc 11 的 tsan_platform.h](https://github.com/gcc-mirror/gcc/blob/releases/gcc-11/libsanitizer/tsan/tsan_platform.h)**
  - **讀哪裡**：檔案開頭 x86_64 那段註解，就是本章位址規劃圖的來源。
  - **前提**：看得懂十六進位位址即可，後面的 C++ 樣板可以跳過。

### 問題追蹤

- **[Launchpad Bug #2056762](https://bugs.launchpad.net/ubuntu/+source/linux/+bug/2056762)** — Ubuntu kernel
  - **這篇說什麼**：kernel 更新把 `mmap_rnd_bits` 從 28 調到 32，TSan 因此全面失效的原始回報與討論。
  - **為什麼值得讀**：同一個症狀的完整診斷過程，可以對照本章的計算。

工具齊了，也看過第一個 bug 了。但我們還沒回答最根本的問題：既然並行這麼容易出錯，為什麼還要用它？

→ [Ch 1 為什麼需要並行](./01-why-concurrency.md)
