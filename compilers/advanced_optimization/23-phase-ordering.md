# Ch 23 — Phase ordering：pass 順序為什麼難

> **目標**：看懂 pass 之間怎麼互相幫忙、互相破壞；能用 `opt` 做出「同一組 pass、不同順序、不同結果」的實驗；能說明 `-O2` 的順序是怎麼妥協出來的。

> **環境**：LLVM 23.1.8（`opt`、`clang`、`llc`），WSL2 Ubuntu 22.04 / x86-64。先執行 `source ~/advopt/env.sh`。不同 LLVM 版本的 pass 名稱、選項與輸出都可能不同。

## 為什麼需要這個？

到目前為止，我們一次看一個 pass。真正的 `-O2` 會把約一百個 pass（含重複）排成一列，前一個的輸出是下一個的輸入。這時會冒出一個單看任何一個 pass 都看不到的問題：**誰先誰後？**

如果每個 pass 都只會讓程式變好，而且彼此不影響，順序就無所謂。實際上兩個前提都不成立：

- 一個 pass 可能替別人**製造機會**。
- 一個 pass 也可能**毀掉**別人需要的樣子，而且毀掉之後找不回來。

這叫做 **phase ordering problem（階段順序問題）**。編譯器研究者從 1990 年代就在系統化地量測它，今天仍沒有通用解。Part 4 的四章，其實都是在回答同一句話：「既然順序排不好，那怎麼辦？」

## 先建立直覺

想像你在整理一箱零件，手上有兩個動作：

- 動作 A：把散落的螺絲依尺寸排好。
- 動作 B：把相同的零件合併成一包。

先排好再合併，相同的螺絲剛好相鄰，合併很順利。先合併再排，合併時根本沒發現它們相同。這是**啟用（enabling）**。

再加一個動作 C：把整箱零件灌膠固定。C 本身完成了「不會散掉」的目標，但之後 A、B 都做不了。這是**禁用（disabling）**。

```
啟用：   A ──製造機會──> B            順序 A,B 比 B,A 好
禁用：   C ──破壞前提──x B            順序 B,C 比 C,B 好
互相啟用： A <──────────> B            A,B,A,B,... 要跑幾輪才夠？
```

第三種最麻煩：沒有任何一個固定的單次順序是對的，只能重複跑。

這個比喻有一個限制：灌膠永遠無法復原，但編譯器裡有些「被破壞的形式」可以由另一個 pass 還原，等一下就會看到。

> 本章會用到 SSA、基本區塊與常見的純量最佳化。不熟的話先回看 [Ch 4 CFG、支配關係與 SSA](./04-cfg-dominance-ssa.md) 與 [Ch 6 純量最佳化](./06-scalar-optimizations.md)。

## 啟用：reassociate 替 GVN 鋪路

**GVN（global value numbering）** 找出計算相同的指令並合併。它認得 `a+b` 和 `b+a` 相同，但不會自己改變括號。**reassociate** 則把加法鏈重排成固定的順序。

把下面存成 `enable.ll`。`%t2` 和 `%u2` 都是 a+b+c，只是括號不同：

```llvm
define i32 @enable(i32 %a, i32 %b, i32 %c) {
  %t1 = add i32 %a, %b
  %t2 = add i32 %t1, %c
  %u1 = add i32 %c, %b
  %u2 = add i32 %u1, %a
  %r = mul i32 %t2, %u2
  ret i32 %r
}
```

兩種順序各跑一次：

```bash
opt -S -passes=gvn,reassociate enable.ll
opt -S -passes=reassociate,gvn enable.ll
```

先 GVN（省略檔頭）：

```llvm
define i32 @enable(i32 %a, i32 %b, i32 %c) {
  %t1 = add i32 %b, %a
  %t2 = add i32 %t1, %c
  %u1 = add i32 %b, %a
  %u2 = add i32 %u1, %c
  %r = mul i32 %u2, %t2
  ret i32 %r
}
```

先 reassociate：

```llvm
define i32 @enable(i32 %a, i32 %b, i32 %c) {
  %t1 = add i32 %b, %a
  %t2 = add i32 %t1, %c
  %r = mul i32 %t2, %t2
  ret i32 %r
}
```

第一份輸出很諷刺：重排之後 `%t1` 和 `%u1` 已經**一字不差**，但 GVN 已經下班了。同樣兩個 pass，一個順序留下五條運算，另一個只剩三條。

## 禁用：simplifycfg 讓 jump threading 無路可走

**Jump threading（跳躍穿引）**處理這種情況：從某個前驅區塊進來時，後面的條件其實已經確定，於是讓那條路直接跳到目的地，跳過判斷。它需要**看得到不同的控制流路徑**。

**simplifycfg** 則會把小的分支換成 `select`（條件選值，不需要跳躍）。它會**消滅控制流路徑**。

`thread.ll`：

```llvm
declare void @hot()
declare void @cold()

define void @thread(i1 %c) {
entry:
  br i1 %c, label %then, label %join
then:
  br label %join
join:
  %v = phi i32 [ 0, %entry ], [ 1, %then ]
  %t = icmp eq i32 %v, 0
  br i1 %t, label %a, label %b
a:
  call void @hot()
  br label %end
b:
  call void @cold()
  br label %end
end:
  ret void
}
```

人眼看得出來：`%c` 為真就走 `b`，為假就走 `a`，中間的 phi 和比較都是多餘的。

```bash
opt -S -passes=jump-threading,simplifycfg thread.ll
opt -S -passes=simplifycfg,jump-threading thread.ll
```

先 jump-threading（省略後面相同的 `a`、`b`、`end` 區塊）：

```llvm
entry:
  br i1 %c, label %b, label %a
...
```

先 simplifycfg：

```llvm
entry:
  %spec.select = select i1 %c, i32 1, i32 0
  %t = icmp eq i32 %spec.select, 0
  br i1 %t, label %a, label %b
...
```

第二種順序裡，`simplifycfg` 把 `then` 區塊併掉，phi 變成 `select`。`entry` 沒有前驅，jump threading 找不到可以穿引的路徑，原樣返回。

### 有時可以補救

這一題還有救，因為另一個 pass 懂得化簡「`select` 之後比較」：

```bash
opt -S -passes=simplifycfg,instcombine,jump-threading thread.ll
```

輸出的 `entry` 又變回 `br i1 %c, label %b, label %a`。但不是每次都有補丁：[Ch 12](./12-loop-transformations.md) 的矩陣乘法，就因為前面的 pass 先把 `C[i][j]` 的累加提升到暫存器，讓 interchange 做不下去。

所以精確的說法是：禁用是**相對於後面還有哪些 pass** 而言的。這也是 `instcombine` 在 pipeline 裡一再出現的原因之一：它是收尾工。

## 前提形式：loop-vectorize 要先有 loop-rotate

有些 pass 不是「效果比較差」，而是**完全不動**，因為輸入不符合它要求的形式。`four.c`：

```c
int four(const int *p) {
    int s = 0;
    for (int i = 0; i < 4; i++)
        s += p[i] * p[i];
    return s;
}
```

先產生「準備好被最佳化、但還沒最佳化」的 IR。直接用 `-O0` 產生的 IR 會帶 `optnone` 屬性，後面的 pass 會跳過它：

```bash
clang -O2 -Xclang -disable-llvm-passes -S -emit-llvm four.c -o four.ll
for p in "sroa,loop-vectorize,loop(loop-rotate)" \
         "sroa,loop(loop-rotate),loop-vectorize"; do
  echo "$p"
  opt -S -passes="function($p)" four.ll | grep -c '<4 x i32>'
done
```

輸出（數字是出現 4 路向量型別的行數）：

```
sroa,loop-vectorize,loop(loop-rotate)
0
sroa,loop(loop-rotate),loop-vectorize
6
```

`loop-rotate` 把「先判斷再執行」的迴圈改成「執行完再判斷」。問問向量化器沒有旋轉時卡在哪裡：

```bash
opt -passes="function(sroa,loop-vectorize)" -disable-output \
    -pass-remarks-analysis=loop-vectorize -pass-remarks-missed=loop-vectorize four.ll
```

```
remark: <unknown>:0:0: loop not vectorized: value that could not be identified as reduction is used outside the loop
remark: <unknown>:0:0: loop not vectorized
```

它說「看不出這是 reduction（累加）」，字面上完全沒提到旋轉。**remark 說的是症狀，不一定是病因**：你可能會去改累加的寫法，但真正缺的是前一個 pass。迴圈形式見 [Ch 10](./10-loop-canonical-scev.md)，向量化見 [Ch 15](./15-loop-vectorization-vplan.md)。

## 底層機制：`-O2` pipeline 長什麼樣

不用猜，直接請 `opt` 印出來：

```bash
opt -passes='default<O2>' -print-pipeline-passes -disable-output four.ll
```

原始輸出是一整行，帶著很多選項。下面去掉 `<...>` 選項、手動換行並加上右側註解，只留骨架：

```
annotation2metadata, forceattrs, inferattrs, ...
function(... simplifycfg, sroa, early-cse),          早期清理：先變成 SSA
ipsccp, called-value-propagation, globalopt,         跨函式常數
function(mem2reg, instcombine, simplifycfg), ...
cgscc(devirt(                                        由 callee 往 caller
    inline, function-attrs, ...
    function(sroa, early-cse, ..., jump-threading, correlated-propagation, ...,
             simplifycfg, instcombine, ..., reassociate, constraint-elimination,
             loop-mssa(..., licm, loop-rotate, licm, simple-loop-unswitch),
             simplifycfg, instcombine,
             loop(loop-idiom, indvars, ..., loop-deletion, loop-unroll-full),
             sroa, ..., gvn, sccp, bdce, instcombine,
             ..., jump-threading, correlated-propagation, adce, memcpyopt, dse, ...,
             simplifycfg, instcombine), ...)),
..., globalopt, globaldce, ...                       inline 之後的全域清理
function(..., loop(loop-rotate, loop-deletion, loop-interchange), loop-distribute, ...,
         loop-vectorize, ..., instcombine, simplifycfg, slp-vectorizer, ...,
         instcombine, loop-unroll, ..., sroa, ..., instcombine, loop-mssa(licm), ...,
         simplifycfg), ...
```

這是 `opt` 的版本。`clang -O2` 實際跑的略有出入，可以用 `clang -O2 -c four.c -o /dev/null -mllvm -print-pipeline-passes` 印出來比對；在 23.1.8 上，clang 少了 `loop-interchange` 與結尾的 `verify`，多了 `declare-to-assign`。

對照前面三個實驗，順序的理由就浮出來了：

| 觀察 | 理由 |
|---|---|
| `reassociate` 在 `gvn` 前面 | 第一個實驗：先排好，才看得出相同 |
| `cgscc` 裡先 `jump-threading`，之後才 `simplifycfg` | 第二個實驗：先穿引，再清理。但更早的清理階段已經跑過兩次 `simplifycfg`，那部分得靠 `instcombine` 補救 |
| `loop-rotate` 在第二次 `licm` 與 `loop-vectorize` 前面 | 第三個實驗：提供它們要的形式 |
| `inline` 與整串純量最佳化包在同一個 `cgscc` 裡 | callee 先變小，caller 才能更準確地判斷要不要 inline，見 [Ch 18](./18-inlining-cost-model.md) |
| 向量化放在很後面 | 先讓 IR 接近最終形狀，cost model 才估得準；太早做會擋住純量化簡 |

重複也是設計的一部分。數一下名稱：

```bash
opt -passes='default<O2>' -print-pipeline-passes -disable-output four.ll \
  | sed 's/<[^>]*>//g' | tr '(),' '\n' | sort | uniq -c | sort -rn | grep -v ' $' | head -5
```

```
      8 simplifycfg
      8 instcombine
      7 function
      4 sroa
      4 licm
```

（`function` 是巢狀結構，不是 pass。）`simplifycfg` 出現八次，而且**每次選項不一樣**。原始輸出裡，前段帶 `keep-loops`、`no-switch-to-lookup`；向量化之後那次才改成 `no-keep-loops`、`switch-to-lookup`。把 switch 變成查表是好事，但太早做會把控制流藏進記憶體載入，後面的 pass 就看不懂了。這是工程師替「禁用」打的補丁：同一個 pass，前面收著做，最後才放開。

### `-O3` 比 `-O2` 多了什麼

把兩份 pipeline 拆行後 `diff`，在 23.1.8 上只有五處差異：多了 `callsite-splitting`、`argpromotion`、`chr`；`simple-loop-unswitch` 開啟 nontrivial 模式；`loop-unroll` 的等級變成 O3。大部分的順序是共用的。部分 pass 還會看優化等級調整內部門檻，這不會出現在 pipeline 文字裡。

## 把所有順序都試一遍？

八個 pass 排成長度 5 的序列（可重複）有 8^5 = 32768 種。每種都從頭跑很浪費，但 Kulkarni 等人（CGO 2006）示範過一個關鍵觀察：**很多不同的順序會走到同一份程式碼**。把「程式碼」當節點、「套用 pass」當邊，要探索的是圖，不是所有字串。

```
          gvn                 licm
   s0 ─────────> s1 ───────────────> s3
    │                                 ↑
    └── licm ──> s2 ───── gvn ────────┘     兩條路到同一個 s3，後續只探索一次
```

受試程式 `search.c` 混合了常數分支、迴圈不變量和括號不同的加法：

```c
int f(const int *p, int n, int a, int b, int c, int mode) {
    int s = 0;
    for (int i = 0; i < n; i++) {
        int flag = 0;
        if (mode) flag = 1;
        int k = (a + b) + c;            /* 迴圈內不變，而且和下面的 m 相等 */
        int m = (c + b) + a;
        if (flag == 0) s += p[i] * k;
        else           s += p[i] * m;
    }
    return s;
}
```

探索器 `explore.py`：

```python
import hashlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

PASSES = {"early-cse": "early-cse", "instcombine": "instcombine", "simplifycfg": "simplifycfg",
          "jump-threading": "jump-threading", "gvn": "gvn", "reassociate": "reassociate",
          "licm": "loop-mssa(licm)", "loop-rotate": "loop(loop-rotate)"}
SRC, DEPTH = sys.argv[1], int(sys.argv[2])

def run(cmd, data):
    return subprocess.run(cmd, input=data, capture_output=True, check=True).stdout

def opt(ir, pipeline):
    return run(["opt", "-S", f"-passes={pipeline}"], ir)

def key(ir):                                 # 註解不算差異；其餘文字相同才算同一份 IR
    return hashlib.sha256(re.sub(rb";.*", b"", ir)).hexdigest()

def cost(ir):                                # .text 位元組數：可重現，不受計時雜訊影響
    obj = run(["llc", "-O2", "-filetype=obj", "-o", "-", "-"], ir)
    return int(re.search(rb"\.text\s+(\d+)", run(["llvm-size", "-A", "-"], obj)).group(1))

raw = open(SRC, "rb").read()
start = opt(raw, "function(sroa)")
seen, frontier, runs = {key(start): ((), start)}, [((), start)], 0
with ThreadPoolExecutor(4) as pool:
    for depth in range(1, DEPTH + 1):
        jobs = [(seq + (p,), ir, PASSES[p]) for seq, ir in frontier for p in PASSES]
        frontier = []
        for seq, ir in pool.map(lambda j: (j[0], opt(j[1], f"function({j[2]})")), jobs):
            if key(ir) not in seen:          # 以前到過這個狀態，後續也都探索過了
                seen[key(ir)] = (seq, ir)
                frontier.append((seq, ir))
        runs += len(jobs)
        print(f"長度 {depth}: 理論序列 {len(PASSES)**depth:>6}  實際執行 {len(jobs):>5}  新 IR {len(frontier):>4}")
    ranked = sorted(pool.map(lambda v: (cost(v[1]), v[0], v[1]), seen.values()))

print(f"不同的 IR {len(seen)} 份，執行 opt {runs} 次")
print(f".text 位元組: 最小 {ranked[0][0]}  中位數 {ranked[len(ranked)//2][0]}  最大 {ranked[-1][0]}")
for c, seq, _ in ranked[:3]:
    print(f"  {c:>4}  {','.join(seq)}")
for level in ("O1", "O2", "O3"):
    print(f"  {cost(opt(raw, f'default<{level}>')):>4}  -{level}")
open("best.ll", "wb").write(ranked[0][2])
```

```bash
clang -O2 -Xclang -disable-llvm-passes -S -emit-llvm search.c -o search.ll
python3 explore.py search.ll 5
```

在我的機器上約 100 秒：

```
長度 1: 理論序列      8  實際執行     8  新 IR    7
長度 2: 理論序列     64  實際執行    56  新 IR   35
長度 3: 理論序列    512  實際執行   280  新 IR  127
長度 4: 理論序列   4096  實際執行  1016  新 IR  323
長度 5: 理論序列  32768  實際執行  2584  新 IR  578
不同的 IR 1071 份，執行 opt 3944 次
.text 位元組: 最小 35  中位數 63  最大 81
    35  jump-threading,reassociate,licm,early-cse,instcombine
    35  reassociate,early-cse,instcombine
    35  reassociate,early-cse,instcombine,jump-threading
   145  -O1
   228  -O2
   468  -O3
```

有三件事值得看：

1. **狀態比序列少得多**。長度 5 的理論序列有 32768 種，累計只遇到 1071 份不同的 IR。這還是高估，因為我們用文字比對，暫存器名稱不同也算不同。
2. **範圍很大**。同樣這八個 pass，最差 81 bytes，最好 35 bytes。好的順序 `reassociate,early-cse,instcombine` 剛好證明兩個分支算的是同一個東西，整個 `if` 消失。
3. **`-O2` 的程式碼大了六倍**。它「輸」了嗎？

### 換一把尺，結論就反過來

`-O2` 的目標是速度。用 `bench.c` 對 4096 個元素重複呼叫，每輪取平均、200 輪取最小：

```c
#include <stdio.h>
#include <time.h>
int f(const int *p, int n, int a, int b, int c, int mode);
static int data[4096];
int main(void) {
    for (int i = 0; i < 4096; i++) data[i] = i;
    double best = 1e9; unsigned sink = 0;
    for (int rep = 0; rep < 200; rep++) {
        struct timespec s, e;
        clock_gettime(CLOCK_MONOTONIC, &s);
        for (int k = 0; k < 200; k++) sink += (unsigned)f(data, 4096, k, 2, 3, k & 1);
        clock_gettime(CLOCK_MONOTONIC, &e);
        double ns = ((e.tv_sec - s.tv_sec) * 1e9 + (e.tv_nsec - s.tv_nsec)) / (200.0 * 4096);
        if (ns < best) best = ns;
    }
    printf("%.3f ns/element (sink=%u)\n", best, sink);
}
```

```bash
clang -O2 -c bench.c -o bench.o
llc -O2 -filetype=obj best.ll -o best.o
opt -passes='default<O2>' search.ll -o - | llc -O2 -filetype=obj -o o2.o
for v in best o2; do clang bench.o $v.o -o $v; ./$v; done
```

在 Ryzen 7 5700G、WSL2、同機有其他負載的情況下跑了數次：35 bytes 版本落在 0.24–0.47 ns/元素，`-O2` 版本落在 0.135–0.139 ns/元素。最小的程式碼比較慢，因為 `-O2` 把迴圈向量化並展開了，用空間換時間。我的八個 pass 裡沒有向量化，再怎麼搜尋也找不到那個版本。

所以搜尋的結果被兩件事框死：**候選 pass 有哪些**，以及**成本函式量的是什麼**。

## 歷史：從手排到搜尋

- **觀察互動**：Whitfield 與 Soffa 在 1990 年代用形式化的規格描述各個轉換的前後條件，系統化地分析誰啟用誰、誰禁用誰。
- **合併 pass**：Click 與 Cooper（TOPLAS 1995）證明，把常數傳播、value numbering 與不可達碼消除合成**一個**分析，能找到分開跑不管重複幾次都找不到的結果。原因是樂觀假設必須同時成立：分開跑時，每個分析都得先對另一個做保守假設。SCCP 就是這個想法的產物。
- **迭代編譯（iterative compilation）**：Bodin 等人（1998）直接編譯、執行、量測，用搜尋選參數。Cooper、Schielke 與 Subramanian（LCTES 1999）用遺傳演算法找能縮小程式碼的 pass 順序。
- **理論上限**：Touati 與 Barthou（CF 2006）證明，在一般化的模型下，「是否存在一個 pass 序列讓執行時間低於某個界限」是**不可判定**的。這是針對序列長度沒有上限的一般模型；限定長度或限定條件就能判定，前面的探索器就是一例。
- **機器學習**：把選 pass 當成強化學習的動作，例如 CompilerGym（CGO 2022）。LLVM 已經實際採用 ML 的地方則是單一決策，例如 inline，見 [Ch 27](./27-mlgo.md)。

## 對比與取捨

| 方案 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 固定順序（`-O2`） | 編譯時間可預期，結果可重現，容易除錯 | 對個別程式不是最佳 | 通用編譯器的預設 |
| 跑到不動點 | 互相啟用的 pass 能跑夠 | 時間不可預期；解不了禁用問題 | 小範圍內，例如 `instcombine` 內部 |
| 迭代編譯／搜尋 | 對特定程式可能更好 | 要重複編譯與執行；可能只適合那組輸入 | 嵌入式、數值函式庫、熱點 kernel |
| 合併成一個大 pass | 內部沒有順序問題，可能找到分開跑找不到的結果 | 難寫、難維護 | SCCP 這類緊密耦合的分析 |
| 保留所有版本再選 | 改寫不破壞資訊 | 空間可能爆炸 | [Ch 24](./24-egraph.md)、[Ch 25](./25-equality-saturation.md) |

**為什麼預設順序是工程折衷？** 它要同時滿足：編譯時間不能失控、對大量不同的程式平均表現好、每次結果一樣、出錯時能二分搜尋到哪個 pass。這裡面只有第二項跟「找到最好的順序」有關。對使用者來說，多 1% 的速度通常不值得編譯時間翻倍，更不值得行為不可預期。

## 踩雷集錦

1. **「多跑幾次 `-O2` 一定更好」**：我把 `search.ll` 連跑三次 `default<O2>`，三次都是 228 bytes、43 行 IR，沒有任何收穫。重複只對還有互相啟用空間的程式有用，而且無法救回已經被破壞的資訊。
2. **「每個 pass 都讓程式變好」**：很多 pass 的工作是**正規化**，不是變快。`reassociate` 沒有減少任何指令，價值全在後面的 pass。
3. **「remark 說什麼就改什麼」**：缺 `loop-rotate` 時，向量化器抱怨的是 reduction。先確認前置 pass 有跑，再改原始碼。
4. **拿 `-O0` 的 IR 餵 `opt`**：函式帶 `optnone`，pass 會被跳過，看起來像「順序沒有影響」。用 `-O2 -Xclang -disable-llvm-passes`。
5. **沿用舊教學的 `opt -passes='default<Os>'`**：23.1.8 會直接報錯：

   ```
   LLVM ERROR: The optimization level "Os" is no longer supported. Use O2 in conjunction with the optsize attribute instead.
   ```

   尺寸偏好現在由函式屬性 `optsize`／`minsize` 表示。
6. **搜尋時過度擬合**：用一組輸入量出來的最佳順序，換一組輸入可能更差。評估用的輸入要和搜尋用的分開。

## 進階：再往深一層

固定 pipeline 的替代品大致有三條路：

- **交錯執行**：把多種改寫放進同一個 worklist，誰能動就動。`instcombine` 就是這樣，裡面大量的規則不必排全域順序。但它仍是**破壞式**的：規則 A 改掉 `x*2` 之後，等著看 `x*2` 的規則 B 就沒機會了。
- **不丟掉舊版本**：把所有等價的寫法都留著，最後才選。這正是 e-graph。
- **不用規則，直接搜尋程式**：見 [Ch 26](./26-superoptimization.md)。

面試常見的追問是：「e-graph 解決了 phase ordering 嗎？」比較準確的答案是：它解決了**純運算式改寫**的順序問題，前提是搜得完。inline、向量化、迴圈轉換這類會改控制流的決策，仍然要排順序。

## 動手練習

1. 在 `explore.py` 的 `PASSES` 加入 `"sccp": "sccp"`，深度設 3。不同的 IR 多了幾份？最小值有變嗎？先猜再跑。
2. 把 `enable.ll` 的 `add` 全改成 `fadd double`。`reassociate,gvn` 還有效嗎？再把每條改成 `fadd reassoc nsz double` 試一次，說明差別。
3. 寫一個自己的例子，讓 `licm,simplifycfg` 和 `simplifycfg,licm` 得到不同 IR。用 `opt -print-after-all` 確認是哪一步分岔。
4. 用 [Ch 9](./09-first-llvm-pass.md) 寫過的 pass，想想它應該放在 pipeline 的哪裡，它啟用誰、需要誰先跑。

## 本章重點整理

- Pass 之間有啟用與禁用兩種互動，所以順序會改變結果。
- `-O2` 用三招應付：精心排列、重複執行清理 pass、讓同一個 pass 前後使用不同選項。
- 搜尋可以找到更好的順序，但答案受限於候選 pass 與成本函式；一般化的問題不可判定。

## 自我檢核

- [ ] 不看筆記，能不能各舉一個啟用與禁用的例子，並說出被製造或被破壞的「形式」是什麼？
- [ ] 如果有人問「為什麼 LLVM 不乾脆跑到不動點？」，你會怎麼回答？
- [ ] 為什麼 1071 份 IR 就能代表三萬多種序列？這個論證依賴 pass 的什麼性質？（提示：輸出只由輸入決定）
- [ ] 你工作中的某個熱點函式，適合拿來做迭代編譯嗎？要量什麼、用什麼輸入？

## 延伸閱讀

### 論文

- **[On the Decidability of Phase Ordering Problem in Optimizing Compilation](https://www.labri.fr/perso/barthou/ps/decidabilite.pdf)** — Touati、Barthou，Computing Frontiers（2006）
  - **核心貢獻**：把 phase ordering 寫成形式化的判定問題，證明一般情況不可判定，並列出可判定的簡化情況。
  - **讀哪裡**：Section 1–3 看問題怎麼定義；Section 4 看哪些限制讓它變成可判定。
  - **前提知識**：知道停機問題與「不可判定」的意思。
- **[CompilerGym: Robust, Performant Compiler Optimization Environments for AI Research](https://arxiv.org/abs/2109.08267)** — Cummins 等，CGO（2022）
  - **核心貢獻**：把 LLVM 的 pass 選擇包成強化學習環境。
  - **讀哪裡**：前半描述狀態、動作與獎勵怎麼設計；對照本章的 `explore.py`。專案的 GitHub repo 目前已封存，把它當論文讀，不要當現行工具。
  - **前提知識**：強化學習的基本名詞。

### 技術文章與官方文件

- **[The acyclic e-graph: Cranelift's mid-end optimizer](https://cfallin.org/blog/2026/04/09/aegraph/)** — Chris Fallin（2026）
  - **讀哪裡**：先讀開頭「Fixpoint Loops and the Pass-Ordering Problem」一節。作者是 Cranelift 的核心開發者，用 GVN 與載入消除互相啟用的例子說明為什麼要換架構。其餘部分留到 Ch 25。
  - **前提知識**：SSA 與 GVN。
- **[Using the New Pass Manager](https://llvm.org/docs/NewPassManager.html)** — LLVM 官方文件
  - **讀哪裡**：介紹 `opt -passes` 語法與把 pass 插入預設 pipeline 的段落。
  - **能學到什麼**：module、cgscc、function、loop 各層怎麼巢狀，看懂本章印出來的那一長串。
  - **前提知識**：寫過一個 pass（Ch 9）。

順序難排，根源是每次改寫都會丟掉舊的寫法。下一章換一種資料結構，讓改寫只增不減。

→ [Ch 24 E-graph 資料結構](./24-egraph.md)
