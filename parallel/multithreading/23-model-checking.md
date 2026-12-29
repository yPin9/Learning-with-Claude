# Ch 23 — Model checking：窮舉所有交錯

> **目標**：親手寫一個能走遍所有交錯的檢查器，用它找出 Peterson 演算法寫錯順序與 lost wakeup 的反例；知道狀態為什麼會爆炸、現成工具怎麼處理，以及「檢查通過」到底保證了什麼。

> **環境**：Python 3.10（WSL2 Ubuntu 22.04）。Relacy 使用 GitHub 上 2026-11 的版本，在 [Ch 0](./00-environment-setup.md) 的 `mtlab` 容器內以 g++ 13.3 編譯。GenMC 使用官方 Docker 映像 `genmc/genmc`（v0.20.0）。CDSChecker、Loom、TLA+ 只做介紹，**未實測**。

## 為什麼需要這個？

[Ch 22](./22-stress-reproduce.md) 的結論不太讓人安心：跑 N 次沒事，只能說出錯率大約小於 3/N。對票務系統也許夠用。但如果你寫的是一把**鎖**，全公司的程式都靠它，你想聽到的是「不可能」。

壓力測試是抽樣。能不能**全部看過**？

把 thread 的每一步當成不可分割的動作，兩個 thread 的執行就只是「誰先走一步」的選擇序列。選擇是有限的，電腦可以全部試一遍。這就是 **model checking**：對一個有限的模型，系統化地檢查每個可達到的狀態是否都滿足性質；不滿足就給你一條通往錯誤的完整步驟。

## 先建立直覺

把程式想成迷宮。**狀態**是某一刻的完整快照：所有共享變數，加上每個 thread 執行到哪一行。每個岔路是「下一步換誰走」：

```text
                    (T0 第0步, T1 第0步, turn=0)
                     T0 走 /            \ T1 走
              (1, 0, ...)              (0, 1, ...)
              /        \               /        \
         (2, 0)       (1, 1) ◄───── 同一個快照，只需探索一次
                         │
                         ▼
                   兩人都在臨界區？ ──► 錯誤！沿路走回去就是反例
```

壓力測試是蒙著眼跑迷宮很多次。model checking 是拿粉筆在每個路口做記號，走遍為止。

兩個重點：不同路線會走到同一個快照，所以要記住去過哪裡；找到錯誤時，走過的路就是**可重現的步驟**，不用再猜。

## 自己寫一個交錯窮舉器

```python
#!/usr/bin/env python3
"""迷你 model checker：把每個 thread 的每一步當成原子動作，走遍所有交錯。"""
from collections import deque

def explore(init, threads, invariant, final=lambda s: None):
    """threads[t] 是一串 (說明, guard, action)；state 是 dict，pc 也放進 state。
    BFS：先找到的反例一定是步數最少的。"""
    n = len(threads)
    start = dict(init, pc=(0,) * n)
    freeze = lambda s: tuple(sorted(s.items()))
    parent = {freeze(start): None}           # 看過的狀態 -> (上一個狀態, 誰走了哪步)
    queue = deque([start])

    def trace(key):
        steps = []
        while parent[key]:
            key, step = parent[key]
            steps.append(step)
        return steps[::-1]

    while queue:
        s = queue.popleft()
        key = freeze(s)
        problem = invariant(s)
        moves = 0
        for t in range(n):
            pc = s["pc"][t]
            if pc == len(threads[t]):
                continue                     # 這個 thread 做完了
            label, guard, action = threads[t][pc]
            if not guard(s):
                continue                     # 現在被擋住，不能走
            moves += 1
            new = dict(s)
            nxt = pc + 1
            jump = action(new)               # 動作可以回傳要跳去的 pc
            if jump is not None:
                nxt = jump
            new["pc"] = s["pc"][:t] + (nxt,) + s["pc"][t + 1:]
            k = freeze(new)
            if k not in parent:
                parent[k] = (key, f"T{t}: {label}")
                queue.append(new)
        done = all(s["pc"][t] == len(threads[t]) for t in range(n))
        if not problem and moves == 0:
            problem = final(s) if done else "deadlock：有人沒做完，但誰都走不動"
        if problem:
            return len(parent), problem, trace(key)
    return len(parent), None, []

def report(name, result):
    states, problem, steps = result
    print(f"{name}: 看過 {states} 個狀態，", end="")
    if problem is None:
        print("所有交錯都沒違反性質")
        return
    print(f"找到反例：{problem}")
    for i, step in enumerate(steps, 1):
        print(f"   {i:2}. {step}")

def always(s):
    return True

def put(**kw):
    """產生一個『把這些值寫進 state』的動作。"""
    return lambda s: s.update(kw)
```

每個 thread 是一串步驟，每步有三樣東西：說明文字、**guard**（什麼時候可以走，例如「鎖沒人拿」）、**action**（怎麼改狀態）。迴圈用「跳到第幾步」表示。

三個設計決定：

- **用 BFS（廣度優先）而不是 DFS**：先找到的反例步數最少，最好讀。代價是要把整層狀態放在記憶體。
- **`parent` 兼作「去過」的記號和回程的線索**，所以能印出完整步驟。
- **沒人走得動、又有人沒做完，就是 deadlock**。這個檢查不用另外寫性質，免費得到。

## 找反例一：Peterson 的兩行能不能對調？

**Peterson 演算法**（1981）用三個普通變數做出兩個 thread 的互斥：先舉手（`flag`），再禮讓（`turn` 設成對方），然後等到「對方沒舉手」或「輪到我」才進去。有人會想：舉手和禮讓，誰先誰後有差嗎？

```python
#!/usr/bin/env python3
from explore import explore, report, always, put

ENTER = 4                                    # 「進入臨界區」是第幾步（從 0 起算）

def peterson(me, turn_first=False):
    other = 1 - me
    set_flag = (f"flag{me}=1", always, put(**{f"flag{me}": 1}))
    set_turn = (f"turn={other}", always, put(turn=other))
    first, second = (set_turn, set_flag) if turn_first else (set_flag, set_turn)
    return [
        first,
        second,
        (f"讀 flag{other}", always,          # 沒舉手就直接進去，否則往下讀 turn
         lambda s: ENTER if s[f"flag{other}"] == 0 else None),
        ("讀 turn", always,                  # 輪到我就進去，否則回去重讀 flag
         lambda s: ENTER if s["turn"] == me else 2),
        ("進入臨界區", always, put(**{f"in{me}": 1})),
        ("離開臨界區", always, put(**{f"in{me}": 0})),
        (f"flag{me}=0，回到開頭", always,
         lambda s: (s.update({f"flag{me}": 0}), 0)[1]),
    ]

def mutual_exclusion(s):
    return "兩個 thread 同時在臨界區" if s["in0"] and s["in1"] else None

init = dict(flag0=0, flag1=0, turn=0, in0=0, in1=0)
report("正確的 Peterson",
       explore(init, [peterson(0), peterson(1)], mutual_exclusion))
report("先寫 turn 再寫 flag",
       explore(init, [peterson(0, True), peterson(1, True)], mutual_exclusion))
```

```text
正確的 Peterson: 看過 48 個狀態，所有交錯都沒違反性質
先寫 turn 再寫 flag: 看過 87 個狀態，找到反例：兩個 thread 同時在臨界區
    1. T0: turn=1
    2. T1: turn=0
    3. T1: flag1=1
    4. T1: 讀 flag0
    5. T0: flag0=1
    6. T0: 讀 flag1
    7. T0: 讀 turn
    8. T0: 進入臨界區
    9. T1: 進入臨界區
```

有差。T0 先禮讓但還沒舉手，T1 禮讓、舉手、讀到 `flag0` 是 0，已經拿到入場資格（第 4 步）。T0 這時才舉手，而 `turn` 已被 T1 改成 0，看起來輪到自己，也進去了。

注意讀 `flag` 和讀 `turn` 是**兩步**。真的程式也是兩次讀取，合成一步會漏掉交錯。

這條反例只有 9 步。用壓力測試要等到排程器剛好在 T0 的兩行之間停很久。這裡花不到一秒，而且**保證是最短的**。

正確版的 48 個狀態包含無限迴圈：thread 離開後會再來一次，永遠不停。但狀態只有有限種，走到重複的就不必再走。這是記住狀態的另一個好處。

> 對性質的分類：「壞事永遠不發生」叫 **safety**（安全性），例如互斥。「好事最終會發生」叫 **liveness**（活性），例如想進去的人終究進得去。我們的檢查器只檢查 safety 與 deadlock。活性要分析狀態圖裡的循環，見 [Ch 11](./11-deadlock-liveness.md)。

## 找反例二：lost wakeup

[Ch 7](./07-condition-variable.md) 說 `pthread_cond_wait` 會「原子地放開鎖並開始睡」。如果自己拆成先 `unlock` 再睡，會怎樣？

```python
#!/usr/bin/env python3
from explore import explore, report, always, put

free  = lambda s: s["m"] == 0
lock  = ("lock", free, put(m=1))
unlock = ("unlock", always, put(m=0))

def signal(s):
    if s["sleeping"]:            # 沒人在睡的話，signal 就消失了
        s["sleeping"] = 0
        s["woken"] = 1

def waiter(atomic_wait):
    check = ("檢查 ready", always, lambda s: 5 if s["ready"] else None)
    woken = ("被叫醒，重新 lock", lambda s: s["woken"] and s["m"] == 0,
             lambda s: (s.update(woken=0, m=1), 1)[1])     # 回到 while 檢查
    if atomic_wait:              # pthread_cond_wait：放鎖和睡著是同一步
        sleep = [("放鎖並睡著（同一步）", always, put(m=0, sleeping=1)),
                 ("(空步)", always, lambda s: None)]
    else:                        # 自己拆成兩步
        sleep = [unlock, ("睡著", always, put(sleeping=1))]
    return [lock, check, *sleep, woken, unlock]

signaler = [lock, ("ready=1", always, put(ready=1)), ("signal", always, signal), unlock]
init = dict(m=0, ready=0, sleeping=0, woken=0)
ok = lambda s: None
report("先 unlock 再睡", explore(init, [waiter(False), signaler], ok))
report("cond_wait（原子地放鎖並睡著）", explore(init, [waiter(True), signaler], ok))
```

```text
先 unlock 再睡: 看過 22 個狀態，找到反例：deadlock：有人沒做完，但誰都走不動
    1. T0: lock
    2. T0: 檢查 ready
    3. T0: unlock
    4. T1: lock
    5. T1: ready=1
    6. T1: signal
    7. T0: 睡著
    8. T1: unlock
cond_wait（原子地放鎖並睡著）: 看過 20 個狀態，所有交錯都沒違反性質
```

第 6 步的 signal 發出時，T0 還沒睡著，通知落空；第 7 步它才睡下去，從此沒人叫它。`signal` 函式裡那個 `if s["sleeping"]` 就是這個 bug 的根源：**條件變數不記住通知**。

把「放鎖」和「睡著」合成一步，22 個狀態變 20 個，反例消失。這就是 API 必須這樣設計的理由，現在你有證據，不必只相信文件。

我們只模型化了一個等待者，也沒有 spurious wakeup。模型沒寫到的情況，檢查器不會替你想到。

## 底層機制：狀態爆炸與 partial-order reduction

### 爆炸有多快

兩個 thread 各 k 步，交錯數是組合數 C(2k, k)；三個 thread 是 (3k)!/(k!)³：

| 每個 thread 的步數 | 2 個 thread | 3 個 thread |
|---|---|---|
| 5 | 252 | 756,756 |
| 10 | 184,756 | 約 5.6 × 10¹² |
| 20 | 約 1.4 × 10¹¹ | 約 5.8 × 10²⁶ |

記住狀態可以省下很多，因為許多交錯會匯流到同一個快照。但真實程式的狀態包含整個 heap，無法便宜地比較與儲存。直接執行 C++ code 的工具多半不存狀態，而是一次次重跑，於是**交錯的數量**又成了瓶頸。

### 大部分交錯其實一樣

如果 T0 寫 `a`、T1 寫 `b`，誰先誰後結果都相同。這兩步是**獨立**的。只有碰同一個變數、且至少一個是寫入時，順序才有意義（這正是「衝突」的定義）。

**Partial-order reduction** 利用這一點：只差在「獨立的步驟互換」的交錯算同一類，每類跑一次就夠。其中一種技巧叫 **sleep set**：從某個岔路先試過 T0 之後，再試 T1 時就讓 T0「睡著」，直到出現與它衝突的動作才叫醒。因為在那之前輪到 T0，只會重複剛才那一類。核心如下（節錄自 `dpor.py`；每步寫成 `("W", "x")` 這種形式）：

```python
def independent(a, b):
    """不同變數，或同變數但都是讀 -> 交換順序結果不變"""
    return a[1] != b[1] or (a[0] == "R" and b[0] == "R")

def count(threads, use_sleep):
    n, runs, states = len(threads), 0, set()
    def dfs(pcs, mem, sleep):
        nonlocal runs
        states.add((pcs, mem))
        ready = [t for t in range(n) if pcs[t] < len(threads[t])]
        if not ready:
            runs += 1
            return
        for t in ready:
            if t in sleep:
                continue               # 先走 t 的情況，前面的分支已涵蓋
            op = threads[t][pcs[t]]
            m = dict(mem)
            if op[0] == "W":
                m[op[1]] = t
            nxt = pcs[:t] + (pcs[t] + 1,) + pcs[t + 1:]
            # t 走了之後，和它獨立的睡眠者繼續睡；衝突的要叫醒
            child = {u for u in sleep if independent(threads[u][pcs[u]], op)}
            dfs(nxt, tuple(sorted(m.items())), child)
            if use_sleep:
                sleep = sleep | {t}
    dfs((0,) * n, (), set())
    return runs, len(states)
```

```text
2 thread，全部不同變數            交錯    252  狀態   36  sleep set 後    1
2 thread，1 個共用變數           交錯    252  狀態   52  sleep set 後    2
2 thread，全部同一變數            交錯    252  狀態   61  sleep set 後  252
3 thread，1 個共用變數           交錯   1680  狀態  104  sleep set 後    6
```

- 全部不同變數：252 種交錯其實只有 **1** 種結果。
- 一個共用變數、各寫一次：重要的是誰先寫，2 種。三個 thread 就是 3! = 6 種。
- 全部寫同一變數：每種順序都不同，**一種也省不了**。

真正決定難度的不是 code 的行數，而是**共享存取的次數**。這也是為什麼要拿小而核心的部分來檢查。

我們的版本要事先知道每個 thread 會碰哪些變數。真實程式要執行了才知道指標指向哪裡。**DPOR**（dynamic partial-order reduction，Flanagan 與 Godefroid，2005）先隨便跑一次，看實際發生了哪些衝突，再回到衝突點補跑相反的順序。GenMC 等現代工具都從這個想法發展而來。

## 模型的盲點：真的硬體不是一步一步來

我們的檢查器說 Peterson 正確。但把它用普通變數寫成 C，在 x86 上**會壞**。原因是我們假設每次寫入立刻被所有人看到，這叫 **sequential consistency**（循序一致）。真的 CPU 會把寫入先放進自己的 store buffer，稍後才寫進 cache，[Ch 25](./25-store-buffer-reordering.md) 會詳談。

把模型改成「寫入先進各自的 buffer，硬體可在任何時刻搬一筆到記憶體；讀取先看自己的 buffer」，同一個正確的 Peterson 立刻出現反例（作者版本的輸出，實作留作練習 3；這版為了縮短，把讀 `flag` 與 `turn` 合成一步，反例在拆開後同樣成立，因為兩人都是讀到 `flag` 為 0 就進入）：

```text
沒有 fence：看過 96 個狀態，兩個 thread 同時在臨界區
    1. T0: flag0=1（進 buffer）
    2. T0: turn=1（進 buffer）
    3. T0: 讀 flag1/turn，進入臨界區
    4. T1: flag1=1（進 buffer）
    5. T1: turn=0（進 buffer）
    6. T1: 讀 flag0/turn，進入臨界區
有 fence：看過 122 個狀態，沒有反例（buffer 上限 4）
```

兩人的舉手都還躺在自己的 buffer 裡，互相看不見。加上「buffer 清空才能往下讀」的 fence 就好了。

教訓：**通過檢查的是你的模型，不是你的程式**。模型漏掉的行為，檢查器也看不見。

## 用現成工具：Relacy

手寫模型會抄錯。Relacy 讓你用 C++ 直接寫要檢查的演算法，把 `std::atomic` 換成 `rl::atomic`，它會接管排程，並模擬 C++ memory model 允許的弱順序。它是 header-only，不用安裝：

```bash
git clone --depth 1 https://github.com/dvyukov/relacy
# 在 mtlab 容器內；-w 關掉 Relacy 標頭自己的警告
g++ -w -std=c++20 -O1 -g -I relacy relacy_pet.cpp -o pet && ./pet
```

```cpp
#include <relacy/relacy.hpp>

#ifndef ORDER_STORE
#define ORDER_STORE rl::mo_seq_cst
#define ORDER_LOAD  rl::mo_seq_cst
#endif

struct peterson_test : rl::test_suite<peterson_test, 2>
{
    rl::atomic<int> flag[2];
    rl::atomic<int> turn;
    rl::var<int> data;                       // 普通變數：Relacy 會查 data race

    void before()                            // 每一次交錯開始前重設
    {
        flag[0].store(0, rl::mo_relaxed);
        flag[1].store(0, rl::mo_relaxed);
        turn.store(0, rl::mo_relaxed);
        data($) = 0;
    }
    void thread(unsigned me)                 // 2 個 thread 都跑這個函式
    {
        unsigned other = 1 - me;
        flag[me].store(1, ORDER_STORE);
        turn.store(other, ORDER_STORE);
        rl::linear_backoff b;
        while (flag[other].load(ORDER_LOAD) == 1 &&
               turn.load(ORDER_LOAD) == (int)other)
            b.yield($);                      // 告訴排程器：我在空轉，換別人
        data($) = data($) + 1;               // 臨界區
        flag[me].store(0, rl::mo_release);
    }
    void after() { RL_ASSERT(data($) == 2); }
};

int main()
{
    rl::test_params p;
    p.search_type = rl::sched_bound;         // 限制 context switch 次數的系統化搜尋
    p.context_bound = 3;
    bool ok = rl::simulate<peterson_test>(p);
    std::cout << "iterations=" << p.stop_iteration
              << (ok ? " 通過" : " 失敗") << std::endl;
    return ok ? 0 : 1;
}
```

看懂四個地方就夠：`before()` 在每次交錯前重設，`thread(me)` 是每個 thread 的內容，`after()` 在全部結束後檢查。`$` 是 Relacy 用來記錄原始碼位置的 macro。

用最嚴格的 `seq_cst`：

```text
iterations: 218
iterations=218 通過
```

換成較弱的 release / acquire（加 `-DORDER_STORE=rl::mo_release -DORDER_LOAD=rl::mo_acquire`）。很多人以為這樣就夠了：

```text
DATA RACE (data race detected)
iteration: 11
（節錄 thread 1 的紀錄，縮短位址與路徑）
[13] 1: atomic store, value=1, (prev value=0), order=release, relacy_pet.cpp(24)
[14] 1: atomic store, value=0, (prev value=1), order=release, relacy_pet.cpp(25)
[15] 1: atomic load, value=0 [NOT CURRENT], order=acquire, relacy_pet.cpp(27)
[16] 1: load, value=0, in thread, relacy_pet.cpp(30)
[17] 1: DATA RACE (data race detected), in thread, relacy_pet.cpp(30)
```

第 11 次就抓到。關鍵是 `[NOT CURRENT]`：T1 讀 T0 的 flag，讀到的是**舊值** 0，雖然 T0 早就寫了 1。和剛才 store buffer 的反例是同一件事，只是這次由工具從 C++ memory model 推出來。各種 memory order 的意義在 [Ch 28](./28-memory-orders.md)。

### 搜尋方式

| `search_type` | 意思 | 這支程式實測 |
|---|---|---|
| `sched_random` | 隨機抽樣，跑 `iteration_count` 次 | 100000 次，通過 |
| `sched_bound` | 系統化，但限制主動切換 thread 的次數 | 上限 3：218 次，通過 |
| `sched_full` | 系統化，不限切換次數 | 2104 次，通過 |

為什麼要限制切換次數？經驗上許多並行 bug 用少數幾次切換就能觸發，CHESS 的作者據此提出這個策略。上限 3 時交錯少了約十倍。代價是：通過只代表「3 次以內沒有」。

## 用現成工具：GenMC

Relacy 要把程式改寫成它的型別。GenMC 直接吃一般的 C11 加 pthread 原始碼。因為它要求執行次數有限，忙等迴圈改成「只試一次，進不去就算了」：

```c
void *t0(void *arg)
{
    (void)arg;
    atomic_store_explicit(&flag0, 1, ST);
    atomic_store_explicit(&turn, 1, ST);
    if (atomic_load_explicit(&flag1, LD) == 0 || atomic_load_explicit(&turn, LD) == 0) {
        data++;
        atomic_store_explicit(&flag0, 0, memory_order_release);
    }
    return NULL;
}

void *t1(void *arg)
{
    (void)arg;
    atomic_store_explicit(&flag1, 1, ST);
    atomic_store_explicit(&turn, 0, ST);
    if (atomic_load_explicit(&flag0, LD) == 0 || atomic_load_explicit(&turn, LD) == 1) {
        data++;
        atomic_store_explicit(&flag1, 0, memory_order_release);
    }
    return NULL;
}
```

（節錄。前面宣告三個 `atomic_int` 與普通的 `int data`；`ST`、`LD` 是用 `-D` 指定的 memory order，預設 `memory_order_seq_cst`；`main` 建立並 join 兩個 thread。）

```bash
# 映像約 2.5 GB
docker run --rm -v "$PWD":/w -w /w genmc/genmc genmc genmc_pet.c
docker run --rm -v "$PWD":/w -w /w genmc/genmc \
    genmc -- -DST=memory_order_release -DLD=memory_order_acquire genmc_pet.c
```

```text
（seq_cst）
No errors were detected.
Number of complete executions explored: 10

（release / acquire，節錄）
Error: Non-atomic race!
Event (2, 4) conflicts with event (1, 5) in graph:
<0, 1> t0:
	(1, 1): Wrel (flag0, 1) genmc_pet.c:16
	(1, 2): Wrel (turn, 1) genmc_pet.c:17
	(1, 3): Racq (flag1, 0) [INIT] genmc_pet.c:18
	(1, 5): Wna (data, 1) genmc_pet.c:19
<0, 2> t1:
	(2, 1): Wrel (flag1, 1) genmc_pet.c:28
	(2, 2): Wrel (turn, 0) genmc_pet.c:29
	(2, 3): Racq (flag0, 0) [INIT] genmc_pet.c:30
	(2, 4): Rna (data, 1) [(1, 5)] genmc_pet.c:31
```

`W`/`R` 是寫/讀，`rel`、`acq`、`na` 是 release、acquire、非 atomic；中括號是這次讀到誰寫的值，`[INIT]` 就是初始值。兩邊的 flag 都讀到 `[INIT]`，結論與 Relacy 一致。兩個獨立的工具、一個手寫模型，找到同一個漏洞。

seq_cst 版只跑了 **10** 種執行就宣告完成，靠的就是前面說的「等價的只跑一次」。

## 對比與取捨

| 工具 | 檢查什麼 | 弱記憶體 | 特色 | 本課狀態 |
|---|---|---|---|---|
| 自己寫的 `explore.py` | 手寫的模型 | 自己加 | 理解原理、檢查小協定 | 實測 |
| Relacy | C++ 測試 | C++ 模型 | header-only，直接改寫演算法 | 實測 |
| GenMC | C/C++ 程式 | C/C++ 等多種模型 | 以 DPOR 為基礎，直接檢查用 pthread 寫的小程式 | 實測 |
| CDSChecker | C/C++11 atomic 程式 | C11 | 針對並行資料結構的研究工具 | 未實測 |
| Loom | Rust 程式 | C11 的一部分 | Tokio 團隊維護；README 說明它不涵蓋全部允許的行為 | 未實測 |
| TLA+ 與 TLC | 用數學語言寫的**設計** | 自己加 | 寫 code 之前檢查協定，也支援活性 | 未實測 |

選擇方式：

- 還在設計協定（誰先通知誰、當機後怎麼恢復）→ TLA+。
- 已有 C++ 的 lock-free 程式 → Relacy 或 GenMC。
- 只想確認四、五行的 memory order → litmus test，[Ch 30](./30-litmus-herd7.md) 的 herd7。
- 整個應用程式 → 都不適合，回到 TSan 與壓力測試。

為什麼不拿 model checking 取代測試？它只能處理小而封閉的程式：thread 數固定、迴圈有上限、沒有真的 I/O。它回答「這個設計在此範圍內有沒有漏洞」，測試回答「組裝起來的系統會不會動」。

## 踩雷集錦

1. **「檢查通過，所以演算法正確」**：完整的說法是「2 個 thread、各做這些事、在這個記憶體模型與界限內正確」。許多 bug 要 3 個 thread 才出現。
2. **把兩步寫成一步**：模型中寫 `x += 1` 當一個 action，就看不到遺失更新。**每次共享存取一步**。
3. **性質寫錯**：互斥檢查寫成永遠不成立的條件，什麼都會通過。先故意弄壞演算法，確認它會報錯。本章每個例子都有一個壞版本，就是這個目的。
4. **沒告訴工具「我在空轉」**：忙等迴圈會產生無限多種交錯。Relacy 要呼叫 `yield`；有些工具會自動處理或要求設定迴圈上限。
5. **拿整支程式去檢查**：共享存取一多就跑不完。抽出核心，把其餘換成最小的驅動程式。

## 進階：再往深一層

- **證明 vs 窮舉**：model checking 對固定大小給答案。要證明「任意多個 thread 都對」，需要 invariant 與歸納（[Ch 12](./12-invariants.md) 的想法），或 Coq、Iris 之類的證明工具。
- **小範圍假說**：實務上多數設計錯誤，在很小的規模就會出現反例。這是經驗，不是定理；它說明了為什麼小模型仍然值得做。
- **對稱性**：thread 0 和 1 做一樣的事時，互換編號的狀態可以算同一個，又能省下一截。TLC 有對稱設定可用。
- **業界案例**：Amazon 的工程師用 TLA+ 檢查 S3、DynamoDB 等系統的設計，並公開寫下他們找到的問題，見延伸閱讀。
- **面試常問**：「怎麼確信你的 lock-free queue 是對的？」可以說：先寫出 invariant 與 linearization point（[Ch 35](./35-progress-linearizability.md)），再用 model checker 檢查 2–3 個 thread 的小情境，最後加 TSan 與壓力測試。

## 動手練習

1. 在 `explore.py` 上寫一個 `counter++` 的模型：讀到區域變數、加一寫回，兩步。用 `final` 檢查結束時是否等於 2。先預測最短反例有幾步（作者的版本是 4 步）。
2. 為 [Ch 11](./11-deadlock-liveness.md) 的哲學家問題建模，3 個人、每人先拿左邊再拿右邊。確認找到 deadlock，再讓其中一人反過來拿。
3. 自己做出 store buffer 版的 Peterson：狀態多兩個 buffer，加上「搬一筆到記憶體」的步驟。比對本章的反例。
4. 把 `relacy_pet.cpp` 改成先寫 `turn` 再寫 `flag`，看 Relacy 第幾次抓到。

## 本章重點整理

- Model checking 走遍有限模型的所有狀態，錯了就給你完整的步驟。
- 交錯數爆炸式成長，但只差在獨立步驟互換的交錯可以只跑一次；難度取決於共享存取的次數。
- 保證的範圍就是模型的範圍：thread 數、界限、記憶體模型都要說清楚。

## 自我檢核

- [ ] 不看書，重建 lost wakeup 的反例步驟，並說出哪兩步合併後它就消失
- [ ] 解釋為什麼 252 種交錯可以只跑 1 種，而另一個例子 252 種都要跑
- [ ] 同事拿 `sched_bound` 通過的結果說「證明完畢」，你會補充什麼？
- [ ] 你手上的系統裡，哪一段小到能建模、又重要到值得？

## 延伸閱讀

### 論文

- **[Dynamic Partial-Order Reduction for Model Checking Software](https://www.cs.columbia.edu/~junfeng/17sp-e6121/papers/dpor.pdf)** — Cormac Flanagan、Patrice Godefroid（POPL 2005）
  - **讀哪裡**：引言與第一個完整例子。先跑懂 `dpor.py`，演算法的證明可跳過
- **[GenMC 專案頁](https://plv.mpi-sws.org/genmc/)** — MPI-SWS，含論文 *Model Checking for Weakly Consistent Libraries*（Kokologiannakis、Raad、Vafeiadis，PLDI 2019）
  - **和本章的關聯**：同時處理交錯與弱記憶體。建議讀完 Part 4 再看
- **[CDSChecker](http://plrg.ics.uci.edu/software_page/42-2/)** — UC Irvine 的專案頁，可從這裡找到論文與程式
- **[Use of Formal Methods at Amazon Web Services](https://lamport.azurewebsites.net/tla/formal-methods-amazon.pdf)** — Newcombe 等人
  - **為什麼值得讀**：工程師的角度，談導入成本、找到哪些 bug、哪些事做不到。不需要會 TLA+

### 工具與教學

- **[Relacy](https://github.com/dvyukov/relacy)** — Dmitry Vyukov，也是 TSan 的主要開發者之一。讀 `test/tutorial.txt` 與 `example/`
- **[Learn TLA+](https://learntla.com/)** — Hillel Wayne 的免費教學，從 PlusCal 開始，適合工程師
- **[Loom](https://github.com/tokio-rs/loom)** — 寫 Rust 的讀者看 README，特別是限制的說明

你現在有四種武器：看同步關係、查規矩、看現場、窮舉交錯。接下來沒有人會告訴你該用哪一種。

→ [練習 C：並行 bug 獵捕](./practice-c-bug-hunt.md)
