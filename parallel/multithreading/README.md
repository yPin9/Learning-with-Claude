# 多執行緒學習筆記：從第一個 pthread 到 work-stealing 排程器

> 給會寫 C、但幾乎沒寫過多執行緒，想把它學到底層的工程師。

這門課先用 C 與 pthreads 看清楚 thread 是什麼、程式為什麼會錯，再用現代 C++ 寫出好維護的並行程式。接著往下挖：cache coherence、memory model、futex、lock-free。最後你會寫出一個 work-stealing 任務排程器，並用工具驗證它。

## 為什麼學這個？

- **單核心不再快速變快**：想用滿現在的 CPU，就得讓多個核心同時做事。
- **並行 bug 最難抓**：它不一定每次發生，加一行 `printf` 可能就消失。你需要的是論證與工具，不是運氣。
- **它是很多領域的地基**：kernel、資料庫、瀏覽器、race condition 漏洞，以及系統職位的面試都會碰到。

## 先修知識

- C 語言：看得懂指標、struct、`malloc`
- Linux 指令列：會編譯、會執行程式
- 沒有也沒關係的：C++（Part 2 會從 C 對照過去）、組合語言、作業系統課

## 課程地圖

### Part 0 — 打底：認識 thread（Ch 0–5）

- [Ch 0 環境搭建與 TSan 初體驗](./00-environment-setup.md)
- [Ch 1 為什麼需要並行](./01-why-concurrency.md)
- [Ch 2 Process 與 thread](./02-process-vs-thread.md)
- [Ch 3 第一個 pthread](./03-first-pthread.md)
- [Ch 4 Race condition](./04-race-condition.md)
- [Ch 5 排程與 context switch](./05-scheduling-context-switch.md)

### Part 1 — 同步原語（Ch 6–12）

- [Ch 6 Mutex 與 critical section](./06-mutex.md)
- [Ch 7 Condition variable](./07-condition-variable.md)
- [Ch 8 Semaphore](./08-semaphore.md)
- [Ch 9 讀寫鎖](./09-rwlock.md)
- [Ch 10 Barrier、once 與 thread-local storage](./10-barrier-once-tls.md)
- [Ch 11 Deadlock 與其他活性問題](./11-deadlock-liveness.md)
- [Ch 12 用 invariant 思考](./12-invariants.md)
- [練習 A：Bounded buffer](./practice-a-bounded-buffer.md)

### Part 2 — 現代 C++ 並行（Ch 13–18）

- [Ch 13 std::thread、jthread 與 RAII](./13-cpp-thread-jthread.md)
- [Ch 14 Lock guard 與 scoped_lock](./14-lock-guards.md)
- [Ch 15 condition_variable、stop_token 與取消](./15-cv-stop-token.md)
- [Ch 16 future、promise 與 async 的陷阱](./16-future-promise-async.md)
- [Ch 17 C++20 的 semaphore、latch 與 barrier](./17-cpp20-sync-primitives.md)
- [Ch 18 執行緒安全的介面設計](./18-thread-safe-interfaces.md)
- [練習 B：Thread pool](./practice-b-thread-pool.md)

### Part 3 — 除錯與驗證（Ch 19–23）

- [Ch 19 ThreadSanitizer 的用法與原理](./19-thread-sanitizer.md)
- [Ch 20 Helgrind、DRD 與靜態 thread safety analysis](./20-helgrind-static-analysis.md)
- [Ch 21 用 gdb 看 deadlock 與 core dump](./21-gdb-multithread.md)
- [Ch 22 壓力測試與穩定重現](./22-stress-reproduce.md)
- [Ch 23 Model checking：窮舉所有交錯](./23-model-checking.md)
- [練習 C：並行 bug 獵捕](./practice-c-bug-hunt.md)

### Part 4 — 硬體與 memory model（Ch 24–30）

- [Ch 24 Cache 與 MESI](./24-cache-coherence.md)
- [Ch 25 Store buffer 與重排](./25-store-buffer-reordering.md)
- [Ch 26 Atomic 操作與 CAS](./26-atomics-cas.md)
- [Ch 27 C11/C++11 memory model](./27-memory-model.md)
- [Ch 28 acquire/release、relaxed 與 seq_cst](./28-memory-orders.md)
- [Ch 29 Fence，以及 x86 與 ARM 的差異](./29-fences-x86-arm.md)
- [Ch 30 Litmus test 與 herd7](./30-litmus-herd7.md)

### Part 5 — 自己造鎖（Ch 31–34）

- [Ch 31 Spinlock](./31-spinlock.md)
- [Ch 32 Ticket lock 與 MCS lock](./32-ticket-mcs-lock.md)
- [Ch 33 Futex](./33-futex.md)
- [Ch 34 剖析 glibc 的 mutex 與 condvar](./34-glibc-mutex-condvar.md)
- [練習 D：用 futex 寫出 mutex 與 condvar](./practice-d-futex-mutex-condvar.md)

### Part 6 — Lock-free（Ch 35–39）

- [Ch 35 Lock-free、wait-free 與 linearizability](./35-progress-linearizability.md)
- [Ch 36 SPSC ring buffer](./36-spsc-ring-buffer.md)
- [Ch 37 Treiber stack 與 ABA 問題](./37-treiber-stack-aba.md)
- [Ch 38 Michael–Scott queue](./38-michael-scott-queue.md)
- [Ch 39 記憶體回收：hazard pointer、epoch 與 RCU](./39-memory-reclamation.md)
- [練習 E：MPMC queue](./practice-e-mpmc-queue.md)

### Part 7 — 效能、資安與面試（Ch 40–44）

- [Ch 40 False sharing 與鎖競爭的量測](./40-false-sharing-contention.md)
- [Ch 41 可擴展設計](./41-scalable-design.md)
- [Ch 42 C++20 coroutine 與 async](./42-coroutine-async.md)
- [Ch 43 並行漏洞](./43-concurrency-vulnerabilities.md)
- [Ch 44 面試題型總整理](./44-interview-patterns.md)
- [練習 F：Race 漏洞分析與修補](./practice-f-race-vulnerability.md)
- [Final Project：Work-stealing 任務排程器](./final-project-work-stealing-scheduler.md)

## 學習方式建議

1. **每個 race 都親手跑出來**：同一支程式多跑幾次，看結果怎麼變。
2. **先預測再執行**：寫下你認為的輸出，再看哪裡猜錯。
3. **故意弄壞它**：拿掉 lock、把 `while` 改成 `if`、把 `release` 改成 `relaxed`，再用工具抓。
4. **不要跳過 Part 3**：後面寫 lock-free 時，你會靠這些工具判斷自己有沒有寫錯。
5. **「跑一百次都沒事」不是證明**：每寫一段，都試著說出它為什麼正確。

## 實驗環境

範例以 WSL2 的 Ubuntu 22.04（gcc 11.4）、x86-64 8 核 16 緒為主。valgrind、rr、herd7 放在 Docker 映像裡，建法見 [Ch 0](./00-environment-setup.md)。x86 看不到的重排（例如 ARM 上的）以 herd7 模擬，文中會標明。

- **完整程式與輸出都實際跑過**；沒跑的會標「未實測」。例外是各章末的「動手練習」，只驗證過一部分。
- **效能數字只適用於這台機器當時的狀況**。背景負載足以翻轉結論，[Ch 9](./09-rwlock.md) 與 [Ch 40](./40-false-sharing-contention.md) 都有實例，請以自己量到的為準。

## 精選資料庫

### 必讀基礎

- **《Operating Systems: Three Easy Pieces》**（Remzi 與 Andrea Arpaci-Dusseau，[線上免費](https://pages.cs.wisc.edu/~remzi/OSTEP/)）：Concurrency 部分（第 25–34 章）對應本課 Part 0–1
- **《C++ Concurrency in Action》第 2 版**（Anthony Williams，Manning，2019）：對應 Part 2、4、6
- **[Is Parallel Programming Hard, And, If So, What Can You Do About It?](https://mirrors.edge.kernel.org/pub/linux/kernel/people/paulmck/perfbook/perfbook.html)**（Paul E. McKenney）：RCU 作者的免費書，對應 Part 4–7

### 推薦論文

- **[Futexes Are Tricky](https://www.akkadia.org/drepper/futex.pdf)**（Ulrich Drepper）：Part 5 的核心材料
- **[Simple, Fast, and Practical Non-Blocking and Blocking Concurrent Queue Algorithms](https://www.cs.rochester.edu/~scott/papers/1996_PODC_queues.pdf)**（Michael 與 Scott，PODC 1996）：Ch 38 的原始論文

### 推薦文章

- **[Memory Models 系列](https://research.swtch.com/mm)**（Russ Cox）：硬體、語言到 Go 的 memory model，適合搭配 Part 4
- **[Preshing on Programming](https://preshing.com/archives/)**（Jeff Preshing）：lock-free 與 memory ordering 的圖解文章

### 讀完本課之後

- **《The Art of Multiprocessor Programming》第 2 版**（Herlihy、Shavit、Luchangco、Spear）：把 lock-free 的理論往下推
- **[io_uring](../../systems/io_uring/README.md)、[kernel_pwn](../../security/kernel_pwn/README.md)、[gpu_cuda](../gpu_cuda/README.md)**：本 repo 的後續課程
