# Ch 41 — 可擴展設計

> **目標**：面對「加了核心卻沒變快」的程式，能依序套用縮小臨界區、批次、分片、per-thread 資料與唯讀快照，並用 Universal Scalability Law 解釋為什麼 thread 加到某個數量反而變慢。

> **環境**：WSL2 Ubuntu 22.04、g++ 11.4、`-std=c++20 -O2`、AMD Ryzen 7 5700G（8 核 16 緒、單一 NUMA node）。數字是 5 次的中位數，括號為最小到最大值；在機器大致空閒時量得，你的數字會不同，請看趨勢，不要看個位數。

## 為什麼需要這個？

[Ch 40](./40-false-sharing-contention.md) 教你找出瓶頸。假設已經確定是鎖競爭，然後呢？

常見的第一反應是換一把「更快的鎖」，但排隊的本質沒變：十個人搶一個櫃台，把櫃台員的手速提高一成，隊伍還是在。**可擴展（scalable）**的意思是「資源加倍，產出也接近加倍」，而它幾乎都來自同一個方向：**讓 thread 之間需要共享的東西變少**。

這也是 Linux 走過的路。早期支援多處理器時，整個 kernel 只有一把 big kernel lock。之後十多年，它被拆成各子系統、各物件的鎖，再進一步變成 per-CPU 資料與 RCU。本章的手法順序大致就是這條路。

## 先建立直覺

把臨界區想成超市唯一的收銀台：

```text
1. 縮小臨界區：在排隊前就把零錢準備好
2. 批次      ：一次結完一整車，不要一件排一次隊
3. 分片      ：多開幾個收銀台，依會員號碼分流
4. per-thread：每人一台自助結帳，打烊時再加總
5. 唯讀快照  ：只是看價目表的人，不必排隊，牆上貼一張就好
```

越往下，共享越少，擴展性越好，但拿到「此刻全店總額」這種**全域一致的答案**也越難。可擴展設計的取捨幾乎都在這裡。

## 手法一：縮小臨界區與批次

一個共用的 log，每筆要先格式化再存入：

```cpp
// 縮小臨界區：把格式化移到鎖外
#include <chrono>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
std::mutex m;
std::vector<std::string> logv;
std::string format(int id, int i) {                 // 只用到區域資料，不需要鎖
    char b[128];
    std::snprintf(b, sizeof b, "thread=%d event=%d value=%.6f", id, i, i / 7.0);
    return b;
}
void wide(int id, int i)   { std::lock_guard g(m); logv.push_back(format(id, i)); }
void narrow(int id, int i) { auto s = format(id, i); std::lock_guard g(m); logv.push_back(std::move(s)); }
void batched(int id, int n) {
    std::vector<std::string> local;
    auto flush = [&] {
        std::lock_guard g(m);
        for (auto &s : local) logv.push_back(std::move(s));
        local.clear();
    };
    for (int i = 0; i < n; ++i) { local.push_back(format(id, i)); if (local.size() == 64) flush(); }
    flush();
}
template <class F> void run(const char *name, int nt, F f) {
    constexpr int kTotal = 800'000;
    logv.clear(); logv.reserve(kTotal);
    auto t0 = std::chrono::steady_clock::now();
    { std::vector<std::jthread> ts;
      for (int id = 0; id < nt; ++id) ts.emplace_back([=] { f(id, kTotal / nt); }); }
    std::chrono::duration<double, std::milli> d = std::chrono::steady_clock::now() - t0;
    std::printf("%-8s threads=%d %6.0f ms  entries=%zu\n", name, nt, d.count(), logv.size());
}
int main() {
    for (int nt : {1, 4, 8}) {
        run("wide", nt, [](int id, int n) { for (int i = 0; i < n; ++i) wide(id, i); });
        run("narrow", nt, [](int id, int n) { for (int i = 0; i < n; ++i) narrow(id, i); });
        run("batched", nt, batched);
    }
}
```

80 萬筆由各 thread 平分，總時間（毫秒，越低越好）：

| 寫法 | 1 thread | 4 threads | 8 threads |
|---|---|---|---|
| `wide`：格式化也在鎖內 | 345（333–378） | 1048（1035–1104） | 1691（1665–1732） |
| `narrow`：只有 `push_back` 在鎖內 | 278（259–290） | 118（110–126） | 131（124–143） |
| `batched`：每 64 筆進一次鎖 | 291（263–301） | 86（81–99） | 57（53–65） |

`wide` 用了 8 個 thread，時間反而是 1 個的將近五倍：工作仍然輪流做，還多付了睡眠與喚醒的成本。`narrow` 到 4 個 thread 就停了，只有 `batched` 在 8 個時還繼續變快。

`wide` 在鎖內做 `snprintf`，那是最花時間的一步，於是所有 thread 輪流格式化。`narrow` 只把 `push_back` 留在鎖內。原則是：

> 鎖內只放「讀寫共享狀態」的動作。計算、格式化、記憶體配置、I/O、呼叫別人的程式碼，都移到鎖外。

`batched` 每 64 筆才拿一次鎖。它的代價是**可見性延遲**：別人暫時看不到還在 `local` 裡的資料，程式當掉時也可能遺失。64 是我們任選的批次大小，加大可減少上鎖次數，但延遲更長。

縮小臨界區有個底線：**不可以切斷不變條件**。把「檢查餘額」和「扣款」拆成兩段臨界區，就變成 [Ch 43](./43-concurrency-vulnerabilities.md) 的 TOCTOU。

## 手法二：分片與 per-thread 計數器

一個所有人都在加的計數器，是最純粹的競爭。比較四種寫法：

```cpp
#include <atomic>
#include <barrier>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <thread>
#include <vector>

constexpr long kOps = 5'000'000;            // 每個 thread 做這麼多次
constexpr std::size_t kLine = 64;           // cache line 大小，見 Ch 40

struct MutexCounter {
    std::mutex m; long n = 0;
    void add(int) { std::lock_guard g(m); ++n; }
    long read() { std::lock_guard g(m); return n; }
};
struct AtomicCounter {
    std::atomic<long> n{0};
    void add(int) { n.fetch_add(1, std::memory_order_relaxed); }
    long read() { return n.load(std::memory_order_relaxed); }
};
template <int N>
struct ShardedCounter {                     // 分片：各 thread 雜湊到 N 格之一
    struct alignas(kLine) Slot { std::atomic<long> n{0}; } s[N];
    void add(int id) { s[id % N].n.fetch_add(1, std::memory_order_relaxed); }
    long read() {
        long t = 0;
        for (auto &x : s) t += x.n.load(std::memory_order_relaxed);
        return t;
    }
};
struct PerThreadCounter {                   // 每格只有一個寫者：load+store 就夠
    struct alignas(kLine) Slot { std::atomic<long> n{0}; } s[16];
    void add(int id) {
        auto &x = s[id].n;
        x.store(x.load(std::memory_order_relaxed) + 1, std::memory_order_relaxed);
    }
    long read() {
        long t = 0;
        for (auto &x : s) t += x.n.load(std::memory_order_relaxed);
        return t;
    }
};

template <class C>
void bench(const char *name, int nt) {
    C c;
    std::barrier start(nt + 1);
    std::vector<std::jthread> ts;
    for (int id = 0; id < nt; ++id)
        ts.emplace_back([&, id] {
            start.arrive_and_wait();
            for (long i = 0; i < kOps; ++i) c.add(id);
        });
    start.arrive_and_wait();
    auto t0 = std::chrono::steady_clock::now();
    ts.clear();                             // jthread 解構時 join
    std::chrono::duration<double> d = std::chrono::steady_clock::now() - t0;
    std::printf("%-10s %d %8.1f Mops/s%s\n", name, nt, nt * kOps / d.count() / 1e6,
                c.read() == nt * kOps ? "" : "  WRONG");
}
int main(int argc, char **argv) {
    int nt = argc > 1 ? std::atoi(argv[1]) : 4;
    if (nt < 1 || nt > 16) return 1;
    bench<MutexCounter>("mutex", nt);
    bench<AtomicCounter>("atomic", nt);
    bench<ShardedCounter<4>>("sharded4", nt);
    bench<PerThreadCounter>("perthread", nt);
}
```

每秒完成的加法次數（百萬次，越高越好）：

| thread 數 | mutex | 單一 atomic | 4 個分片 | per-thread |
|---|---|---|---|---|
| 1 | 164（157–173） | 558（523–563） | 543（527–563） | 1754（1333–1972） |
| 2 | 62（49–74） | 108（103–118） | 1096（1069–1112） | 3262（2479–3704） |
| 4 | 60（58–66） | 96（93–101） | 2079（1813–2174） | 5465（3706–6511） |
| 8 | 45（43–50） | 90（87–91） | 432（422–469） | 6457（5353–6700） |

三件事值得注意：

- **atomic 不會擴展**。從 1 個 thread 到 8 個，總產量掉到約六分之一。`fetch_add` 沒有鎖，但那條 cache line 仍要搬來搬去。「lock-free 就會快」是誤解。
- **4 個分片在 4 個 thread 時最好**，8 個時兩人共用一格，又開始競爭，產量掉到五分之一左右。
- **per-thread 持續成長**，因為每格只有一個寫者。

### 底層機制：為什麼 `load` 加 `store` 就夠了

`PerThreadCounter::add` 沒有用 `fetch_add`。x86 的 `fetch_add` 會產生帶 `lock` 前綴的指令，即使沒人競爭，也比一般讀寫慢得多。而這一格**只有一個 thread 會寫**，所以「讀出、加一、寫回」之間不可能有人插隊，用兩個 relaxed 操作就正確。

```text
 T0 ──寫──▶ [格 0]─┐
 T1 ──寫──▶ [格 1]─┤  各在自己的 cache line，平時互不打擾
 T2 ──寫──▶ [格 2]─┼──▶ read()：逐格相加
 T3 ──寫──▶ [格 3]─┘    只有讀的時候才產生 cache 傳輸
```

為什麼仍要宣告成 `atomic`？因為 `read()` 會從別的 thread 讀它。用一般的 `long` 就是 data race。`relaxed` 的 atomic 在 x86 上編譯成普通的 `mov`，沒有額外成本。

### 代價：讀到的不是同一瞬間

`read()` 逐格加總時，其他 thread 還在加，所以結果不對應任何一個確定的時刻。這個計數器只增不減，因此得到的值會介於「開始讀」與「讀完」之間的真實值；用於統計足夠，用於「餘額不得為負」則**不行**。

讀取的成本也變高：從一次讀取變成走訪所有格子。所以這個設計適合**寫多讀少**，剛好和讀寫鎖相反。如果需要偶爾準確又不想每次走訪，可以讓每個 thread 累積到門檻才併入全域值，誤差上限是「門檻 × thread 數」。[OSTEP](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-locks-usage.pdf) 稱之為 approximate counter。

## 手法三：分片的資料結構

計數器能拆，是因為加法可以分開做再合併。map 則依 key 拆：同一個 key 永遠落在同一片，每片有自己的鎖。

```cpp
#include <array>
#include <barrier>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <optional>
#include <thread>
#include <unordered_map>
#include <vector>

// libstdc++ 的 std::hash<整數> 是恆等函式。先乘奇數常數再混合高低位，
// 讓「選分片」與「選 bucket」用到的位元都夠亂
struct Mix {
    std::size_t operator()(std::uint64_t k) const {
        k *= 0x9E3779B97F4A7C15ull;             // 2^64 / 黃金比例，取奇數
        return k ^ (k >> 32);
    }
};

template <class K, class V, std::size_t N>
class ShardedMap {
    struct alignas(64) Shard {
        mutable std::mutex m;
        std::unordered_map<K, V, Mix> map;
    };
    std::array<Shard, N> shards_;
    static std::size_t index(const K &k) { return (Mix{}(k) >> 48) % N; }   // 用高位
public:
    void put(const K &k, V v) {
        auto &s = shards_[index(k)];
        std::lock_guard g(s.m);
        s.map.insert_or_assign(k, std::move(v));
    }
    std::optional<V> get(const K &k) const {
        auto &s = shards_[index(k)];
        std::lock_guard g(s.m);
        auto it = s.map.find(k);
        if (it == s.map.end()) return std::nullopt;
        return it->second;
    }
    // 要一致的總數就得同時持有全部的鎖；一律依索引由小到大，避免 deadlock
    std::size_t size() const {
        std::array<std::unique_lock<std::mutex>, N> g;
        for (std::size_t i = 0; i < N; ++i) g[i] = std::unique_lock(shards_[i].m);
        std::size_t t = 0;
        for (auto &s : shards_) t += s.map.size();
        return t;
    }
};
template <std::size_t N>
void bench(int nt) {
    constexpr int kOps = 400'000, kKeys = 4096;
    ShardedMap<int, int, N> m;
    for (int i = 0; i < kKeys; ++i) m.put(i, i);
    std::barrier start(nt + 1);
    std::vector<std::jthread> ts;
    for (int id = 0; id < nt; ++id)
        ts.emplace_back([&, id] {
            std::uint32_t x = 2463534242u + id;     // xorshift32 的種子，不可為 0
            start.arrive_and_wait();
            for (int i = 0; i < kOps; ++i) {
                x ^= x << 13; x ^= x >> 17; x ^= x << 5;
                int k = x % kKeys;
                if (x >> 28 == 0) m.put(k, i);      // 約 1/16 是寫入
                else if (!m.get(k)) std::puts("missing key");
            }
        });
    start.arrive_and_wait();
    auto t0 = std::chrono::steady_clock::now();
    ts.clear();
    std::chrono::duration<double> d = std::chrono::steady_clock::now() - t0;
    std::printf("shards=%-3zu threads=%d %6.1f Mops/s size=%zu\n", N, nt,
                nt * kOps / d.count() / 1e6, m.size());
}
int main(int argc, char **argv) {
    int shards = argc > 1 ? std::atoi(argv[1]) : 16, nt = argc > 2 ? std::atoi(argv[2]) : 4;
    if (nt < 1 || nt > 16) return 1;
    switch (shards) {                       // N 是編譯期常數，所以逐一列出
        case 1:  bench<1>(nt);  break;
        case 4:  bench<4>(nt);  break;
        case 16: bench<16>(nt); break;
        case 64: bench<64>(nt); break;
        default: return 1;
    }
}
```

每秒操作次數（百萬次），約 1/16 是寫入：

| 分片數 | 1 thread | 4 threads | 8 threads |
|---|---|---|---|
| 1 | 60.5（48–64） | 14.4（14–16） | 9.9（9–11） |
| 4 | 55.4（53–56） | 19.9（20–21） | 15.7（13–17） |
| 16 | 55.1（53–57） | 34.8（34–36） | 31.8（31–36） |
| 64 | 64.6（57–71） | 61.1（58–64） | 72.3（68–74） |

老實解讀：分片確實有用（8 個 thread 時 9.9 對 72.3，約 7 倍），但**要切到 64 片，8 個 thread 才勉強贏過單 thread 的 60.5**。用了 8 倍的核心，只多做兩成的事。每次操作只有十幾奈秒，而上鎖、解鎖和搬運「鎖所在的 cache line」就占了大半。結論是：分片解決了排隊，沒有解決共享本身；操作這麼短時，根本不該為每次查詢付一次跨核同步的錢。臨界區越長，分片的效益才越明顯。

設計上的三個重點：

- **hash 要夠亂**。libstdc++ 的 `std::hash<int>` 直接回傳原值，若 key 有規律，某些分片會特別擠。我們第一版用恆等 hash，key 又是連續整數，1 片時每個 bucket 剛好一個元素，4 片時平均要比對兩個，結果**只有 1 個 thread** 時 4 片也比 1 片慢一倍以上。那和鎖無關，推測主因就是 hash 汙染了量測。改用 `Mix` 之後，兩邊才能公平比較。
- **選分片與選 bucket 要用不同的位元**。若都用低位，同一片內的 key 低位全部相同，會擠在少數 bucket。
- **跨分片操作要付全價**。`size()` 要一致的答案就得同時拿所有的鎖，並依固定順序避免 deadlock（[Ch 11](./11-deadlock-liveness.md)）。能接受近似值時，逐片加總即可。

## 手法四：讀多寫少的設計

設定檔、路由表這類資料，每秒讀百萬次，幾分鐘才改一次。比較三種做法，寫者每毫秒更新一次，並檢查讀者有沒有看到「改到一半」的狀態：

```cpp
// 讀多寫少：mutex、shared_mutex、整份替換的不可變快照
#include <atomic>
#include <chrono>
#include <cstdio>
#include <map>
#include <memory>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <thread>
#include <vector>
using Config = std::map<std::string, int>;
struct WithMutex {
    std::mutex m; Config c{{"timeout", 1}, {"retry", 1}};
    int read() { std::lock_guard g(m); return c.find("timeout")->second - c.find("retry")->second; }
    void write(int v) { std::lock_guard g(m); c["timeout"] = v; c["retry"] = v; }
};
struct WithShared {
    std::shared_mutex m; Config c{{"timeout", 1}, {"retry", 1}};
    int read() { std::shared_lock g(m); return c.find("timeout")->second - c.find("retry")->second; }
    void write(int v) { std::unique_lock g(m); c["timeout"] = v; c["retry"] = v; }
};
struct WithSnapshot {                       // 讀者各自快取快照，版本變了才重拿
    std::mutex m; std::shared_ptr<const Config> cur =
        std::make_shared<const Config>(Config{{"timeout", 1}, {"retry", 1}});
    alignas(64) std::atomic<unsigned> ver{1};
    int read() {
        thread_local std::shared_ptr<const Config> mine;
        thread_local unsigned seen = 0;
        if (ver.load(std::memory_order_acquire) != seen) {
            std::lock_guard g(m);
            mine = cur; seen = ver.load(std::memory_order_relaxed);
        }
        return mine->find("timeout")->second - mine->find("retry")->second;
    }
    void write(int v) {
        auto next = std::make_shared<const Config>(Config{{"timeout", v}, {"retry", v}});
        std::lock_guard g(m);
        cur = std::move(next);
        ver.fetch_add(1, std::memory_order_release);
    }
};
template <class T> void bench(const char *name, int nt) {
    constexpr long kOps = 1'000'000;
    static T t;
    std::atomic<long> torn{0};
    std::atomic<bool> stop{false};
    std::jthread w([&] { for (int v = 2; !stop; ++v) { t.write(v); std::this_thread::sleep_for(std::chrono::milliseconds(1)); } });
    auto t0 = std::chrono::steady_clock::now();
    { std::vector<std::jthread> ts;
      for (int i = 0; i < nt; ++i) ts.emplace_back([&] { long bad = 0; for (long k = 0; k < kOps; ++k) bad += t.read() != 0; torn += bad; }); }
    std::chrono::duration<double> d = std::chrono::steady_clock::now() - t0;
    stop = true;
    std::printf("%-9s readers=%d %7.1f Mreads/s torn=%ld\n", name, nt, nt * kOps / d.count() / 1e6, torn.load());
}
int main() { for (int nt : {1, 4, 8}) { bench<WithMutex>("mutex", nt); bench<WithShared>("shared", nt); bench<WithSnapshot>("snapshot", nt); } }
```

每秒讀取次數（百萬次），所有組合的 `torn` 都是 0：

| 做法 | 1 個讀者 | 4 個讀者 | 8 個讀者 |
|---|---|---|---|
| mutex | 31.7（30–32） | 12.8（12–13） | 9.1（8–9） |
| shared_mutex | 30.6（25–31） | 47.5（45–50） | 31.1（29–33） |
| 快照 | 37.3（36–38） | 119.9（92–145） | 185.4（161–205） |


- **mutex**：讀者也要互相排隊，thread 越多越慢。
- **shared_mutex**：讀者可以同時進入，但每次都要修改「目前有幾個讀者」，那條 cache line 仍是共享的（[Ch 9](./09-rwlock.md)），所以 8 個讀者時又掉回 1 個讀者的水準。
- **快照**：資料一旦發布就**不再修改**，要改就複製一份、改好、換掉指標。讀者平時只讀 `ver`，沒有人寫它時，每個核都能保有自己的唯讀副本，不需要傳輸。

快照的代價：寫入要複製整份資料；舊版本要等最後一個讀者換掉才釋放；讀者可能短暫看到舊值。這個想法推到極致就是 RCU（[Ch 39](./39-memory-reclamation.md)）。

正確性的重點是 `shared_ptr` 的複製在鎖內進行。多個 thread 同時讀寫**同一個** `shared_ptr` 物件是 data race；它的引用計數是 atomic，指標本身不是。C++20 另有 `std::atomic<std::shared_ptr<T>>`，本課的 GCC 11 還不支援（實測編譯失敗，g++-12 可以）。

## 手法五：work stealing 的觀念

[練習 B](./practice-b-thread-pool.md) 的 thread pool 只有一個 queue，所有 worker 都要搶它的鎖。工作越短，搶鎖的時間占比越高。若給每個 worker 一個 queue，競爭消失，卻出現新問題：有人忙死，有人閒著。

**Work stealing** 兩者兼顧：

```text
 worker 0          worker 1          worker 2（自己的做完了）
┌────────┐        ┌────────┐        ┌────────┐
│ 新工作  │◀─底部  │        │        │  (空)  │
│  ...   │ 自己    └────────┘        └────────┘
│ 舊工作  │ 存取                           │
└───▲────┘                               │
    └────────── 從頂端偷 ─────────────────┘
```

- 自己的工作從**底部**放入與取出（後進先出），剛產生的資料還在 cache 裡。
- 閒著的人從別人的**頂端**偷（先進先出）。在分治型工作中，越早放進去的通常越大塊，偷一次可以忙很久。
- 兩端分開，所以平常不會碰到；只有剩最後一個時才需要仔細同步。

重點是**只有閒人才付同步的代價**，忙的人幾乎不受影響。[Final Project](./final-project-work-stealing-scheduler.md) 會完整實作它。

## Universal Scalability Law：為什麼會變慢

Amdahl 定律（[Ch 1](./01-why-concurrency.md)）說循序部分決定加速的上限，曲線最後變平。但前面的 atomic 計數器不是變平，是**下降**。Neil Gunther 的 Universal Scalability Law（USL）多加了一項：

```text
                    N
C(N) = ─────────────────────────────
        1 + α(N − 1) + β·N(N − 1)
             └ 排隊      └ 互相協調
```

- `C(N)`：N 個 thread 的產量是 1 個的幾倍。
- **α（contention）**：必須排隊的比例。只有它時，曲線趨近 1/α，就是 Amdahl。
- **β（coherency）**：thread 兩兩之間保持一致的成本。N 個人有 N(N−1) 組關係，所以它成平方成長，最後一定壓過分子的 N。

β 大於 0 時會有最高點，出現在 `N* = sqrt((1 − α) / β)`。超過它，**加 thread 就是減產**。

用最小平方法擬合真實數據：

```python
# 對 C(N) = N / (1 + a(N-1) + bN(N-1)) 做線性最小平方：N/C - 1 = a(N-1) + bN(N-1)
import sys
def fit(pts):                       # pts: [(N, throughput)]，第一筆必須是 N=1
    x1 = pts[0][1]
    rows = [(n - 1, n * (n - 1), n / (x / x1) - 1) for n, x in pts if n > 1]
    s11 = sum(p * p for p, q, y in rows); s22 = sum(q * q for p, q, y in rows)
    s12 = sum(p * q for p, q, y in rows)
    t1 = sum(p * y for p, q, y in rows); t2 = sum(q * y for p, q, y in rows)
    det = s11 * s22 - s12 * s12
    return (t1 * s22 - t2 * s12) / det, (t2 * s11 - t1 * s12) / det
pts = [tuple(map(float, a.split(':'))) for a in sys.argv[1:]]
a, b = fit(pts)
print(f"alpha={a:.4f} beta={b:.5f}")
if 0 <= a < 1 and b > 0: print(f"peak N* = {((1 - a) / b) ** 0.5:.1f}")
for n, x in pts:
    print(f"N={n:.0f} measured={x:.0f} model={pts[0][1] * n / (1 + a * (n - 1) + b * n * (n - 1)):.0f}")
```

拿 [Ch 40](./40-false-sharing-contention.md) 的 `cont 200 2000`（臨界區短、外面工作多），量 1 到 16 個 thread，單位是每毫秒操作數：

```text
$ python3 usl.py 1:901 2:1626 3:2222 4:2667 6:2439 8:1923 12:1754 16:1852
alpha=0.2186 beta=0.01605
peak N* = 7.0
N=1 measured=901 model=901
N=2 measured=1626 model=1441
N=4 measured=2667 model=1950
N=8 measured=1923 model=2102
N=16 measured=1852 model=1773
```

（輸出有刪節。）β 大於 0，模型正確指出「加 thread 終究會減產」。但它說最高點在 7，實測卻在 4，而且 4 個 thread 時低估了將近三成。模型是平滑曲線，真實程式在某個點之後大量進入睡眠與喚醒，是突然轉彎。所以 N* 只能告訴你「大概在個位數」，要精確就得自己量那幾個點。

再拿前面單一 atomic 計數器的中位數：

```text
$ python3 usl.py 1:558 2:108 4:96 8:90
alpha=8.2823 beta=-0.16529
```

α 代表比例，不該大於 1；β 是**負的**，「互相協調讓大家更快」也說不通。原因看原始數據就懂：從 1 個 thread 到 2 個，產量直接掉到五分之一，之後幾乎持平，根本不是 USL 描述的形狀。遇到這種參數，就老實說「這份資料不適用這個模型」，不要硬算 N*。結論用不著模型：**這份工作用 1 個 thread 最好**，因為它除了搶同一條 line 之外什麼都沒做。

USL 是一個**描述性模型**：它能指出形狀和大概的轉折點，不能告訴你原因。它也沒有考慮 SMT（同一實體核的兩個硬體執行緒共用運算單元）、降頻與記憶體頻寬。用少數幾點往外推很遠，結果不可信。

## 對比與取捨

| 手法 | 得到 | 付出 | 什麼時候用 |
|---|---|---|---|
| 縮小臨界區 | 持有時間變短 | 要仔細確認不變條件 | **永遠先做** |
| 批次 | 上鎖次數變少 | 延遲、當機時遺失 | 小而頻繁的寫入 |
| 分片 | 競爭降為約 1/片數 | 跨片操作變貴、熱門 key 無解 | 依 key 存取 |
| per-thread 加總 | 寫入幾乎零競爭 | 讀取變慢、不是瞬間值 | 統計、計數 |
| 不可變快照、RCU | 讀者不互相影響 | 寫入要複製、會讀到舊值 | 讀遠多於寫 |
| 不要共享 | 沒有同步 | 要重新切割問題 | 能做到就優先 |

「為什麼不直接換 lock-free？」因為 lock-free 解決的是**進度保證**（有人被切走時別人仍能前進），不是共享。前面的 atomic 就是 lock-free，照樣隨 thread 數下降。

## 踩雷集錦

1. **「鎖拆得越細越好」**：每把鎖都有成本，也多一個 deadlock 的機會。一個操作要拿三把細鎖，可能比一把粗鎖慢。
2. **「分片數等於 thread 數就夠」**：key 是隨機的，會撞在一起。通常取 thread 數的數倍，再用量測決定。
3. **熱門 key**：所有人都查同一個 key 時，分幾片都沒用。要用快照或 per-thread cache。
4. **per-thread 陣列忘了對齊**：每人一格卻擠在同一條 line，又回到 false sharing。
5. **benchmark 只測單一 thread 數**：1 個 thread 時最快的寫法，8 個時可能最慢。要畫出整條曲線。
6. **把統計用的近似值拿來做決策**：「庫存 = 各片加總」同時有人在扣，會超賣。

## 進階：再往深一層

**NUMA（只講觀念，本課環境未實測）。** 多插槽伺服器上，每顆 CPU 有自己的記憶體，存取別人的要繞路，延遲較高、頻寬較低，這叫 NUMA（non-uniform memory access）。本機只有一個 node，看不到效果。理論上要注意：

- Linux 預設採 first-touch：page 由**第一次寫它的 thread** 所在的 node 提供。由主執行緒初始化整個大陣列，資料就會全部落在同一個 node。
- 對策是由之後要用它的 thread 各自初始化，並用 `numactl` 或綁核固定位置。
- 分片可以依 node 切，偷工作時先偷同一個 node 的。

要驗證，請在 `numactl --hardware` 顯示多個 node 的機器上量。

**聰明的競爭者：combining。** 讓拿到鎖的人順手把其他等待者的工作一起做完，資料就一直留在同一個核上。延伸關鍵字是 flat combining。

**先問要不要平行。** 若單 thread 每秒能做六千萬次查詢，而需求只有一百萬次，最可擴展的設計就是一個 thread 加一個 queue。

## 動手練習

1. 把 `ShardedCounter<4>` 改成 16 片，畫出 1 到 16 個 thread 的曲線。它追得上 per-thread 嗎？
2. 拿掉 `PerThreadCounter::Slot` 的 `alignas`，重新量 8 個 thread。這是哪一章的現象？
3. 在 `smap.cpp` 讓九成的操作都查 key 0。64 片還有幫助嗎？先預測。
4. 用你自己的程式量 5 個以上的 thread 數，丟進 `usl.py`。先看模型和實測差多少，再決定要不要相信它的 N*。

## 本章重點整理

- 可擴展來自減少共享，不是更快的鎖。
- 順序：縮小臨界區、批次、分片、per-thread、快照。每往下一步，全域一致的答案就更貴。
- 單一 atomic 也不會擴展，瓶頸是 cache line 的獨占權。
- USL 的 α 是排隊，β 是互相協調；β 讓曲線不只變平，還會下降。
- 分片不是萬靈丹：操作太短時，同步成本本身就超過工作。

## 自我檢核

- [ ] 不看筆記，說出五種手法，各舉一個它**不適用**的情況
- [ ] 解釋為什麼 per-thread 計數器可以用 `load` 加 `store`，單一計數器不行
- [ ] 主管說「換成 lock-free 就會快」，你會先要求看什麼數據？
- [ ] 某服務 8 個 thread 每秒 10 萬次，16 個時剩 8 萬次。用 USL 的語言描述可能的原因，並說出下一步要量什麼
- [ ] 你目前的專案中，哪個共享狀態其實可以不共享？

## 延伸閱讀

### 論文

- **[An Analysis of Linux Scalability to Many Cores](https://www.usenix.org/conference/osdi10/analysis-linux-scalability-many-cores)** — Boyd-Wickizer 等人，OSDI 2010
  - **核心貢獻**：在 48 核上找出並修正 kernel 的瓶頸，其中提出 sloppy counter
  - **讀哪裡**：sloppy counter 那一節，對照本章的 per-thread 計數器；看它如何處理「需要準確值」的情況
- **[Scheduling Multithreaded Computations by Work Stealing](https://dl.acm.org/doi/10.1145/324133.324234)** — Blumofe、Leiserson，JACM 46(5)，1999
  - **讀哪裡**：前言與演算法描述；時間與空間上界的證明可先跳過
  - **和本章的關聯**：Final Project 的理論基礎

### 技術文章

- **[How to Quantify Scalability](https://www.perfdynamics.com/Manifesto/USLscalability.pdf)** — Neil J. Gunther
  - **讀哪裡**：公式與 α、β 的意義。需要高中程度的代數
  - **學到什麼**：不同 α、β 組合各對應哪種系統行為，出自提出者本人

### 書籍

- **[Is Parallel Programming Hard, And, If So, What Can You Do About It?](https://mirrors.edge.kernel.org/pub/linux/kernel/people/paulmck/perfbook/perfbook.html)** — Paul E. McKenney（免費）
  - **讀哪裡**：Counting 一章，整章只談計數器，從本章的版本一路推到有上限的精確計數；接著看 Partitioning and Synchronization Design
  - **注意**：以 C 與 kernel 風格撰寫，讀完本課 Part 4 再看比較順

前面都假設 thread 在忙著算。如果它們大部分時間在等網路和磁碟，該減少的就不是鎖，而是 thread 本身。

→ [Ch 42 C++20 coroutine 與 async](./42-coroutine-async.md)
