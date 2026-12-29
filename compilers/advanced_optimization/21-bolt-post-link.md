# Ch 21 — BOLT 與連結後最佳化

> **目標**：理解為什麼連結完成之後還有東西可以最佳化，能用 `llvm-bolt` 實際重排一個執行檔，讀懂 dyno-stats，並判斷自己的程式值不值得做。

> **環境**：LLVM 23.1.8、GNU ld 2.38、perf 7.4.0，WSL2 Ubuntu 22.04、Ryzen 7 5700G。先 `source ~/advopt/env.sh`。這台機器不支援分支堆疊取樣，所以主流程用 BOLT 的插樁模式。

## 為什麼需要這個？

[Ch 20](./20-pgo.md) 的 PGO 已經會把熱路徑排在一起了，為什麼還要再排一次？因為編譯器排版的時候，有三件事它看不到：

1. **最後的位址**。編譯一個 `.c` 時，不知道別的 `.o` 有多大、自己會被放在哪。
2. **函式之間的關係**。函式順序大多由連結器決定，通常是照輸入檔的順序。
3. **最佳化之後的樣子**。PGO 的數據對應到**最佳化之前**的 IR。經過 inlining、展開、分支合併之後，數據要一路換算，越換越不準。

第三點是 BOLT 論文（CGO 2019）的核心論證：profile 進場越晚，影響的最佳化越少，但**對應越準**。如果直接對最終的機器碼取樣，那麼數據和它要指導的程式碼是同一份東西，沒有換算誤差。

這類工具叫 **連結後最佳化器（post-link optimizer）**。想法不新，論文列出的前輩包括 Spike、Etch、FDPR 和 Ispike，多半是廠商自用。BOLT（Binary Optimization and Layout Tool）由 Facebook 開發並開源，後來併入 LLVM。論文報告它在自家資料中心負載上最多加速 8.0%，而且是**疊在**函式重排與 LTO 之上；對 GCC 和 Clang 自己，疊在 FDO 與 LTO 之上最多 20.4%。

> perf_bench 課的 [PGO／BOLT／Propeller 章](../../systems/perf_bench/11-pgo-bolt-propeller.md) 從使用者角度介紹這三者。本章看內部：它重排了什麼、依據什麼、什麼時候沒用。

## 先建立直覺

CPU 執行指令前要先拿到指令，這一段叫**前端（frontend）**。它有三個小容量的快取：

| 結構 | 存什麼 | 裝不下時 |
|---|---|---|
| L1 I-cache | 最近用過的指令，以 64 位元組的 cache line 為單位（本機 32 KiB） | 去 L2 拿，前端停頓 |
| iTLB | 程式碼分頁的位址翻譯，一般以 4 KiB 分頁為單位 | 查頁表 |
| BTB（branch target buffer） | 「這個位址有個會跳走的分支，目標在哪」 | 前端繼續往下拿錯的指令，之後才發現 |

想像一本 800 頁的食譜，你每天只做其中 40 道菜，但它們散在各處，每道菜中間還夾著半頁「如果烤箱起火」的說明。BOLT 做的事是把書拆開，重新裝訂：

```
重排前                                  重排後
┌──────────────────────┐               ┌──────────────┐
│ f1 熱 │ f1 冷        │               │ f1 熱│ f7 熱 │ ← .text：緊密
├──────────────────────┤               │ f9 熱│ ...   │
│ f2（沒人用）          │               ├──────────────┤
├──────────────────────┤               │ f1 冷│ f7 冷 │ ← .text.cold
│ ...                  │               │ f9 冷│ ...   │
├──────────────────────┤               ├──────────────┤
│ f7 熱 │ f7 冷 │ f7 熱 │               │ f2 ...       │ ← 原來的 .text，沒動
└──────────────────────┘               └──────────────┘
```

內容一個字都沒改，翻頁次數大減。這個比喻的限制在於：書的順序只影響翻頁，程式碼的順序還會影響**分支成不成立**，後面會看到這一項在我們的例子裡影響最大。

## 三種重排

**一、基本區塊重排（basic block reordering）。** 讓最常走的後繼緊接在後面，直接「落下去」（fall-through），不必跳。

**二、冷熱分割（hot/cold splitting）。** 把函式裡沒走到的區塊搬到另一個 section，函式剩下的部分變小。

**三、函式重排（function reordering）。** 把常一起執行的函式放在相鄰位置，降低 I-cache 與 iTLB 的壓力。

### 怎麼評分一種排法

1990 年 Pettis 與 Hansen 的經典做法是貪婪地把最熱的邊接起來。它只看 fall-through，不在乎跳躍的距離。2018 年 Newell 與 Pupyrev 提出 **ext-TSP** 分數：fall-through 拿滿分；短距離的跳躍也給一點分，因為目標多半還在快取裡。LLVM 的 `CodeLayout.cpp` 就是這篇論文的實作，條件分支的預設權重是：

| 跳躍種類 | 分數 |
|---|---|
| 直接落下去 | 1.0 × 次數 |
| 往前跳，距離 d < 1024 位元組 | 0.1 × 次數 × (1 − d/1024) |
| 往後跳，距離 d < 640 位元組 | 0.1 × 次數 × (1 − d/640) |

小 CFG 可以窮舉。這是一個迴圈，裡面有兩個很少走的大區塊 B 和 E：

```python
"""用 ext-TSP 分數比較基本區塊的排法。小 CFG 直接窮舉。"""
from itertools import permutations

SIZE = {"A": 16, "B": 200, "C": 24, "D": 16, "E": 200, "F": 24}    # 位元組
EDGE = {("A","B"): 1, ("A","C"): 999, ("B","C"): 1,                # 執行次數
        ("C","D"): 1000, ("D","E"): 2, ("D","F"): 998,
        ("E","F"): 2, ("F","A"): 990}

def score(order):
    addr, pos = {}, 0
    for b in order: addr[b] = pos; pos += SIZE[b]
    total = 0.0
    for (s, t), n in EDGE.items():
        end = addr[s] + SIZE[s]
        if end == addr[t]:  total += n                               # 直接落下去
        elif end < addr[t]: total += 0.1 * n * max(0, 1 - (addr[t] - end) / 1024)
        else:               total += 0.1 * n * max(0, 1 - (end - addr[t]) / 640)
    return total

def taken(order):
    nxt = dict(zip(order, order[1:]))
    return sum(n for (s, t), n in EDGE.items() if nxt.get(s) != t)

src = tuple("ABCDEF")
best = max((("A",) + p for p in permutations("BCDEF")), key=score)   # 入口固定在最前面
for name, o in [("原始碼順序", src), ("ext-TSP 最佳", best)]:
    print(f"{name}: {' '.join(o)}  分數 {score(o):7.1f}  成立的跳躍 {taken(o)}")
```

```
原始碼順序: A B C D E F  分數  1191.4  成立的跳躍 2987
ext-TSP 最佳: A C D F E B  分數  3084.1  成立的跳躍 996
```

熱路徑 A→C→D→F 連成一線，冷的 E、B 被推到最後，剩下的成立跳躍幾乎都是迴圈回到開頭那一次。真實函式的區塊太多，不能窮舉，所以 LLVM 用貪婪合併：每個區塊起初自成一條鏈，每次挑「合併後分數增加最多」的兩條，而且合併時允許把其中一條切開再插入。

## 做一個有症狀的程式

只有幾百行的程式整個塞得進 I-cache，重排沒有意義。我們需要「程式碼很多、熱的部分很散」的東西，用腳本產生：

```python
"""產生一個「程式碼很多、熱路徑很散」的 C 程式。用法：gen.py > big.c"""
import random
FUNCS, STEPS, HOT = 3000, 6, 600     # 函式數、每個函式的檢查數、真正會跑到的函式數
rng = random.Random(1)
hot = rng.sample(range(FUNCS), HOT)  # 熱函式隨機散在整個檔案裡
print('#include <stdint.h>\n#include <stdio.h>\n#include <stdlib.h>')
print('__attribute__((noinline)) void fail(int f, int s, uint32_t x)'
      ' { fprintf(stderr, "f%d step %d x=%u\\n", f, s, x); exit(1); }')
for f in range(FUNCS):
    print(f'__attribute__((noinline)) uint32_t f{f}(uint32_t x, uint32_t m) {{')
    for s in range(STEPS):
        k = rng.randrange(1, 1 << 16) | 1
        # m 執行時永遠是 0，所以大括號裡是冷路徑；編譯器不知道這件事
        print(f'  if (m & {1 << s}) {{ x ^= x << {s + 3}; x *= {k}u; x += m / (x | 1);'
              f' if (x % {k}u == {s}) fail({f}, {s}, x); x = (x >> 5) | (x << 27); }}')
        print(f'  x = x * {k}u + {s};')
    print('  return x;\n}')
print('typedef uint32_t (*fn)(uint32_t, uint32_t);')
print('static fn const table[] = {' + ','.join(f'f{h}' for h in hot) + '};')
print(f'''int main(int argc, char **argv) {{
  int rounds = argc > 1 ? atoi(argv[1]) : 1000;
  uint32_t m = argc > 2 ? (uint32_t)atoi(argv[2]) : 0, x = 1;
  for (int r = 0; r < rounds; r++)
    for (int i = 0; i < {HOT}; i++) x = table[i](x, m);
  printf("%u\\n", x);
}}''')
```

`HOT` 個熱函式隨機散落在 3000 個函式裡。每個函式有 6 個檢查，`m` 執行時永遠是 0，所以大括號裡從不執行；但編譯器看不出來，會把它們直接排在熱路徑中間。這模仿的是真實伺服器程式裡無所不在的錯誤處理。

```bash
python3 gen.py > big.c
clang -O2 -Wl,--emit-relocs big.c -o big        # 約 40 秒
```

`--emit-relocs`（`-q`）是唯一的額外要求，它叫連結器把**重定位（relocation）**資訊留在執行檔裡。重定位記錄「這個位置存的是某個符號的位址」。要搬動函式，就得改掉所有指向它的地方，BOLT 靠這份清單才不會漏。

## 完整流程：插樁模式

```bash
# 1. 直接對執行檔插樁，不用重新編譯
llvm-bolt big -instrument -instrumentation-file=$PWD/big.fdata -o big.inst
# 2. 跑訓練負載，結束時寫出 big.fdata
./big.inst 2000
# 3. 重排
llvm-bolt big -data=big.fdata -o big.bolt \
  -reorder-blocks=ext-tsp -reorder-functions=cdsort \
  -split-functions -split-all-cold -dyno-stats
```

`big.fdata` 是文字檔，記錄的是分支：

```
1 f550 7 1 f550 3a 0 2000
1 f550 44 1 f550 7c 0 2000
1 main 85 1 f550 0 0 2000
```

欄位依序是：來源（1 代表符號、名稱、函式內偏移）、目的（同樣三欄）、預測失敗次數、執行次數。第一行的意思是「`f550` 偏移 0x7 的分支跳到偏移 0x3a，共 2000 次」。插樁不知道預測結果，所以倒數第二欄是 0。

第三步的輸出值得逐段讀：

```
BOLT-INFO: enabling relocation mode
BOLT-INFO: 606 out of 3010 functions in the binary (20.1%) have non-empty execution profile
...
BOLT-INFO: basic block reordering modified layout of 602 functions (99.34% of profiled, 19.97% of total)
BOLT-INFO: splitting separates 69140 hot bytes from 260419 cold bytes (20.98% of split functions is hot).
```

- `relocation mode`：找到重定位了，可以搬函式。
- 熱函式的內容裡，真正熱的只有 21%。原本每載入一段熱程式碼，都要附帶搬進大約四倍的冷程式碼。

### 讀 dyno-stats

`-dyno-stats` 把 profile 套在重排前後的程式碼上，算出動態統計。它是**計算**出來的，不是量測：

```
             7200006 : executed forward branches (=)
                   0 : taken forward branches (-100.0%)
             1202000 : executed backward branches (=)
             1199999 : taken backward branches (=)
                   0 : executed unconditional branches (=)
...
            39634081 : executed instructions (-0.0%)
...
             8402006 : total branches (=)
             1199999 : taken branches (-85.7%)
             7202007 : non-taken conditional branches (+359102.3%)
```

最重要的一行是 `taken branches (-85.7%)`。執行的指令數幾乎沒變，分支總數也沒變，但八成五的分支從「跳走」變成「不跳」。剩下的 120 萬次正好是 600 個函式 × 2000 輪，也就是 `main` 裡的迴圈。

## 底層機制：看一個函式的前後

`f550` 原本的開頭：

```
0000000000048d60 <f550>:
   48d60:      	pushq	%rax
   48d61:      	movl	%edi, %eax
   48d63:      	testb	$0x1, %sil
   48d67:      	je	0x48d9a <f550+0x3a>      ; 幾乎每次都跳
   48d69:      	leal	(,%rax,8), %ecx          ; 冷路徑從這裡
   ...                                            ; 共 0x31 位元組
   48d97:      	roll	$0x1b, %eax              ; 到這裡
   48d9a:      	imull	$0xa345, %eax, %edx
   48da0:      	testb	$0x2, %sil
   48da4:      	je	0x48ddc <f550+0x7c>      ; 又跳
```

BOLT 之後，整個熱函式只剩這些：

```
0000000000403c80 <f550>:
  403c80:      	pushq	%rax
  403c81:      	movl	%edi, %eax
  403c83:      	testb	$0x1, %sil
  403c87:      	jne	0x420000 <f550.cold.0>
  403c8d:      	imull	$0xa345, %eax, %edx     # imm = 0xA345
  403c93:      	testb	$0x2, %sil
  403c97:      	jne	0x420036 <f550.cold.0+0x36>
  403c9d:      	imull	$0xf1c1, %edx, %eax     # imm = 0xF1C1
  403ca3:      	incl	%eax
  ...
  403cee:      	addl	$0x5, %eax
  403cf1:      	popq	%rcx
  403cf2:      	retq
```

三件事同時發生：

1. `je` 反轉成 `jne`。條件相反，「不跳」變成常態。
2. 冷程式碼搬到 `.text.cold`，做完再 `jmp 0x403c8d` 跳回來。
3. 熱路徑從散佈在將近 400 個位元組，縮成 0x73 = 115 個位元組，兩條 cache line 左右。

程式的語意完全沒變。BOLT 沒有重新配置暫存器，也沒有刪掉任何運算。

它內部的流程是一個小型的後端，只是輸入是機器碼：

```
ELF ─► 找函式（符號表）─► 反組譯 ─► 建 CFG ─► 貼上 profile
                                                    │
新 ELF ◄─ 改寫 ELF、更新重定位與 eh_frame ◄─ 產生機器碼 ◄─ 重排、分割
```

最困難的不是重排，是「建 CFG」：分辨哪些位元組是指令、哪些是資料；跳躍表指向哪裡；例外處理表怎麼跟著更新。看不懂的函式，BOLT 會保守地留在原地。

輸出檔裡原本的程式碼還在，只是改了名字：

```
  [14] .bolt.org.text    PROGBITS        0000000000004080 004080 177067 00  AX  0   0 16
  [28] .text             PROGBITS        0000000000400000 400000 012da2 00  AX  0   0 2097152
  [29] .text.cold        PROGBITS        0000000000412dc0 412dc0 041a33 00  AX  0   0 64
```

沒有 profile 的函式留在 `.bolt.org.text`。新的 `.text` 對齊到 2 MiB（2097152），方便放進一個大分頁。

## 哪一種重排在起作用

把三種重排拆開，並加入 PGO 對照：

| 版本 | 秒 | cycles | L1I miss | iTLB miss | branch miss |
|---|---|---|---|---|---|
| `big`（`-O2`） | 2.48 | 10.6 G | 50 M | 10,400 K | 211 M |
| 只重排函式 | 1.68 | 7.4 G | 21 M | 91 K | 191 M |
| 只重排區塊 | 0.69 | 3.0 G | 35 M | 39 K | 58 M |
| 區塊＋分割 | 0.67 | 2.7 G | 29 M | 7 K | 58 M |
| 全部（BOLT） | 0.65 | 2.7 G | 32 M | 7 K | 58 M |
| PGO（`-fprofile-use`） | 0.73 | 3.0 G | 76 M | 23 K | 58 M |
| PGO＋BOLT | 0.62 | 2.6 G | 22 M | 5 K | 57 M |

條件：`./big 100000`，WSL2，`:u`。秒數是 5 次 user time 的最小值，計數器是另外跑 `perf stat -r5` 的平均。所有版本執行的指令數都是 19.8 億，差別全在前端。

這張表可以檢驗幾個常見的說法：

**「BOLT 就是在減少 I-cache miss」——只是一部分。** 只重排函式，L1I 和 iTLB miss 都大減，時間從 2.48 降到 1.68。但更大的一步來自區塊重排：branch miss 從 211 M 掉到 58 M 的版本，時間全都到了 0.7 秒上下，即使 L1I miss 比「只重排函式」還多。

為什麼不跳的分支比較便宜？這些分支的方向從不改變，照理說很好預測。合理的解釋是 BTB：分支要「跳走」時，前端得先從 BTB 查到目標；600 個函式各有好幾個會成立的跳躍，BTB 裝不下就會誤判。不成立的分支不需要目標。這是從數據推的，我們沒有直接量 BTB 的計數器。

**單獨的效果不能相加。** 函式重排單獨做省 0.8 秒，在區塊重排之後再做，幾乎沒有剩餘空間（0.67 到 0.65，已接近雜訊）。它們搶的是同一批停頓。

**PGO 已經拿走大部分好處。** PGO 之後再做 BOLT，從 0.73 到 0.62，約 15%。這比單獨做 BOLT 的 3.8 倍誠實得多，也更接近真實專案的情況。這個程式是刻意設計的極端例子，**不要期待自己的程式快這麼多**。

## 沒有插樁權限時：取樣

BOLT 的標準用法是 `perf record -j any,u` 搭配 `perf2bolt`，需要分支堆疊。沒有的話，`perf2bolt` 會產生空的 profile：

```
$ perf record -o p.data -e cycles:u ./big 100000
$ perf2bolt big -p p.data -o p.fdata
...
PERF2BOLT: wrote 0 objects and 0 memory objects to p.fdata
BOLT-INFO: 0 out of 3010 functions in the binary (0.0%) have non-empty execution profile
```

加上 `-ba`（basic events，舊名 `-nl`）改用純 IP 取樣：

```
$ perf2bolt big -p p.data -ba -o p.fdata
...
PERF2BOLT: read 5034 basic samples
BOLT-INFO: 601 out of 3010 functions in the binary (20.0%) have non-empty execution profile
BOLT-WARNING: BOLT is estimated to optimize better with 809.2x more samples. ...
```

用它重排，時間是 0.78 秒，介於原版 2.48 和插樁版 0.65 之間。BOLT 在這時會印出 `CFG flow conservation gap 100.00%`：五千個樣本攤在幾千個區塊上，流量根本對不起來，它只能猜邊的次數。

論文也比較過：在他們的測試裡，沒有 LBR 的效能損失最多約 5%，仔細調整後可以縮到 1% 以內。我們的差距是 20%，因為樣本少，而且這個程式每個熱區塊幾乎一樣熱。

## Propeller：同樣的目標，不拆執行檔

BOLT 要反組譯整個執行檔，記憶體用量隨檔案大小成長，也不容易分散到多台機器。Google 的 **Propeller**（ASPLOS 2023）走另一條路：不改寫執行檔，而是**重新連結**。

關鍵是讓連結器能搬動比函式更小的單位。`-fbasic-block-sections` 會把基本區塊放進各自的 section。我們手寫一份區塊清單，示範編譯器這一半：

```c
int check(int x, int limit) {
    if (x > limit) {
        fprintf(stderr, "too big: %d > %d\n", x, limit);
        exit(1);
    }
    return x * 2;
}
```

```
$ printf 'v1\nf check\nc 0 2\n' > bb.txt      # check 的區塊 0、2 是熱的，其餘是冷的
$ clang -O2 -fbasic-block-sections=list=bb.txt -c hc.c -o hc.o
$ llvm-readelf -SW hc.o | grep text
  [ 2] .text             PROGBITS        0000000000000000 000040 000045 00  AX  0   0 16
  [ 4] .text.hot.check   PROGBITS        0000000000000000 000090 00000d 00  AX  0   0 16
  [ 6] .text.split.check PROGBITS        0000000000000000 00009d 000027 00  AX  0   0  1
...
```

`check` 被切成 13 位元組的熱段和 39 位元組的冷段，連結器可以分開放。真正的 Propeller 流程由工具從 LBR 樣本產生這份清單，再加上一份給連結器的符號順序；只有熱的模組要重編，其餘沿用建置快取。那段流程需要分支堆疊，本章未實測。

| | BOLT | Propeller |
|---|---|---|
| 動手的時間點 | 連結完成後，直接改執行檔 | 重新產生熱模組，再連結一次 |
| 需要原始碼／IR | 不需要（要符號表，搬函式要重定位） | 需要 |
| 反組譯 | 要，看不懂的函式就跳過 | 不需要 |
| 擴充性 | 單機、單一行程 | 配合分散式建置與快取 |
| 能做的事 | 佈局之外，還有 ICF、去虛擬化等機器碼層級的最佳化 | 以佈局為主 |

Propeller 論文報告兩者效能相當，記憶體用量在大型程式上少 30–70%。這是 Google 自己的數據。手上只有執行檔時選 BOLT；已經有大型分散式建置系統時，Propeller 比較合身。

## 什麼時候值得做

先量，再決定。前端沒有瓶頸的程式，重排得不到好處。

- **適合**：`.text` 很大、熱點分散、沒有單一熱迴圈。例如編譯器、資料庫、直譯器、瀏覽器。
- **不適合**：時間都花在幾個緊湊的迴圈，例如矩陣乘法、影像處理。整個熱區本來就在 I-cache 裡。
- **順序**：先做 PGO，它能改的東西更多（inlining、向量化）；再做 LTO；最後才是 BOLT。

## 踩雷集錦

1. **忘了 `--emit-relocs`**：區塊重排仍可進行，函式重排會直接失敗：
   ```
   BOLT-ERROR: function reordering only works when relocations are enabled
   ```
2. **先 strip 再 BOLT**：BOLT 靠符號表找函式：
   ```
   BOLT-ERROR: stripped binaries are not supported. If you know what you're doing, use --allow-stripped to proceed
   ```
   正確順序是 BOLT 之後再 strip。只去掉除錯資訊的 `strip -g` 沒問題。
3. **把 dyno-stats 當成效能量測**：它是用 profile 算出來的。`taken branches -85.7%` 不代表快 85%。一定要另外計時。
4. **用插樁版的時間評估**：`big.inst` 的佈局和開銷都不同，只能用來收集資料。
5. **profile 和執行檔對不上**：`.fdata` 用函式內的位元組偏移，重編之後偏移會變。BOLT 會回報 stale 的函式數量。每次發佈都要重新收集。
6. **以為 BOLT 會讓檔案變小**：它通常變大，因為原來的 `.text` 還留著；本章的 `big` 從 2.3 MB 變成 6.6 MB。變小的是**同時需要在快取裡**的部分。

## 進階：再往深一層

**函式排序的演算法。** `-reorder-functions` 有好幾種選擇。早期的 `hfsort` 依呼叫關係把函式聚成群，盡量讓呼叫者和被呼叫者相鄰。本章用的 `cdsort`（cache-directed sort）是較新的做法，直接最佳化一個快取局部性的估計函數。實作和 ext-TSP 放在同一個檔案 `CodeLayout.cpp`。

**逆向工程的角度。** 被 BOLT 處理過的執行檔很好認：有 `.bolt.org.*` section 和 `.note.bolt_info`。分析時要注意，一個函式會被切成不相鄰的兩段，反組譯器可能把 `f550.cold.0` 當成另一個函式；而 `.bolt.org.text` 裡的同名程式碼是**不會執行的舊版**，下斷點要下在新的 `.text`。[Ch 39](./39-reversing-optimized-binaries.md) 會處理更多這類情形。

**安全性的代價。** 保留重定位與符號，等於把更完整的地圖留在執行檔裡。發佈前應該 strip。另外，BOLT 會搬動程式碼，任何對程式碼位元組做自我校驗的機制都會失效，簽章也必須在 BOLT 之後才做。

## 動手練習

1. 把 `gen.py` 的 `HOT` 改成 20 再重做一遍。先預測：20 個函式大約多少位元組？I-cache 裝得下嗎？BOLT 還有效果嗎？
2. 改寫 `layout.py`，把 Pettis–Hansen 的貪婪法實作出來（每次接起最熱的、兩端都還空著的邊），和窮舉結果比較。
3. 用 `strip -g`、`strip` 分別處理 `big`，各跑一次 BOLT，確認踩雷第 2 點。

<details>
<summary>第 1 題思路</summary>

用重排後的熱區大小估：600 個函式共 69140 位元組，每個約 115 位元組，20 個約 2.3 KB。即使是重排前每個約 500 位元組，總共也只有 10 KB，裝得進 32 KiB 的 L1I；會成立的分支只有一百多個，BTB 也沒有壓力。所以你應該看到差距大幅縮小。如果沒有縮小，那就是本章「以 branch miss 為主因」的解釋需要修正，請用 `perf stat` 找證據。

</details>

## 本章重點整理

- 連結後才知道最終位址與函式關係，數據也能直接對應機器碼，所以佈局適合留到這時做。
- 三種重排：區塊（減少成立的跳躍）、冷熱分割（縮小熱區）、函式（改善 I-cache 與 iTLB）。
- BOLT 只改佈局，不改運算；搬函式需要 `--emit-relocs`。
- 效益取決於前端是不是瓶頸。先做 PGO，再看剩下多少。

## 自我檢核

- [ ] 能說出編譯器在排版時看不到的三件事
- [ ] 不看筆記，解釋 `je` 為什麼變成 `jne`，以及這為什麼會變快
- [ ] 看到 dyno-stats 的 `taken branches -85.7%`，你能說出什麼、不能說出什麼？
- [ ] 有人主張「BOLT 變快是因為 I-cache」，你會用哪一組對照實驗檢驗？
- [ ] 你維護的程式適合 BOLT 嗎？你會先量哪個計數器？

## 延伸閱讀

### 論文

- **[BOLT: A Practical Binary Optimizer for Data Centers and Beyond](https://arxiv.org/abs/1807.06735)** — Panchenko、Auler、Nell、Ottoni，CGO（2019）
  - **讀哪裡**：導論（為什麼晚一點注入 profile 反而好）、最佳化 pass 的表格、LBR 與非 LBR 的比較
  - **能學到什麼**：重建 CFG 的困難，以及本章沒談的其他機器碼最佳化
  - **前提知識**：Ch 20 的 PGO
- **[Improved Basic Block Reordering](https://arxiv.org/abs/1809.04676)** — Newell、Pupyrev，IEEE Transactions on Computers（2020）
  - **讀哪裡**：ext-TSP 的定義，以及和 Pettis–Hansen 的比較
  - **能學到什麼**：為什麼「最大化 fall-through」不是最好的目標
  - **前提知識**：本章的評分表
- **[Propeller: A Profile Guided, Relinking Optimizer for Warehouse-Scale Applications](https://snehasish.github.io/assets/pdf/shen-asplos23.pdf)** — Shen 等，ASPLOS（2023）
  - **讀哪裡**：1.1 節「Why Do We Need a New Paradigm?」與 basic block sections 的設計
  - **能學到什麼**：同一個問題在「單機工具」與「分散式建置」兩種前提下的不同答案
  - **前提知識**：連結器與 section 的概念

### 文件

- **[BOLT README（23.1.8）](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/bolt/README.md)**
  - **讀哪裡**：「Usage」的 Step 0 到 Step 3，以及「Multiple Profiles」
  - **能學到什麼**：對長時間執行的服務如何取樣、如何合併多份 profile
  - **前提知識**：跑過本章流程
- **[Optimizing Clang: A Practical Example of Applying BOLT](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/bolt/docs/OptimizingClang.md)**
  - **讀哪裡**：整篇
  - **能學到什麼**：把本章流程套在真正的大型程式上，包含 PGO＋LTO 之後再做 BOLT
  - **前提知識**：會從原始碼建置 LLVM

PGO 補足執行資訊，BOLT 補足位址資訊。還缺一塊：編譯時看不到其他檔案的**內容**。下一章把整個程式的 IR 放在一起。

→ [Ch 22 LTO、去虛擬化與函式特化](./22-lto-devirtualization.md)
