# Ch 11 — Deadlock 與其他活性問題

> **目標**：能解釋 deadlock 為什麼發生、用固定的上鎖順序從設計上排除它，並分辨 livelock、starvation 與 priority inversion 這幾種「沒有當掉，但也沒有前進」的問題。

> **環境**：WSL2 Ubuntu 22.04、gcc 11.4.0、glibc 2.35、8 核 16 緒。編譯：`gcc -std=c11 -Wall -Wextra -O2 -g -pthread xxx.c -o xxx`。優先權反轉一節在 [Ch 0](./00-environment-setup.md) 建立的 `mtlab` 容器裡執行。會卡住的程式一律用 `timeout` 包住。

## 為什麼需要這個？

並行程式的正確性分成兩半：

- **Safety（安全性）**：壞事不會發生。例如計數不會錯、餘額不會變負數。
- **Liveness（活性）**：好事終究會發生。例如等鎖的人終究會拿到鎖。

這個區分來自 Lamport 1977 年的論文。前幾章加鎖都是在顧 safety，而且有一個偷懶的極端解：讓所有 thread 永遠停住，就絕對不會有 race。加鎖加得越多，越容易往這個極端靠近。

本章處理另一半：四種讓程式停止前進的方式。

## 先建立直覺

```text
Deadlock（死結）          兩個人各拿一支筷子，都等對方放下。全部睡著，CPU 0%。
Livelock（活結）          走廊相遇，同時往左讓、同時往右讓。很忙，但沒人通過。
Starvation（飢餓）        櫃檯一直有人插隊。別人都在前進，只有你沒有。
Priority inversion        總經理在等工讀生還鑰匙，工讀生卻一直被中階主管叫去做別的事。
（優先權反轉）
```

從外面觀察的第一個線索是 CPU 使用率：接近 0 可能是 deadlock，燒滿可能是 livelock。

## Deadlock：四個條件同時成立

轉帳要動兩個帳戶，所以要拿兩把鎖：

```c
// d1_abba.c：兩把鎖、相反的順序
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>

typedef struct { pthread_mutex_t m; long balance; } account_t;

static account_t a = {PTHREAD_MUTEX_INITIALIZER, 1000};
static account_t b = {PTHREAD_MUTEX_INITIALIZER, 1000};

static void transfer(account_t *from, account_t *to, long amt) {
#ifdef ORDERED
    // 不管誰轉給誰，一律先鎖位址小的那個
    account_t *first  = (uintptr_t)from < (uintptr_t)to ? from : to;
    account_t *second = first == from ? to : from;
#else
    account_t *first = from, *second = to;      // 錯：順序取決於呼叫者
#endif
    if (from == to) return;                     // 自己轉給自己：同一把鎖不能鎖兩次
    pthread_mutex_lock(&first->m);
    pthread_mutex_lock(&second->m);
    from->balance -= amt;
    to->balance += amt;
    pthread_mutex_unlock(&second->m);
    pthread_mutex_unlock(&first->m);
}

#define N 1000000
static void *a_to_b(void *x) { for (int i = 0; i < N; i++) transfer(&a, &b, 1); return x; }
static void *b_to_a(void *x) { for (int i = 0; i < N; i++) transfer(&b, &a, 1); return x; }

int main(void) {
    pthread_t t1, t2;
    pthread_create(&t1, NULL, a_to_b, NULL);
    pthread_create(&t2, NULL, b_to_a, NULL);
    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    printf("a=%ld b=%ld\n", a.balance, b.balance);
}
```

先不加 `ORDERED`。T1 一直做 a→b，T2 一直做 b→a：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread d1_abba.c -o d1_bad
$ timeout 3 ./d1_bad; echo "exit=$?"
exit=124
```

124 是 `timeout` 時間到的回傳值，程式卡住了：

```text
   T1：transfer(a, b)          T2：transfer(b, a)
   持有 a.m                     持有 b.m
   等   b.m ───────────────►    等   a.m
        ▲                            │
        └────────────────────────────┘
```

1971 年 Coffman、Elphick、Shoshani 整理出 deadlock 的四個必要條件，**缺一個就不會發生**：

| 條件 | 意思 | 如何破壞它 |
|---|---|---|
| Mutual exclusion（互斥） | 資源一次只能給一個人 | 改成不共享，或只讀 |
| Hold and wait（持有並等待） | 手上拿著一個，又去等另一個 | 一次拿齊，或先放掉再等 |
| No preemption（不可搶奪） | 不能從別人手上拿走 | 拿不到就自己放手（trylock） |
| Circular wait（循環等待） | 等待關係圍成一圈 | **規定上鎖順序** |

這張表的用法是**選一個來破壞**。最常用的是最後一個，因為它不用改變資料結構，也不需要重試。

## 固定上鎖順序

規則：替所有的鎖定一個全域順序，任何人要拿多把鎖時，都依這個順序拿。

**為什麼這樣就不會循環？** 假設有一圈人互相等待。每個人手上都有某把鎖，並等著一把**順序更後面**的鎖。沿著圈走，順序一路變大，繞回起點時卻要等於自己，矛盾。所以圈不可能存在。這個論證與 thread 數量、鎖的數量、時序都無關。

帳戶沒有天然的順序時，常用位址或唯一編號。上面 `ORDERED` 的版本就是先鎖位址小的：

```text
$ gcc -std=c11 -Wall -Wextra -O2 -g -pthread -DORDERED d1_abba.c -o d1_ok && ./d1_ok
a=1000 b=1000
```

兩個細節：

- `from == to` 要先擋掉，否則會對同一把鎖上兩次。
- C 標準沒有定義用 `<` 比較兩個不相關物件的指標，所以先轉成 `uintptr_t` 再比。帳戶若有編號，用編號更清楚。

不同層級的鎖則用層級當順序，並寫在註解裡：「先 `bank->m`，再 `account->m`，最後 `log->m`」。

### 還沒卡住就先抓到

deadlock 需要剛好的時序，測試時往往不出現。TSan 會記錄「拿著 X 時又去拿 Y」的關係，只要關係圖中出現圈就回報，**不需要真的卡住**。把 `N` 改成 1，程式正常結束，仍然被抓到：

```bash
sed 's/#define N 1000000/#define N 1/' d1_abba.c > d1_one.c
gcc -std=c11 -Wall -Wextra -O2 -g -pthread -fsanitize=thread d1_one.c -o d1_tsan
setarch -R ./d1_tsan      # -R 關閉位址隨機化，原因見 Ch 0
```

```text
WARNING: ThreadSanitizer: lock-order-inversion (potential deadlock) (pid=951599)
  Cycle in lock order graph: M0 (0x555555558060) => M1 (0x555555558020) => M0
...（截短）
SUMMARY: ThreadSanitizer: lock-order-inversion (potential deadlock) /home/ypp/mtlab/part1/d1_one.c:22 in transfer
==================
ThreadSanitizer: reported 1 warnings
a=1000 b=1000
```

工具只看得到實際執行過的路徑，沒跑到的上鎖順序它不知道。TSan 細節在 [Ch 19](./19-thread-sanitizer.md)，對已經卡住的程式用 gdb 找出誰在等誰，在 [Ch 21](./21-gdb-multithread.md)。

### 不只 mutex 會死結

循環裡的「資源」可以是任何要等的東西：

- 抱著鎖呼叫 `pthread_join`，而對方結束前需要那把鎖。
- 抱著 mutex 等 semaphore（[Ch 8](./08-semaphore.md) 跑過）。
- 同一個 thread 對普通 mutex 上鎖兩次：只有一個人的圈。
- 抱著鎖呼叫使用者提供的 callback，callback 又回頭呼叫你的函式。

最後一種最難發現，因為圈的另一半在別人的程式碼裡。原則是**不要抱著鎖呼叫你不認識的程式碼**。

## 哲學家就餐：把四個條件用一遍

Dijkstra 提出的經典題，EWD310 裡就有「五個用餐的哲學家」。五個人圍一圈，每兩人之間一支叉子，要拿到左右兩支才能吃。每個人都先拿左邊時：

```text
        P0
     f0    f1          每個人拿到左手的叉子
   P4        P1        → 五支全被拿走
    f4      f2         → 每個人都在等右手那支
      P3  P2           → 圍成一圈
        f3
```

三個版本只差幾行：

```c
static void *philosopher(void *arg) {
    int id = (int)(size_t)arg;
    int l = id, r = (id + 1) % N;
#ifdef ORDERED                              // 破壞循環等待：一律先拿編號小的
    if (l > r) { int t = l; l = r; r = t; }
#endif
    for (int i = 0; i < MEALS; i++) {
#ifdef SEATS                                // 最多 N-1 人入座，圍不成一圈
        sem_wait(&seats);
#endif
        pthread_mutex_lock(&fork_[l]);
        pthread_mutex_lock(&fork_[r]);
        meals[id]++;
        pthread_mutex_unlock(&fork_[r]);
        pthread_mutex_unlock(&fork_[l]);
#ifdef SEATS
        sem_post(&seats);
#endif
    }
    return NULL;
}
```

```text
$ timeout 3 ./d3_bad; echo "exit=$?"        # 都先拿左邊
exit=124
$ ./d3_ord                                   # -DORDERED
total meals = 500000
$ ./d3_seat                                  # -DSEATS
total meals = 500000
```

- `ORDERED` 破壞循環等待。前四個人順序不變，只有 P4 變成先拿 0 號再拿 4 號，圈就斷了。
- `SEATS` 用 semaphore 限制最多 4 人入座。5 支叉子分給 4 個人，至少有一個人拿得到兩支，他吃完就會放開。

兩者都能保證系統會前進，但**都不保證每個人都公平地吃到**，那是 starvation 的問題。

## Trylock、退避與 livelock

有時候順序定不出來，例如第二把鎖是哪一把，要看過第一把保護的資料才知道。這時可以破壞「不可搶奪」：第二把拿不到，就把第一把放掉重來。

```c
static void *worker(void *p) {
    arg_t *a = p;
    for (int i = 0; i < ROUNDS; i++) {
        long tries = 0;
        for (;;) {
            pthread_mutex_lock(a->first);
            spin_us(20);
            if (pthread_mutex_trylock(a->second) == 0) break;   // 兩把都到手
            pthread_mutex_unlock(a->first);                     // 放手，讓對方先
            tries++;
#ifdef BACKOFF
            // 隨機等待，上限隨失敗次數加倍：20、40、80 ... 最多 1280 us
            long cap = 20L << (tries < 6 ? tries : 6);
            spin_us(rand_r(&a->seed) % cap);
#endif
        }
        pthread_mutex_unlock(a->second);
        pthread_mutex_unlock(a->first);
        a->retries += tries;
        if (tries > a->worst) a->worst = tries;
    }
    return NULL;
}
```

T1 先 A 後 B，T2 先 B 後 A，各成功 200 次：

```text
$ timeout 10 ./d2_bad       # 失敗後立刻重試
retries: T1=164500 T2=176846   worst streak: 27337

$ ./d2_ok                   # -DBACKOFF：失敗後隨機等一段時間
retries: T1=39 T2=38   worst streak: 5
```

第一個版本沒有 deadlock，但為了 400 次成功重試了三十多萬次，最慘的一次連續失敗 27337 次。兩邊步調太一致：同時拿、同時失敗、同時放、再同時拿。這就是 **livelock**：每個 thread 都在執行，整體幾乎沒有進展。

對策是打破對稱：

- **隨機**：兩邊等不一樣久，總有一個先走完。
- **上限隨失敗次數加倍**（exponential backoff，指數退避）：越擠就越分散。乙太網路的碰撞處理也用同樣的想法。

它是用機率換取前進，不像固定順序有絕對的保證。**能定順序就定順序。**

## Starvation：別人都在前進，只有你沒有

POSIX 的 mutex 不保證先等的人先拿到。讓 4 個 thread 反覆「拿鎖、忙 0.1 ms、放鎖、馬上再拿」，共 2 秒：

```c
static void *greedy(void *p) {
    arg_t *a = p;
    while (!stop) {
        double s = now_ms();
        pthread_mutex_lock(&m);
        double w = now_ms() - s;
        if (w > a->worst_wait) a->worst_wait = w;
        streak = last == a->id ? streak + 1 : 1;
        last = a->id;
        if (streak > longest) longest = streak;
        a->got++;
        for (double e = now_ms() + 0.1; now_ms() < e; ) { }     // 抱著鎖忙 0.1 ms
        pthread_mutex_unlock(&m);                               // 放開，下一圈立刻再搶
    }
    return NULL;
}
```

```text
$ ./d4_starve
T0: got lock  2234 times, worst wait    95.7 ms
T1: got lock  2298 times, worst wait   203.0 ms
T2: got lock  2007 times, worst wait   247.0 ms
T3: got lock  2838 times, worst wait   114.8 ms
longest streak by one thread: 352
```

總次數看起來差不多，但細看有兩個數字很刺眼：某個 thread **連續**拿了 352 次；T2 最久等了 247 ms。若完全輪流，每次大約只要等 0.3 ms。

原因是放鎖的人正在 CPU 上跑，下一圈馬上就能再搶；而被叫醒的人要先經過 kernel 喚醒、排程，等他來到時鎖又被拿走了。

這是刻意的取捨。強制輪流的話，每次換手都要等對方醒來，總吞吐量會下降。[Ch 32](./32-ticket-mcs-lock.md) 會做出嚴格先來先得的鎖並比較代價。應用層的處理方式通常是：縮短持鎖時間，並避免「放開後立刻再拿」的迴圈。

讀寫鎖的 writer starvation 是同一類問題，見 [Ch 9](./09-rwlock.md)。

## Priority inversion：高優先權被低優先權卡住

即時系統用固定優先權排程：高的能跑時，低的就不能跑（[Ch 5](./05-scheduling-context-switch.md)）。加上鎖以後，直覺會被打破：

```text
優先權
 高  H        ┌lock→等待─────────────────────────────┐拿到
 中  M      ┌─┴═══════════ 執行 200 ms ═════════════┐│
 低  L  lock┤ （持有鎖，但被 M 搶走 CPU，無法放鎖）  └┴ unlock
```

H 等 L 放鎖是合理的。問題出在 M：它跟這把鎖毫無關係，卻因為優先權比 L 高而一直佔著 CPU，使 L 沒辦法放鎖。結果是 **H 實際上在等 M**，而且要等多久取決於 M，沒有上限。

實際跑出來。三個 thread 都釘在同一個 CPU，用 `SCHED_FIFO`：

```c
static void *low(void *a) {                 // 低：持鎖做 20 ms 的工作
    pthread_mutex_lock(&m);
    burn(20);
    pthread_mutex_unlock(&m);
    return a;
}

static void *mid(void *a) {                 // 中：不碰鎖，但要吃 200 ms CPU
    nap(5);
    burn(200);
    return a;
}

static void *high(void *a) {                // 高：晚一點來拿鎖，量等了多久
    nap(10);
    double s = now_ms();
    pthread_mutex_lock(&m);
    *(double *)a = now_ms() - s;
    pthread_mutex_unlock(&m);
    return a;
}
```

這種排程需要特權，所以在容器裡執行：

```bash
docker run --rm --cap-add SYS_NICE --ulimit rtprio=99 -v "$PWD":/w -w /w mtlab ./d5_prio
```

```text
PRIO_NONE            high waited  209.9 ms
PRIO_INHERIT         high waited   15.7 ms
```

普通 mutex 讓最高優先權的 thread 等了約 210 ms，大致是 M 的 200 ms 加上 L 剩下的工作。第二行的 mutex 啟用了 **priority inheritance**（優先權繼承）：H 開始等待時，L 暫時得到 H 的優先權，於是 M 搶不走 CPU，L 很快做完並放鎖。啟用方式：

```c
pthread_mutexattr_t a;
pthread_mutexattr_init(&a);
pthread_mutexattr_setprotocol(&a, PTHREAD_PRIO_INHERIT);
pthread_mutex_init(&m, &a);
```

這個機制需要知道「鎖在誰手上」，所以 semaphore 做不到。

### 案例：Mars Pathfinder（1997）

探測器登陸火星後，電腦不時重置。JPL 的飛行軟體負責人 Glenn Reeves 事後寫下經過：

- 高優先權的 `bc_dist` 工作負責分送匯流排資料，低優先權的 `ASI/MET` 工作負責氣象資料。
- `ASI/MET` 透過 VxWorks 的 pipe 傳資料，`select()` 內部用了一把 mutex。它持有這把 mutex 時，被中優先權的工作搶走 CPU。
- `bc_dist` 要拿同一把 mutex，於是卡住，沒有在週期內完成。
- 週期為 0.125 秒。下一輪的 `bc_sched` 開始時發現 `bc_dist` 還沒做完，便重置電腦。

修法是把這類 mutex 的優先權繼承選項打開，也就是修改一個全域設定並上傳到火星。

兩個常被忽略的教訓。第一，那把鎖**不在應用程式裡**，而是藏在系統函式庫的 `select()` 中，團隊並不知道自己用了它。第二，根據同一份紀錄，登陸前測試時就看過這個現象，但無法重現，而上線後的負載超出了測試假設的「最佳情況」。

流傳最廣的版本是 Mike Jones 轉述一場演講的文章，情節較簡化。上面採用 Reeves 本人的說明。

## 對比與取捨

| 問題 | 特徵 | 主要對策 | 對策的代價 |
|---|---|---|---|
| Deadlock | 一群 thread 永遠睡著 | 固定上鎖順序 | 要全專案遵守 |
| Livelock | 一直重試，CPU 很高 | 隨機退避 | 平均延遲增加，只有機率保證 |
| Starvation | 個別 thread 等很久 | 公平鎖、縮短臨界區 | 公平鎖的吞吐量較低 |
| Priority inversion | 高優先權被不相關的人拖住 | Priority inheritance | 鎖的操作較慢，要全部設定正確 |

## 踩雷集錦

1. **「測試跑了一整晚沒卡住，所以沒有 deadlock」**：它要剛好的時序。用上鎖順序來論證，再用 TSan 找反例。
2. **「程式沒反應就是 deadlock」**：先看 CPU。燒滿的是 livelock 或無窮迴圈，接近 0 還可能是 lost wakeup（[Ch 7](./07-condition-variable.md)）。
3. **「用 trylock 就不會死結，比較安全」**：換來的是 livelock 的可能，還要正確地放掉所有已拿到的鎖並重頭檢查狀態。
4. **「換成 recursive mutex 就能解決自我死結」**：它讓程式繼續跑，但外層函式可能正處於改到一半的狀態，內層看到的就是壞掉的資料。
5. **「解鎖也要按照相反順序，不然會死結」**：解鎖不會等待，順序不影響 deadlock。反序解鎖只是比較好讀。
6. **「優先權反轉就是低優先權先跑」**：有界的等待是正常的。問題在於被**無關的**中優先權無限拉長。

## 進階：再往深一層

**事先偵測。** Linux kernel 的 lockdep 會在執行期記錄鎖的「類別」之間的順序，第一次看到相反順序就報告，概念和 TSan 的鎖順序圖相同，但是以類別而非個別的鎖為單位，所以涵蓋更廣。

**用型別或工具強制順序。** C++ 的 `std::scoped_lock(m1, m2)` 可以一次拿多把鎖而不會死結，做法就是 trylock 加放手重來（[Ch 14](./14-lock-guards.md)）。

**事後恢復。** 資料庫不禁止使用者以任意順序鎖資料列，而是在等待圖裡找圈，挑一個交易 rollback。能這樣做，是因為交易本來就能復原；一般 C 程式做不到。

## 動手練習

1. 將 `d1_abba.c` 擴充成三個帳戶、三個 thread，分別做 a→b、b→c、c→a。畫出等待圖，再驗證 `ORDERED` 仍然有效。
2. 讓 `d1_bad` 在背景卡住，用 `top -H -p <pid>` 與 `cat /proc/<pid>/task/*/wchan` 觀察每個 thread 的狀態。
3. 在 `d2_livelock.c` 把隨機等待改成兩邊固定等 20 us，看看重試次數會不會下降，並解釋原因。

## 本章重點整理

- Safety 是壞事不發生，liveness 是好事終會發生；加鎖時兩邊都要顧。
- Deadlock 需要四個條件同時成立，最實用的破壞方式是固定上鎖順序。
- Trylock 加重試可能造成 livelock，要用隨機退避打破對稱。
- 一般 mutex 不公平；要公平就得付出吞吐量。
- Priority inversion 讓高優先權被不相關的中優先權拖住，優先權繼承可以解決。

## 自我檢核

- [ ] 不看筆記，用反證法說明「固定順序不會死結」
- [ ] 線上服務突然沒有回應，你會先看哪三件事來分辨是哪一種活性問題？
- [ ] 能說出 Mars Pathfinder 的三個工作各扮演什麼角色，以及為什麼測試沒有攔下它
- [ ] 檢查你手上的專案：有沒有抱著鎖呼叫 callback 或做 I/O 的地方？

## 延伸閱讀

### 論文

- **[System Deadlocks](https://dl.acm.org/doi/10.1145/356586.356588)** — Coffman、Elphick、Shoshani，ACM Computing Surveys 3(2)（1971）
  - **核心貢獻**：整理四個必要條件，並比較預防、避免與偵測三類策略
  - **讀哪裡**：前面定義四個條件的部分即可；後面的偵測演算法選讀
- **[Hierarchical Ordering of Sequential Processes（EWD310）](https://www.cs.utexas.edu/~EWD/transcriptions/EWD03xx/EWD310.html)** — Edsger W. Dijkstra
  - **讀哪裡**：直接跳到「the problem of the Five Dining Philosophers」
  - **和本章的關聯**：原作者如何一步步排除死結，需要先懂 [Ch 8](./08-semaphore.md) 的 P 與 V

### 一手紀錄

- **[What really happened on Mars? 的回應](https://www.cs.cornell.edu/courses/cs614/1999sp/papers/pathfinder2.html)** — Glenn Reeves（JPL，1997；康乃爾大學課程存檔）
  - **讀哪裡**：整篇，重點是問題成因、如何在地面重現，以及「為什麼發射前沒抓到」
  - **為什麼值得讀**：由軟體負責人本人說明，比多數轉述精確。[Mike Jones 的原始文章](https://www.cs.cornell.edu/courses/cs614/1999sp/papers/pathfinder.html)可一併對照

### 官方文件

- **[Runtime locking correctness validator（lockdep）](https://docs.kernel.org/locking/lockdep-design.html)** — Linux kernel 文件
  - **讀哪裡**：開頭的 Lock-class 與依賴關係規則；中斷狀態那部分需要 kernel 背景，可略過

### 書籍

- **[《Operating Systems: Three Easy Pieces》Common Concurrency Problems 章](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-bugs.pdf)** — Remzi 與 Andrea Arpaci-Dusseau
  - **讀哪裡**：整章；前半引用一份真實軟體的並行 bug 統計，後半逐一討論四個條件的破壞方式

「固定順序所以不會有圈」這種論證，不必跑程式就能確定結果。下一章把這種思考方式用到資料正確性上。

→ [Ch 12 用 invariant 思考](./12-invariants.md)
