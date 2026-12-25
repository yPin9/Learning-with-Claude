# Ch 20 — PGO：用執行數據指導最佳化

> **目標**：能完整跑一次 clang 的 PGO 流程，說得出計數器放在哪、數據如何改變 inlining、程式碼佈局與向量化，並且親手做出一個「profile 選錯、程式變慢四倍」的反例。

> **環境**：LLVM 23.1.8、WSL2 Ubuntu 22.04、Ryzen 7 5700G。先 `source ~/advopt/env.sh`。取樣那一節用 perf 7.4.0；你的機器不一定開放硬體計數器給 WSL 或虛擬機，那一節附有確認方式。

## 為什麼需要這個？

到目前為止，編譯器一直在猜。[Ch 18](./18-inlining-cost-model.md) 的 inliner 只看得到靜態的程式碼大小，[Ch 19](./19-pre-lazy-code-motion.md) 的 PRE 不敢讓任何一條路徑變慢，因為它們都不知道哪條路常走。

猜測有多粗略？這是一個 `switch`，三個 `case` 分別處理三種紀錄。沒有執行數據時，LLVM 的 `print<branch-prob>` 印出：

```
  edge %for.body -> %sw.default probability is 0x000002ab / 0x80000000 = 0.00%
  edge %for.body -> %sw.bb probability is 0x2aaaa9c7 / 0x80000000 = 33.33%
  edge %for.body -> %for.body.i probability is 0x2aaaa9c7 / 0x80000000 = 33.33%
  edge %for.body -> %vector.body37 probability is 0x2aaaa9c7 / 0x80000000 = 33.33%
```

`sw.default` 是 0%，因為那條路最後呼叫 `exit`，啟發式認得這種形狀。其他三條平分，因為它真的不知道。如果實際負載 98% 都是第一種，這個猜測就差得很遠。

早期的解法是叫人標註：C 的 `register`、GCC 的 `__builtin_expect`。人也常猜錯，而且沒人會去標幾萬個分支。**Profile-guided optimization（PGO）** 的想法是：先跑一次，量出來，再編譯一次。1990 年 Pettis 與 Hansen 的〈Profile Guided Code Positioning〉是佈局這一塊的經典起點，後面的 [Ch 21](./21-bolt-post-link.md) 會再遇到它。

## 先建立直覺

把編譯器想成排貨架的店員。靜態啟發式是「看包裝大小猜銷量」；PGO 是「看上個月的銷售紀錄」。熱門商品放門口，沒人買的搬進倉庫。

```
 原始碼 ──► 編譯（加計數器）──► rec.gen ──► 用「訓練負載」跑一次
    │                                              │
    │                                         default_*.profraw
    │                                              │  llvm-profdata merge
    │                                              ▼
    └────► 編譯（讀數據）◄───────────────────  x.profdata
                 │
                 ▼
              最終執行檔
```

比喻有一個重要的破綻：店員只能搬貨，不會把貨弄壞；PGO 也一樣，**數據錯了，結果仍然正確，只是可能更慢**。profile 是提示，不是保證。這點和 [Ch 30](./30-speculation-deopt.md) 的 JIT 投機不同：那裡猜錯必須有回退機制，這裡猜錯只賠速度。

## 完整跑一次

被測程式 `rec.c` 處理一串 64 位元組的紀錄，第 0 個位元組是種類：

```c
// rec.c：處理一串紀錄，每筆 64 位元組，第 0 個位元組是種類
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { REC = 64, N = 1 << 15 };           // 2 MiB 的紀錄，留在 L3 以內

// 種類 0：短紀錄，只有兩個欄位
static uint32_t do_small(const uint8_t *r) {
    uint32_t a, b;
    memcpy(&a, r + 4, 4);
    memcpy(&b, r + 8, 4);
    return a ^ (b >> 3);
}

// 種類 1：整筆加總
static uint32_t do_sum(const uint8_t *r) {
    uint32_t s = 0;
    for (int i = 1; i < REC; i++)
        s += r[i];
    return s;
}

// 種類 2：文字紀錄，逐字元分類
static uint32_t do_text(const uint8_t *r) {
    uint32_t letters = 0, digits = 0, other = 0;
    for (int i = 1; i < REC; i++) {
        uint8_t c = r[i];
        if (c >= 'a' && c <= 'z')      letters++;
        else if (c >= '0' && c <= '9') digits++;
        else                           other++;
    }
    return letters * 3 + digits * 5 + other;
}

uint32_t process(const uint8_t *buf, int n) {
    uint32_t acc = 0;
    for (int i = 0; i < n; i++) {
        const uint8_t *r = buf + (size_t)i * REC;
        switch (r[0]) {
        case 0:  acc += do_small(r); break;
        case 1:  acc += do_sum(r);   break;
        case 2:  acc += do_text(r);  break;
        default: fprintf(stderr, "bad record %d\n", i); exit(1);
        }
    }
    return acc;
}

// 用法：rec <種類 1 的百分比> <種類 2 的百分比> <重複次數>
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int p1 = atoi(argv[1]), p2 = atoi(argv[2]), rounds = atoi(argv[3]);
    uint8_t *buf = malloc((size_t)N * REC);
    uint32_t x = 12345;                    // xorshift32 的種子，非零即可
    for (int i = 0; i < N * REC; i++) {
        x ^= x << 13; x ^= x >> 17; x ^= x << 5;
        buf[i] = (uint8_t)(x >> 8);
    }
    for (int i = 0; i < N; i++) {
        x ^= x << 13; x ^= x >> 17; x ^= x << 5;
        int k = (int)(x % 100);
        buf[i * REC] = k < p1 ? 1 : k < p1 + p2 ? 2 : 0;
    }
    uint32_t acc = 0;
    double best = 1e9;                     // 每筆紀錄的最短奈秒數
    for (int i = 0; i < rounds; i++) {
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        acc += process(buf, N);
        clock_gettime(CLOCK_MONOTONIC, &t1);
        double ns = (t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec);
        if (ns / N < best) best = ns / N;
    }
    printf("%u  %.2f ns/record\n", acc, best);
    free(buf);
    return 0;
}
```

命令列參數決定種類 1 和種類 2 的百分比，剩下的是種類 0。先建立一個函式，把三個步驟包起來：

```bash
clang -O2 rec.c -o rec.base

pgo() {  # 用法：pgo <名稱> <種類1 %> <種類2 %> <重複次數>
  local n=$1; shift; rm -rf prof.$n
  clang -O2 -fprofile-generate=prof.$n rec.c -o rec.gen     # 1. 加計數器
  ./rec.gen "$@" > /dev/null                                # 2. 跑訓練負載
  llvm-profdata merge prof.$n -o $n.profdata                #    合併成編譯器讀的格式
  clang -O2 -fprofile-use=$n.profdata rec.c -o rec.$n       # 3. 帶數據重編
}
pgo mix   1  1 200      # 98% 種類 0，種類 1、2 各 1%
pgo small 0  0 200      # 只有種類 0
pgo text  1 98 200      # 98% 種類 2
```

看一下量到什麼：

```
$ llvm-profdata show --all-functions --counts small.profdata
...
  process:
    Hash: 0x00b8e87b7fec88a4
    Counters: 9
    Block counts: [0, 0, 0, 0, 6553600, 0, 6553600, 200, 0]
Instrumentation level: IR  entry_first = 0  instrument_loop_entries = 0
```

`6553600` = 32768 筆 × 200 輪，`200` 是 `process` 被呼叫的次數。`Hash` 是控制流圖的指紋，等一下會用到。

## 底層機制一：計數器放在哪

最直接的做法是每個基本區塊放一個計數器。LLVM 放得更少。看這個函式：

```c
int step(int x, int y) {
    int r = 0;
    if (x > 0) r += x * y; else r -= y;
    if (y > 9) r ^= x;     else r += 3;
    return r;
}
```

它有 7 個區塊，但 `opt -S -passes=pgo-instr-gen` 只插了 3 個計數器：

```llvm
if.then:                                          ; preds = %entry
  %mul = mul nsw i32 %x, %y
  %add = add nsw i32 0, %mul
  br label %if.end

if.else:                                          ; preds = %entry
  call void @llvm.instrprof.increment(ptr @__profn_step, i64 536873293986372656, i32 3, i32 2)
  ...
if.then2:                                         ; preds = %if.end
  call void @llvm.instrprof.increment(ptr @__profn_step, i64 536873293986372656, i32 3, i32 0)
  ...
if.else3:                                         ; preds = %if.end
  call void @llvm.instrprof.increment(ptr @__profn_step, i64 536873293986372656, i32 3, i32 1)
```

3 個就夠，因為流量守恆：每個區塊「流進來的次數等於流出去的次數」。記三個計數器為 c0、c1、c2：

```
if.then2 = c0,  if.else3 = c1            （直接量到）
if.end   = c0 + c1                       （流出的和）
entry    = if.end = c0 + c1              （兩條路都匯合到 if.end）
if.then  = entry − if.else = c0 + c1 − c2
```

一般化的說法：在 CFG 上取一棵生成樹（spanning tree），只在**不在樹上**的邊放計數器，樹上的邊可以推回來。把出口接回入口當作一條虛擬邊之後，邊數減節點數再加 1 就是需要的計數器數。這裡是 9 − 7 + 1 = 3。

哪些邊該放進樹裡？熱的。LLVM 的 `PGOInstrumentation.cpp` 開頭寫明演算法來自 Knuth 與 Stevenson 1973 年的論文，並且取**最大**權重的樹，讓計數器落在比較冷的邊。此時還沒有 profile，所以權重來自靜態猜測。`CFGMST.h` 還把關鍵邊的權重乘上 1000，盡量不在上面放計數器，否則就得分割它（見 Ch 19）。

每個計數器最後會變成 load、add、store 三個動作：

```llvm
  %pgocount1 = load i64, ptr @__profc_step, align 8
  %1 = add i64 %pgocount1, 1
  store i64 %1, ptr @__profc_step, align 8
```

這不是原子操作。多執行緒程式同時跑會漏計，預設接受這個誤差；需要精確時可加 `-fprofile-update=atomic`，代價是更慢。

> **兩種插樁**：`-fprofile-generate` 在 LLVM IR 上插樁，給最佳化用。`-fprofile-instr-generate` 在 clang 前端插樁，能對回原始碼，主要給測試覆蓋率（`llvm-cov`）用。最佳化請用前者。

## 底層機制二：數據怎麼進到 IR

重編時，編譯器讀進計數、推回每條邊，再寫成 metadata。上面 `small` 版本的 `process`：

```llvm
define dso_local i32 @process(...) local_unnamed_addr #0 !prof !46 {
...
  switch i8 %0, label %sw.default [
...
  ], !prof !49
...
!46 = !{!"function_entry_count", i64 200}
!49 = !{!"branch_weights", i32 0, i32 6553600, i32 0, i32 0}
```

**branch weight** 是一個分支各出口的相對權重。後面的 pass 不直接讀它，而是透過兩個分析：

- **BranchProbabilityInfo（BPI）**：每條邊的機率。有 `!prof` 就用，沒有就靠啟發式。
- **BlockFrequencyInfo（BFI）**：把機率沿 CFG 傳播，算出每個區塊相對於函式入口的執行頻率。

同一個函式，`opt -passes='print<block-freq>'` 在兩種情況下的輸出：

```
沒有 profile                              有 profile（small）
 - entry: float = 1.0                      - entry: float = 1.0, ..., count = 200
 - for.body: float = 20.0                  - for.body: float = 32767.7, ..., count = 6553532
 - sw.bb: float = 6.6666                   - sw.bb: float = 32767.7, ..., count = 6553532
 - for.body.i: float = 6.6666              - for.body.i: float = 0.00048828, ..., count = 0
```

左邊的 `20.0` 是純猜測：不知道圈數時，啟發式假設迴圈會跑若干圈。右邊是真的 32768 圈。注意 `count` 是 6553532 而不是 6553600，因為頻率經過有限精度的換算。

## 底層機制三：哪些決策會改變

### Inlining

`inl.c` 有一個中型函式 `mix`，在熱迴圈裡呼叫一次，在從沒執行過的分支裡呼叫兩次：

```c
    for (int i = 0; i < n; i++) h = mix(h, i);        // 熱
    if (n < 0) h = mix(h, 1) + mix(h, 2);             // 從沒執行過
```

沒有 profile 時，三個呼叫點一視同仁，全部 inline：

```
inl.c:13:37: remark: 'mix' inlined into 'main' with (cost=230, threshold=337) ...
inl.c:14:20: remark: 'mix' inlined into 'main' with (cost=225, threshold=337) ...
inl.c:14:32: remark: 'mix' inlined into 'main' with (cost=225, threshold=337) ...
```

有 profile 時：

```
inl.c:13:37: remark: 'mix' inlined into 'main' with (cost=always): benefit over cost ...
inl.c:14:20: remark: 'mix' not inlined into 'main' because too costly to inline (cost=225, threshold=45) ...
inl.c:14:32: remark: 'mix' not inlined into 'main' because too costly to inline (cost=225, threshold=45) ...
```

冷呼叫點的門檻從 337 降到 45（`-inline-cold-callsite-threshold` 的預設值），熱呼叫點則改用成本效益分析，算出省下的週期值得這些大小。如果效益分析沒有下結論，熱呼叫點的門檻是 3000（`-hot-callsite-threshold`）。

> 實際輸出裡還有另一組 `threshold=112` 的訊息。那是 PGO 專用的 **pre-inliner**：它在插樁之前先 inline 很小的函式，減少計數器數量。插樁與重編兩次都要跑它，CFG 才對得上。112 是它的門檻 75（`-preinline-threshold`）加上「被呼叫者只有一個區塊」的 50% 獎勵。

### 程式碼佈局

`small` 版本裡，種類 0 的處理緊接著迴圈，其他種類全部搬到函式後面：

```
    10d0:      	movq	%rdx, %r9
    10d3:      	shlq	$0x6, %r9
    10d7:      	movzbl	(%rdi,%r9), %r8d
    10dc:      	testl	%r8d, %r8d
    10df:      	jne	0x1109 <process+0x59>       ; 不是種類 0 才跳走
    10e1:      	movl	0x8(%rdi,%r9), %r8d         ; do_small 已經 inline 在這裡
    10e6:      	shrl	$0x3, %r8d
    10ea:      	xorl	0x4(%rdi,%r9), %r8d
    10ef:      	addl	%r8d, %eax
    10f2:      	incq	%rdx
    10f5:      	addq	$0x40, %rsi
    10f9:      	cmpq	%rcx, %rdx
    10fc:      	jne	0x10d0 <process+0x20>
```

整個熱迴圈只有一個會成立的跳躍（回到開頭）。沒有 profile 的版本，熱迴圈的跳躍分散在 `0x11a5` 到 `0x1679` 之間。比較順序也變了：PGO 版先測種類 0。

### 向量化與展開

這是最容易被忽略的一項。同一份 `rec.c`，不帶 profile 時 `do_sum` 和 `do_text` 的迴圈都有向量化：

```
rec.c:21:5: remark: vectorized loop (vectorization width: 4, interleaved count: 2) ...
rec.c:29:5: remark: vectorized loop (vectorization width: 4, interleaved count: 2) ...
```

帶 `small.profdata` 時：

```
rec.c:21:5: remark: the cost-model indicates that vectorization is not beneficial [-Rpass-missed=loop-vectorize]
rec.c:29:5: remark: the cost-model indicates that vectorization is not beneficial [-Rpass-missed=loop-vectorize]
```

數據說這兩個迴圈執行 0 次，編譯器就不替它們花程式碼大小。訓練時沒走到的路，會退回最樸素的純量迴圈。

## 效果，以及 profile 不代表真實負載時的下場

每筆紀錄的奈秒數。程式本身回報每輪的最小值，再取 5 次執行中最小的：

| 執行檔（訓練負載） | 測：全部種類 0 | 測：各 1% | 測：98% 種類 2 | 測：98% 種類 1 |
|---|---|---|---|---|
| `rec.base`（無 PGO） | 0.75 | 1.25 | 30.5 | 4.09 |
| `rec.mix`（98% 種類 0） | 0.72 | 1.14 | 30.0 | 4.13 |
| `rec.small`（100% 種類 0） | 0.73 | 2.11 | **122.5** | **17.1** |
| `rec.text`（98% 種類 2） | 1.20 | 1.60 | 30.2 | 4.13 |
| `rec.gen`（插樁版） | 0.76 | 1.70 | 98.9 | 4.42 |

條件：WSL2、Ryzen 7 5700G、`-O2`、無 `-march`。同一欄的中位數與最小值差距在 2% 以內，所以小於幾個百分點的差別不要當真。

> 我們第一次量的時候，同一台機器上還跑著別的編譯工作。那次 `rec.text` 看起來在自己的負載上快 20%，機器安靜後重測，差距消失了。量出「有效」時，先懷疑環境。

讀這張表：

1. **訓練對了，收穫很小。** `rec.mix` 在自己的負載上快約 9%，`rec.text` 和 `rec.small` 在自己的負載上和基準沒有可靠的差別。這支程式很小，指令快取與分支預測本來就不是瓶頸。PGO 的主場是大型程式。
2. **訓練錯了，代價很大。** `rec.small` 遇到種類 2 或種類 1 為主的負載，都慢約 4 倍。原因就是上一節看到的：沒有向量化。
3. **佈局也會反過來咬人。** `rec.text` 把種類 0 當成少數，測全部種類 0 時從 0.75 變成 1.20。
4. **1% 就能救回來。** `rec.mix` 的訓練資料只有 1% 的種類 1 和 2，但它在另外兩種負載上完全沒有變差。

第 2、4 點合起來是 PGO 最重要的實務規則：**「很少走」和「從沒走過」是兩件事**。訓練負載不必精準重現線上的比例，但每一條你在乎的路徑都要走到。

把多種負載合併的做法是分別收集再加權：

```bash
llvm-profdata merge -weighted-input=9,a.profraw -weighted-input=1,b.profraw -o all.profdata
```

## 取樣式 PGO：不插樁也能收集

插樁版有自己的問題。上表的 `rec.gen` 在種類 2 上比基準慢 3.2 倍，這種執行檔不能放到線上，只能靠人造的訓練負載，於是又回到「負載不具代表性」。

**Sample PGO** 換一個方向：直接對線上的正式執行檔取樣，用除錯資訊把位址對回原始碼位置。Google 在 CGO 2016 發表的 AutoFDO 是代表作。

```
插樁：精確次數，慢，要特製執行檔        對應方式：CFG 上的計數器編號
取樣：統計估計，幾乎不影響執行，正式檔   對應方式：函式內行號偏移 + discriminator
```

**Discriminator** 是除錯資訊裡的小編號，用來區分同一行上的不同區塊，例如 `for` 那一行同時有條件和遞增。

標準流程靠 CPU 的分支堆疊，例如 Intel 的 LBR（Last Branch Record），`perf record -b` 會記下最近幾十次成立的分支：

```bash
perf record -b -e cycles:u ./app             # 本段未實測：本機不支援分支堆疊
llvm-profgen --binary=./app --perfdata=perf.data --output=app.prof
clang -O2 -fprofile-sample-use=app.prof ...
```

先確認你的環境支不支援。在我們這台 WSL2 上會失敗：

```
$ perf record -b -e cycles:u ls
Error:
...
cycles:uH: PMU Hardware or event type doesn't support branch stack sampling.
```

給 `llvm-profgen` 一份沒有 `-b` 的資料，它也不收：`error: Invalid perf script input!`。

### 沒有分支堆疊時自己轉

普通的 `perf record` 還是能用，它記錄「被打斷時停在哪條指令」。LLVM 的 sample profile 有文字格式，我們可以自己產生：

```python
"""把 perf 的 IP 取樣（沒有分支堆疊）轉成 LLVM 的文字格式 sample profile。
用法：perf script -F ip | ip2prof.py <執行檔，非 PIE，帶 -gmlt> > out.prof"""
import collections, json, subprocess, sys

def base_discriminator(d):
    """解出 LLVM discriminator 的 base 欄位（前綴編碼，見 DebugInfoMetadata.h）。"""
    if d & 1: return 0
    d >>= 1
    return ((d >> 1) & 0xfe0) | (d & 0x1f) if d & 0x20 else d & 0x1f

hits = collections.Counter(int(l, 16) for l in sys.stdin if l.strip())
req = "\n".join(hex(a) for a in hits)
out = subprocess.run(["llvm-symbolizer", "-e", sys.argv[1], "--inlines", "--output-style=JSON"],
                     input=req, capture_output=True, text=True, check=True).stdout

node = lambda: {"body": collections.Counter(), "calls": {}}
top = collections.defaultdict(node)
for (addr, n), line in zip(hits.items(), out.splitlines()):
    frames = json.loads(line).get("Symbol", [])[::-1]            # 最外層在前
    # 沒有除錯資訊（libc），或編譯器合成的指令（行號 0）：丟掉
    if not frames or any(f["Line"] < max(f["StartLine"], 1) for f in frames): continue
    cur = top[frames[0]["FunctionName"]]
    for f, inner in zip(frames, frames[1:] + [None]):
        loc = (f["Line"] - f["StartLine"], base_discriminator(f["Discriminator"]))
        if inner is None:
            cur["body"][loc] = max(cur["body"][loc], n)          # 同一位置取最熱的指令
        else:
            cur = cur["calls"].setdefault((loc, inner["FunctionName"]), node())

total = lambda f: sum(f["body"].values()) + sum(map(total, f["calls"].values()))
fmt = lambda l: f"{l[0]}.{l[1]}" if l[1] else f"{l[0]}"
def dump(f, depth):
    pad = " " * depth
    for l, n in sorted(f["body"].items()): print(f"{pad}{fmt(l)}: {n}")
    for (l, name), g in sorted(f["calls"].items()):
        print(f"{pad}{fmt(l)}: {name}:{total(g)}"); dump(g, depth + 1)
for name, f in sorted(top.items(), key=lambda kv: -total(kv[1])):
    print(f"{name}:{total(f)}:0"); dump(f, 1)                   # 沒有分支資料，函式入口次數填 0
```

```bash
clang -O2 -gmlt -fdebug-info-for-profiling -no-pie rec.c -o rec.dbg
perf record -F 2000 -e cycles:u -o s.data ./rec.dbg 1 1 40000
perf script -i s.data -F ip | python3 ip2prof.py rec.dbg > s.mix.prof
clang -O2 -gmlt -fprofile-sample-use=s.mix.prof rec.c -o rec.smix
```

`-gmlt` 只產生行號表，比 `-g` 小。`-no-pie` 讓位址固定，省掉換算。產生的檔案可以直接讀：

```
process:2073:0
 2.1: 16
 2.2: 280
 3: 18
 4: 1334
 11: 5
 5: do_small:305
  4: 305
 6: do_sum:49
  2.1: 6
  3: 43
 7: do_text:66
...
```

`5: do_small:305` 的意思是「`process` 開頭往下第 5 行，inline 進來的 `do_small`，共 305 個樣本」。行號用相對偏移，所以在函式上方加註解不會讓 profile 失效。

同樣條件下的結果（ns／筆，5 次最小值）：

| 執行檔 | 全部種類 0 | 各 1% | 98% 種類 2 |
|---|---|---|---|
| `rec.base` | 0.75 | 1.25 | 30.5 |
| `rec.smix`（取樣，98% 種類 0） | 0.72 | 1.14 | 30.2 |
| `rec.ssmall`（取樣，100% 種類 0） | 0.72 | 1.16 | 31.5 |

三千多個樣本就得到和插樁版 `rec.mix` 相同的效果。更有意思的是最後一格：同樣是「只用種類 0 訓練」，插樁版慢到 122.5，取樣版是 31.5，幾乎沒受傷。看 IR 裡那個 `switch` 的權重就知道原因：

```llvm
!65 = !{!"branch_weights", i32 0, i32 386, i32 339, i32 339}
```

種類 1、2 明明一個樣本都沒有，權重卻不是 0。樣本有漏有偏，`sample-profile` pass 必須把殘缺的計數補成流量一致的一組數字，推論時沒有把這兩條路當成死路，迴圈因此保住了向量化。插樁的 0 是量到的事實，取樣的 0 只是「沒看到」。

> 文件裡有個旗標叫 `-fprofile-sample-accurate`，看起來像是「沒抽到就當成冷」。我們試了：在這個例子裡權重完全一樣，兩個迴圈也照樣向量化。不要只看旗標名稱就下結論。

這個自製轉換有明確的缺陷，不要拿去上線：樣本數反映的是**時間**，不是**次數**，慢指令會被高估；沒有分支資料，函式入口次數只能填 0。這正是業界想要 LBR 的理由。

### CSSPGO

取樣式 PGO 有兩個老問題。其一，最佳化之後行號對應會失真：程式碼被複製、合併、刪除，樣本歸不回原位。其二，同一個函式從不同呼叫者進來，行為可能不同，混在一起平均就失去資訊。

Meta 的 **CSSPGO**（Context-Sensitive Sampling-based PGO，CGO 2024）對應兩個解法：

- **Pseudo-probe**：在每個區塊放一個不產生指令的標記，隨最佳化一起移動，只在執行檔裡留 metadata。
- **上下文敏感**：同時取樣分支堆疊和呼叫堆疊，還原「誰呼叫了誰」。

標記本身可以看到：

```
$ clang -O2 -fpseudo-probe-for-profiling -S -emit-llvm rec.c -o - | grep pseudoprobe | head -2
  call void @llvm.pseudoprobe(i64 5817753744843240784, i64 1, i32 0, i64 -1)
  call void @llvm.pseudoprobe(i64 5817753744843240784, i64 2, i32 0, i64 -1)
$ clang -O2 -gmlt -fpseudo-probe-for-profiling -c rec.c -o probe.o && llvm-readelf -SW probe.o | grep pseudo
  [ 6] .pseudo_probe_desc PROGBITS ...
  [23] .pseudo_probe     PROGBITS ...
```

論文報告它在 Meta 的伺服器負載上比 AutoFDO 再快 1–5%，額外開銷可忽略；相對地，他們量到插樁版的開銷約 73%。完整流程需要分支堆疊，本機未實測。

## 對比與取捨

| | 插樁 PGO | 取樣 PGO（AutoFDO） | CSSPGO |
|---|---|---|---|
| 收集開銷 | 高（本章例子最多 3.2 倍） | 低 | 低 |
| 計數品質 | 精確 | 統計估計，對應會失真 | 介於兩者 |
| 需要 | 特製執行檔、訓練負載 | 正式執行檔、行號資訊、最好有 LBR | 同左，加 pseudo-probe |
| 沒看到的程式碼 | 確定是 0，當成冷 | 由流量推論補值，不一定是 0 | 同左 |
| 適合 | 有好的 benchmark 的工具：編譯器、直譯器、瀏覽器 | 能從線上取樣的伺服器 | 大型伺服器群 |

`__builtin_expect` 還有用嗎？有，但只適合你能保證的事，例如錯誤處理。它不會更新，負載變了也不會告訴你。

## 踩雷集錦

1. **以為 profile 只影響分支排列**：本章最大的效能差距來自向量化被關掉。inlining、展開、向量化都會看冷熱。
2. **以為「PGO 至少不會更慢」**：`rec.small` 慢了 4 倍。訓練沒走到的路徑，要當成「被要求縮小體積」來想。
3. **改了程式卻沿用舊 profile**：插樁 profile 用 CFG 指紋比對。只加註解沒事；多加一個 `if`，那個函式的數據會整份丟棄：
   ```
   warning: rec_new.c: function control flow change detected (hash mismatch) process Hash = 5832819441022948 up to 21922000 count discarded [-Wbackend-plugin]
   ```
   只是一個 warning，在大型建置裡很容易被淹沒。
4. **第一步和第三步用不同的旗標**：插樁和重編的最佳化等級、巨集、pre-inliner 設定不同，CFG 就對不上，結果同第 3 點。
5. **程式沒有正常結束，拿不到 `.profraw`**：計數在 `exit` 時才寫檔。被 `SIGKILL` 的伺服器什麼都不會留下，要自己呼叫 `__llvm_profile_write_file()`，或用 `-fprofile-continuous` 讓計數持續同步到檔案。
6. **直接把 `.profraw` 餵給 `-fprofile-use`**：要先用 `llvm-profdata merge` 轉換。即使只有一個檔案也要。

## 進階：再往深一層

**Value profiling。** 除了次數，插樁還會記錄某些「值」：間接呼叫的目標、`memcpy` 的長度。編譯器據此產生「先比較最常見的值，再走一般路徑」的程式碼。間接呼叫那一項叫 indirect call promotion，[Ch 22](./22-lto-devirtualization.md) 會實跑。

**Context-sensitive 插樁。** `-fcs-profile-generate` 在 inlining **之後**再插一次樁，讓同一個函式在不同呼叫點有各自的計數。代價是要多跑一輪訓練。

**資安角度。** profile 會洩漏資訊：哪些分支沒走過、哪些函式名稱存在，都寫在 `.profdata` 裡。更細的問題是，PGO 會依照訓練資料決定要不要把無分支的程式碼改成分支。替 constant-time 程式碼開 PGO 之前，先讀 [Ch 38](./38-optimization-vs-security.md)，並檢查最後的組語。

## 動手練習

1. 用同一個 `rec.gen` 先跑 `0 0 200`，再跑 `50 50 1`，兩份計數合併後重編。只多一輪訓練，`rec.small` 的災難消失了嗎？先猜，再量。
2. 對 `step` 函式手動給一組 c0、c1、c2，照本章的公式推回 7 個區塊的次數，再寫 `main` 呼叫它，用 `llvm-profdata show --counts` 核對。
3. 把 `s.small.prof` 裡 `do_small` 的樣本數乘以 100 再編譯，看 `switch` 的權重怎麼變。推論出來的另外兩個權重跟著變了嗎？

<details>
<summary>第 1 題結果</summary>

消失了。兩個迴圈都恢復向量化，種類 1、2 為主的負載也回到基準的水準。

原因要看 `llvm-profdata show --detailed-summary`：LLVM 依照「累計涵蓋多少比例的總次數」劃分冷熱。`do_sum` 每筆紀錄的內層迴圈跑 63 圈，所以一輪 50/50 就累積了約百萬次，遠遠離開冷的區間。

</details>

## 本章重點整理

- PGO 用執行數據取代靜態猜測。數據錯只影響速度，不影響正確性。
- 計數器只放在生成樹以外的邊，其餘用流量守恆推回。
- 數據以 `!prof` 進入 IR，經 BPI、BFI 影響 inlining、佈局、展開與向量化。
- 訓練負載要涵蓋每一條在乎的路徑。「少」可以，「零」很危險。

## 自我檢核

- [ ] 不看筆記，畫出 PGO 三步驟，標出每一步的輸入和輸出檔
- [ ] 能解釋為什麼 7 個區塊用 3 個計數器就夠
- [ ] 同事說「我們開 PGO 之後線上變慢」，你會先問哪三個問題？
- [ ] 能說明插樁的 0 和取樣的 0 有什麼不同，以及造成的後果
- [ ] 你手上的專案適合插樁還是取樣？理由是什麼？

## 延伸閱讀

### 論文

- **[AutoFDO: Automatic Feedback-Directed Optimization for Warehouse-Scale Applications](https://research.google/pubs/autofdo-automatic-feedback-directed-optimization-for-warehouse-scale-applications/)** — Chen、Li、Moseley，CGO（2016）
  - **讀哪裡**：系統架構與「如何容忍過期的 profile」
  - **能學到什麼**：為什麼線上取樣能取代插樁，以及對應失真如何處理
  - **前提知識**：本章的取樣一節
- **[Revamping Sampling-Based PGO with Context-Sensitivity and Pseudo-Instrumentation](https://htyu.github.io/paper/Revamping_Sampling_based_PGO_with_Context_sensitivity_and_Pseudo_instrumentation_preprint.pdf)** — He、Yu、Wang、Oh，CGO（2024）
  - **讀哪裡**：導論的動機，以及評估中 profile 品質與開銷的比較
  - **能學到什麼**：CSSPGO 的兩個設計各貢獻多少
  - **前提知識**：先懂 AutoFDO 的對應方式
- **[Optimally Profiling and Tracing Programs](https://static.aminer.org/pdf/PDF/000/546/002/optimally_profiling_and_tracing_programs.pdf)** — Ball、Larus，ACM TOPLAS 16(3)（1994）
  - **讀哪裡**：用生成樹放置計數器的部分；追蹤（tracing）可跳過
  - **能學到什麼**：本章「3 個計數器就夠」的完整論證
  - **前提知識**：圖論的生成樹

### 官方文件

- **[Clang User's Manual：Profile Guided Optimization](https://clang.llvm.org/docs/UsersManual.html#profile-guided-optimization)**
  - **讀哪裡**：「Differences Between Sampling and Instrumentation」與檔名樣式（`%p`、`%m`、`%c`）
  - **能學到什麼**：多行程、長時間執行的程式該怎麼收集
  - **前提知識**：跑過本章的三步驟
- **[How To Build Clang and LLVM with PGO](https://llvm.org/docs/HowToBuildWithPGO.html)**
  - **讀哪裡**：整篇
  - **能學到什麼**：大型專案如何選訓練負載
  - **前提知識**：會用 CMake 建 LLVM
- **[LLVM Block Frequency Terminology](https://llvm.org/docs/BlockFrequencyTerminology.html)**
  - **讀哪裡**：整篇，很短
  - **能學到什麼**：branch weight、probability、frequency 的精確差別
  - **前提知識**：Ch 4 的 CFG

想看量測方法而不是編譯器內部，可讀 [perf_bench 的 PGO 章](../../systems/perf_bench/11-pgo-bolt-propeller.md)。

PGO 在編譯時決定佈局，但那時還不知道最後的位址，也看不到連結進來的其他東西。下一章等連結完再動手。

→ [Ch 21 BOLT 與連結後最佳化](./21-bolt-post-link.md)
