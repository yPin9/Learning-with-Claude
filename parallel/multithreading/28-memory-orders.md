# Ch 28 — acquire/release、relaxed 與 seq_cst

> **目標**：為每個 atomic 操作選出正確的 memory order，說得出它建立了哪條邊、少給了什麼，並知道它在 x86 與 ARM 上編成什麼指令。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。AArch64 組語由 `aarch64-linux-gnu-gcc` 11.4.0 與 mtlab 容器內的 clang 18.1.3 產生，只看組語，未在 ARM 上執行。herd7 為容器內的 7.59（安裝見 [Ch 0](./00-environment-setup.md)，用法見 [Ch 30](./30-litmus-herd7.md)）。

## 為什麼需要這個？

atomic 預設的 `seq_cst` 最好推理，為什麼還要其他選項？因為「所有 seq_cst 操作有一個大家都同意的總順序」並不免費。在 x86 上，每個 seq_cst store 都要排空 store buffer；在其他架構上，需要更強的 load/store 指令或 fence。

而許多程式用不到這麼強的保證。發布一份資料，要的是「資料先於旗標」；統計命中次數連順序都不需要。C++11 因此讓你逐一操作指定順序。代價是：**選弱了，程式就壞了，而且在 x86 上常常測不出來。**

## 先建立直覺

把四種強度想成四種通知方式：

```text
relaxed   白板上的計數：數字不會寫壞，但看到數字不代表知道其他任何事
release   寄出包裹：   我在這之前做好的東西，全部裝進去
acquire   打開包裹：   收到之後，裡面的東西我都看得到
seq_cst   公證處登記： 除了寄收包裹，所有登記還排成一份大家一致的名冊
```

`acq_rel` 用在 RMW：同時打開上一個包裹，再寄出新的一個。

> 本章用 happens-before 圖推理。如果 sb、sw 這兩種邊還不熟，先回看 [Ch 27 — C11/C++11 memory model](./27-memory-model.md) 的「三個關係」。

## 總表

| order | 可用於 | 給你什麼 | 不給你什麼 |
|---|---|---|---|
| `relaxed` | 全部 | 不可分割、該變數的 modification order | 與其他變數的任何順序 |
| `acquire` | load、RMW 的讀 | 之後的操作不會被看成跑到前面 | 對之前的操作沒有約束 |
| `release` | store、RMW 的寫 | 之前的操作不會被看成拖到後面 | 對之後的操作沒有約束 |
| `acq_rel` | RMW | 兩者都有 | 不同變數之間的單一總順序 |
| `seq_cst` | 全部 | acquire/release，加上所有 seq_cst 操作的總順序 | 與較弱操作混用時的直覺 |

用錯位置是未定義行為。把 `memory_order_release` 傳給 load，gcc 會警告：

```text
bad2.c:2:31: warning: invalid memory model for ‘__atomic_load’ [-Winvalid-memory-model]
```

acquire 與 release 都是**單向**的：

```text
     普通操作 a                         普通操作 a
        │ 可以往下穿過                      ✗ 不可往下穿過
  ══ load(acquire) ══                 ══ store(release) ══
        ✗ 不可往上穿過                      │ 可以往上穿過
     普通操作 b                         普通操作 b
```

## relaxed：只要數字，不要順序

正當用途：計數器、進度百分比、產生唯一 ID，或是在別處已有同步的情況。

反例是拿 relaxed 發布資料，[Ch 27](./27-memory-model.md) 的 `publish_rlx` 已經用 TSan 抓過。換 herd7 用 C11 模型判定（`x` 是資料、`y` 是旗標，問 `y==1` 且 `x==0` 是否可能）：

| 旗標的寫入／讀取 | herd7 的 Observation | 結論 |
|---|---|---|
| relaxed / relaxed | `Sometimes 1 3` | 可能看到旗標卻看不到資料 |
| release / relaxed | `Sometimes 1 3` | 可能，**少一邊就沒用** |
| relaxed / acquire | `Sometimes 1 3` | 可能 |
| release / acquire | `Never 0 3` | 不可能 |

`Sometimes 1 3` 表示模型允許的執行中，1 個符合所問的情況、3 個不符合。這張表最重要的一課是中間兩列：acquire 與 release **必須成對**。

## acquire / release：發布與轉手

```text
Thread 0                              Thread 1
data = ...                            while (!ready.load(acquire)) ;
   │ sb                                  │ sb
   ▼                                     ▼
ready.store(1, release) ───sw───►     使用 data
```

凡是「準備好一批資料，然後交給別人」，都適用：設旗標、把節點指標掛進 lock-free 結構、解鎖。

### 真實情境：reference count

`shared_ptr` 這類引用計數，同時示範了 relaxed 與 acq_rel 的正當用法：

```c
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

#ifndef DEC_ORDER
#define DEC_ORDER memory_order_acq_rel
#endif

struct obj {
    atomic_int refs;
    int log[4];                      /* 普通資料：每個 thread 寫自己的格子 */
};

static void put(struct obj *o) {
    /* fetch_sub 回傳舊值；舊值是 1 表示自己是最後一個持有者 */
    if (atomic_fetch_sub_explicit(&o->refs, 1, DEC_ORDER) == 1) {
        int sum = 0;
        for (int i = 0; i < 4; i++) sum += o->log[i];
        printf("最後一個持有者負責釋放，sum = %d\n", sum);
        free(o);
    }
}

struct arg { struct obj *o; int id; };

static void *worker(void *p) {
    struct arg *a = p;
    a->o->log[a->id] = a->id + 1;
    put(a->o);
    return NULL;
}

int main(void) {
    struct obj *o = calloc(1, sizeof *o);
    struct arg args[4];
    pthread_t t[4];
    atomic_init(&o->refs, 1);                          /* main 自己持有一份 */
    for (int i = 0; i < 4; i++) {
        atomic_fetch_add_explicit(&o->refs, 1, memory_order_relaxed);
        args[i] = (struct arg){o, i};
        pthread_create(&t[i], NULL, worker, &args[i]);
    }
    put(o);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    return 0;
}
```

```text
最後一個持有者負責釋放，sum = 10
```

- **增加用 relaxed**：能增加，代表你已經合法持有一份，物件不會消失，也沒有要讀誰的資料。
- **減少用 acq_rel**：release 的部分是「我對物件的寫入，要讓最後釋放的人看到」；acquire 的部分是「如果我是最後一個，我要看到所有人的寫入」。

```text
T1: log[0]=1 ─sb→ fetch_sub(release 面) ──┐ sw
T2: log[1]=2 ─sb→ fetch_sub(release 面) ──┤ sw
                                          ▼
最後一個：               fetch_sub(acquire 面) ─sb→ 讀 log[]、free
```

把 `DEC_ORDER` 改弱，用 TSan 檢查（`-fsanitize=thread -DDEC_ORDER=...`，以 `setarch -R` 執行）：

| DEC_ORDER | 印出的 sum | TSan |
|---|---|---|
| `acq_rel` | 10 | 無警告 |
| `release` | 10 | `reported 4 warnings` |
| `relaxed` | 10 | `reported 4 warnings` |

三個版本印出的答案都對，只有 TSan 分得出來。常見的變形是「減用 release，只有最後一個再補 `atomic_thread_fence(memory_order_acquire)`」，在 ARM 上可以讓非最後的減法便宜一些，見 [Ch 29](./29-fences-x86-arm.md)。

## seq_cst：什麼時候 acquire/release 不夠？

只要協定是「**寫自己的變數，再讀別人的變數**」，就需要 seq_cst。它就是 [Ch 25](./25-store-buffer-reordering.md) 的 SB：

```text
T0: x.store(1, release)          T1: y.store(1, release)
      │  release 對「之後」沒有約束       │
      ▼  所以下面的 load 可以先生效       ▼
    y.load(acquire) → 0              x.load(acquire) → 0
```

沒有任何人讀到對方的寫入，因此一條 sw 都沒有，acquire/release 完全使不上力。herd7 的判定：

| SB 使用的 order | Observation |
|---|---|
| relaxed | `Sometimes 1 3` |
| release / acquire | `Sometimes 1 3` |
| seq_cst | `Never 0 3` |

這在 x86 上真的會出事：Ch 25 的 Peterson 鎖，store 從 seq_cst 改成 release 之後，一千萬次加法少了數千次。

第二種需要 seq_cst 的情況是 **IRIW**（independent reads of independent writes）：兩個 writer 各寫一個變數，兩個 reader 以相反順序讀，問他們能否對「誰先發生」意見相反。

```text
T0: x=1     T1: y=1     T2: 讀 x→1, 讀 y→0     T3: 讀 y→1, 讀 x→0
                        「x 先」               「y 先」
```

C11 模型下，release/acquire 版本是 `Sometimes 1 15`，seq_cst 版本是 `Never 0 15`。x86 與現行 ARMv8 的硬體不會讓 acquire 版本發生，但 POWER 可以，語言標準也允許，所以不能依賴。

### 總順序 S 的正確讀法

標準說：所有 seq_cst 操作（含 fence）存在單一總順序 S，且 S 與各變數的 coherence 順序相容。有兩個限制：

1. **只有 seq_cst 操作在 S 裡**。旁邊的 relaxed 操作不會因為附近有 seq_cst 就變乖。
2. **S 不保證與所有 happens-before 一致**。C++20 起明文如此，混用 seq_cst 與 acquire/release 時可能得到意外結果。

所以「把其中一個改成 seq_cst 保險一下」不是有效策略。要嘛整個協定都用 seq_cst，要嘛畫圖證明較弱的版本正確。

## 底層機制：編譯成什麼？

```c
int  load_rlx(atomic_int *p) { return atomic_load_explicit(p, memory_order_relaxed); }
int  load_acq(atomic_int *p) { return atomic_load_explicit(p, memory_order_acquire); }
int  load_sc (atomic_int *p) { return atomic_load_explicit(p, memory_order_seq_cst); }
void store_rlx(atomic_int *p) { atomic_store_explicit(p, 1, memory_order_relaxed); }
void store_rel(atomic_int *p) { atomic_store_explicit(p, 1, memory_order_release); }
void store_sc (atomic_int *p) { atomic_store_explicit(p, 1, memory_order_seq_cst); }
/* add_rlx / add_ar / add_sc：atomic_fetch_add_explicit 配三種 order */
```

`-O2` 的實際結果（省略載入常數與 `ret`）：

| 操作 | x86-64（gcc 11） | ARMv8.0（gcc 11） | ARMv8.1（gcc 11） |
|---|---|---|---|
| load relaxed | `mov` | `ldr` | `ldr` |
| load acquire | `mov` | `ldar` | `ldar` |
| load seq_cst | `mov` | `ldar` | `ldar` |
| store relaxed | `mov` | `str` | `str` |
| store release | `mov` | `stlr` | `stlr` |
| store seq_cst | **`xchg`** | `stlr` | `stlr` |
| fetch_add relaxed | `lock xadd` | `ldxr`/`stxr` 迴圈 | `ldadd` |
| fetch_add acq_rel | `lock xadd` | `ldaxr`/`stlxr` 迴圈 | `ldaddal` |
| fetch_add seq_cst | `lock xadd` | `ldaxr`/`stlxr` 迴圈 | `ldaddal` |

讀表的重點：

- **x86 上 relaxed、acquire、release 的指令相同**。差別只在編譯器能不能搬動周圍的程式碼。這就是 x86 測不出 order 寫錯的原因。
- **x86 上唯一變貴的是 seq_cst store**，因為唯一放鬆的重排是 store→load。讀取不用付錢。
- **ARMv8 上 acquire 與 seq_cst load 在這裡都是 `ldar`**。ARMv8.3 的 `ldapr` 較弱，足以實作 acquire。clang 18 以 `-march=armv8.3-a` 編譯時，acquire 產生 `ldapr`，seq_cst 產生 `ldar`。

### 量測

單一 thread、無競爭，各做一億次，5 次中位數，機器同時有其他負載，請只看量級：

| 操作 | ns/op |
|---|---|
| load relaxed / seq_cst | 0.78 / 0.68 |
| store relaxed / release | 0.75 / 0.75 |
| store seq_cst（`xchg`） | 3.1 |
| fetch_add relaxed（`lock xadd`） | 2.8 |
| `atomic_thread_fence(seq_cst)`（gcc 產生 `lock or`） | 2.9 |
| `mfence` | 22 |

（編譯時加了 `-falign-loops=32`。沒加時，release store 曾量到 1.7 ns，relaxed 是 0.8 ns，而兩者的機器碼迴圈完全相同。這是迴圈對齊造成的假差異，提醒你別太快相信 microbenchmark。）

結論：在 x86 上，把 load 從 seq_cst 降級沒有指令上的好處；只有**高頻的 store** 值得考慮降成 release。先量測，再降級。

## Release sequence：通知可以經過 RMW 傳遞

引用計數有個細節：最後一個 thread 讀到的值是**前一個** thread 的 `fetch_sub` 寫的，不是更早的那些。那為什麼與所有人都同步了？其一是每個 `fetch_sub` 都是 acq_rel，可以逐棒傳遞。但即使中間的 RMW 是 relaxed，標準也保證它不會打斷。

**Release sequence** 是以某個 release 寫入為首、在 modification order 中連續的一串寫入，後面接的都是 RMW。acquire 讀到這一串中的**任何一個**，都與開頭的 release 同步：

```text
T0: x=1 ─sb→ y.store(1, release) ─┐
                                  │ release sequence
T1:          y.fetch_add(1, relaxed)   ← 1 變 2，沒有打斷
                                  │
T2:          y.load(acquire) 讀到 2 ─sb→ 讀 x，保證是 1
```

| T1 的操作 | herd7：T2 讀到 2 卻看到 x==0？ |
|---|---|
| `fetch_add(1, relaxed)` | `Never 0 9` |
| 讀到 1 後 `store(2, relaxed)` | `Sometimes 1 7`，鏈被打斷 |

還有一個**語言版本差異**：release 之後，由**同一個 thread** 做的普通 store 算不算在內？

- C11 到 C23：算。C23 草案 N3220 的條文仍寫著「由執行 release 的同一個 thread 進行，或是 RMW」。
- C++11 到 C++17：算。**C++20 起不算**（提案 P0982），只剩 RMW。

所以下面這段在 C 有保證，在 C++20 沒有。不要依賴它，第二個 store 也寫成 release 就好：

```c
atomic_store_explicit(&y, 1, memory_order_release);
atomic_store_explicit(&y, 2, memory_order_relaxed);   /* 讀到 2 的人與 release 同步嗎？ */
```

herd7 7.59 的 C 模型把這種情況判定為 `Never`，也就是採用舊規則。工具有自己的模型版本，結論要對照你使用的標準。

## consume：請不要使用

`memory_order_consume` 原意是利用**資料相依**：先讀指標 `p`，再讀 `p->x`，多數硬體本來就會照順序做，不需要 fence。Linux 的 RCU 大量依賴這件事。

但要在語言層級定義「相依」非常困難，因為編譯器會把相依最佳化掉。主流編譯器都放棄，直接當成 acquire。我們的 AArch64 測試也看得到，gcc 11 對 consume 產生的是 `ldar`，不是 `ldr`。

現況：

- **C++26**：採納 P3475R2，正式廢棄（deprecated）。工作草案把它移到 Annex D，規定它「與 `memory_order::acquire` 意義相同」；`std::kill_dependency` 只回傳參數。相依關係的整套定義也從核心條文刪除。
- **C23**：N3220 仍保留 consume 與相關條文。
- **實務**：寫 `acquire`。kernel 開發者則使用 `rcu_dereference()`，那是另一套由 kernel 自行定義的模型。

## Out-of-thin-air：relaxed 的理論黑洞

考慮這個 relaxed 程式，`x` 和 `y` 都從 0 開始：

```text
T0: r0 = x; y = r0;          T1: r0 = y; x = r0;
問：兩個 r0 都是 42，可以嗎？
```

直覺是不可能，42 從哪來？但用候選執行的規則檢查：T0 讀到 T1 寫的 42，T1 讀到 T0 寫的 42，**彼此自圓其說**，沒有違反 coherence。這叫 **out-of-thin-air（OOTA，憑空出現）** 值。

herd7 把這個洞照得很清楚：

```text
Test LB+data Allowed
States 2
0:r0=S8; 1:r0=S8;
0:r0=0; 1:r0=0;
```

`S8` 是一個未定的符號值，意思是「任何值，只要兩邊相同」。換成 `rc11.cat` 模型，只剩 `0, 0`，因為 RC11 直接禁止「程式順序與讀取來源」形成環。

為什麼標準不照做？因為那會連帶禁止合理的行為。以下是沒有相依的版本（LB，load buffering）：

```text
T0: r0 = x; y = 1;           T1: r0 = y; x = 1;       r0 都是 1？
```

C11 模型判定 `Sometimes 1 3`，RC11 判定 `Never 0 3`；而 ARM 架構允許它發生。採用 RC11 就得在 ARM 的 relaxed 存取之間加料。如何只禁止 OOTA、不禁止 LB，至今沒有公認的標準解法。目前的標準用一段文字處理：實作「應該」確保不會算出循環依賴自身的值，並說明硬體與常見編譯器做法不會產生它。

實務結論：你不會在真實機器上遇到 OOTA。它的影響在於 relaxed 程式的形式驗證很困難。

## 對比與取捨

| 需求 | 選擇 | 理由 |
|---|---|---|
| 不確定 | `seq_cst` | 可以用交錯法推理 |
| 發布資料、解鎖 | `release` 配 `acquire` | 一條 sw 就夠 |
| 計數器、統計 | `relaxed` | 沒有要保護的其他資料 |
| 引用計數減少 | `acq_rel` | 既寄出也可能是收件人 |
| 寫自己、讀別人 | `seq_cst` | 需要擋 store→load |
| 指標相依 | `acquire` | consume 已被廢棄 |

降級流程建議：先用 seq_cst 寫對；量測證明它是熱點；畫圖證明較弱的 order 足夠；用 TSan 與 herd7 檢查；最後在註解寫下每個 release 與哪個 acquire 配對。

## 踩雷集錦

1. **「release 會讓寫入立刻被看到」**：不會。它規定順序，不規定速度。任何 order 的 store 都會在合理時間內可見，標準用的是「建議」措辭。
2. **「acquire 能保證讀到最新值」**：不能。要讀到 modification order 的最新值並據此更新，請用 RMW。
3. **「一邊用 release 就夠了」**：看上面的表，`Sometimes`。
4. **「在 x86 上測過了，order 是對的」**：acquire/release/relaxed 的指令一模一樣，測的只是編譯器這次沒有搬動。
5. **「acq_rel 等於 seq_cst」**：SB 與 IRIW 是反例。x86 上 RMW 的指令相同，只是巧合。
6. **「所有操作改 seq_cst 就修好了 race condition」**：order 不會讓兩個操作變成一個。`load` 加 `store` 之間的縫還在。

## 進階：再往深一層

**編譯器會最佳化 atomic 嗎？** 標準允許，例如把連續兩個 relaxed store 合併成一個。主流編譯器目前相當保守，[Ch 27](./27-memory-model.md) 的 `read_twice_atomic` 就老實讀了兩次。但不要依賴「沒有合併」，進度條的中間值理論上可以消失。

**C++ 與 Rust 相同嗎？** Rust 的 atomic 文件說明其模型採用 C++20 的 atomic 規則，而且沒有提供 consume。C 與 C++ 則有上面 release sequence 的差異，混合語言專案要取最嚴格的一方。

**面試題：「為什麼 lock 用 acquire、unlock 用 release？」** 回答時畫圖：unlock 的 release 與下一個 lock 的 acquire 形成 sw，臨界區內的寫入因此 happens before 下一個臨界區。[Ch 31](./31-spinlock.md) 會用這個組合寫出 spinlock。

## 動手練習

1. 寫一個 `stop` 旗標：worker 在迴圈中檢查，main 設定後 join。`relaxed` 夠不夠？如果 worker 離開後還要讀 main 準備的另一個普通變數呢？
2. 把 `refcount.c` 的減法改成 `release`，並在 `== 1` 的分支開頭加上 `atomic_load_explicit(&o->refs, memory_order_acquire)`，用 TSan 檢查。畫圖說明它為什麼成立。
3. 以下 seqlock 風格的片段少了什麼順序？`seq++（relaxed）; data = v; seq++（relaxed）`。列出 reader 可能看到的壞結果。

練習 1 的參考：單純停止時 relaxed 足夠，因為 join 本身提供同步；要讀其他普通資料就需要 release/acquire。練習 2 的參考：acquire load 讀到的值位於所有 `fetch_sub` 的 release sequence 中，因此與每一個 release 同步；我們實測 TSan 沒有警告。

## 本章重點整理

- relaxed 給不可分割，release/acquire 給一條跨 thread 的邊，seq_cst 再加上全體一致的總順序。
- acquire 與 release 要成對，而且要真的讀到那個值。
- 「寫自己、讀別人」的協定需要 seq_cst，因為 release 不約束之後的 load。
- x86 上多數 order 的指令相同，所以正確性必須靠推理與工具，不能靠測試。

## 自我檢核

- [ ] 不看筆記，能否說出引用計數的加為什麼可以 relaxed、減為什麼不行？
- [ ] 能否用一張圖說明 acquire/release 為何救不了 SB？
- [ ] 同事把所有 seq_cst 改成 acq_rel 並說「測試都過」，你會要求看哪些東西？
- [ ] 能否解釋 release sequence 在 C23 與 C++20 的差異？

## 延伸閱讀

### 論文

- **[Repairing Sequential Consistency in C/C++11](https://plv.mpi-sws.org/scfix/paper.pdf)** — Lahav、Vafeiadis、Kang、Hur、Dreyer，PLDI（2017）
  - **核心貢獻**：指出原本 seq_cst 語意與 POWER 編譯方式衝突，提出 RC11 模型；C++20 的修訂受其影響。
  - **讀哪裡**：第 1、2 節的例子；定義部分可對照容器內的 `rc11.cat`。
  - **和本章的關聯**：本章的 RC11 判定結果就來自這個模型。

### 文章

- **[Acquire and Release Semantics](https://preshing.com/20120913/acquire-and-release-semantics/)** — Jeff Preshing（2012）
  - **讀哪裡**：整篇；圖解哪些重排被擋下。
  - **為什麼值得讀**：建立單向屏障的直覺，前提只要讀過 Ch 25。

### 官方文件

- **[C++ 工作草案 [atomics.order]](https://eel.is/c++draft/atomics.order)**
  - **讀哪裡**：第 1 段各 order 定義、第 4 到 7 段總順序 S 與註解、第 8 到 10 段 out-of-thin-air。
- **[P3475R2: Defang and deprecate memory_order::consume](https://open-std.org/JTC1/SC22/WG21/docs/papers/2025/p3475r2.pdf)** — Hans Boehm（2025）
  - **讀哪裡**：前兩頁的 Rationale；後面的條文修改可跳過。
- **[P0982R1: Weaken release sequences](https://open-std.org/Jtc1/sc22/wg21/docs/papers/2018/p0982r1.html)** — Boehm、Giroux、Vafeiadis（2018）
  - **能學到什麼**：為什麼同 thread 的 relaxed store 被移出 release sequence。

順序也可以獨立於 atomic 操作之外，寫成單獨的 fence。下一章看它的配對規則，以及 ARM 上真正執行的是什麼。

→ [Ch 29 Fence，以及 x86 與 ARM 的差異](./29-fences-x86-arm.md)
