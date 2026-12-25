# Ch 1 — 最佳化全貌：編譯器能做和不能做的事

> **目標**：能說出編譯器改寫程式時遵守的唯一規則，並用它預測「這段程式編譯器會幫我改嗎？不會的話，是什麼擋住它？」

> **環境**：LLVM/Clang 23.1.8，x86-64 Linux（WSL2）。安裝見 [Ch 0](./00-environment-setup.md)。時間數字來自 Ryzen 7 5700G，量測時機器上有其他工作，只看數量級。

## 為什麼需要這個？

下面這支程式把十億個數字加起來，然後不使用結果：

```c
/* side.c */
#include <stdio.h>
int main(void) {
    int unused = 0;
    for (int i = 0; i < 1000000000; i++)
        unused += i % 7;
    puts("done");
    return 0;
}
```

```console
$ clang -O0 side.c -o side && time ./side
done
real	0m4.038s
$ clang -O2 side.c -o side && time ./side
done
real	0m0.002s
```

兩千倍的差距，不是因為 CPU 突然變快。`-O2` 把整個迴圈刪了。

編譯器憑什麼刪掉你寫的程式？它什麼時候**不敢**刪？這兩個問題貫穿整門課。大部分人對最佳化的認識停在「開 `-O2` 會變快」，於是遇到不變快的時候只能亂試。知道規則之後，你可以推理。

最佳化的需求和高階語言一樣老。1957 年 IBM 推出 FORTRAN 編譯器時，程式設計師習慣手寫組語，不相信機器產生的程式碼夠快。所以那個編譯器從第一版起就投入大量心力在最佳化上。它要解決的問題沒有變過：**讓人寫好讀的程式，由機器負責把它變快，而且結果不能變。** 難處全在最後那句「結果不能變」。

## 先建立直覺

想像你請了一位搬家公司，合約上只有一條：

> 搬完之後，從窗外看進去，每樣東西都要在對的位置。

搬家公司可以拆箱重裝、可以走捷徑、可以把兩趟併成一趟。發現一個箱子搬來搬去最後丟掉，他可以直接不搬。你在窗外看不出差別，他就沒有違約。

編譯器就是這家搬家公司。C 標準規定的不是「CPU 要執行哪些指令」，而是「從外面看起來要像什麼」。這條原則叫 **as-if rule**（視同規則）：只要可觀察的行為和照著原始碼執行一樣，編譯器想怎麼改都行。

```
          你寫的 C                           編譯器產生的機器碼
   +----------------------+             +----------------------+
   | 變數、迴圈、函式呼叫 |             | 可能完全不同的步驟   |
   +----------+-----------+             +----------+-----------+
              |                                    |
              v                                    v
        可觀察的行為        ==必須相同==      可觀察的行為
   （輸出、檔案、volatile 存取、結束狀態）
```

這個比喻有一個限制：搬家公司可以打電話問你「這箱能丟嗎？」，編譯器不能。它只能靠自己證明。**證明不出來，就不能動。** 這是本章後半的主題。

## as-if rule：什麼算「可觀察」

C11 標準（草案 N1570）5.1.2.3 第 6 段列出最低要求，整理成白話是三件事：

1. 對 `volatile` 物件的存取，要嚴格照抽象機器的規則執行。
2. 程式結束時，寫進檔案的資料要和照原始碼執行的結果一樣。
3. 互動裝置（例如終端機）的輸入輸出順序要合理，提示字要在等待輸入之前出現。

注意**沒有**列在上面的東西：執行時間、記憶體用量、變數放在哪裡、迴圈跑了幾圈。這些改變都不算違約。所以開頭的 `side.c` 可以整個迴圈刪掉：結果沒有印出來，也沒有寫進任何檔案，外面的人看不出差別。同理，如果程式印出 1 加到 100 的和，編譯器會在編譯時算好，組語裡只剩常數 5050。

（為了好讀，本章的組語都去掉了 `.file`、`.type` 這類給組譯器看的指示行。）

### `volatile`：告訴編譯器「外面有人在看」

```c
/* vol.c */
int plain(int *p)              { *p = 1; *p = 2; return *p; }
int vol(volatile int *p)       { *p = 1; *p = 2; return *p; }
```

```asm
plain:
	mov	dword ptr [rdi], 2
	mov	eax, 2
	ret
vol:
	mov	dword ptr [rdi], 1
	mov	dword ptr [rdi], 2
	mov	eax, dword ptr [rdi]
	ret
```

`plain` 裡的 `*p = 1` 馬上被蓋掉，沒有人來得及看見，所以被刪除；回傳值也不用真的去讀記憶體。`vol` 三次存取都保留。你寫 kernel 的 MMIO 時用 `volatile` 類的存取，就是因為裝置暫存器的「寫 1 再寫 2」對硬體有意義，而編譯器不知道。

### 前提：程式沒有未定義行為

as-if rule 還有一個隱藏條件。它保證的是「**合法**程式的行為不變」。如果程式觸發未定義行為（undefined behavior，UB），標準對結果沒有任何要求，編譯器也就沒有東西需要保持。

```c
/* ovfmain.c */
#include <limits.h>
#include <stdio.h>
__attribute__((noinline)) int grows(int x) { return x + 1 > x; }
int main(void) { printf("%d\n", grows(INT_MAX)); }
```

```
-O0:         0
-O2:         1
-O2 -fwrapv: 0
```

有號整數溢位是 UB。`-O2` 的推理是：「合法程式裡 `x + 1` 不會溢位，所以 `x + 1 > x` 永遠成立」，整個函式變成 `mov eax, 1`。`-fwrapv` 要求 clang 把有號溢位定義成繞回，這個推理就不成立了。

這不是編譯器壞掉。它相信了一個前提，而你的輸入違反了前提。[Ch 8](./08-ub-poison-freeze.md) 會把這件事講完整，Part 6 則會看到它的資安後果。

## 四個層次：編譯器看得多遠

最佳化常依「一次看多大範圍」分類。範圍越大，機會越多，分析成本也越高。

```
interprocedural   +-- 函式 A --------------+      +-- 函式 B --+
（函式之間）      |                        |<---->|            |
                  |  global（整個函式）    |      +------------+
                  |  +--- loop ---------+  |
                  |  | [basic block]    |  |
                  |  |   local          |  |
                  |  +------------------+  |
                  +------------------------+
```

**Basic block**（基本區塊）是一段中間沒有分支、只能從頭進從尾出的指令，Ch 3 會正式介紹。現在把它當成「直直往下跑的一段程式」即可。

用一個檔案示範四種：

```c
/* layers.c */
int local_opt(int x) {
    int a = x * 8;
    int b = x * 8;
    return a + b;
}

int global_opt(int x, int c) {
    int flag = 1;
    if (c)
        x = x + 1;
    if (flag)
        return x;
    return x * 1000;
}

int loop_opt(int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += 3;
    return s;
}

static int square(int x) { return x * x; }
int ipo_opt(void) { return square(12) + 1; }
```

```asm
local_opt:
	mov	eax, edi
	shl	eax, 4
	ret
global_opt:
	mov	eax, edi
	cmp	esi, 1
	sbb	eax, -1
	ret
loop_opt:
	xor	eax, eax
	test	edi, edi
	cmovg	eax, edi
	lea	eax, [rax + 2*rax]
	ret
ipo_opt:
	mov	eax, 145
	ret
```

逐個看它推理了什麼：

- **local**：兩次 `x * 8` 是同一個值，只算一次；`x*8 + x*8 = x*16`，左移 4 位。看這三行就能得到結論。
- **global**：`flag` 永遠是 1，所以 `x * 1000` 那條路走不到，刪掉。要得到這個結論，必須確認 `if (c)` 那條路上沒有人改 `flag`，也就是要看過整個函式。這裡的 global 指「整個函式」，不是「整個程式」，是歷史留下來的用詞。剩下的 `sbb` 是用進位旗標做「`c` 不為 0 就加 1」，省掉一次跳躍。
- **loop**：加了 `n` 次 3 等於 `n * 3`。`cmovg` 處理 `n` 是負數的情況：迴圈一圈都不跑，答案必須是 0。漏掉這個，就是一個 miscompile（編譯器把對的程式編錯）。
- **interprocedural**：把 `square` 的內容搬進來（inlining，函式內聯），再算出 145。`square` 是 `static`，外面沒有人能呼叫它，所以連函式本體都從輸出中消失了。

這四種是互相餵食的。`ipo_opt` 先做跨函式的內聯，才出現 local 的常數計算機會。所以編譯器會把清理用的 pass 重複跑很多次。**Pass** 是一趟對程式的分析或改寫，[Ch 23](./23-phase-ordering.md) 專門討論它們的順序。

## 底層機制：一次 -O2 裡發生什麼

```
 C 原始碼
    |  前端（clang）：語法、型別檢查
    v
 LLVM IR  <---- 中間表示：和語言、CPU 都大致無關
    |  中端：一長串 pass，反覆改寫 IR
    |     化簡 -> 內聯 -> 化簡 -> 迴圈 -> 向量化 -> 清理
    v
 LLVM IR（最佳化過）
    |  後端（llc 的部分）：選指令、分配暫存器、排程
    v
 組語 / 機器碼
```

這門課的主場是中端。它工作在 LLVM IR（intermediate representation，中間表示）上，所以 C、Rust、Swift 可以共用同一組最佳化。後端的細節在 [compiler_backend](../compiler_backend/README.md)。

中端跑了哪些 pass，可以叫 `opt` 印出來：

```console
$ opt -passes='default<O2>' -print-pipeline-passes -disable-output /dev/null
```

輸出很長。我們整理了各等級 pass 名稱的差異（把輸出拆成一行一個名稱，再用 `comm` 比較）：

- O2 比 O1 多了 `gvn`、`dse`、`jump-threading`、`correlated-propagation`、`slp-vectorizer` 等；O1 沒有任何 O2 缺少的 pass。
- O3 比 O2 多了 `argpromotion`、`callsite-splitting`、`chr`。

O3 和 O2 的 pass 清單幾乎相同，差別更多在**參數**。例如同一個 `simple-loop-unswitch`，O2 印出 `no-nontrivial`，O3 印出 `nontrivial`。這個參數允許它把迴圈複製成兩份。

## 最佳化等級：-O0 到 -Oz

同一個檔案，只換等級：

```c
/* mix.c */
static int clamp(int x) { return x < 0 ? 0 : x > 255 ? 255 : x; }

void brighten(unsigned char *p, int n, int d) {
    for (int i = 0; i < n; i++)
        p[i] = (unsigned char)clamp(p[i] + d);
}

int dot(const int *a, const int *b, int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        s += a[i] * b[i];
    return s;
}
```

用 `llvm-size` 看程式碼大小，再從 `llvm-objdump -d` 的輸出找有沒有 `xmm`：

```
-O0   362 bytes  SIMD: no
-O1   168 bytes  SIMD: no
-O2   597 bytes  SIMD: yes
-O3   597 bytes  SIMD: yes
-Os   149 bytes  SIMD: no
-Oz   148 bytes  SIMD: no
```

SIMD 是一條指令同時處理多筆資料，`xmm` 是它用的 128 位元暫存器。數字說了幾件和直覺不同的事：

- `-O2` 的程式碼**比 `-O0` 還大**。向量化要多準備一份迴圈和收尾程式，用空間換時間。
- `-O3` 和 `-O2` 在這裡大小完全一樣。

| 等級 | 定位 | 什麼時候用 |
|---|---|---|
| `-O0` | 幾乎不最佳化，每個變數都在記憶體裡 | 除錯、學習對照 |
| `-Og` | 和 `-O1` 跑相同的最佳化，另外盡量保留變數 | 要除錯又嫌 `-O0` 慢 |
| `-O1` | 介於兩者之間，不做自動向量化 | 較少用 |
| `-O2` | 啟用大部分最佳化 | **預設選這個** |
| `-O3` | 再加上較花編譯時間、或可能讓程式變大的轉換 | 有量測證明有幫助時 |
| `-Os` / `-Oz` | 像 `-O2`，但以縮小程式碼為優先 | 韌體、下載大小有限制時 |

這些是 clang 的定義。GCC 的同名等級內容不同，例如 GCC 要到 12 版才在 `-O2` 開啟自動向量化。跨編譯器比較時，不要假設 `-O2` 等於 `-O2`。

## 編譯器為何保守

開頭的比喻說過，編譯器不能打電話問你。只要有**一種**合法的情況會讓改寫後的結果不同，它就得放棄。先看三個最常見的阻礙：

```c
/* blocked.c */
extern int get(void);

int twice_call(void) { return get() + get(); }

int alias(int *a, int *b) {
    *a = 1;
    *b = 2;
    return *a;
}

float fp(float x) { return x + 0.0f; }
```

```asm
twice_call:
	push	rbx
	call	get@PLT
	mov	ebx, eax
	call	get@PLT
	add	eax, ebx
	pop	rbx
	ret
alias:
	mov	dword ptr [rdi], 1
	mov	dword ptr [rsi], 2
	mov	eax, dword ptr [rdi]
	ret
```

| 函式 | 你以為 | 編譯器擔心 | 怎麼解除 |
|---|---|---|---|
| `twice_call` | 呼叫一次乘 2 就好 | `get` 在別的檔案，可能印東西、可能每次回傳不同值 | 讓它看到定義：`static`、放標頭檔、LTO（[Ch 22](./22-lto-devirtualization.md)） |
| `alias` | 一定回傳 1 | `a` 和 `b` 可能指向同一個 `int`，那就要回傳 2 | `restrict`（[Ch 7](./07-alias-analysis.md)） |
| `fp`（組語仍有 `addss`） | 加 0 沒有作用 | `-0.0 + 0.0` 是 `+0.0`，符號位元變了 | `-fno-signed-zeros`，前提是你不在乎 |

第四個阻礙是「有寫入」，也是實務上很貴的一種：

```c
/* str.c */
#include <string.h>

int count_a(const char *s) {
    int c = 0;
    for (size_t i = 0; i < strlen(s); i++)
        if (s[i] == 'a') c++;
    return c;
}

void upper(char *s) {
    for (size_t i = 0; i < strlen(s); i++)
        if (s[i] >= 'a' && s[i] <= 'z') s[i] -= 32;    /* 32 = 'a' - 'A' */
}
```

兩個函式的迴圈條件都呼叫 `strlen`。`-O2` 的結果不同：

- `count_a`：`strlen` 只在迴圈前呼叫**一次**。迴圈只讀不寫，字串長度不可能變。
- `upper`：`call strlen@PLT` 留在迴圈裡，**每圈都呼叫**。

`upper` 會寫 `s[i]`。寫入的值如果是 0，字串就變短了。你知道小寫字母減 32 不會變成 0，這個編譯器沒有推論到這一步，所以保守地每圈重算。結果是 O(n²) 的程式。改法是進迴圈前先寫 `size_t n = strlen(s);`，條件改用 `i < n`。

這就是「知道編譯器被什麼擋住」的價值：你加一行，就給了它證明不了的事實。

## 不能替你做的事

有些事情不是證明不出來，而是根本不在編譯器的工作範圍。

### 演算法

檢查陣列有沒有重複元素，一個用雙層迴圈，一個先排序：

```c
int dup_n2(const int *a, int n) {
    for (int i = 0; i < n; i++)
        for (int j = i + 1; j < n; j++)
            if (a[i] == a[j]) return 1;
    return 0;
}
```

排序版本先複製陣列、呼叫 `qsort`，再檢查相鄰元素是否相等。50,000 個不重複的整數，各跑三次取最小值：

| 等級 | 雙層迴圈 | 排序 |
|---|---|---|
| `-O0` | 3547 ms | 3.5 ms |
| `-O2` | 893 ms | 3.0 ms |

`-O2` 讓雙層迴圈快了約 4 倍，但沒有開最佳化的排序版本仍然快上兩百多倍。編譯器改善的是每一步的成本，不會把 O(n²) 換成 O(n log n)。它不知道你的意圖是「找重複」，只看到一堆比較。

### 資料佈局

一百萬個粒子，只加總質量。左邊是結構的陣列（array of structs，AoS），右邊把質量單獨放成一個陣列（struct of arrays，SoA）：

```c
enum { N = 1 << 20 };                       /* 約一百萬筆 */
struct Particle { float x, y, z, mass; char name[48]; };   /* 64 bytes */

float sum_aos(const struct Particle *p) {
    float s = 0;
    for (int i = 0; i < N; i++) s += p[i].mass;
    return s;
}
/* sum_soa 相同，只是參數改成 const float *mass，迴圈裡加 mass[i] */
```

每次執行內部重複 21 次取最小值，再執行三次，這是其中一次（另兩次的比例相近）：

```
sizeof=64  AoS 6.212 ms  SoA 0.785 ms
```

差約 8 倍，做的加法次數卻一樣。CPU 從記憶體搬資料的最小單位是一條 cache line，在這台機器上是 64 bytes。AoS 每搬一條只用到 4 bytes；SoA 每搬一條用到 16 個 `float`。而且 AoS 總共 64 MiB，放不進這顆 CPU 16 MiB 的 L3 cache。

編譯器為什麼不幫你重排？因為 C 規定結構成員的順序，而且結構可能被寫進檔案、傳給別的函式庫、被別的檔案用指標存取。要重排，得先證明整個程式沒有任何人依賴原本的佈局。這幾乎做不到。所以資料佈局是**你的**工作，[Ch 17](./17-cache-data-layout.md) 會深入。

## 對比與取捨

| 誰來做 | 擅長 | 不擅長 |
|---|---|---|
| 編譯器 | 重複計算、常數、迴圈小改寫、選指令 | 需要知道意圖、需要全域保證的改寫 |
| 你 | 演算法、資料佈局、告訴編譯器它不知道的事實 | 逐行微調指令，容易錯也難維護 |
| 執行期資訊（PGO、JIT） | 哪條路常走、實際型別 | 需要先跑過，多一份複雜度 |

編譯器為什麼不乾脆更激進一點，例如「99% 的情況不會錯就改」？因為剩下的 1% 會是無法除錯的 bug。JIT 可以這樣賭，前提是賭錯時能退回去，這是 [Ch 30](./30-speculation-deopt.md) 的主題。

## 踩雷集錦

1. **「-O3 一定比 -O2 快」**：上面的雙層迴圈在 `-O3` 量到 517–977 ms，`-O2` 是 893–1072 ms，看起來 `-O3` 贏了。但我們比對 `dup_n2` 的反組譯，兩者**完全相同**。差異全是雜訊。先看產生的程式碼有沒有不同，再談時間。
2. **「-O2 壞了，-O0 是好的，所以編譯器有 bug」**：多數情況是程式有 UB，只是 `-O0` 沒有利用它。先用 `-fsanitize=undefined,address` 檢查自己的程式。真正的 miscompile 存在，但輪到懷疑它以前要先排除這一步。
3. **「我寫了，它就會執行」**：清除密碼用的 `memset` 是經典受害者。函式結尾的 `memset(key, 0, sizeof key)` 在 `-O2` 會完全消失，因為 `key` 之後沒有人讀，對 as-if rule 來說不可觀察。留在記憶體裡的祕密不算「行為」。我們在 clang 23 實測確實如此，解法見 [Ch 38](./38-optimization-vs-security.md)。
4. **「加 `-Ofast` 比較快又沒壞處」**：它會打開 `-ffast-math`，允許改變浮點結果。clang 23 已經對它發出棄用警告，建議改用 `-O3` 或明確寫出 `-ffast-math`。
5. **「`opt -passes='default<Os>'` 就是 -Os」**：舊文章常這樣寫。在 LLVM 23 會得到錯誤 `The optimization level "Os" is no longer supported. Use O2 in conjunction with the optsize attribute instead.`。現在 `-Os` 的意思是「跑 O2 的管線，並在函式上標記 `optsize`」，由各個 pass 自己看標記決定是否收斂。

## 進階：再往深一層

**合法和有利是兩個問題。** 每個最佳化都要回答：

1. 合法嗎（legality）？所有合法輸入的可觀察行為都不變嗎？
2. 划算嗎（profitability）？在目標 CPU 上會變好嗎？

前者有對錯，可以證明。後者靠估計，稱為成本模型（cost model）。`-Os` 沒有向量化 `mix.c`，不是因為不合法，而是因為成本模型認為它太佔空間。看到「編譯器沒有做某件事」，先分清楚是哪一種：不合法要給它事實（`restrict`、`static`），不划算要改變它的估計（執行回饋、目標 CPU 旗標）。

**精化，而不是相等。** 「行為相同」其實不夠精確。原始程式如果允許多種結果（例如函式引數的求值順序未指定），編譯器可以選其中一種。所以正確的說法是：最佳化後的行為，必須是原程式**允許的行為之一**。這個關係叫精化（refinement），[Ch 36](./36-translation-validation.md) 會用它自動檢查 LLVM 的最佳化對不對。

## 動手練習

1. 把 `side.c` 的 `unused` 改成 `volatile int`，用 `-O2` 重編。先猜時間會是多少，再量。
2. 在 `alias` 的兩個參數加上 `restrict`，看組語的哪一行改變了。然後用 `alias(&x, &x)` 呼叫它，`-O0` 和 `-O2` 的結果一樣嗎？誰的錯？
3. 把 `upper` 改成先存長度，確認 `call strlen` 移到迴圈外。

<details>
<summary>練習 2 參考解答</summary>

加上 `restrict` 後，最後的 `mov eax, dword ptr [rdi]` 變成 `mov eax, 1`。用 `alias(&x, &x)` 呼叫，`-O0` 印 2，`-O2` 印 1。

`restrict` 是你對編譯器的承諾：在這個範圍內，透過 `a` 存取的物件不會被別的指標修改。傳入同一個位址就違反承諾，屬於 UB，錯在呼叫者。這和前面有號溢位的例子是同一個模式：編譯器相信前提，前提不成立時結果就沒有保證。

</details>

## 本章重點整理

- as-if rule：合法程式的可觀察行為不變，其他都能改。時間、記憶體用量和變數位置不算可觀察。
- 最佳化分 local、global（整個函式）、loop、interprocedural 四個範圍，彼此製造機會，所以 pass 會重複執行。
- 編譯器證明不了就不動。外部函式、別名、浮點規則是最常見的三道牆。
- 演算法與資料佈局是你的工作。

## 自我檢核

- [ ] 用自己的話說明為什麼刪掉空轉迴圈合法，刪掉 `volatile` 寫入卻不合法
- [ ] 有人說「-O2 把我的程式改壞了」，你會依序問哪些問題？
- [ ] 回想你最近寫的一個熱迴圈：裡面有哪些事實你知道、但編譯器不知道？
- [ ] 舉一個「合法但不划算」和一個「划算但不合法」的改寫

## 延伸閱讀

### 論文

- **[Compiler Transformations for High-Performance Computing](https://people.eecs.berkeley.edu/~fateman/264/papers/bacon.pdf)** — Bacon、Graham、Sharp，ACM Computing Surveys（1994）
  - **讀哪裡**：先讀前言與討論「轉換何時正確」的部分，其餘當字典查
  - **學到什麼**：每種轉換的目的、合法條件和例子，可搭配本課 Part 2
  - **前提知識**：能讀 C 或 Fortran 迴圈。硬體背景是 1990 年代的，效能結論不要照搬

### 標準與官方文件

- **[C11 草案 N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf)**
  - **讀哪裡**：5.1.2.3「Program execution」，約兩頁
  - **學到什麼**：可觀察行為的原文，以及標準自己舉的最佳化例子
  - **前提知識**：可先看 [c_sysprog 的讀標準教學](../../programming/c_sysprog/04-reading-the-standard.md)
- **[clang 指令手冊](https://clang.llvm.org/docs/CommandGuide/clang.html)**
  - **讀哪裡**：「Code Generation Options」的 `-O` 系列
  - **學到什麼**：每個等級的官方定義，尤其是 `-Og` 與 `-Ofast` 的現況
  - **前提知識**：無

### 部落格

- **[What Every C Programmer Should Know About Undefined Behavior](https://blog.llvm.org/2011/05/what-every-c-programmer-should-know.html)** — Chris Lattner（LLVM 創始人，2011）
  - **讀哪裡**：三篇系列的第一篇
  - **學到什麼**：編譯器作者怎麼看 UB，每種 UB 換來哪些最佳化
  - **前提知識**：本章「程式沒有未定義行為」一節

規則知道了，接下來要能親眼確認編譯器做了什麼，而不是用猜的。

→ [Ch 2 讀懂編譯器輸出：組語與 optimization remarks](./02-reading-compiler-output.md)
