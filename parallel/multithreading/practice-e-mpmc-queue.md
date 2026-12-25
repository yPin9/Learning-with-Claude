# 練習 E：MPMC queue

> **目標**：把 Ch 35–39 學到的東西拼起來，實作 Dmitry Vyukov 的有界 MPMC queue，用壓力測試證明它不遺失、不重複、不亂序，再親手讓它「卡住」，說清楚它為什麼嚴格來說不是 lock-free。

> **環境**：WSL2 Ubuntu 22.04，gcc 11.4.0，AMD Ryzen 7 5700G。旗標 `g++ -std=c++20 -Wall -Wextra -O2 -g -pthread`。TSan 以 `setarch -R` 執行（[Ch 0](./00-environment-setup.md)）。

## 背景與動機

你在寫 thread pool（[練習 B](./practice-b-thread-pool.md)），任務佇列成了瓶頸：多個執行緒放工作、多個執行緒拿工作，全部搶同一把鎖。你手上的選項各有缺點：

- [Ch 36](./36-spsc-ring-buffer.md) 的 ring buffer 很快，但只能一對一。
- [Ch 38](./38-michael-scott-queue.md) 的 MS queue 不限執行緒數，但每筆要配置節點，還得搬出 [Ch 39](./39-memory-reclamation.md) 的回收機制。

**MPMC**（multi-producer multi-consumer）的有界陣列版介於兩者之間：記憶體一次配置好，不需要回收，也沒有 ABA。Vyukov 在 2010 年公開的設計非常受歡迎，Rust 標準函式庫的有界 channel 就是以它為基礎。

### 核心想法：每一格都有自己的號碼牌

SPSC 的格子何時可寫、何時可讀，看 head 與 tail 就知道。多個 producer 時行不通：tail 前進只代表**有人佔了**這一格，不代表資料**已經寫好**。Vyukov 的解法是每格附一個序號 `seq`，讓格子自己說明狀態：

```text
佔位：enqueue_pos / dequeue_pos 像取號機，用 CAS 抽一張票 pos
落點：第 pos 張票對應第 pos % 容量 格

格子的 seq            意義
seq == pos            等著「第 pos 張 push 票」來寫
seq == pos + 1        寫好了，等著「第 pos 張 pop 票」來讀
seq == pos + 容量     讀完了，等著下一輪的 push 票
```

以容量 4 的第 0 格為例，`seq` 的一生是：

```text
0 ──push #0──► 1 ──pop #0──► 4 ──push #4──► 5 ──pop #4──► 8 ...
```

## 任務規格

實作 `mpmc.hpp`：

```cpp
template <class T> class MpmcQueue {
public:
    explicit MpmcQueue(std::size_t capacity);
    bool try_push(T v);              // 成功 true；滿了 false
    std::optional<T> try_pop();      // 空的回傳 nullopt
};
```

| 項目 | 要求 |
|---|---|
| 執行緒 | 任意多個執行緒同時呼叫兩個函式 |
| 容量 | 必須是 2 的次方且 ≥ 2，否則丟 `std::invalid_argument` |
| 型別 | 支援只能 move 的型別，如 `std::unique_ptr<int>`；可以要求 `T` 能預設建構，且 move 不丟例外 |
| 順序 | 同一個 producer 放入的元素，被取出的順序與放入相同 |
| 禁止 | mutex、condition variable、semaphore、`atomic_thread_fence` |
| 記憶體 | 建構之後 queue 本身不再配置記憶體 |
| memory order | 不可以全部使用預設的 seq_cst；每一處都要能說明理由 |
| 驗收 | 壓力測試、TSan、ASan + UBSan 全部通過 |

禁止 standalone fence 有實際理由：TSan 不支援它（[Ch 19](./19-thread-sanitizer.md)），用了就會有誤報，無法拿 TSan 當驗收標準。

**為什麼容量至少是 2？** 容量為 1 時，「寫好了」是 `pos + 1`，「讀完了」是 `pos + 容量`，也是 `pos + 1`，兩種狀態無法區分。

## 期望輸出範例

```text
輸入：./test 300000
輸出：
單執行緒測試通過
壓力測試通過：不遺失、不重複、各 producer 順序正確
```

```text
邊界輸入：MpmcQueue<int> q(3)
輸出：丟出 std::invalid_argument
```

## 如果你卡住了

1. **不知道從哪裡開始**：先忘掉多執行緒，用紙筆把容量 2 的 queue 走過 push、push、push（滿）、pop、push，每一步寫下兩格的 `seq`。
2. **CAS 成功了，資料要何時發布？** 抽到票只代表格子是你的。別人看的是 `seq`，不是 `enqueue_pos`。
3. **`seq` 和 `pos` 比較有三種結果**：相等、`seq` 較小、`seq` 較大。各代表什麼？哪一種該重試，哪一種該放棄？
4. **比較時索引會溢位嗎？** 用減法後轉成有號數判斷正負，不要直接用 `<`。
5. **TSan 報 `value` 上的 data race**：找出寫 `value` 與讀 `value` 之間，靠哪個變數的 release/acquire 相連。相反方向（讀完到下一輪覆寫）也需要一對。

## 實作步驟建議

### Step 1：資料結構

定義 `Cell { std::atomic<std::size_t> seq; T value; }`，建構時把第 i 格的 `seq` 設為 i。把兩個 `pos` 放在不同的 cache line。

### Step 2：單執行緒版的 push 與 pop

用 load 與 store 寫出三種比較結果的處理。讓空、滿、FIFO 與反覆繞圈的測試通過。

### Step 3：用 CAS 抽票

把「`pos` 加一」換成 `compare_exchange_weak`。失敗時 `pos` 會被更新成最新值，直接重試。

### Step 4：決定 memory order

先全部用 seq_cst 讓測試通過，再逐一放寬。每放寬一個，寫一句話說明為什麼足夠，並用 TSan 跑一次。

### Step 5：壓力測試

沿用 [Ch 38](./38-michael-scott-queue.md) 的 `stress.hpp`，它會檢查三件事：不遺失、不重複、每個 consumer 看到的同一 producer 流水號只增不減。測試小容量（2）與大容量（1024），以及 1×1、4×4、7×1、1×7。

### Step 6：讓它卡住

在 push 的 CAS 之後、發布之前加一個暫停點，用 semaphore 停住一個 producer，觀察其他執行緒還能不能前進。寫下你的結論，再看解答。

## 測試用例

| 輸入 | 預期 | 說明 |
|---|---|---|
| 容量 4，連續 push 4 次再 push | 前四次 `true`，第五次 `false` | 滿 |
| 空的 queue 呼叫 `try_pop` | `nullopt` | 空 |
| 容量 4，填滿再清空，重複 1000 次 | 順序與放入相同 | 反覆繞圈 |
| 容量 0、1、3、100 | `std::invalid_argument` | 非法容量 |
| `std::unique_ptr<int>`，解構時還有剩餘 | ASan 無洩漏 | 只能 move 的型別 |
| 容量 2，4 個 producer、4 個 consumer | 不遺失、不重複、不亂序 | 競爭最激烈 |
| 容量 1024，7×1 與 1×7 | 同上 | 不對稱負載 |

測試程式：

```cpp
// test.cpp
#include <memory>
#include <string>
#include "../38/stress.hpp"
#include "mpmc.hpp"
int main(int argc, char** argv) {
    std::uint32_t n = argc > 1 ? std::atoi(argv[1]) : 30'000;
    for (std::size_t bad : {0, 1, 3, 100}) {                      // 非法容量
        bool threw = false;
        try { MpmcQueue<int> q(bad); } catch (const std::invalid_argument&) { threw = true; }
        CHECK(threw);
    }
    MpmcQueue<std::string> q(4);
    for (int round = 0; round < 1000; round++) {                  // 單執行緒：空、滿、FIFO、反覆繞圈
        CHECK(!q.try_pop());
        for (int i = 0; i < 4; i++) CHECK(q.try_push(std::to_string(round + i)));
        CHECK(!q.try_push("overflow"));
        for (int i = 0; i < 4; i++) CHECK(*q.try_pop() == std::to_string(round + i));
    }
    MpmcQueue<std::unique_ptr<int>> mv(2);                        // 只能 move 的型別
    CHECK(mv.try_push(std::make_unique<int>(5)));
    CHECK(**mv.try_pop() == 5);
    CHECK(mv.try_push(std::make_unique<int>(6)));                 // 留在裡面，解構時要釋放
    std::puts("單執行緒測試通過");

    for (std::size_t cap : {2, 8, 1024})
        for (auto [p, c] : {std::pair{1, 1}, {4, 4}, {7, 1}, {1, 7}}) {
            MpmcQueue<std::uint64_t> mq(cap);
            queue_stress(p, c, n, [&](int, std::uint64_t v) { return mq.try_push(v); }, [&](int) { return mq.try_pop(); });
        }
    std::puts("壓力測試通過：不遺失、不重複、各 producer 順序正確");
}
```

`#include` 路徑假設 `35/`、`38/` 與 `e/` 是相鄰目錄，請依你的位置調整。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考實作</summary>

```cpp
// mpmc.hpp
#pragma once
#include <atomic>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <stdexcept>
#include <type_traits>
#include <utility>
struct NoHook { void operator()() const {} };

template <class T> class MpmcQueue {
    // 佔到格子之後若丟出例外，那一格就永遠不會發布，整個 queue 卡死
    static_assert(std::is_nothrow_move_assignable_v<T> && std::is_nothrow_move_constructible_v<T>);
    struct Cell { std::atomic<std::size_t> seq; T value; };
    const std::size_t mask;
    const std::unique_ptr<Cell[]> cells;
    alignas(64) std::atomic<std::size_t> enqueue_pos{0};
    alignas(64) std::atomic<std::size_t> dequeue_pos{0};
    char pad[64 - sizeof(std::atomic<std::size_t>)];   // 避免後面的物件共用 dequeue_pos 的 line

    static std::size_t checked(std::size_t cap) {
        if (cap < 2 || !std::has_single_bit(cap)) throw std::invalid_argument("容量必須是 2 的次方且至少為 2");
        return cap;
    }
public:
    explicit MpmcQueue(std::size_t cap) : mask(checked(cap) - 1), cells(new Cell[cap]()) {
        for (std::size_t i = 0; i < cap; i++) cells[i].seq.store(i, std::memory_order_relaxed);
    }
    MpmcQueue(const MpmcQueue&) = delete;

    template <class Hook = NoHook> bool try_push(T v, Hook after_claim = {}) {
        std::size_t pos = enqueue_pos.load(std::memory_order_relaxed);                      // P1
        for (;;) {
            Cell& c = cells[pos & mask];
            std::size_t seq = c.seq.load(std::memory_order_acquire);                        // P2
            auto diff = static_cast<std::intptr_t>(seq - pos);
            if (diff == 0) {                                         // 這一格正等著第 pos 張票
                if (enqueue_pos.compare_exchange_weak(pos, pos + 1, std::memory_order_relaxed)) {   // P3 佔位
                    after_claim();                                   // 測試用的暫停點
                    c.value = std::move(v);
                    c.seq.store(pos + 1, std::memory_order_release); // P4 發布
                    return true;
                }                                                    // CAS 失敗時 pos 已更新成新值
            } else if (diff < 0) {
                return false;                                        // 上一輪的資料還沒被取走：滿
            } else {
                pos = enqueue_pos.load(std::memory_order_relaxed);   // 這張票已被別人用掉，換新的
            }
        }
    }
    template <class Hook = NoHook> std::optional<T> try_pop(Hook after_claim = {}) {
        std::size_t pos = dequeue_pos.load(std::memory_order_relaxed);                      // C1
        for (;;) {
            Cell& c = cells[pos & mask];
            std::size_t seq = c.seq.load(std::memory_order_acquire);                        // C2
            auto diff = static_cast<std::intptr_t>(seq - (pos + 1));
            if (diff == 0) {
                if (dequeue_pos.compare_exchange_weak(pos, pos + 1, std::memory_order_relaxed)) {   // C3
                    after_claim();
                    std::optional<T> v(std::move(c.value));
                    c.seq.store(pos + mask + 1, std::memory_order_release);                 // C4 歸還給下一輪
                    return v;
                }
            } else if (diff < 0) {
                return std::nullopt;                                 // 還沒發布：空，或 producer 停在半路
            } else {
                pos = dequeue_pos.load(std::memory_order_relaxed);
            }
        }
    }
};
```

```text
$ g++ -std=c++20 -Wall -Wextra -O2 -g -pthread test.cpp -o test && ./test 300000
單執行緒測試通過
壓力測試通過：不遺失、不重複、各 producer 順序正確
$ setarch -R ./test_tsan      # 連跑三次，沒有任何報告
$ ./test_asan                 # -fsanitize=address,undefined，沒有任何報告
```

### 每個 memory order 為什麼足夠

| 位置 | order | 理由 |
|---|---|---|
| P1、C1 讀 pos | relaxed | 只是猜測，猜錯會被 P2 的比較或 CAS 發現 |
| P2 讀 seq | acquire | 配對 C4。看到格子已歸還，才保證上一輪的 consumer 讀完了 `value` |
| P3 CAS | relaxed | 要的是「每張票只有一人抽到」，這由 RMW 的不可分割性保證；資料不靠它傳遞 |
| P4 寫 seq | release | 發布 `value`，配對 C2 |
| C2 讀 seq | acquire | 配對 P4，看到「寫好了」就看得到 `value` |
| C3 CAS | relaxed | 同 P3 |
| C4 寫 seq | release | 保證我對 `value` 的讀取先於下一輪覆寫，配對 P2 |

和 SPSC 一樣有兩對 release/acquire：一對送資料過去，一對把空格送回來。差別是同步從全域的 head/tail 搬到了**每一格自己的 `seq`**。

P2 看到 `seq == pos` 之後、P3 成功之前，格子的狀態會不會改變？不會。只有抽到第 pos 張票的人能把 `seq` 從 pos 改成 pos + 1，而那張票還沒被抽走，否則 P3 會失敗。`pos` 是 64-bit 且只增不減，實務上也不會有 ABA。

### Linearization point

| 結果 | 生效點 |
|---|---|
| push 成功 | P4 寫入 `seq`：從這一刻起資料才可能被取走 |
| pop 成功 | C3 成功的 CAS |
| 回報滿或空 | P2 或 C2 的 load，但**意義較弱**，見下 |

### 為什麼它不是 lock-free

把一個 producer 停在 P3 與 P4 之間：

```cpp
// stall.cpp
#include <cstdio>
#include <semaphore>
#include <thread>
#include "../35/lincheck.hpp"
#include "mpmc.hpp"
int main() {
    MpmcQueue<int> q(4);
    std::binary_semaphore claimed{0}, resume{0};
    std::thread a([&] { q.try_push(1, [&] { claimed.release(); resume.acquire(); }); });
    claimed.acquire();
    std::puts("A 佔了第 0 格，還沒發布就停住");
    int ok = 0;
    for (int v : {2, 3, 4}) ok += q.try_push(v);
    std::printf("B 依序 push 2、3、4：成功 %d 次\n", ok);
    bool popped = false;
    for (int i = 0; i < 1'000'000 && !popped; i++) popped = q.try_pop().has_value();
    std::printf("C 試了一百萬次 pop：%s\n", popped ? "拿到了" : "全部回報空的，雖然裡面有三筆已完成的資料");
    std::printf("B 再 push 5：%s\n", q.try_push(5) ? "成功" : "失敗（滿了）");
    resume.release();
    a.join();
    std::printf("A 醒來並發布後：");
    while (auto v = q.try_pop()) std::printf("%d ", *v);
    std::printf("\n");

    using enum Op::Kind;                    // 把上面的情節寫成歷史，交給 Ch 35 的檢查器
    report("歷史：A 的 push(1) 進行中，B 的 push(2) 完成，之後 C 的 pop 說空的",
           {{0, 0, Enq, 1, 0, 7}, {1, 0, Enq, 2, 1, 2}, {2, 0, Deq, EMPTY, 3, 4}});
}
```

```text
A 佔了第 0 格，還沒發布就停住
B 依序 push 2、3、4：成功 3 次
C 試了一百萬次 pop：全部回報空的，雖然裡面有三筆已完成的資料
B 再 push 5：失敗（滿了）
A 醒來並發布後：1 2 3 4 
歷史：A 的 push(1) 進行中，B 的 push(2) 完成，之後 C 的 pop 說空的
  sequentially consistent? 是： [T2 p.deq()=EMPTY] [T0 p.enq(1)] [T1 p.enq(2)]
  linearizable?            否
```

[Ch 35](./35-progress-linearizability.md) 的試金石是「把任一執行緒永遠停在任一行，其他人還做得完嗎」。這裡 A 停住之後：

1. 所有 consumer 都拿不到東西，因為下一張 pop 票對應第 0 格，而它還沒發布。後面三筆完好的資料也拿不出來。
2. 填滿之後，所有 producer 也放不進東西。

**整個系統不再前進，只因為一個執行緒停住**，所以它是 blocking。程式碼裡一把鎖都沒有，但「佔了格子還沒發布」就是一把藏起來的、只鎖一格的鎖。Vyukov 自己在發表時就說明，它不具備正式定義上的 lock-free 進度保證，只是沒有用鎖實作。Rust 嵌入式函式庫 `heapless` 也因為這一點，把以它為基礎的 `mpmc` 標為 deprecated。

有人會說：`try_pop` 立刻就返回了，沒有卡住啊。沒錯，每次**呼叫**都會結束，但它回傳的「空」並不符合規格。檢查器的判定說明了這一點：B 的 push(2) 早已完成，而且沒有人取走，之後的 pop 卻說是空的，這**不是 linearizable**。兩種說法是同一件事的兩面：

- 把 `nullopt` 解讀成「queue 是空的」：操作會結束，但答案不 linearizable。
- 把 `nullopt` 解讀成「現在拿不到，請重試」：語意正確，但重試迴圈可能永遠等下去，是 blocking。

### 那它還能用嗎？

能，而且很常用。A 停住的窗口只有幾道指令，被換下 CPU 的機率低，醒來後就恢復正常。需要小心的是：

- **即時系統或 signal handler**：高優先權 consumer 若自旋等待被它搶佔的 producer，會永遠等不到，也就是 priority inversion（[Ch 11](./11-deadlock-liveness.md)）。
- **執行緒可能在中途被殺掉**：那一格永遠不會發布。
- **用「pop 失敗」判斷工作做完了**：可能漏掉已完成的資料。結束條件請另外用計數判斷，我們的壓力測試就是這樣寫的。

`static_assert` 要求 move 不丟例外，也是同一個理由：佔位之後丟例外，等於永遠停在那裡。

### 確認測試抓得到錯

把 P4 的 release 改成 relaxed，TSan 立刻報告：

```text
WARNING: ThreadSanitizer: data race       （節錄）
  Read of size 8 at 0x7b0800000028 by thread T2:
  Previous write of size 8 at 0x7b0800000028 by thread T1:
    #0 bool MpmcQueue<unsigned long>::try_push<NoHook>(unsigned long, NoHook) mpmc.hpp:42
```

</details>

## 效能比較

四種 queue 都用同一套驅動程式：N 個 producer、N 個 consumer，總共傳 400,000 筆 `long`，遇到滿或空就 `yield`，重複 7 次取中位數。有界的兩種容量都是 1024。two-lock 來自 Ch 38，「MS + HP」是 Ch 39 接上 hazard pointer 的版本。

```text
P x C            Vyukov   mutex ring     two-lock      MS + HP   (每筆 ns，中位數)
1 x 1               5.0         46.8         76.6         99.2
2 x 2              37.1         58.1        134.0         91.7
4 x 4              66.5         80.1        152.2        138.1
8 x 8              85.4         95.3        161.5        151.3
```

低負載時連跑三輪，排名大致穩定；只有 8×8 的 Vyukov 與 mutex ring 互有勝負（其中一輪是 111.9 對 94.3）。讀這張表時注意：

- **1×1 時優勢最大**，因為幾乎沒有 CAS 失敗，也不進 kernel。
- **執行緒越多，每筆越貴**。所有 producer 仍在搶同一個 `enqueue_pos`，這是無法靠換寫法消除的熱點。[Ch 41](./41-scalable-design.md) 的分片才是根本解法。
- **有界陣列版普遍勝過鏈結串列版**，連一把 mutex 的 ring 也贏過 two-lock 與 MS queue。合理的解釋是省掉每筆的節點配置與指標追逐，這裡沒有單獨量測驗證。

機器忙碌時結果會大幅變動：我們在 load average 20 到 25 之間跑過兩輪，4×4 的 Vyukov 一輪是 39 ns，另一輪是 226 ns。被換下 CPU 的執行緒剛好佔著格子時，其他人就得等，這正是「不是 lock-free」在效能上的樣子（這是推論，沒有追蹤排程事件證實）。

想自己重現，驅動程式的核心是：

```cpp
// 每個 producer；consumer 對稱，改呼叫 try_pop
start.arrive_and_wait();                     // std::barrier，讓全部執行緒同時起跑
for (int j = 0; j < kTotal / pairs; j++)
    while (!q.try_push(j)) std::this_thread::yield();
```

## 延伸挑戰（加分）

- **阻塞版**：加上 `push()` 與 `pop()`，用 C++20 的 `atomic::wait` 等待該格的 `seq` 改變。每次發布都 `notify_all` 會付出多少成本？能否只在有人等待時才通知？
- **消除格子之間的 false sharing**：把 `Cell` 對齊到 64 bytes 再量一次。吞吐量變好還是變差？記憶體用量多了幾倍？
- **ticket 版**：把 CAS 換成 `fetch_add`，抽到票的人一定要等到自己的格子可用。它在高競爭下會更快嗎？`try_push` 還做得出來嗎？
- **批次 pop**：一次 CAS 抽走連續 k 張票。要先檢查幾格的 `seq`？
- **接回練習 B**：把 thread pool 的佇列換成你的版本，並處理「pop 說空的，但其實有工作」的關閉問題。

## 自我檢核

- [ ] 合上書，能否寫出 `seq` 的三種狀態與各自的轉換？
- [ ] 能否說明兩個 `pos` 的 CAS 為什麼可以 relaxed，而 `seq` 不行？
- [ ] 能否用一個停住的執行緒說服同事「沒有 mutex 不等於 lock-free」？
- [ ] 能否指出自己的實作和參考解答的差異，並說明各自的取捨？
- [ ] 把 P2 的 acquire 改成 relaxed，你能預測 TSan 會抱怨哪兩次存取嗎？動手驗證。

## 延伸閱讀

- **[Simple and efficient bounded MPMC queue](https://groups.google.com/g/lock-free/c/-bqYlfbQmH0)** — Dmitry Vyukov，lock-free 論壇（2010）
  - **讀哪裡**：整篇，含原始程式碼與作者對進度保證的說明。
  - **注意**：網路上許多文章與原始碼註解引用 `1024cores.net` 的介紹頁。我們在 2026 年 12 月查證時，該網址會轉址到不相關的網站，請不要點進去，以這篇原始貼文為準。
- **[Rust 標準函式庫 `mpmc/array.rs`](https://doc.rust-lang.org/src/std/sync/mpmc/array.rs.html)**
  - **讀哪裡**：開頭的說明與 `start_send`、`write` 兩個函式。看它怎麼把「佔位」與「寫入」拆開，並加上阻塞等待。不會 Rust 也能對照 `stamp` 與本練習的 `seq`。
- **[heapless `mpmc` 模組說明](https://docs.rs/crate/heapless/0.9.3/source/src/mpmc.rs)**
  - **讀哪裡**：檔案開頭的 Deprecation 段落，說明搶佔式環境下的實際影響。

Part 6 到此結束。你已經看過好幾次「理論上該快、實測卻不快」的結果，下一個 Part 就專門處理這件事：用工具找出時間花在哪裡。

→ [Ch 40 False sharing 與鎖競爭的量測](./40-false-sharing-contention.md)
