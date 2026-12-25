# Ch 4 — Race condition

> **目標**：能從組合語言的層次說明 `counter++` 為什麼會算錯，能區分 race condition 與 data race，並且知道為什麼 `volatile` 救不了你。

> **環境**：gcc 11.4.0、clang 14.0.0、WSL2 Ubuntu 22.04、x86-64（8 核 16 緒）。編譯旗標為 `-std=c11 -Wall -Wextra -g -pthread`，最佳化等級會逐一標明，因為它正是本章的主角之一。

## 為什麼需要這個？

[Ch 3](./03-first-pthread.md) 的加總程式讓每條執行緒只寫自己的那一格，所以相安無事。但真實程式總有非共用不可的東西：連線計數、帳戶餘額、快取、任務佇列。

單執行緒時代，工程師習慣一種推理方式：「這行執行完，再執行下一行」。這個習慣在共用資料面前會失效，而且失效的方式很陰險：不當機、不報錯，只是偶爾給你一個錯的數字。

這一章要把「偶爾」拆開來看。看懂之後，Part 1 的鎖才不會變成照抄的咒語。

## 先建立直覺

冰箱上貼著一張紙，寫著家裡的雞蛋數量。規則是：買了一顆蛋，就把數字加一。

兩個室友同時買蛋回家：

```text
 時間   室友 A                   冰箱上的紙        室友 B
  │                                  10
  │    看紙：10                      10
  │                                  10         看紙：10
  │    心算：11                      10
  │                                  10         心算：11
  │    擦掉，寫上 11                 11
  │                                  11         擦掉，寫上 11
  ▼
        實際上有 12 顆，紙上寫 11
```

沒有人算錯。問題在於「看 → 算 → 寫」是三個動作，中間有空隙讓別人插進來。B 寫下的 11，是根據一個已經過期的數字算出來的，A 的那一次更新就這樣被蓋掉。這種錯誤叫 **lost update（更新遺失）**。

這個比喻有一個限制：室友看得到彼此，會說「等等我先寫」。執行緒看不到彼此，除非你明確加上協調機制。

## 看見它：兩條執行緒各加一百萬次

```c
#include <pthread.h>
#include <stdio.h>

#define N 1000000                     /* 每個執行緒加一百萬次 */

static long counter = 0;

static void *worker(void *arg) {
    (void)arg;
    for (int i = 0; i < N; i++)
        counter++;
    return NULL;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, NULL, worker, NULL);
    pthread_create(&b, NULL, worker, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("%ld\n", counter);
    return 0;
}
```

先用 `-O0`（不最佳化）編譯，跑八次：

```text
1583956 991451 1052751 1435693 1730147 2000000 1007212 1894035
```

預期是 2000000。八次裡只對了一次。注意第二個數字 991451：它比**一條**執行緒自己加的次數還少。

跑 200 次的統計（你的數字會不同）：

| 最小 | 第 25 百分位 | 中位數 | 第 75 百分位 | 最大 |
|---|---|---|---|---|
| 744639 | 1093895 | 1643285 | 2000000 | 2000000 |

有超過四分之一的次數是正確的。如果你只測一兩次，很可能就這樣上線了。

## 底層機制：`counter++` 是三個動作

C 語言裡它是一行，CPU 眼中不是。用 `objdump` 看 `worker` 的組合語言：

```bash
gcc -std=c11 -Wall -Wextra -O0 -g -pthread counter.c -o counter_O0
objdump -d --no-show-raw-insn -M intel counter_O0
```

迴圈的核心是這三行：

```text
    11be:	mov    rax,QWORD PTR [rip+0x2e53]        # 4018 <counter>
    11c5:	add    rax,0x1
    11c9:	mov    QWORD PTR [rip+0x2e48],rax        # 4018 <counter>
```

不熟組合語言也沒關係，它就是冰箱故事的三步：

| 指令 | 白話 | 冰箱版 |
|---|---|---|
| `mov rax, [counter]` | 把記憶體裡的 counter 讀進暫存器 rax | 看紙 |
| `add rax, 1` | 在暫存器裡加一 | 心算 |
| `mov [counter], rax` | 把 rax 寫回記憶體 | 寫上新數字 |

**暫存器（register）** 是 CPU 內部的小格子，每條執行緒各有一套自己的。所以兩條執行緒的 `rax` 互不相干，它們共用的只有記憶體裡的 `counter`。

### 交錯表

把兩條執行緒的指令依時間排開，就是**交錯（interleaving）**。這是分析並行 bug 最基本的工具，請親手畫過幾次。

一種正確的交錯：

| 時間 | 執行緒 A | A 的 rax | 執行緒 B | B 的 rax | counter |
|---|---|---|---|---|---|
| 1 | 讀 | 0 | | | 0 |
| 2 | 加 | 1 | | | 0 |
| 3 | 寫 | 1 | | | **1** |
| 4 | | | 讀 | 1 | 1 |
| 5 | | | 加 | 2 | 1 |
| 6 | | | 寫 | 2 | **2** |

一種錯誤的交錯：

| 時間 | 執行緒 A | A 的 rax | 執行緒 B | B 的 rax | counter |
|---|---|---|---|---|---|
| 1 | 讀 | 0 | | | 0 |
| 2 | | | 讀 | 0 | 0 |
| 3 | 加 | 1 | | | 0 |
| 4 | 寫 | 1 | | | **1** |
| 5 | | | 加 | 1 | 1 |
| 6 | | | 寫 | 1 | **1** |

加了兩次，結果是 1。每條各 3 個動作，交錯的總數是 C(6,3) = 20 種。其中只有 2 種是對的：A 三步全做完才輪到 B，或反過來。其餘 18 種裡，後來的人都在先來的人寫回之前就讀了。

那為什麼實測沒有錯九成？因為 20 種交錯的機率並不平均。執行緒常常不是真的逐指令交錯，而是一條先跑了一大段，另一條才開始。

### 把空隙撐大，就能穩定重現

既然問題出在讀和寫之間的空隙，我們故意在那裡睡 1 毫秒：

```c
#define _GNU_SOURCE          /* 為了 usleep 的宣告 */
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static long counter = 0;

static void *worker(void *arg) {
    (void)arg;
    for (int i = 0; i < 5; i++) {
        long tmp = counter;           /* 1. 讀 */
        usleep(1000);                 /*    故意在中間停 1 ms */
        counter = tmp + 1;            /* 2+3. 加一、寫回 */
    }
    return NULL;
}

int main(void) {
    pthread_t a, b;
    pthread_create(&a, NULL, worker, NULL);
    pthread_create(&b, NULL, worker, NULL);
    pthread_join(a, NULL);
    pthread_join(b, NULL);
    printf("%ld（預期 10）\n", counter);
    return 0;
}
```

```text
5（預期 10）
5（預期 10）
6（預期 10）
6（預期 10）
5（預期 10）
```

只加 5 次也幾乎次次出錯。「把可疑的空隙撐大」是實用的除錯技巧，[Ch 22](./22-stress-reproduce.md) 會系統化地使用它。

這也解釋了為什麼加 `printf` 常讓 bug 消失或出現：它改變了空隙的位置與長度。

## 編譯器最佳化造成的怪現象

同一份 `counter.c`，換三種最佳化等級，各跑八次：

| 等級 | 結果 |
|---|---|
| `-O0` | 1583956、991451、1052751、1435693、1730147、2000000、1007212、1894035 |
| `-O1` | 1000000 × 8 次 |
| `-O2` | 2000000 × 8 次 |

`-O1` 每次都剛好**少一半**，`-O2` 每次都對。原始碼一個字都沒改。答案在組合語言裡。

**`-O1`**：編譯器發現迴圈一直讀寫同一個變數很浪費，改成先讀進暫存器，在暫存器裡加完，最後才寫回一次：

```text
    11ad:	mov    rdx,QWORD PTR [rip+0x2e64]        # 開頭讀一次 counter
    11b4:	lea    rax,[rdx+0x1]
    11b8:	add    rdx,0xf4241
    11bf:	mov    rcx,rax                           # ┐
    11c2:	add    rax,0x1                           # │ 迴圈：只動暫存器
    11c6:	cmp    rax,rdx                           # │
    11c9:	jne    11bf <worker+0x16>                # ┘
    11cb:	mov    QWORD PTR [rip+0x2e46],rcx        # 結尾寫回一次
```

讀與寫之間的空隙，從一兩個指令變成整個迴圈。兩條執行緒開頭都讀到 0，結尾都寫回 1000000。

**`-O2`**：編譯器更進一步，發現整個迴圈等於加一個常數：

```text
    1254:	add    QWORD PTR [rip+0x2db9],0xf4240        # 0xf4240 = 1000000
```

一百萬次迴圈變成一條指令。空隙小到兩條執行緒幾乎不可能撞上，所以看起來正確。Ch 0 的 `-O2` 五次全對，就是這個原因。**它依然是錯的程式**，TSan 對它照樣報告 data race。

### 更嚇人的例子：永遠停不下來

一條執行緒等旗標，main 在 0.1 秒後舉旗：

```c
#define _GNU_SOURCE          /* 為了 usleep 的宣告 */
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

static int done = 0;

static void *waiter(void *arg) {
    (void)arg;
    while (!done)
        ;                             /* 等 main 舉旗 */
    printf("看到旗標了\n");
    return NULL;
}

int main(void) {
    pthread_t t;
    pthread_create(&t, NULL, waiter, NULL);
    usleep(100 * 1000);
    done = 1;
    printf("main 舉旗\n");
    fflush(stdout);
    pthread_join(t, NULL);
    return 0;
}
```

因為它可能卡死，用 `timeout` 限制 3 秒（被砍掉時結束碼是 124）：

```bash
gcc -std=c11 -Wall -Wextra -O0 -g -pthread flag.c -o flag_O0 && timeout 3 ./flag_O0; echo "結束碼 $?"
gcc -std=c11 -Wall -Wextra -O2 -g -pthread flag.c -o flag_O2 && timeout 3 ./flag_O2; echo "結束碼 $?"
```

```text
main 舉旗
看到旗標了
結束碼 0
main 舉旗
結束碼 124
```

`-O2` 版本永遠不會結束。看它的組合語言：

```text
    1284:	mov    eax,DWORD PTR [rip+0x2d92]        # 401c <done>   只讀一次
    128a:	test   eax,eax
    128c:	jne    1290 <waiter+0x10>
    128e:	jmp    128e <waiter+0xe>                 # 跳到自己，無窮迴圈
```

編譯器的推理是：迴圈裡沒有人改 `done`，那讀一次就夠了；讀到 0，就永遠是 0。它把 `while (!done);` 變成了 `if (!done) for (;;);`。

這不是編譯器的 bug。C 標準允許編譯器**假設程式沒有 data race**，在這個假設下，「沒有協調就被別人改掉」不可能發生。你違反了約定，它沒有義務照顧你。

## Race condition 與 data race

這兩個詞常被混用，但它們是不同的東西，面試也愛問。

**Data race（資料競爭）** 是 C/C++ 標準定義的術語。同時滿足以下條件就是：

1. 兩條執行緒存取**同一個記憶體位置**，至少一方是**寫**。
2. 至少一方不是 atomic 操作（atomic 是「不可分割」的特殊存取，下面會用到）。
3. 兩次存取之間沒有先後保證（標準的用語是沒有 happens-before 關係，例如 join 就能建立這種關係）。

後果是**整個程式**的行為未定義，不是「讀到舊值或新值」而已。上面的無窮迴圈就是例子。

**Race condition（競爭條件）** 是邏輯層次的說法：結果正不正確，取決於誰先誰後。它不看記憶體存取，只看你的需求有沒有被滿足。

### 沒有 data race，但有 race condition

提款程式。每次讀寫都用 `atomic`，所以完全沒有 data race：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

static atomic_long balance = 100;     /* 每次讀、每次扣款各自都是原子的 */
static atomic_int paid = 0;

static void *withdraw(void *arg) {
    (void)arg;
    if (balance >= 100) {             /* 檢查 */
        balance -= 100;               /* 動作：檢查的結論可能已經過期 */
        paid++;
    }
    return NULL;
}

int main(void) {
    int overdrawn = 0;
    for (int round = 0; round < 20000; round++) {
        balance = 100;
        paid = 0;
        pthread_t a, b;
        pthread_create(&a, NULL, withdraw, NULL);
        pthread_create(&b, NULL, withdraw, NULL);
        pthread_join(a, NULL);
        pthread_join(b, NULL);
        if (paid == 2) overdrawn++;
    }
    printf("20000 回合裡，%d 回合領了兩次錢\n", overdrawn);
    return 0;
}
```

執行三次：

```text
20000 回合裡，3 回合領了兩次錢
20000 回合裡，33 回合領了兩次錢
20000 回合裡，4 回合領了兩次錢
```

你的次數會不同，機器閒的時候甚至可能是 0，多跑幾次就會出現。帳戶只有 100 元，卻有人領走 200 元。機率不到千分之二，在每天百萬筆交易的系統上就是每天都發生。

用 TSan 跑，它抓到 25 回合領了兩次錢，但**沒有任何警告**：

```text
20000 回合裡，25 回合領了兩次錢
```

TSan 沒有失職。它找的是 data race，這裡確實沒有。「檢查完到扣款之間，餘額不能變」是**你的**規則，工具不知道。

這個形狀叫 **check-then-act**：先檢查、再根據結論行動，但行動時結論已經過期。檔案系統的 TOCTOU 漏洞是同一件事，見 [Ch 43](./43-concurrency-vulnerabilities.md)。

### 四種組合

| | 有 race condition | 沒有 race condition |
|---|---|---|
| **有 data race** | `counter++` 沒保護 | 只用來顯示進度的 `long progress`，差一點也沒人在意 |
| **沒有 data race** | 上面的提款程式 | 正確的程式 |

右上角很誘人，常被稱為「良性的（benign）data race」。但前面的無窮迴圈已經示範過：只要有 data race，編譯器就不欠你任何承諾。今天良性，換個編譯器版本就未必。進度顯示這種需求，請用 atomic。

## 為什麼 `volatile` 不是解法

網路上很多舊文章會說「共用變數加 `volatile` 就好」。`volatile` 的意思是：告訴編譯器「每次讀寫都要真的碰記憶體，不要省略」。

把 `counter` 改成 `static volatile long counter`，用 `gcc -O2` 編譯跑八次：

```text
850207 570010 930765 1458371 1111950 1245751 1026711 790875
```

比沒加時（`-O2` 全對）看起來更糟。因為 `volatile` 逼編譯器老實地做一百萬次「讀、加、寫」，空隙全部回來了：

```text
    1260:	mov    rax,QWORD PTR [rip+0x2db1]        # 讀
    1267:	add    rax,0x1                           # 加
    126b:	mov    QWORD PTR [rip+0x2da6],rax        # 寫
```

### 那如果編成一條指令呢？

有趣的是，clang 14 對同一份 `volatile` 程式會產生單一指令：

```text
    11d0:	add    QWORD PTR [rip+0x2e70],0x1        # 直接對記憶體加一
```

一條指令總該不可分割了吧？跑八次：

```text
2000000 1741551 1738955 1609938 1691254 1612872 1852341 2000000
```

還是錯。一條指令在 CPU 內部仍然是讀、加、寫三個動作，**另一個核心**可以在中間插進來。

做個對照實驗：用 `taskset -c 2` 把整支程式限制在一顆 CPU 上（`taskset` 會在 [Ch 5](./05-scheduling-context-switch.md) 介紹），並把次數加到每條一億次，讓它們有機會切換。預期是 200000000：

| 版本 | 限制在一顆 CPU，跑 5 次 |
|---|---|
| gcc `-O0`，三條指令 | 178343380、175580520、161655182、178675937、174576404 |
| clang `volatile`，一條指令 | 200000000 × 5 次 |

這張表把兩種「插隊」分開了：

```text
一顆 CPU：兩條執行緒輪流用，OS 只會在「指令與指令之間」切換
          三條指令 → 會被切在中間 → 錯
          一條指令 → 切不進去     → 對

多顆 CPU：兩條執行緒真的同時跑，指令內部的讀與寫也會交錯
          三條指令 → 錯
          一條指令 → 還是錯
```

順帶一提：單核心**不能**保證沒有 race，只有一條指令那種特例能倖免。另外，如果每條只加一百萬次，限制在一顆 CPU 上時兩個版本我們跑 20 次全對，因為一條跑完了都還沒輪到切換。又一個「測了沒事」的假象。

### volatile 到底缺什麼

| 你需要的保證 | `volatile` | `atomic`（預設用法） |
|---|---|---|
| 編譯器不省略讀寫 | 有 | 實務上有 |
| 讀-改-寫不可分割 | **沒有** | 有 |
| 限制與其他變數讀寫的先後順序（跨核心可見） | **沒有** | 有 |
| 在 C 標準裡能避免 data race | **沒有** | 有 |

前面的 `flag.c` 加上 `volatile` 後確實會停，我們試過。但 TSan 仍然報告 data race。它在這個編譯器與 x86 上「剛好能動」，標準沒有給你承諾。`volatile` 的正當用途是記憶體映射的硬體暫存器之類的場合，不是執行緒同步。

（Java 的 `volatile` 是另一回事，它有同步語意。別把兩邊的經驗互相套用。）

## 正確的方向：預告

把 `counter` 的型別換成 `atomic_long`（要 `#include <stdatomic.h>`），其他不動，跑五次：

```text
2000000 2000000 2000000 2000000 2000000
```

組合語言多了一個 `lock` 前綴：

```text
    1260:	lock add QWORD PTR [rip+0x2daf],0x1        # 4018 <counter>
```

`lock` 要求 CPU 讓這次「讀、加、寫」對其他核心而言不可分割。TSan 也不再報告。

## 對比與取捨

| 做法 | 能解決 `counter++` | 能解決提款 | 在哪裡學 |
|---|---|---|---|
| `volatile` | 否 | 否 | 本章，忘掉它 |
| 各自一份，最後合併 | 能 | 不適用 | [Ch 3](./03-first-pthread.md) 的加總 |
| `atomic` | 能 | 單獨用不行，要改寫演算法 | [Ch 26](./26-atomics-cas.md) |
| mutex（鎖） | 能 | 能 | [Ch 6](./06-mutex.md) |

優先順序是由上往下數第二列開始：**能不共用就不共用**，那是最快也最不會錯的。非共用不可時，先用 mutex。atomic 留到你能說清楚理由時再用。

## 踩雷集錦

1. **「一行 C 就是一個動作」**：`counter++` 至少是讀、加、寫三步。`x = y`、`flag = true` 也不保證不可分割。
2. **「編成一條指令就安全」**：在多核心上，沒有 `lock` 的單一指令依然會遺失更新，上面有實測。
3. **「加 `volatile` 就好」**：它只約束編譯器不省略存取，不提供不可分割，也不建立先後順序。
4. **「全部換成 atomic 就沒有 race」**：你只會消滅 data race。check-then-act 這種邏輯錯誤還在，而且 TSan 從此不再提醒你。
5. **「讀不會怎樣，只有寫要保護」**：一方讀、一方寫就構成 data race。`while (!done)` 只是讀，照樣變成無窮迴圈。

## 進階：再往深一層

**經典面試題：兩條執行緒各加 N 次，結果最小可能是多少？**

直覺會答 N。實測的 991451 已經推翻它了。正確答案是 **2**（N ≥ 2，並假設每次加一都是完整的讀、加、寫，且照順序交錯）：

| 步驟 | 執行緒 A | 執行緒 B | counter |
|---|---|---|---|
| 1 | 讀到 0，停住 | | 0 |
| 2 | | 做完 N-1 次 | N-1 |
| 3 | 寫回 0+1 | | **1** |
| 4 | | 開始最後一次：讀到 1，停住 | 1 |
| 5 | 做完剩下的 N-1 次 | | N |
| 6 | | 寫回 1+1 | **2** |

關鍵在於：一個「停住很久才寫回」的人，可以抹掉別人任意多次的更新。實測最小值遠大於 2，是因為這種交錯極不可能自然發生。但**正確性要看最壞情況，不是看機率**。

嚴格來說，這支程式有 data race，標準連「結果至少是 2」都不保證。這題討論的是硬體層次的模型。

**一個更根本的問題：Pthreads 能只靠函式庫實作嗎？** 早期的 C 標準完全沒提到執行緒，編譯器不知道別的執行緒存在，可能做出單執行緒下合法、多執行緒下致命的最佳化。Hans Boehm 在 2005 年的論文指出，沒有語言層級的約定，函式庫再怎麼小心也補不起來。這推動了 C11 與 C++11 加入 memory model，也就是 [Ch 27](./27-memory-model.md) 的主題。

## 動手練習

1. 畫出兩條執行緒各做**兩次** `counter++` 時，讓結果等於 2 的交錯表。再試著找出結果等於 3 的。
2. 把 `N` 依序改成 100、10000、1000000，用 `-O0` 各跑 50 次，統計出錯的比例。解釋趨勢。
3. 寫一支程式：一條執行緒反覆把 `struct { long a, b; }` 的兩個欄位設成相同的值，另一條反覆檢查 `a == b`（先用 `volatile`，讓編譯器不要省略存取）。我們跑一次，500 多萬次讀取裡有 200 多萬次看到不相等。說明為什麼把兩個欄位各自改成 atomic 也沒有用。
4. 對提款程式，寫下你認為「不可分割的範圍」應該從哪一行到哪一行。帶著答案去讀 Ch 6。

## 本章重點整理

- `counter++` 是讀、加、寫三步，中間被插隊就會遺失更新。
- 編譯器假設程式沒有 data race，因此可以把讀寫移出迴圈、合併，甚至造出無窮迴圈。
- Data race 是標準定義的未定義行為；race condition 是邏輯錯誤。兩者可以各自單獨存在。
- `volatile` 不提供不可分割與先後順序，不能用來做執行緒同步。

## 自我檢核

- [ ] 不看筆記，畫出一張讓 `counter++` 算錯的交錯表
- [ ] 面試官問「race condition 和 data race 差在哪」，能各舉一個只有其中一種的例子
- [ ] 同事說「我測了一萬次都對」，能用 `-O2` 的例子說明為什麼這不算證明
- [ ] 能解釋為什麼 `volatile` 版在多核心上會錯，單一指令的版本在單核心上卻不會
- [ ] 回想你寫過的程式，有沒有哪裡是 check-then-act？

## 延伸閱讀

### 論文

- **[Threads Cannot be Implemented as a Library](https://doi.org/10.1145/1065010.1065042)** — Hans-J. Boehm，PLDI 2005
  - **核心貢獻**：用幾個短例子說明，語言不定義執行緒語意時，編譯器的正確最佳化會破壞多執行緒程式。
  - **讀哪裡**：第 4 節「Correctness issues」，尤其 4.3「Register promotion」，正是本章 `-O1` 把變數搬進暫存器的現象。
  - **前提**：讀過本章即可看懂例子。
- **[How to Miscompile Programs with "Benign" Data Races](https://www.usenix.org/conference/hotpar-11/how-miscompile-programs-benign-data-races)** — Hans-J. Boehm，HotPar 2011
  - **核心貢獻**：逐一拆解大家以為無害的 data race，示範編譯器怎麼把它們弄壞。
  - **和本章的關聯**：直接回應「四種組合」表格右上角那一格。

### 部落格

- **[Race Condition vs. Data Race](https://blog.regehr.org/archives/490)** — John Regehr（2011）
  - **這篇說什麼**：用四個版本的轉帳函式，走過本章那張 2×2 表格的每一格。
  - **讀哪裡**：整篇，不長。作者是編譯器測試領域的研究者。

### 官方文件

- **[Why the "volatile" type class should not be used](https://docs.kernel.org/process/volatile-considered-harmful.html)** — Linux kernel 文件
  - **讀哪裡**：整篇。它說明 kernel 開發者為什麼幾乎一律拒絕 `volatile`，以及少數的正當例外。
- **[C memory model](https://en.cppreference.com/w/c/language/memory_model)** — cppreference
  - **讀哪裡**：「Threads and data races」一節，是 data race 定義的整理，標準原文在 C11 §5.1.2.4。
  - **注意**：其中的 happens-before 要到 Ch 27 才會正式定義，現在看懂前兩句就好。

我們一直在說「執行緒被切在中間」「一條先跑了一大段」。到底是誰在決定切換？什麼時候切？切一次要付多少代價？

→ [Ch 5 排程與 context switch](./05-scheduling-context-switch.md)
