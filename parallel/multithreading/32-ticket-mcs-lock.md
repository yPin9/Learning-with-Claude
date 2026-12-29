# Ch 32 — Ticket lock 與 MCS lock

> **目標**：做出兩種先到先得的鎖，說明 MCS 如何讓每個等待者只看自己的 cache line，並用數據看到公平鎖在執行緒多於 CPU 時怎麼崩壞。

> **環境**：WSL2 Ubuntu 22.04、g++ 11.4、AMD Ryzen 7 5700G（8 核 16 緒，單一 NUMA node）。`lockbench.cpp` 與 `locks.hpp` 來自 [Ch 31](./31-spinlock.md)。

## 為什麼需要這個？

[Ch 31](./31-spinlock.md) 的 TTAS 與退避都不公平：解鎖瞬間誰手快誰拿到。剛解鎖的核心手上還握著 cache line，佔盡優勢，可能連續搶到很多次，其他人則一直等。這是 [Ch 11](./11-deadlock-liveness.md) 講過的 starvation（飢餓）。

在幾十到上百核的機器上，這不只是「不好看」。Linux 早期的 x86 spinlock 就有這種問題，因此 2.6.25（2008）改成 ticket lock。公平之後又發現新的瓶頸：所有等待者盯著同一條 cache line。4.2（2015）的 x86 再換成以 MCS 為基礎的 qspinlock。本章照著這條歷史走一遍。

## 先建立直覺

**Ticket lock 是銀行的叫號機。** 進門抽一張號碼，抬頭看螢幕，叫到你才上前。公平，但每次跳號，全部的人都要抬頭看一次螢幕。

**MCS lock 是排隊時拍前後的肩膀。** 你只記得自己前面是誰；前面的人辦完，回頭拍你一下。其他人完全不受打擾。

```text
Ticket：          serving=7
             ↗    ↑    ↑    ↖        跳號時，全部副本失效、全部重讀
          等8    等9   等10   等11

MCS：   持鎖 ──→ [等] ──→ [等] ──→ [等] ←─ tail
              拍肩膀：一次只動到一個人的 cache line
```

> 需要 [Ch 24](./24-cache-coherence.md) 的 Shared / Modified 狀態，以及 [Ch 28](./28-memory-orders.md) 的 acquire / release。

## 兩把鎖的實作

```cpp
// locks2.hpp — Ch 32
#pragma once
#include "locks.hpp"

struct TicketLock {
    std::atomic<uint32_t> next{0};       // 下一張要發的號碼
    std::atomic<uint32_t> serving{0};    // 目前叫到幾號
    void lock() {
        uint32_t me = next.fetch_add(1, std::memory_order_relaxed);
        while (serving.load(std::memory_order_acquire) != me) _mm_pause();
    }
    void unlock() {                      // 只有持鎖者會寫 serving，不需要 RMW
        serving.store(serving.load(std::memory_order_relaxed) + 1,
                      std::memory_order_release);
    }
};

struct McsLock {
    struct alignas(64) Node {            // 每個等待者一個，各占一條 cache line
        std::atomic<Node*> next{nullptr};
        std::atomic<bool>  wait{false};
    };
    std::atomic<Node*> tail{nullptr};

    void lock(Node& me) {
        me.next.store(nullptr, std::memory_order_relaxed);
        me.wait.store(true, std::memory_order_relaxed);
        Node* prev = tail.exchange(&me, std::memory_order_acq_rel);   // (1) 排到隊尾
        if (prev == nullptr) return;                                  // 前面沒人
        prev->next.store(&me, std::memory_order_release);             // (2) 告訴前一位我在你後面
        while (me.wait.load(std::memory_order_acquire)) _mm_pause();  // (3) 只看自己的 node
    }
    void unlock(Node& me) {
        Node* succ = me.next.load(std::memory_order_acquire);
        if (succ == nullptr) {
            Node* expected = &me;
            if (tail.compare_exchange_strong(expected, nullptr,
                    std::memory_order_release, std::memory_order_relaxed))
                return;                                               // 真的沒有人
            // 有人做完 (1) 但還沒做 (2)：等他把 next 填好
            while ((succ = me.next.load(std::memory_order_acquire)) == nullptr) _mm_pause();
        }
        succ->wait.store(false, std::memory_order_release);           // 交棒
    }
};

struct McsAdapter {                      // 讓 MCS 也有 lock()/unlock()，供 benchmark 用
    McsLock m;                           // 限制：同一執行緒不可同時持有兩把
    static McsLock::Node& node() { thread_local McsLock::Node n; return n; }
    void lock()   { m.lock(node()); }
    void unlock() { m.unlock(node()); }
};
```

### Ticket lock 逐行看

- `next.fetch_add(1)` 是抽號碼。它是 atomic RMW，不會重號，而且**每人一定只做一次**，不像 TAS 要反覆重試。用 relaxed 就夠：抽號碼只要求不重複，資料的可見性由 `serving` 負責。
- `serving` 只有持鎖者會寫，所以「讀出來加一再寫回」不需要 RMW；release 把臨界區的寫入交給下一位。
- 32 位元號碼會繞回 0。因為只比較「是否相等」，只要同時等待的人數少於 2³²，繞回沒有影響。

它的成本藏在 `serving`。解鎖寫一次，N 個等待者的副本全部失效，接著 N 個核心都要重新讀取，但其中只有一個人是真的輪到。這叫 cache 廣播：**每次交接的 coherence 流量和等待人數成正比**。

### MCS lock 逐行看

MCS 是作者 Mellor-Crummey 與 Scott 的縮寫。等待者帶著自己的 node 排成鏈結串列，鎖本身只有一個 `tail` 指標。

```text
(1) B 執行 tail.exchange(&B)，得知前一位是 A        tail → B，A.next 還是空的
(2) B 寫 A.next = &B                               A → B
(3) B 在 B.wait 上自旋                              B 只讀自己的 cache line
    A 解鎖：看 A.next，是 B，寫 B.wait = false       只讓 B 的一條 line 失效
```

解鎖有一個微妙之處：A 看到 `next` 是空的，有兩種可能。

- 真的沒人：CAS 把 `tail` 從 A 改回空，成功就結束。
- 有人做完 (1) 但還沒做 (2)：`tail` 已經不是 A，CAS 失敗。這時一定要等對方把 `next` 填好，否則他會永遠等下去。

由於 `(1)` 的 `exchange` 決定了先後，排隊順序嚴格先到先得。每次交接的 coherence 流量是**固定的**，和等待人數無關，這叫本地自旋（local spinning）。

代價是介面：`lock` 和 `unlock` 都要傳入同一個 node，而且 node 在整個持鎖期間必須有效。放在 stack 上通常最方便：

```cpp
McsLock m;
{
    McsLock::Node me;      // 每次上鎖都要有自己的 node，解鎖後才能離開 scope
    m.lock(me);
    // ... 臨界區 ...
    m.unlock(me);
}
```

兩把鎖都用 `lockbench` 的 TSan 版跑過，沒有報告，互斥檢查（各 thread 次數總和等於計數器）也通過。

## 實測一：每個 thread 都有自己的 CPU

條件同 Ch 31：每個 thread 綁在不同的實體核心，中位數，單位百萬次上鎖／秒。TTAS 指加了 `pause` 的版本：

| 執行緒數 | TTAS | Ticket | MCS | `pthread_mutex` |
|---|---|---|---|---|
| 1 | 17.3 | 15.9 | 15.2 | 12.6 |
| 2 | 17.9 | 16.6 | 22.2 | 16.1 |
| 4 | 12.8 | 8.4 | 12.3 | 13.2 |
| 8 | 6.9 | **2.9** | **10.4** | 9.8 |

8 個 thread 時的公平程度（最忙的 thread 次數 ÷ 最閒的，1 表示完全平均）：

| TTAS | 退避 | Ticket | MCS | `pthread_mutex` |
|---|---|---|---|---|
| 1.60 | 1.29 | **1.01** | **1.01** | 1.11 |

- **Ticket 隨人數急遽變慢**：2 到 8 個 thread 掉到不足五分之一，符合「每次交接通知所有人」的預期。
- **MCS 下降平緩**：8 個 thread 時是 ticket 的三倍多，這就是本地自旋的價值。
- **兩者都幾乎完全公平**。
- 不公平的程度和時機有關：量測 50 ms 夠長，搶鎖的運氣會互相抵銷。在有背景負載時，我量到 TTAS 的比值可以到 3 以上。

這些數字是挑機器閒置時量的。**這個前提非常關鍵**：另一輪量測剛好有其他程式占用部分核心，8 個 thread 的中位數變成 ticket 0.56、MCS 1.5，而 mutex 仍有 9.5。沒有改任何程式碼，只是有人來分 CPU。

## 底層機制：為什麼公平鎖怕搶占？

現在讓 thread 數超過 CPU 數，也就是 oversubscription（超額訂閱）。只給 4 顆 CPU，跑 4、5、8 個 thread：

6 次的中位數，單位百萬次上鎖／秒：

| 執行緒數（4 顆 CPU） | TTAS | Ticket | MCS | `pthread_mutex` |
|---|---|---|---|---|
| 4 | 12.7 | 9.4 | 13.3 | 13.7 |
| **5** | 10.3 | **0.43** | **0.46** | 12.7 |
| 8 | 7.3 | 0.39 | 0.32 | 11.8 |

```text
4 → 5 個 thread
Ticket  ███████████████████ 9.4   →  ▉ 0.43
MCS     ██████████████████████████▌ 13.3  →  ▉ 0.46
mutex   ███████████████████████████▍ 13.7  →  █████████████████████████▍ 12.7
```

**只多了一個 thread**，公平鎖的吞吐量就掉到二十分之一以下，mutex 幾乎沒有感覺。連「公平」都不見了：8 個 thread 時最忙與最閒的次數比超過 2000 倍，因為短短 100 ms 內，有些 thread 幾乎沒排到 CPU。

原因可以畫出來。公平鎖規定下一位**一定是**某個特定的 thread，不管它現在有沒有在 CPU 上：

```text
4 顆 CPU，8 個 thread，順序 A B C D E F G H

CPU 上：  A（持鎖） B  C  D
不在 CPU：E F G H

A→B→C→D 交接很快。D 解鎖，輪到 E，但 E 不在 CPU 上。
CPU 上的 A B C D 又排到了 E 後面，全部在空轉，直到時間片用完，
排程器才換 E 上來。每輪到一個不在場的人，就浪費掉一段時間片。
```

TTAS 不會這樣：鎖一放開，**正好在 CPU 上**的人就能拿走。不公平在這裡成了優點。這個現象在佇列中有人被搶占時叫 lock waiter preemption，和 Ch 31 的 lock holder preemption 是兩件事。前者只有公平鎖會有，所以公平鎖受的傷害加倍。

這也解釋了 mutex 為什麼選擇不公平：[Ch 34](./34-glibc-mutex-condvar.md) 會看到 glibc 解鎖時先放開再叫人，讓在場的人能插隊。

## Linux 的 qspinlock 簡介

kernel 持有 spinlock 時會關閉搶占，所以公平鎖在裸機上可行。但 MCS 直接搬進 kernel 有兩個障礙：`spinlock_t` 必須維持 4 bytes（它嵌在無數結構裡），而且 `spin_unlock` 的介面沒有地方傳 node。qspinlock 的解法是：

```text
32 位元（NR_CPUS < 16K 時）
┌──────────────────────────┬─────────┬────────┐
│ tail：CPU 編號 + 巢狀層級   │ pending │ locked │
│          16 bits          │  8 bits │ 8 bits │
└──────────────────────────┴─────────┴────────┘
```

- **node 改放在 per-CPU 陣列**。持有 spinlock 的程式不會被搬到別的 CPU，最多巢狀 4 層（一般、softirq、hardirq、NMI），所以每顆 CPU 準備 4 個 node 就夠。`tail` 存「CPU 編號 + 第幾層」，不必存 8 bytes 的指標。
- **第一位等待者不排隊**，而是設定 `pending`，直接盯著 `locked`。兩個人競爭是最常見的情況，這樣不必碰到 node 的 cache line。第三個人來才開始排 MCS 佇列。
- **解鎖只要把 `locked` 那個 byte 寫成 0**，不需要知道佇列長怎樣。

虛擬機裡又有新問題：hypervisor 可以把整顆虛擬 CPU 搶占掉，關閉搶占也沒用，等於回到 oversubscription。kernel 因此有 paravirtualized 版本（pvqspinlock），等太久的虛擬 CPU 會請 hypervisor 讓它停下來，輪到時再叫醒。這和 futex 的想法一致，只是下移了一層。

## 對比與取捨

| 鎖 | 公平 | 交接的 coherence 成本 | 大小 | 怕 oversubscription | 適用情境 |
|---|---|---|---|---|---|
| TTAS | 否 | 解鎖瞬間 O(N) | 1 byte | 中（持鎖者被搶占） | 低競爭 |
| Ticket | 是 | 每次 O(N) | 8 bytes（可縮小） | **非常怕** | 核心數不多、需要公平 |
| MCS | 是 | 固定 | 8 bytes + 每位等待者 64 bytes | **非常怕** | 多核、高競爭、關閉搶占的環境 |
| qspinlock | 大致公平 | 多數情況固定 | 4 bytes | kernel 內不適用，虛擬機需 PV 版 | Linux kernel |
| futex mutex | 否 | 視情況 | 4 bytes（pthread 為 40） | 不怕 | user space 預設 |

為什麼不乾脆用「公平又會睡」的鎖？可以，但交接時下一位正在睡，得等它醒來，鎖在這段時間是閒置的，這叫 lock convoy。實務上的折衷是平常允許插隊，有人等太久才強制交棒；Linux kernel 的 mutex 與 WebKit 的鎖都有這類設計。

## 踩雷集錦

1. **「公平一定比較好」**：公平保證的是等待時間的上限，不是吞吐量。它禁止「剛好在場的人先做」這個最佳化。
2. **「MCS 理論上可擴展，所以我的程式會變快」**：在 8 核、單一 NUMA node 的機器上，差距可能很小，甚至輸給 TTAS。它的優勢出現在核心多、跨 socket 的機器。先量再說。
3. **「node 可以用同一個 thread_local」**：只有同時最多持有一把這種鎖時成立。巢狀持有兩把 MCS lock 會把 node 覆寫，佇列直接損壞。本章 `McsAdapter` 有這個限制。
4. **「解鎖時 `next` 是空的就表示沒人」**：可能有人正在 (1) 和 (2) 之間。省略那個等待迴圈，會造成極少見的永久卡死。
5. **「ticket lock 可以輕鬆做出 trylock」**：抽了號碼就不能反悔，否則叫到你時沒人應，後面全部卡住。正確做法是用 CAS，只在 `next == serving` 時才抽號。同理，帶 timeout 的排隊鎖也比 mutex 難做得多。

## 進階：再往深一層

- **Proportional backoff**：ticket lock 的等待者知道前面還有幾個人（`me - serving`），可以依人數決定等多久再看螢幕，減少廣播。缺點和 Ch 31 的退避一樣，時間單位要調。
- **CLH lock**：另一種佇列鎖，等待者看的是**前一位**的 node。解鎖更短，但 node 的所有權會往後傳。Java 的 `AbstractQueuedSynchronizer` 就是由 CLH 變形而來。
- **NUMA-aware lock**：跨 socket 的 cache line 搬移比同 socket 貴得多。cohort lock 與 CNA 這類設計會先在同一個 node 內連續交接幾次，再換到別的 node，用一點公平換吞吐量。本課的機器只有一個 NUMA node，看不到這個效果。
- **換個角度**：鎖成為瓶頸時，換更好的鎖通常只是延後問題。把資料切開、讓大家不必搶同一把鎖，效果大得多，這是 [Ch 41](./41-scalable-design.md) 的主題。

## 動手練習

1. 幫 `TicketLock` 加上正確的 `try_lock()`，並寫測試確認失敗時不會卡住後面的人。
2. 刪掉 `McsLock::unlock` 中等待 `next` 的迴圈，改成直接返回。用 `timeout 10 ./lockbench mcs 4` 跑幾次，觀察結果。
3. 執行 `for n in 2 4 5 8; do taskset -c 0,2,4,6 ./lockbench ticket $n; done`，再換成 `mutex`。找出 ticket 崩壞的轉折點，並用自己的話解釋為什麼剛好在那裡。
4. 刪掉 `Node` 的 `alignas(64)`。你預期會變慢嗎？什麼情況下 node 會真的共用 cache line？

## 本章重點整理

- ticket lock 用兩個計數器達成先到先得，代價是每次交接都通知所有等待者。
- MCS lock 讓等待者排成串列，各自在自己的 cache line 上自旋，交接成本固定。
- 公平鎖指定了下一位是誰；那個人若不在 CPU 上，所有人一起等，執行緒多於 CPU 時吞吐量急遽下降。
- Linux qspinlock 把 MCS 壓進 4 bytes，靠 per-CPU node 與 pending 位元維持介面和低競爭時的速度。

## 自我檢核

- [ ] 能在白板上寫出 MCS 的 lock 與 unlock，並指出那個「等 next 填好」的空窗
- [ ] 能分別說明 lock holder preemption 與 lock waiter preemption，以及哪一種鎖怕哪一種
- [ ] 面試官問「ticket lock 和 TTAS 哪個好」，你能依核心數、競爭程度、是否會被搶占給出答案
- [ ] 能解釋 qspinlock 為什麼不需要呼叫者提供 node

## 延伸閱讀

### 論文

- **[Algorithms for Scalable Synchronization on Shared-Memory Multiprocessors](https://www.cs.rochester.edu/u/scott/papers/1991_TOCS_synch.pdf)** — Mellor-Crummey、Scott，ACM TOCS 1991
  - **核心貢獻**：提出 MCS lock 與對應的可擴展 barrier，證明 busy-wait 不一定會造成互連壅塞
  - **讀哪裡**：spin lock 一節的 ticket lock 與 list-based queuing lock，以及實驗結果
  - **和本章的關聯**：`McsLock` 就是論文的演算法加上 C++11 memory order。作者也提供[各種鎖的虛擬碼](https://www.cs.rochester.edu/research/synchronization/pseudocode/ss.html)

### 部落格 / 技術文章

- **[MCS locks and qspinlocks](https://lwn.net/Articles/590243/)** — Jonathan Corbet（LWN，2014）
  - **這篇說什麼**：從 ticket lock 的 cache 問題講到 qspinlock 如何把 MCS 塞進 32 位元
  - **讀哪裡**：整篇不長；「Qspinlocks」一節對照本章的位元圖。寫作時 qspinlock 尚未合併，細節與現行版本略有出入

### 原始碼

- **[`kernel/locking/qspinlock.c`（v6.18）](https://github.com/torvalds/linux/blob/v6.18/kernel/locking/qspinlock.c)**
  - **讀哪裡**：開頭的設計註解，以及 `queued_spin_lock_slowpath` 上方的狀態轉換圖
  - **前提**：先讀完上面的 LWN 文章，否則 `(tail, pending, locked)` 的記號很難跟

### 書籍

- **《The Art of Multiprocessor Programming》第 2 版** — Herlihy、Shavit、Luchangco、Spear（Morgan Kaufmann，2020）
  - **讀哪裡**：Spin Locks and Contention 一章，涵蓋退避、陣列鎖、CLH、MCS 與帶 timeout 的版本

到這裡的鎖都在等待時燒 CPU。要讓等待者真的去睡、又不漏掉喚醒，需要 kernel 幫忙，那個介面就是 futex。

→ [Ch 33 Futex](./33-futex.md)
