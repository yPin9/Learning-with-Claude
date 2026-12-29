# Ch 12 — 用 invariant 思考

> **目標**：能替共享資料寫出不變量，用「拿鎖時成立、放鎖前恢復」來論證一段並行程式正確，並看出「每一行都有鎖卻仍然錯」的程式錯在哪裡。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。

## 為什麼需要這個？

到目前為止，我們找 bug 的方式是畫交錯圖：T1 做到這裡、T2 插進來……。這很適合**說明**一個已知的 bug，卻不適合**證明**沒有 bug。

兩個 thread 各執行 10 個步驟，可能的交錯有 C(20,10) = 184756 種。三個 thread 各 10 步，超過 5 兆種。人腦和測試都列舉不完。

另一條路是不看交錯，改看**狀態**：找出一句話，不管怎麼交錯都成立。這句話叫 **invariant**（不變量）。只要每一小段程式都不會破壞它，它就永遠成立，交錯有幾兆種都一樣。

這個方法由 Floyd 與 Hoare 在 1960 年代末用於循序程式，1970 年代推廣到並行程式。Hoare 設計 monitor 時，附帶的就是一套以不變量為核心的證明規則。換句話說，**鎖從一開始就是設計來維護不變量的**。

## 先建立直覺

把臨界區想成一間手術室：

```text
  門關著、沒人在裡面時：病人狀態穩定          ← 不變量成立
  進去、關門
      中途：胸腔是打開的                      ← 不變量暫時不成立，但外面看不到
  縫合完畢
  開門、出來：病人狀態必須又是穩定的          ← 不變量恢復
```

外面的人只會在門打開時看到病人，所以永遠看到穩定的狀態。鎖的意義不是「保護這一行」，而是**把不穩定的中間狀態藏起來**。

於是問「哪裡要加鎖？」就變成兩個更好回答的問題：

1. 這份資料的不變量是什麼？
2. 從哪一行開始它被破壞，到哪一行才恢復？那整段都要在同一次持鎖裡。

## 詞彙

| 名詞 | 意思 | 例子 |
|---|---|---|
| Invariant（不變量） | 只要沒有人持鎖就一定成立 | `a + b == TOTAL` |
| Precondition（前置條件） | 呼叫者要負責保證的事 | `check(q)`：呼叫時持有 `q->m` |
| Postcondition（後置條件） | 函式返回時保證的事 | `pop()` 返回的值是最早放入的那個 |

注意三者各由誰負責。前置條件是**呼叫者**的責任，後置條件是**函式**的責任，不變量是**每一個拿鎖的人**共同的責任。

## 每一步都有鎖，錢還是消失了

兩個帳戶，總額應該永遠是 2000。`add()` 有好好上鎖，沒有任何未保護的存取：

```c
// i1_transfer.c：每次存取都有鎖，錢還是會「暫時消失」
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>

#define TOTAL 2000                  // 不變量：a + b == TOTAL

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static long a = 1000, b = 1000;     // 都被 m 保護
static atomic_int stop;

static void add(long *acct, long d) {
    pthread_mutex_lock(&m);
    *acct += d;
    pthread_mutex_unlock(&m);
}

static void transfer(long *from, long *to, long amt) {
#ifdef FIXED
    pthread_mutex_lock(&m);         // 前提：不變量成立
    *from -= amt;                   //   這裡不變量暫時不成立，但沒人看得到
    *to += amt;
    pthread_mutex_unlock(&m);       // 放鎖前：不變量恢復
#else
    add(from, -amt);                // 每一步都有鎖……
    add(to, amt);                   // ……但兩步之間，錢不在任何帳戶裡
#endif
}

static void *mover(void *arg) {
    while (!stop) { transfer(&a, &b, 7); transfer(&b, &a, 7); }
    return arg;
}

int main(void) {
    pthread_t t[2];
    int bad = 0;
    long worst = 0;
    for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, mover, NULL);
    for (int i = 0; i < 100000; i++) {          // 稽核員：隨時來查總額
        pthread_mutex_lock(&m);
        long sum = a + b;
        pthread_mutex_unlock(&m);
        if (sum != TOTAL) { bad++; if (TOTAL - sum > worst) worst = TOTAL - sum; }
    }
    stop = 1;
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    printf("audits with wrong total: %d / 100000, worst shortfall: %ld\n", bad, worst);
    printf("final a+b = %ld\n", a + b);
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread i1_transfer.c -o i1_bad && ./i1_bad
audits with wrong total: 5685 / 100000, worst shortfall: 7
final a+b = 2000
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DFIXED i1_transfer.c -o i1_ok && ./i1_ok
audits with wrong total: 0 / 100000, worst shortfall: 0
final a+b = 2000
```

稽核員有 5% 以上的機會看到錢不見了。更麻煩的是**最後的總額是對的**，只檢查最終結果的測試會通過。

用 TSan 跑錯的版本：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=thread i1_transfer.c -o i1_tsan
$ setarch -R ./i1_tsan
audits with wrong total: 39808 / 100000, worst shortfall: 14
final a+b = 2000
```

**沒有任何警告**，而它是對的：每次存取都有同一把鎖，沒有 data race。這是 race condition 而不是 data race（[Ch 4](./04-race-condition.md) 的區分）。工具不知道你的不變量是 `a + b == TOTAL`，只有你知道。

用不變量看，錯誤一眼可見：

```text
        lock                                lock
        a -= 7                              b += 7
        unlock  ← 放鎖時 a+b == 1993        unlock
                  不變量沒有恢復就開門了
```

`add()` 作為單獨的函式沒有錯，錯在把兩次 `add()` 組合起來。**由正確的小操作組合出的大操作，不會自動正確。** 介面設計如何避免這個陷阱，見 [Ch 18](./18-thread-safe-interfaces.md)。

## 前置條件會過期

第二種典型錯誤：檢查時成立，使用時已經不成立。餘額 100，兩個人同時各領 100：

```c
static long get(void) {
    pthread_mutex_lock(&m);
    long v = balance;
    pthread_mutex_unlock(&m);
    return v;
}

static void sub(long amt) {         // 前置條件：balance >= amt（但沒有人檢查）
    pthread_mutex_lock(&m);
    balance -= amt;
    pthread_mutex_unlock(&m);
}

static void *withdraw(void *arg) {
    pthread_barrier_wait(&start);
#ifdef FIXED
    pthread_mutex_lock(&m);
    if (balance >= 100) balance -= 100;     // 檢查與動作在同一個臨界區
    pthread_mutex_unlock(&m);
    (void)get; (void)sub;
#else
    if (get() >= 100)                       // 鎖一放開，這個答案就可能過期
        sub(100);
#endif
    return arg;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread i2_withdraw.c -o i2_bad && ./i2_bad
overdrawn: 1 / 5000 rounds
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DFIXED i2_withdraw.c -o i2_ok && ./i2_ok
overdrawn: 0 / 5000 rounds
```

5000 回合只出現 1 次。在 TSan 下時序改變，同一支程式出現了 423 次，但 TSan 一樣沒有警告。這種發生率的 bug，很可能通過所有測試後才在上線時出現。

`sub()` 的前置條件是 `balance >= amt`。呼叫者檢查過了，但 `get()` 返回時已經放鎖，從那一刻起，手上的數字就只是**歷史紀錄**。

> **規則**：在持鎖期間得到的事實，只在**同一次**持鎖期間有效。放鎖再拿鎖之後，能假設的只剩不變量。

這條規則同時解釋了 [Ch 7](./07-condition-variable.md) 為什麼要用 `while`：`pthread_cond_wait` 內部會放鎖，所以醒來時，先前檢查的結果全部作廢。

## 底層機制：論證是怎麼運作的

要證明不變量 I 永遠成立，用的是數學歸納法，要檢查兩件事：

1. **起點**：初始化完成、其他 thread 還沒開始時，I 成立。
2. **每一步**：對每個臨界區，假設進去時 I 成立，推出離開時 I 也成立。

互斥保證臨界區一個接一個執行，不會重疊。所以整個執行過程就是：

```text
初始化 ── I ──[臨界區]── I ──[臨界區]── I ──[臨界區]── I ── ...
              T2          T1          T1
```

不管是哪個 thread、什麼順序，每個接點上 I 都成立。要檢查的東西從「交錯的數量」變成「臨界區的數量」，前者爆炸，後者就是程式碼的長度。

這個論證有兩個前提，漏掉就不成立：

- **所有**碰到這份資料的程式都拿同一把鎖。有一處忘了，歸納的鏈就斷了。
- `pthread_cond_wait` 要當成**兩個**臨界區：它先放鎖再拿鎖。所以呼叫 `wait` 之前 I 必須成立，返回之後只能假設 I。

## 完整示範：把不變量寫成程式

以 bounded buffer 為例。先用文字寫下不變量：

- **I1**：`0 <= count <= CAP`
- **I2**：`(head + count) % CAP == tail`（三個變數互相一致）
- **I3**：累計放入數 − 累計取出數 == `count`

`pushed` 與 `popped` 對功能沒有用處，只為了表達 I3 而存在。這種變數叫 **ghost variable**（幽靈變數）。

```c
typedef struct {
    pthread_mutex_t m;
    pthread_cond_t  not_full, not_empty;
    int  buf[CAP];
    int  head, tail, count;             // 都被 m 保護
    long pushed, popped;                // 只為了論證而存在（ghost variable）
} queue_t;

// 呼叫前提：持有 q->m
static void check(const queue_t *q) {
    assert(0 <= q->count && q->count <= CAP);               // I1
    assert((q->head + q->count) % CAP == q->tail);          // I2
    assert(q->pushed - q->popped == q->count);              // I3
}

static void push(int v) {
    pthread_mutex_lock(&q.m);
    check(&q);
    while (q.count == CAP) {
        check(&q);                                          // wait 會放鎖，所以先要恢復不變量
        pthread_cond_wait(&q.not_full, &q.m);
        check(&q);                                          // 醒來時只能假設不變量，不能假設條件
    }
#ifdef BROKEN
    q.count++;                                              // 「先佔位」
    pthread_mutex_unlock(&q.m);                             // 「寫資料不用抱著鎖，比較快」
    q.buf[q.tail] = v;
    pthread_mutex_lock(&q.m);
    q.tail = (q.tail + 1) % CAP;
    q.pushed++;
#else
    q.buf[q.tail] = v;
    q.tail = (q.tail + 1) % CAP;
    q.count++;
    q.pushed++;
#endif
    check(&q);
    pthread_cond_signal(&q.not_empty);
    pthread_mutex_unlock(&q.m);
}

static int pop(void) {
    pthread_mutex_lock(&q.m);
    check(&q);
    while (q.count == 0) pthread_cond_wait(&q.not_empty, &q.m);
    int v = q.buf[q.head];
    q.head = (q.head + 1) % CAP;
    q.count--;
    q.popped++;
    check(&q);
    pthread_cond_signal(&q.not_full);
    pthread_mutex_unlock(&q.m);
    return v;
}
```

逐段論證正確版的 `push`：

| 位置 | 已知的事 | 理由 |
|---|---|---|
| `lock` 之後 | I | 沒有人持鎖時 I 成立 |
| `while` 結束後 | I 且 `count < CAP` | I 給出 `count <= CAP`，迴圈結束表示不等於 `CAP` |
| `buf[tail] = v` | 寫入的是空格 | 由 I2 與 `count < CAP`，`tail` 不在有資料的範圍內 |
| `tail`、`count` 更新後 | I1、I2 恢復 | 兩者同時加 1，I2 等式兩邊一起前進；`count` 仍不超過 `CAP` |
| `pushed++` 後 | I3 恢復 | 兩邊各加 1 |
| `unlock` | I | 可以開門了 |

不用想像任何交錯，也不必管有幾個生產者。

正確版在 3 對 3、各 50000 個項目下通過：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread i3_queue.c -o i3_ok && ./i3_ok
sum = 3750075000 (expected 3750075000)
```

### 看起來對的「優化」

`BROKEN` 的想法很常見：先佔好位置，複製資料時不要抱著鎖，縮短臨界區。結果：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DBROKEN i3_queue.c -o i3_bad && ./i3_bad
i3_bad: i3_queue.c:26: check: Assertion `(q->head + q->count) % CAP == q->tail' failed.
```

`count` 已經加了，`tail` 還沒動，I2 不成立，卻在這時放鎖。下一個進來的人在門口就被 `check` 攔下。實際的傷害是：消費者看到 `count > 0`，領走一格**還沒寫入**的資料；另一個生產者則會寫到同一個 `tail`。

把 assert 關掉再跑（`-DNDEBUG`），三次都是同樣的結果：

```text
$ timeout 5 ./i3_nd; echo "exit=$?"
exit=124
```

一個卡死的程式，沒有任何線索。有 assert 時，則直接說出是哪一條不變量、在哪一行被發現。**不變量檢查把「很久以後的奇怪症狀」變成「出錯當下的明確訊息」。**

這個優化的方向不是不可能，但需要替每一格加上「已預留、尚未寫好」的狀態，也就是**換一個較弱的不變量**，並讓所有人遵守。[練習 E](./practice-e-mpmc-queue.md) 的 MPMC queue 就是這條路。

## 該把哪些不變量寫下來？

| 類型 | 例子 |
|---|---|
| 範圍 | `0 <= count <= CAP`、`refcount >= 1` |
| 多個欄位一致 | `count` 等於串列的節點數；兩份索引指向同一批物件 |
| 守恆 | 帳戶總額不變；放入 − 取出 == 現存 |
| 單向 | `closed` 一旦為真就不會變回假；序號只增不減 |
| 歸屬 | 「在 free list 裡的物件，沒有其他人持有指標」 |

單向的不變量特別好用：它不會過期。放鎖之後仍然可以相信「已經關閉」，因為沒有人能把它改回去。[Ch 10](./10-barrier-once-tls.md) 的 `gen` 也屬於這一種。

寫在程式碼裡的格式建議是：每個欄位註明由哪把鎖保護，結構上方列出不變量。

```c
// 不變量（沒有人持有 m 時成立）：
//   total == accounts[0..n-1].balance 的總和
struct bank {
    pthread_mutex_t m;
    long  total;          // 被 m 保護
    int   n;              // 初始化後不變，讀取不需鎖
    struct account *accounts;   // 內容被 m 保護
};
```

## 對比與取捨

| 方法 | 能發現什麼 | 不能發現什麼 |
|---|---|---|
| 壓力測試（[Ch 22](./22-stress-reproduce.md)） | 有碰巧發生且會造成可見症狀的錯誤 | 發生率低的、最後結果恰好正確的 |
| TSan（[Ch 19](./19-thread-sanitizer.md)） | 執行到的 data race | 沒有 data race 的邏輯錯誤，例如本章前兩例 |
| 不變量論證 | 所有交錯下的 safety | 不變量本身列漏或列錯；deadlock 等 liveness 問題 |
| 不變量 + `assert` | 把論證的錯誤提早暴露 | 沒跑到的路徑 |
| Model checking（[Ch 23](./23-model-checking.md)） | 小規模下的所有交錯 | 狀態太多時跑不完 |

它們互補：用論證設計，用 assert 與工具檢查論證有沒有漏洞。

## 踩雷集錦

1. **「每個變數的存取都有鎖，所以是 thread-safe」**：第一個例子完全符合，還是錯。要看的是不變量在放鎖時有沒有恢復。
2. **「用兩把鎖分別保護 `a` 和 `b`，並行度更高」**：不變量同時牽涉兩者，就必須同時持有兩把鎖才能讀或寫。鎖的劃分應該跟著不變量走。
3. **「只有寫的人需要上鎖，讀一下沒關係」**：稽核員就是讀的人。讀取多個變數也需要一致的快照。
4. **「提早 return 的路徑不重要」**：錯誤處理路徑最容易在不變量尚未恢復時就放鎖離開。
5. **「在 `assert` 裡做必要的工作」**：`-DNDEBUG` 會把整個 assert 移除，連同裡面的副作用。
6. **「最後結果正確就代表過程正確」**：`final a+b` 從頭到尾都是 2000。

## 進階：再往深一層

**不變量不是越強越好。** 太強會難以維持，迫使臨界區變大；太弱則推不出你要的結論。例如只有 I1 時，無法證明 `push` 寫的是空格，必須加上 I2。寫不出證明時，通常代表要調整不變量，而這個過程本身就會逼你發現設計問題。

**lock-free 也用同一招。** 沒有鎖就沒有「門」，不變量必須在**每一次原子操作之後**都成立，因為別人隨時看得到。這就是 lock-free 困難的根源，[Ch 35](./35-progress-linearizability.md) 會用 linearizability 把它說清楚。

**liveness 要另外證明。** 不變量只說「壞事不發生」。要證明「終會前進」，用的是上鎖順序（[Ch 11](./11-deadlock-liveness.md)）或「某個量每次都會減少」這類論證。

**資安角度。** 許多 race 漏洞就是「前置條件過期」：檢查權限後，在使用之前狀態被換掉（TOCTOU，time-of-check to time-of-use）。[Ch 43](./43-concurrency-vulnerabilities.md) 會回到這個主題。

## 動手練習

1. 替一個雙向鏈結串列（含 `head`、`tail`、`count`）寫下至少四條不變量，包含空串列的情況，並寫成 `check()`。
2. 在 `i3_queue.c` 的 `pop` 裡，把 `q.count--` 移到 `unlock` 之後。先指出它違反哪一條，再執行看 assert 是否抓到同一條。
3. 替 `i1_transfer.c` 加上「單筆手續費 1 元進入 `fee` 帳戶」。新的不變量是什麼？哪些行必須在同一次持鎖裡？

## 本章重點整理

- 不變量是沒有人持鎖時必定成立的事實；鎖的工作是藏住它暫時不成立的期間。
- 用歸納法論證：起點成立，且每個臨界區都會恢復它，就不必列舉交錯。
- 放鎖之後，先前檢查到的事實全部作廢，只剩不變量可信。
- 沒有 data race 不代表正確；TSan 不知道你的不變量。
- 把不變量寫成 `check()`，讓錯誤在發生的當下就現形。

## 自我檢核

- [ ] 不看筆記，用不變量解釋為什麼 `cond_wait` 外面必須是 `while`
- [ ] 同事說「這段每個存取都上鎖了，TSan 也乾淨」，你會接著問哪個問題？
- [ ] 能說明歸納論證依賴的兩個前提，並各舉一個被破壞的例子
- [ ] 挑一個你寫過的共享結構，寫出它的不變量。有沒有哪條路徑會在恢復之前放鎖？

## 延伸閱讀

### 論文

- **[Proving the Correctness of Multiprocess Programs](https://lamport.azurewebsites.net/pubs/proving.pdf)** — Leslie Lamport，IEEE TSE SE-3(2)（1977）
  - **核心貢獻**：把並行程式的性質分成 safety 與 liveness，並給出以斷言證明的方法
  - **讀哪裡**：引言與第一個例子；完整證明需要一點邏輯符號的耐心
  - **和本章的關聯**：本章的歸納論證是它的簡化版，多了「互斥讓臨界區不重疊」這個前提
- **[Monitors: An Operating System Structuring Concept](https://pages.cs.wisc.edu/~remzi/Classes/736/Spring2000/Papers/hoare-monitors.pdf)** — C. A. R. Hoare，CACM 17(10)（1974）
  - **讀哪裡**：談證明規則的段落，看不變量如何同時出現在 wait 與 signal 的前後
  - **和本章的關聯**：說明 `wait` 為何要視為「放棄並重新取得不變量」

### 書籍

- **[《Is Parallel Programming Hard, And, If So, What Can You Do About It?》](https://mirrors.edge.kernel.org/pub/linux/kernel/people/paulmck/perfbook/perfbook.html)** — Paul E. McKenney
  - **讀哪幾章**：談 validation 的章節，說明為什麼低機率的 bug 光靠測試難以排除
  - **前提知識**：本章即可；書中談 RCU 的部分留到 [Ch 39](./39-memory-reclamation.md) 之後

- **《The Art of Multiprocessor Programming》第 2 版** — Herlihy、Shavit、Luchangco、Spear（2020）
  - **讀哪幾章**：談 concurrent objects 的前段章節，看同樣的想法如何推廣到沒有鎖的情況
  - **定位**：偏理論，建議在 [Ch 35](./35-progress-linearizability.md) 前後閱讀

Part 1 的工具與論證方法都有了。接下來把它們用在一個真實元件上，並用測試與 TSan 檢查你的論證。

→ [練習 A：Bounded buffer](./practice-a-bounded-buffer.md)
