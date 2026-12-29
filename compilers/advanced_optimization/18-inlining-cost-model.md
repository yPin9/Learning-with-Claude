# Ch 18 — Inlining 的啟發式與 cost model

> **目標**：讀懂 inline remark 裡的 `cost` 與 `threshold`，能說出一個呼叫為什麼被展開或保留，並判斷何時該用屬性介入。

> **環境**：LLVM/clang 23.1.8、perf 7.4.0，WSL2 Ubuntu 22.04，Ryzen 7 5700G（L1i 32 KiB）。門檻與分數都是 23.1.8 的實作細節，換版本會變；推理方法不會。

## 為什麼需要這個？

前面每一章的最佳化幾乎都停在函式邊界。看到 `call`，編譯器不知道裡面讀寫了什麼、回傳什麼範圍的值，只好做最壞的假設。

偏偏好的程式碼就是由小函式組成的。C++ 的 `operator[]`、Rust 的 iterator、C 的存取函式，每一個都是一道牆。

**Inlining（內聯展開）** 把被呼叫者（callee）的內容抄進呼叫者（caller），牆就不見了。這個想法很早就有人量化研究，例如 Scheifler 在 1977 年對 CLU 語言的分析。困難的從來不是「怎麼抄」，是「抄哪些」。抄太少，最佳化被擋住；抄太多，程式膨脹，指令 cache 裝不下。

## 先建立直覺

很多人以為 inline 的好處是省下 `call` 和 `ret`。那只是零頭。

想像一份食譜寫著「醬汁做法見第 80 頁」，第 80 頁是通用做法：「如果吃素……如果是辣味……如果是六人份……」。把第 80 頁抄過來，省下的翻頁時間很少。真正的好處是：你已經知道今天是兩人份、不辣，**抄過來之後可以把用不到的段落全部劃掉**，剩下的還能和前後步驟合併。

```
 呼叫端知道的事                 被呼叫端的程式
 mode = 0                      if (mode == 0) return len;
        │                      for (...) { 很多工作 }
        └───── inline ──────►  mode 已知 → 迴圈整段刪除 → 只剩 return len
```

這也帶出決策的核心：inline 的代價不是「函式有多大」，而是「**帶入這個呼叫點的資訊之後，還剩多大**」。同一個函式，不同呼叫點可以有不同的答案。

## 真正的收益：量一次

```c
static ATTR int32_t apply(enum op o, int32_t a, int32_t b) {
    switch (o) {
    case ADD: return a + b;
    case SUB: return a - b;
    default:  return a * b;
    }
}
void add_arrays(int32_t *restrict r, const int32_t *a, const int32_t *b, int n) {
    for (int i = 0; i < n; i++)
        r[i] = apply(ADD, a[i], b[i]);
}
```

`ATTR` 一次留空，一次設成 `__attribute__((noinline))`。資料在 L1 內，多輪取最小：

| `apply` | ns / 元素 |
|---|---|
| 讓編譯器 inline | 0.045 |
| `noinline` | 1.278 |

差 28 倍。一次呼叫大約值幾個 cycle，解釋不了這個差距。差別在後續：展開後 `switch` 因為 `ADD` 是常數而消失，迴圈主體只剩一個加法，於是可以向量化（[Ch 15](./15-loop-vectorization-vplan.md)）。`noinline` 版的迴圈裡有 `callq`，向量化器連考慮的機會都沒有。

## 讀 remark

存成 `inl.c`：

```c
#include <stddef.h>
#include <stdint.h>

/* A：呼叫端給常數，被呼叫端的 switch 會塌成一個分支 */
enum op { ADD, SUB, MUL, AVG, MIN_, MAX_ };
static int32_t apply(enum op o, int32_t a, int32_t b) {
    switch (o) {
    case ADD: return a + b;
    case SUB: return a - b;
    case MUL: return a * b;
    case AVG: return (int32_t)(((int64_t)a + b) / 2);
    case MIN_: return a < b ? a : b;
    case MAX_: return a > b ? a : b;
    }
    return 0;
}
void add_arrays(int32_t *restrict r, const int32_t *a, const int32_t *b, size_t n) {
    for (size_t i = 0; i < n; i++)
        r[i] = apply(ADD, a[i], b[i]);
}
int32_t apply_any(enum op o, int32_t a, int32_t b) {
    return apply(o, a, b);
}

/* B：同一個函式，兩種呼叫。大小卡在 225 附近 */
extern void log_event(int, int);
int checksum(const uint8_t *p, int len, int mode) {
    int s = 0;
    if (mode == 0)
        return len;
    for (int i = 0; i < len; i++) {
        s = s * 31 + p[i];
        if (mode & 1) s ^= s >> 7;
        if (mode & 2) s += p[i] << 3;
        if (mode & 4) log_event(i, s);
    }
    if (mode & 8) { log_event(-1, s); log_event(-2, s ^ len); }
    if (mode & 16) { log_event(-3, s); log_event(-4, s + len); }
    if (mode & 32) { log_event(-5, s); log_event(-6, s - len); }
    return s;
}
int use_off(const uint8_t *p, int len)      { return checksum(p, len, 0); }
int use_mode(const uint8_t *p, int len)     { return checksum(p, len, 3); }
int use_any(const uint8_t *p, int len, int m) { return checksum(p, len, m); }
__attribute__((cold)) int use_cold(const uint8_t *p, int len, int m) { return checksum(p, len, m); }

/* C：遞迴、noinline、indirect */
int fact(int n) { return n <= 1 ? 1 : n * fact(n - 1); }
int use_fact(int n) { return fact(n); }
__attribute__((noinline)) static int slow_path(int x) { log_event(x, 0); return -1; }
int check(int x) { return x > 100 ? slow_path(x) : x; }
static int twice(int x) { return 2 * x; }
static int call(int (*f)(int), int x) { return f(x) + 1; }
int via_ptr(int x) { return call(twice, x); }
```

```bash
clang -O2 -march=znver3 -c inl.c -Rpass=inline -Rpass-missed=inline
```

節錄，去掉位置資訊：

```
'apply' inlined into 'add_arrays' with (cost=-40, threshold=337)
'apply' inlined into 'apply_any' with (cost=-14945, threshold=225)
'checksum' inlined into 'use_off' with (cost=-45, threshold=337)
'checksum' inlined into 'use_mode' with (cost=15, threshold=225)
'checksum' not inlined into 'use_any' because too costly to inline (cost=410, threshold=225)
'checksum' not inlined into 'use_cold' because too costly to inline (cost=410, threshold=50)
'fact' not inlined into 'fact' because it should never be inlined (cost=never): recursive
'fact' inlined into 'use_fact' with (cost=-5, threshold=225)
'slow_path' not inlined into 'check' because it should never be inlined (cost=never): noinline function attribute
```

規則是 `cost < threshold` 就展開。`checksum` 是最好的教材，四個呼叫點四種結果：

- `use_off`：`mode = 0`，第一個 `if` 直接回傳，成本 -45。
- `use_mode`：`mode = 3`，六個 `if` 都有答案，剩一個小迴圈，成本 15。
- `use_any`：`mode` 未知，全部都要留，成本 410，超過 225。
- `use_cold`：成本一樣是 410，但呼叫者標了 `cold`，門檻降到 50。

## 底層機制：分數怎麼算

`InlineCost.cpp` 不會真的展開再量大小。它拿著呼叫點的實際引數，**模擬走過 callee**：能算成常數的指令免費，確定走不到的區塊不看。

### 成本

| 項目 | 分數 |
|---|---|
| 不能化簡的一般指令 | 每條 +5 |
| callee 裡面的呼叫 | 每個再 +25，另計引數 |
| 迴圈 | 每個 +25 |
| 省下的這次呼叫 | -(5 × 引數個數 + 5 + 25) |
| callee 是 `static`，而且這是最後一個呼叫點 | -15000 |

分數大致代表程式碼大小，**不是 cycle 數**。這一點常被誤會。

用發行版的 `opt` 可以逐條看：

```bash
clang -O2 -Xclang -disable-llvm-passes -S -emit-llvm inl.c -o inl.ll
opt -passes='function(sroa,early-cse,simplifycfg,instcombine),print<inline-cost>' \
    -print-instruction-comments -disable-output inl.ll
```

第一個呼叫 `apply(ADD, a[i], b[i])`：

```
      Analyzing call of apply... (caller:add_arrays)
; cost before = -45, cost after = -45, ..., cost delta = 0
  switch i32 %0, label %18 [
...
; cost before = -45, cost after = -40, ..., cost delta = 5
  %5 = add nsw i32 %1, %2
...
; No analysis for the instruction
  %7 = sub nsw i32 %1, %2
...
      NumInstructionsSimplified: 4
      NumInstructions: 5
      Cost: -40
      Threshold: 337
```

起點 -45 來自三個引數：`-(5×3 + 5 + 25)`。`switch` 的條件是常數，免費。只有 `add` 要付 5 分。`sub` 那一支標示 `No analysis`：走不到，所以沒有看。最後 -40。

`apply_any` 的 `o` 未知，同樣從 -45 出發，光是 `switch` 就加了 55 分。它最後得到 -14945，是因為它是 `apply` 的最後一個呼叫點：展開之後，`apply` 本體就能刪掉，整體不會變大，所以送 15000 分。

### 門檻

| 情況 | 門檻 |
|---|---|
| `-O2` 一般情況 | 225 |
| `-O3` | 250 |
| callee 標了 `inline` | 325 |
| 最佳化大小（`-Os`） | 50 |
| 最小化（`-Oz`） | 5 |
| 冷的呼叫點或冷函式 | 45 |
| profile 顯示很熱的呼叫點 | 3000 |

表裡是基準值，之後還會調整。最常見的是：callee 化簡之後只剩**一個基本區塊**，門檻加五成，225 變 337。上面的 `add_arrays` 和 `use_off` 就是這樣來的。直線程式碼展開後最容易和周圍合併，值得放寬。

`inline` 關鍵字在 C/C++ 主要是連結規則，但在 clang 它確實有一點提示效果。把 `checksum` 標成 `inline` 再跑：

```
'checksum' not inlined into 'use_any' because too costly to inline (cost=410, threshold=325)
```

門檻升到 325，這次還是不夠。

熱呼叫點的 3000 和一般的 225 差了十三倍。沒有 profile 時，編譯器不知道哪裡是熱的，這正是 [Ch 20 — PGO](./20-pgo.md) 的動機。

## 底層機制：由下往上走

展開的順序也會影響結果。LLVM 依呼叫圖**由下往上（bottom-up）** 處理：先處理被呼叫的，再處理呼叫別人的。

```
   entry ─► top_ ─► mid ─► leaf
     4       3       2       1      ← 處理順序
```

```c
/* bottom-up：三層包裝 */
extern int sink(int);
static int leaf(int x) { return x * 2 + 1; }
static int mid(int x) { return leaf(x) + leaf(x + 1); }
static int top_(int x) { return mid(x) * mid(x + 2); }
int entry(int x) { return sink(top_(x)); }
```

```
'leaf' inlined into 'mid' with (cost=-25, threshold=337)
'leaf' inlined into 'mid' with (cost=-15025, threshold=337)
'mid' inlined into 'top_' with (cost=-25, threshold=337)
'mid' inlined into 'top_' with (cost=-15025, threshold=337)
'top_' inlined into 'entry' with (cost=-15015, threshold=337)
```

看 `mid` 進入 `top_` 的成本：-25，和 `leaf` 進入 `mid` 一樣低。因為 `mid` 吸收 `leaf` 之後已經**先被最佳化過**：`(2x+1) + (2(x+1)+1)` 合成了 `4x+4`。由下往上的好處就在這裡，每次評估的都是化簡後的大小。

互相遞迴的函式會形成環，分不出誰在下面。LLVM 把這樣的一組當成一個單位，叫 **SCC（strongly connected component，強連通元件）**，整個流程因此稱為 CGSCC（call graph SCC）管線。

由下往上也有代價：決定 `leaf` 是否進入 `mid` 時，還不知道 `top_` 會帶什麼常數進來。如果 `leaf` 太大而沒有展開，之後 `mid` 被抄進 `top_`，那個 `leaf` 呼叫會以新的呼叫點再評估一次，這時就能用上新的資訊。

## 失敗的例子：過度 inline

既然 inline 能解鎖最佳化，全部展開如何？

下面的 `mix` 有 16 輪運算，沒有任何分支，傳進去的也不是常數，所以展開後什麼都化簡不了。程式用 128 個不同的呼叫點輪流呼叫它：

```c
/* 128 個呼叫點輪流執行，都呼叫同一個中等大小的 mix */
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#define R1(k) x ^= x >> 29; x *= 0xBF58476D1CE4E5B9ull + 2 * (k); x += y << 7; y ^= x >> 31; \
              y *= 0x94D049BB133111EBull + 2 * (k); y += x << 9;
#define R4(k) R1(k) R1(k + 1) R1(k + 2) R1(k + 3)
#define R16(k) R4(k) R4(k + 4) R4(k + 8) R4(k + 12)
static ATTR uint64_t mix(uint64_t x, uint64_t y) {
    R16(1)
    return x ^ y;
}
#define SITE(i) __attribute__((noinline)) static uint64_t s##i(uint64_t v) { return mix(v + i, v ^ i) + i; }
#define E8(M, p) M(p##0) M(p##1) M(p##2) M(p##3) M(p##4) M(p##5) M(p##6) M(p##7)
#define E64(M, p) E8(M, p##0) E8(M, p##1) E8(M, p##2) E8(M, p##3) E8(M, p##4) E8(M, p##5) E8(M, p##6) E8(M, p##7)
#define ALL(M) E64(M, 10) E64(M, 11)
ALL(SITE)
#define PTR(i) s##i,
static uint64_t (*const volatile site[])(uint64_t) = { ALL(PTR) };
int main(int argc, char **argv) {
    (void)argv;
    int n = argc > 1 ? 8 : 128;                /* 給任一參數：只用 8 個呼叫點 */
    uint64_t v = 1;
    double best = 1e30;
    enum { CALLS = 1 << 22 };
    for (int r = 0; r < 9; r++) {
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        for (int i = 0; i < CALLS; i++) v = site[i & (n - 1)](v);
        clock_gettime(CLOCK_MONOTONIC, &t1);
        double t = (t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec);
        if (t < best) best = t;
    }
    printf("sites=%-4d %.2f ns/call (v=%llx)\n", n, best / CALLS, (unsigned long long)v);
}
```

編譯器的意見是不要：

```
'mix' not inlined into 's1177' because too costly to inline (cost=765, threshold=337)
```

用 `always_inline` 強迫它：

```bash
clang -O2 '-DATTR=__attribute__((always_inline)) inline' bloat.c -o b_inline
clang -O2 '-DATTR=__attribute__((noinline))'             bloat.c -o b_call
```

每個組合跑 6 次，取 cycles 最小的一次，除以呼叫次數：

| 版本 | `.text` | 128 個呼叫點：cycles / 次 | 每次從 L2 補的指令 line | 8 個呼叫點：cycles / 次 |
|---|---|---|---|---|
| `always_inline` | 123,049 bytes | 157 | **13.9** | 136 |
| `noinline` | 13,873 bytes | 138 | 0.02 | 138 |

- **指令變少，反而變慢**。`always_inline` 的指令數少 2%（95.9 億對 97.8 億），128 個呼叫點時 cycles 卻多 14%。
- **原因可以用紙筆算出來**。展開後每個函式 887 bytes，`887 / 64 = 13.9` 條 cache line。128 份共 111 KB，L1i 只有 32 KB，輪完一圈回來早就被擠掉，每次都要從 L2 重新拿 13.9 條。實測剛好 13.9。
- **只用 8 個呼叫點時兩者相同**。八份約 7 KB，放得下。省下的 `call` 和 `ret` 在這裡幾乎看不到差別。

最後一點解釋了為什麼這種問題很難抓：微基準測試只有一個呼叫點，永遠量不到。它只在完整的大程式裡出現，而且平均分散在各處，不會有一個明顯的熱點。

> 量的事件是 AMD 專用的 `ic_cache_fill_l2`。通用的 `L1-icache-load-misses` 在這台機器上多次執行差了三十幾倍，不適合拿來下結論。

## 用屬性介入

| 屬性 | 效果 | 適合 |
|---|---|---|
| `always_inline` | 不看成本就展開 | 不展開就失去意義的小函式，例如 intrinsics 的包裝 |
| `noinline` | 永遠不展開 | 錯誤處理、想在 profile 裡單獨看見的函式 |
| `cold` | 降低門檻，並把函式移到冷區 | 幾乎不會執行的路徑 |
| `hot` | 把函式移到熱區 | 已量測確認的熱點；有 PGO 就不需要 |
| `flatten` | 把函式裡的所有呼叫盡量展開 | 單一核心迴圈，比逐個標註方便 |

`always_inline` 不是萬能。遞迴函式無法展開進自己，`-O2` 會這樣說：

```
'f' not inlined into 'f' because it should never be inlined (cost=never): recursive call
```

### 把冷路徑搬走

比「讓更多東西 inline」更有效的，常常是**把不該 inline 的部分切出去**：

```c
extern void report(const char *, int);
__attribute__((cold, noinline)) static void fail(int x) {
    report("bad value", x);
    report("retry", x + 1);
}
int parse(int x) {
    if (__builtin_expect(x < 0, 0)) { fail(x); return -1; }
    return x * 7;
}
__attribute__((hot)) int hot_fn(int x) { return x * 9; }
```

```asm
	.text
parse:
	testl	%edi, %edi
	js	.LBB0_1
	leal	(,%rdi,8), %eax
	subl	%edi, %eax
	retq
.LBB0_1:
	pushq	%rax
	callq	fail
	...
	.section	.text.unlikely.,"ax",@progbits
fail:
	...
	.section	.text.hot.,"ax",@progbits
hot_fn:
	...
```

`fail` 進了 `.text.unlikely.`，連結器會把這類函式集中到一起。熱路徑不必和錯誤處理共用 cache line。

另一個好處是 `parse` 變小了，所以它自己更容易被展開進別人。這種寫法叫 **outlining（外移）**：錯誤訊息的格式化、重新配置緩衝區這類程式碼，移到 `cold, noinline` 函式裡，留下短短的快速路徑。

## 對比與取捨

| 做法 | 優點 | 缺點 |
|---|---|---|
| 相信預設 | 不用維護，跟著編譯器進步 | 不知道哪裡熱 |
| 手動屬性 | 精準、立即有效 | 程式改了之後，標註可能過時 |
| 調整 `-inline-threshold` | 一次影響全部 | 太粗，熱的冷的一起放寬 |
| PGO | 依實際執行頻率決定 | 要收集並維護 profile |
| LTO（[Ch 22](./22-lto-devirtualization.md)） | 跨檔案也能展開 | 連結變慢 |

跨檔案那一列常被忽略：一般編譯時，編譯器看不到別的 `.c` 的函式本體，**門檻再高也沒用**。這時要開 LTO，或把定義放進標頭檔。

為什麼不找出最佳的展開組合？因為每個決定會影響其他決定，組合數隨呼叫點數量指數成長。Theodoridis 等人在 2022 年針對程式碼大小，用縮減過的搜尋空間找出部分程式的最佳解，拿來和 LLVM 比較，結果顯示現有啟發式仍有改善空間。[Ch 27](./27-mlgo.md) 會看到用機器學習取代這些人工分數的做法。

## 踩雷集錦

1. **「inline 是為了省 call 的時間」**：省 call 是零頭，重點是後續化簡。展開後什麼都化簡不了的大函式，`bloat.c` 示範了它會變慢。
2. **「加了 `inline` 關鍵字就會展開」**：它在 clang 只把門檻從 225 提高到 325。要保證得用 `always_inline`。
3. **「cost 是執行時間」**：它接近程式碼大小。一個 cost 很低的 callee 可能含有很慢的除法。
4. **「函式太大所以不會 inline」**：只有一個呼叫點的 `static` 函式有 15000 分的優惠，幾百行也會消失。
5. **「微基準測試變快，就把它標成 `always_inline`」**：微基準的 i-cache 永遠夠用。要在完整程式上量。
6. **「反組譯裡找不到這個函式，代表沒有執行」**：它可能被抄到二十個地方。

## 進階：再往深一層

**逆向時的影響**。Inlining 是 release 版 binary 難讀的主要原因之一：函式邊界消失，同一段邏輯出現很多份，而且每一份因為常數不同而長得不一樣。函式比對工具依賴函式的形狀，自然會受影響。2025 年有研究專門檢查這件事對機器學習式 binary 分析的衝擊（見延伸閱讀）。實務上的線索是：同一組特殊常數在多處出現，通常就是同一個被展開的函式。[Ch 39](./39-reversing-optimized-binaries.md) 會深入處理。

**除錯資訊**。DWARF 用 `DW_TAG_inlined_subroutine` 記錄展開的來源，所以 `addr2line -i` 和 `perf report` 仍能顯示原本的呼叫鏈。發行版本只要保留分離的除錯檔，這些資訊就還在。

**安全屬性的邊界**。`noinline` 也會用在效能以外的地方，例如避免大型區域陣列被併進遞迴函式的 stack frame。不過它只是最佳化指示，不是安全保證，`noinline` 函式仍可能被改寫簽章或特化。

## 動手練習

1. 替 `checksum` 再加一個 `mode = 16` 的呼叫點。先估計成本會落在 15 和 410 之間的哪裡，再看 remark。
2. 把 `use_any`、`use_cold` 刪掉，只留一個 `mode` 未知的呼叫，並把 `checksum` 改成 `static`。cost 變成多少？為什麼？
3. 用 `clang -O2 -mllvm -inline-threshold=1000` 重編 `inl.c`，比較 `.text` 大小與被展開的數量。
4. 把 `bloat.c` 的呼叫點改成 16、32、64，找出 `always_inline` 開始變慢的位置，和「份數 × 887 bytes 超過 32 KB」的預測比對。

## 本章重點整理

- Inlining 的主要收益是讓呼叫端的資訊流進 callee，解鎖常數傳播、死碼刪除與向量化。
- 成本是「帶入這個呼叫點的已知資訊後，剩下多少程式碼」，所以同一個函式在不同呼叫點有不同結果。
- `cost < threshold` 才展開。門檻受最佳化等級、冷熱與 `inline` 提示影響。
- LLVM 由下往上處理呼叫圖，讓每次評估都面對已化簡的 callee。
- 過度展開的代價是 i-cache，微基準測試看不到，完整程式才會出現。

## 自我檢核

- [ ] 看到 `cost=-14980, threshold=337`，說出這個 callee 的兩個特徵
- [ ] 為什麼由下往上，而不是由上往下？由下往上會錯過什麼？
- [ ] 同事想把一個 200 行的函式標成 `always_inline`，你會問哪些問題？
- [ ] 不看表格，估算 `static int inc(int x) { return x + 1; }` 被呼叫兩次時，第一個呼叫點的 cost
- [ ] 你的專案裡，哪段錯誤處理適合移到 `cold, noinline` 函式？

## 延伸閱讀

### 論文

- **[Understanding and Exploiting Optimal Function Inlining](https://doi.org/10.1145/3503222.3507744)** — Theodoridis、Grosser、Su，ASPLOS（2022）
  - **核心貢獻**：以程式碼大小為目標，實際找出最佳展開組合，拿來檢驗 LLVM 的啟發式
  - **讀哪裡**：先看[讀書會投影片](https://systems-rg.github.io/slides/2022-04-15-inlining.pdf)抓重點，再讀論文中搜尋空間的定義
  - **和本章的關聯**：說明「由下往上的貪婪決策」離最佳解有多遠
  - **前提知識**：本章，以及基本的圖論詞彙
- **[A Deep Dive into Function Inlining and its Security Implications for ML-based Binary Analysis](https://arxiv.org/abs/2512.14045)** — Abusabha 等（2025，arXiv）
  - **讀哪裡**：第 IV、V 節，整理了 LLVM 的決策流程與旗標之間的微妙互動
  - **能學到什麼**：展開策略如何改變 binary 的樣貌，以及對分析工具的影響
  - **前提知識**：本章；第 V 節之後需要一點 binary 相似度分析的背景

### 官方文件與原始碼

- **[InlineCost.cpp（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/llvm/lib/Analysis/InlineCost.cpp)**
  - **讀哪裡**：檔案開頭的 `cl::opt` 列出所有門檻；再看 `CallAnalyzer` 的 `visit*` 函式，每種指令如何計分
  - **能學到什麼**：remark 裡每一分的來源
  - **前提知識**：[Ch 9](./09-first-llvm-pass.md)
- **[Attributes in Clang](https://clang.llvm.org/docs/AttributeReference.html)**
  - **讀哪裡**：搜尋 `always_inline`、`noinline`、`flatten` 三個條目
  - **能學到什麼**：每個屬性保證什麼、不保證什麼，以及可以標在單一呼叫敘述上的寫法
  - **前提知識**：無

展開之後，同一個計算常常在幾條路徑上重複出現。下一章處理「只在某些路徑上重複」的情況。

→ [Ch 19 — 部分冗餘消除（PRE）與 Lazy Code Motion](./19-pre-lazy-code-motion.md)
