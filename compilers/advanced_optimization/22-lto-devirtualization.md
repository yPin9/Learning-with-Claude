# Ch 22 — LTO、去虛擬化與函式特化

> **目標**：能用 full LTO 與 ThinLTO 編譯程式並說出兩者的差別，理解「看得到全部程式」為什麼能開啟去虛擬化、全域值傳播與函式特化，也知道這個前提不成立時程式會怎麼壞掉。

> **環境**：LLVM 23.1.8（clang、lld），WSL2 Ubuntu 22.04，Ryzen 7 5700G。先 `source ~/advopt/env.sh`。

## 為什麼需要這個？

C 的編譯單位是一個 `.c` 檔。這個設計來自記憶體以 KB 計算的年代：一次處理一個檔案，最後由連結器把位址填好。它帶來平行編譯和增量建置，代價是編譯器永遠只看到一小塊。

看這兩個檔案：

```c
// filter.c
int threshold = 10;                 // 沒有任何人改過它
int debug_calls;                    // 只寫不讀

int keep(int x) { return x > threshold; }

int apply(const int *v, int n, int (*pred)(int)) {
    int c = 0;
    for (int i = 0; i < n; i++)
        c += pred(v[i]);
    debug_calls++;
    return c;
}

int unused_api(int x) { return x * 31 + threshold; }
```

```c
// main.c
#include <stdio.h>
int keep(int x);
int apply(const int *v, int n, int (*pred)(int));
int main(int argc, char **argv) {
    int v[64];
    for (int i = 0; i < 64; i++) v[i] = i * argc;
    printf("%d\n", apply(v, 64, keep));
}
```

身為讀者，你一眼看出三件事：`threshold` 永遠是 10；`pred` 永遠是 `keep`；`unused_api` 沒人用。編譯 `filter.c` 的時候，編譯器一件都不能確定，因為別的檔案可能改 `threshold`、可能傳別的 `pred`、可能呼叫 `unused_api`。

**Link-time optimization（LTO）** 把最佳化延後到連結階段，這時所有檔案都在場。它開啟的不只是跨檔案 inlining，更重要的是讓「沒有別人會用到」變成**可以證明**的事實。

## 先建立直覺

把一個大專案想成一家公司，每個 `.c` 是一個部門。

```
一般編譯                 full LTO                     ThinLTO
┌────┐ ┌────┐           ┌────┐ ┌────┐               ┌────┐ ┌────┐
│ a.c│ │ b.c│           │ a.c│ │ b.c│               │ a.c│ │ b.c│
└─┬──┘ └─┬──┘           └─┬──┘ └─┬──┘               └─┬──┘ └─┬──┘
  ▼      ▼                ▼      ▼                    ▼      ▼
 機器碼  機器碼            IR     IR                 IR+摘要  IR+摘要
  │      │                └──┬───┘                    └──┬───┘
  │      │                   ▼                           ▼  只讀摘要，決定誰搬什麼
  │      │              合併成一個大模組              全域分析（循序、快）
  │      │                   ▼  單執行緒為主          ┌──┴───┐
  │      │                最佳化                    最佳化   最佳化（平行）
  ▼      ▼                   ▼                        ▼      ▼
  └─連結─┘                  連結                      └─連結─┘
```

- 一般編譯：各部門關起門做事，只交換電話號碼（符號）。
- **Full LTO**：把所有人叫進同一間會議室。資訊最完整，但房間有多大，會就能開多大。
- **ThinLTO**：每個部門交一頁摘要，總部讀完所有摘要後告訴各部門「你去影印那一份過來」，然後各自平行工作。

比喻的破綻：摘要會漏掉細節。待會就會看到 ThinLTO 因此錯過一個 full LTO 抓到的機會。

## 核心概念：三種編法實跑

```bash
clang -O2 filter.c main.c -o app.none
clang -O2 -flto=full -fuse-ld=lld filter.c main.c -o app.full
clang -O2 -flto=thin -fuse-ld=lld filter.c main.c -o app.thin
```

加上 `-flto` 後，`-c` 產生的 `.o` 不是機器碼：

```
$ clang -O2 -flto=thin -c filter.c -o f.o && file f.o
f.o: LLVM IR bitcode
```

看三個成品還剩下哪些符號：

| | text（位元組） | `apply` | `keep` | `unused_api` | `threshold` |
|---|---|---|---|---|---|
| `app.none` | 2782 | 在 | 在 | 在 | 在 |
| `app.thin` | 2684 | 在 | 在 | 消失 | 消失 |
| `app.full` | 2487 | 消失 | 消失 | 消失 | 消失 |

Full LTO 的 `main` 只剩一個 `printf` 呼叫，`apply` 和 `keep` 都 inline 進去並向量化了。ThinLTO 的 `main` 把 `apply` 拿進來了，但迴圈裡仍然 `callq keep`。

## 底層機制一：internalize

為什麼 full LTO 敢刪掉 `apply`？關鍵步驟叫 **internalize**：把「確定沒有外人會用」的符號，從 external linkage 改成 `internal`，等於替你補上 C 的 `static`。

加上 `-Wl,-save-temps`，lld 會留下每個階段的 bitcode。從 `llvm-dis app.full.0.2.internalize.bc -o -` 裡挑出來看：

```llvm
@threshold = internal global i32 10, align 4
define internal ... @keep(...)
define internal ... @apply(...)
define dso_local ... @main(...)
```

只有 `main` 保住對外的身分，`unused_api` 直接不見。有了 `internal`，後面都是舊工具：

- `@threshold` 是 internal，全程式沒有人寫它 → 當成常數 10（[Ch 6](./06-scalar-optimizations.md) 的常數傳播擴大到全域變數）。
- `@apply` 是 internal 且只有一個呼叫者 → inline 之後原函式可以刪除。

誰決定哪些符號「確定沒有外人用」？連結器。它知道哪些符號會被非 LTO 的 `.o`、共享函式庫或動態符號表引用，並透過 symbol resolution 告訴 LLVM。所以 LTO 必須有連結器配合，GNU ld 要靠外掛，lld 則內建支援。這也說明了為什麼**編共享函式庫時 LTO 的效果常打折**：預設可見度下，每個 external 符號都可能被外面使用，不能 internalize。加 `-fvisibility=hidden` 再逐一開放 API 才有解。

## 底層機制二：ThinLTO 的摘要

ThinLTO 的 `.o` 除了 IR，還帶一份 summary。用 `llvm-dis` 看（只留重要欄位）：

```
$ llvm-dis f.o -o - | grep '^\^'
^1 = gv: (name: "keep", summaries: (function: (..., insts: 4, funcFlags: (..., readOnly: 1, ...), refs: (readonly ^5))))
^3 = gv: (name: "apply", summaries: (function: (..., insts: 18, funcFlags: (..., hasUnknownCall: 1, ...), refs: (^4))))
...
$ llvm-dis m.o -o - | grep '"main"'
^7 = gv: (name: "main", summaries: (function: (..., insts: 15, ..., calls: ((callee: ^2), (callee: ^4)), refs: (^1, ^6))))
```

每個函式只有：多少指令、呼叫誰、引用誰、幾個旗標。連結時的 **thin link** 只讀這些，不讀 IR，所以很快。它做兩類決定：

1. **匯入（import）**：`main` 呼叫 `^2`（`apply`，18 條指令），夠小，把定義複製一份給 `main.c` 用。複製品的 linkage 是 `available_externally`，意思是「內容給你看、給你 inline，但不要輸出，正本在別處」。
2. **全域屬性**：`threshold` 只被讀 → 可當常數；`unused_api` 沒人引用 → 刪除。

現在可以解釋剛才的差別。`main` 的摘要裡，`keep`（`^1`）出現在 `refs`，不在 `calls`：`main` 只是把它的位址傳出去。摘要階段不知道「`apply` inline 進來之後，`pred(...)` 會變成呼叫 `keep`」，因此沒有匯入 `keep` 的內容。等 inline 完成、真相大白時，已經來不及回頭匯入了。

這是用摘要換速度的真實代價。ThinLTO 論文（CGO 2017）的結論是：這種代價多半不大，它保留了 full LTO 大部分的效果，建置時間卻能接近沒有 LTO。

### 增量建置

摘要還帶來另一個好處。每個模組的最佳化結果，由它自己的 IR 加上它匯入的東西決定，因此可以快取：

```bash
clang -O2 -flto=thin -fuse-ld=lld -Wl,--thinlto-cache-dir=tc f.o m.o -o tapp
ls tc | grep -c llvmcache-
```

| 動作 | 快取裡的項目數 |
|---|---|
| 第一次連結 | 2 |
| 什麼都沒改，再連一次 | 2（全部命中） |
| 改 `main.c` 的迴圈上限 | 3（只重編 `main`） |
| 改 `filter.c` 的 `threshold` 初值 | 5（兩個都重編） |

最後一列值得想一下：`main.c` 沒有改，卻也重編了，因為它的結果用到了 `filter.c` 的內容。Full LTO 沒有這種粒度，改一行就要重做整個大模組。

## 進階用法一：全程式去虛擬化

C++ 的虛擬呼叫在執行時查 vtable，編譯器看不到目標，也就不能 inline。如果看得到**所有**衍生類別，情況就不同了。

```cpp
// shape.h
struct Shape {
    virtual ~Shape() {}
    virtual int area() const = 0;
};
Shape *make(int kind, int a);
```

```cpp
// shape.cpp
#include "shape.h"
struct Square : Shape {
    int a;
    explicit Square(int a) : a(a) {}
    int area() const override { return a * a; }
};
Shape *make(int kind, int a) { return new Square(a); }
```

```cpp
// use.cpp
#include <cstdio>
#include "shape.h"
__attribute__((noinline)) int twice(const Shape *s) { return 2 * s->area(); }
int main(int argc, char **) {
    Shape *s = make(0, argc + 2);
    printf("%d\n", twice(s));
    delete s;
}
```

一般 `-O2`，`twice` 是標準的虛擬呼叫：

```
    11a0:      	pushq	%rax
    11a1:      	movq	(%rdi), %rax
    11a4:      	callq	*0x10(%rax)
    11a7:      	addl	%eax, %eax
```

開啟 **whole-program devirtualization（WPD）**：

```
$ clang++ -O2 -fuse-ld=lld -flto -fwhole-program-vtables -fvisibility=hidden \
      -Rpass=wholeprogramdevirt shape.cpp use.cpp -o w1
...
use.cpp:4:69: single-impl: devirtualized a call to _ZNK6Square4areaEv
```

```
0000000000001978 <_Z5twicePK5Shape>:
    1978:      	imull	%esi, %esi
    197b:      	leal	(%rsi,%rsi), %eax
    197e:      	retq
```

虛擬呼叫消失，`a * a` 直接算。連 `s->a` 的載入都不見了，因為 `twice` 變成 internal 之後，呼叫者可以改傳數值而不傳指標。

三個旗標缺一不可，少任何一個，我們都量到 `callq *0x10(%rax)` 還在：

| 旗標 | 提供什麼 |
|---|---|
| `-flto` | 看得到所有模組 |
| `-fwhole-program-vtables` | 在 IR 裡標記「這個 vtable 屬於哪個型別」 |
| `-fvisibility=hidden` | 保證沒有別的共享函式庫會衍生 `Shape` |

第三項最常被漏掉。clang 靠 `llvm.type.test` 表達「這個 vtable 指標一定是 `Shape` 家族的一員」；可見度不是 hidden 時，產生的是較弱的 `llvm.public.type.test`，預設不拿來最佳化。連結時加 `-Wl,--lto-whole-program-visibility` 也能達到同樣效果，由你在最後一步才擔保。

### 不只一個實作時

加一個衍生類別 `Strip`，single-impl 就失敗，虛擬呼叫留下來。但還有一招：如果每個實作都**回傳常數**：

```cpp
// shape3.cpp
#include "shape.h"
struct Unit : Shape { int area() const override { return 1; } };
struct Dozen : Shape { int area() const override { return 12; } };
Shape *make(int kind, int) {
    if (kind == 0) return new Unit;
    return new Dozen;
}
```

```
use.cpp:4:69: virtual-const-prop: devirtualized a call to _ZNK4Unit4areaEv
```

```
    1ac8:      	movl	-0x14(%rdi), %eax
    1acb:      	addl	%eax, %eax
    1acd:      	retq
```

LLVM 把 1 和 12 存在各自 vtable 的**前面**，虛擬呼叫變成一次記憶體載入。這叫 **virtual constant propagation**。`%rdi` 在這裡已經是 vtable 指標，`-0x14` 就是它前面那個格子。

## 失敗案例：前提不成立

WPD 的前提是「我看到了全部的衍生類別」。如果程式用 `dlopen` 載入外掛呢？

```cpp
// plugin.cpp：編成 .so，執行時才載入
#include "shape.h"
struct Fixed : Shape { int area() const override { return 1000; } };
extern "C" Shape *make_plugin() { return new Fixed; }
```

```cpp
// host.cpp
#include <cstdio>
#include <dlfcn.h>
#include "shape.h"
__attribute__((noinline)) int twice(const Shape *s) { return 2 * s->area(); }
int main(int argc, char **) {
    printf("%d\n", twice(make(0, argc + 2)));
    void *h = dlopen("./plugin.so", RTLD_NOW);
    if (!h) { puts(dlerror()); return 1; }
    auto f = (Shape *(*)())dlsym(h, "make_plugin");
    printf("%d\n", twice(f()));
}
```

```
$ clang++ -O2 shape.cpp host.cpp -o h0 && ./h0
18
2000
$ clang++ -O2 -fuse-ld=lld -flto -fwhole-program-vtables -fvisibility=hidden shape.cpp host.cpp -o h1 && ./h1
18
0
```

第二個數字應該是 2000。沒有編譯警告、沒有連結警告、沒有執行錯誤，只有錯的答案。`twice` 已經被編成「一定是 `Square`」，所以它把外掛的 `Fixed` 物件當成 `Square`，讀 offset 8 的 `a`。但 `Fixed` 只有 8 個位元組。用 AddressSanitizer 編同一個程式會直接指出來：

```
ERROR: AddressSanitizer: heap-buffer-overflow on address 0x71ea76be0078 ...
READ of size 4 at 0x71ea76be0078 thread T0
    #0 ... in Square::area() const (.llvm.merged) .../shape.cpp:6:40
    #1 ... in twice(Shape const*) .../host.cpp:5:69
```

原始碼沒有任何記憶體錯誤，錯誤是建置旗標造成的。這是一個典型的 type confusion：你用 `-fvisibility=hidden` 簽了一份「沒有外人衍生這個類別」的保證書，然後違反了它。

正確的修法是告訴編譯器這個類別有外人。把 `shape.h` 改成 `struct [[clang::lto_visibility_public]] Shape`，用同一組旗標重編，輸出回到 18 和 2000。

### 同一套機制的防禦用途

`llvm.type.test` 還有另一個消費者：**Control-Flow Integrity（CFI）**。WPD 假設檢查一定通過，用它來最佳化；CFI 真的執行檢查，失敗就中止。

```
$ clang++ -O2 -fuse-ld=lld -flto -fvisibility=hidden -fsanitize=cfi-vcall shape.cpp host.cpp -o hcfi && ./hcfi
Illegal instruction (core dumped)
```

加上 `-fno-sanitize-trap=cfi` 可以看到原因：

```
host.cpp:5:66: runtime error: control flow integrity check for type 'Shape' failed during virtual call (vtable address 0x7d4fdfa11da8)
...
host.cpp:5:66: note: check failed in .../hcfi2, vtable located in ./plugin.so
```

同一個外掛：在 WPD 之下是無聲的錯誤，在 CFI 之下是明確的中止。這也解釋了 clang 的 CFI 為什麼要求 LTO：它需要全程式的型別清單，才能列出合法的 vtable。

## 進階用法二：indirect call promotion

看不到全部的目標，但有執行數據呢？[Ch 20](./20-pgo.md) 提過插樁會記錄間接呼叫的目標：

```c
// icp.c
#include <stdio.h>
#include <stdlib.h>
typedef unsigned (*op_t)(unsigned, unsigned);
static unsigned add(unsigned a, unsigned b) { return a + b; }
static unsigned mix(unsigned a, unsigned b) { return (a ^ b) * 16777619u; }
static unsigned rot(unsigned a, unsigned b) { return (a << 7 | a >> 25) + b; }
op_t ops[3] = { add, mix, rot };            // 非 static：編譯器不能假設內容不變

__attribute__((noinline))
unsigned fold(const unsigned char *kind, int n, unsigned h) {
    for (int i = 0; i < n; i++)
        h = ops[kind[i]](h, i);
    return h;
}

int main(int argc, char **argv) {
    enum { N = 1 << 16 };
    static unsigned char kind[N];
    int rounds = argc > 1 ? atoi(argv[1]) : 100;
    for (int i = 0; i < N; i++) kind[i] = i % 100 == 0 ? 0 : i % 100 == 1 ? 2 : 1;
    unsigned h = 1;
    for (int r = 0; r < rounds; r++) h = fold(kind, N, h);
    printf("%u\n", h);
}
```

```
$ clang -O2 -fprofile-generate=ip icp.c -o icp.gen && ./icp.gen > /dev/null
$ llvm-profdata merge ip -o icp.profdata
$ clang -O2 -fprofile-use=icp.profdata icp.c -o icp.pgo -Rpass=pgo-icall-prom
icp.c:13:13: remark: Promote indirect call to mix with count 6422400 out of 6553600 [-Rpass=pgo-icall-prom]
```

**Indirect call promotion（ICP）** 把 `ops[k](h, i)` 改寫成：

```c
op_t f = ops[kind[i]];
if (f == mix) h = (h ^ i) * 16777619u;   // 98%：已經 inline
else          h = f(h, i);               // 2%：照舊
```

`./icp 5000` 從 0.70 秒降到 0.35 秒（7 次最小值，`-O2`，WSL2，同機有其他工作）。收穫來自 inline 省下的呼叫開銷，不是來自比較本身。

ICP 和 WPD 的根本差異：**ICP 保留後路**。猜錯會走 `else`，永遠正確，所以不需要任何全程式保證，外掛也安全。

## 進階用法三：IPSCCP 與函式特化

LTO 之後，很多函式變成 internal，編譯器看得到每一個呼叫點。**Interprocedural SCCP（IPSCCP）** 把 Ch 6 的 SCCP 跨過函式邊界：

```c
static int scale(int x, int unit, int debug) {
    if (debug) return -1;
    return x * unit;
}
int a(int x) { return scale(x, 8, 0); }
int b(int x) { return scale(x + 1, 8, 0); }
```

`opt -S -passes='function(sroa),ipsccp'` 之後的 `scale`：

```llvm
define internal i32 @scale(i32 noundef %0, i32 noundef %1, i32 noundef %2) #0 {
  br label %4

4:                                                ; preds = %3
  %5 = mul nsw i32 %0, 8
  br label %6

6:                                                ; preds = %4
  ret i32 %5
}
```

兩個呼叫點都傳 `unit = 8`、`debug = 0`，所以參數被換成常數，`debug` 分支整個刪除。

如果呼叫點傳的常數**不一樣**，格的交會（meet）就變成「不是常數」，IPSCCP 放棄。**Function specialization** 的回應是：那就複製函式，一個常數一份。

```c
// spec.c
static int cmp_up(int a, int b)   { return a < b; }
static int cmp_down(int a, int b) { return a > b; }

static void sort(int *v, int n, int (*before)(int, int)) {
    for (int i = 1; i < n; i++) {
        int x = v[i], j = i;
        while (j > 0 && before(x, v[j - 1])) { v[j] = v[j - 1]; j--; }
        v[j] = x;
    }
}
void sort_up(int *v, int n)    { sort(v, n, cmp_up); }
void sort_down(int *v, int n)  { sort(v, n, cmp_down); }
void sort_both(int *a, int *b, int n) { sort(a, n, cmp_up); sort(b, n, cmp_down); }
```

```
$ opt -S -passes='ipsccp<func-spec>' -funcspec-min-function-size=1 spec.ll | grep -E 'define|call'
define dso_local void @sort_up(ptr noundef %0, i32 noundef %1) #0 {
  call void @sort.specialized.2(ptr noundef %0, i32 noundef %1, ptr noundef @cmp_up)
...
define internal void @sort.specialized.1(ptr noundef %0, i32 noundef %1, ptr noundef %2) #0 {
  %18 = call i32 @cmp_down(i32 noundef %10, i32 noundef %17)
define internal void @sort.specialized.2(ptr noundef %0, i32 noundef %1, ptr noundef %2) #0 {
  %18 = call i32 @cmp_up(i32 noundef %10, i32 noundef %17)
```

間接呼叫 `before(...)` 變成直接呼叫，下一步就能 inline。效果和 C++ 的 `std::sort` 用 template 產生不同版本相同，差別在這裡由編譯器決定。

注意我們調了 `-funcspec-min-function-size=1`。預設是 500 條指令，小函式不會特化，因為它們通常會被 inline，那樣更好：對 `spec.c` 直接用 `-O2`，`sort` 會 inline 進每個呼叫者，根本沒有特化的機會。所以函式特化的定位是「太大不能 inline，但某個參數是常數時值得」。

## 對比與取捨

三種處理間接呼叫的方法：

| | WPD | ICP | 函式特化 |
|---|---|---|---|
| 依據 | 看到全部衍生類別 | 執行數據 | 呼叫點傳入常數 |
| 猜錯時 | 錯誤結果 | 走慢路徑，仍正確 | 不會猜錯（有證明） |
| 需要 LTO | 要 | 不用 | 不用，但 LTO 給它更多機會 |
| 代價 | 建置前提 | 一次比較、程式碼變大 | 程式碼複製 |

兩種 LTO：

| | Full LTO | ThinLTO |
|---|---|---|
| 連結時記憶體 | 隨整個程式的 IR 成長 | 隨摘要與同時編譯的模組成長 |
| 平行 | 有限 | 每個模組獨立 |
| 增量 | 每次重做 | 模組級快取 |
| 最佳化品質 | 上限較高 | 接近，偶有遺漏（如本章的 `keep`） |
| 適合 | 小型、韌體、在乎每個位元組 | 大型專案的預設選擇 |

為什麼不把所有原始碼 `#include` 成一個檔（unity build）？效果和 full LTO 類似，也不需要特殊連結器，但不同檔案的 `static` 名稱和巨集會互相衝突，也同樣失去增量建置。

## 踩雷集錦

1. **以為 `-flto` 就會去虛擬化**：還要 `-fwhole-program-vtables` 與 hidden 可見度。用 `-Rpass=wholeprogramdevirt` 確認，不要假設。
2. **替有外掛的程式開 WPD**：如上，會無聲地算錯。先盤點哪些類別會跨越共享函式庫邊界。
3. **用不支援的連結器**：GNU ld 沒有外掛時不認得 bitcode：
   ```
   main.full.o: file not recognized: file format not recognized
   ```
   同理，`ar`、`nm`、`ranlib` 也要換成 `llvm-ar`、`llvm-nm`、`llvm-ranlib`。
4. **以為連結時的 `-O2` 會蓋過編譯時的 `-O0`**：`-O0` 會替函式加上 `optnone` 和 `noinline`。我們把 `filter.c` 用 `-O0 -flto` 編、再用 `-O2` 連結，`keep` 和 `apply` 都還留在執行檔裡。最佳化等級要在編譯那一步就給。
5. **LTO 揭露了潛藏的 UB**：兩個檔案對同一個函式宣告不同的型別，分開編譯時剛好能動，LTO 看到兩邊之後就可能不能動。程式在開 LTO 之後壞掉，先懷疑程式碼，再懷疑編譯器。
6. **把 `.o` 當成機器碼來分析**：LTO 的 `.o` 是 bitcode，`objdump` 看不到組語。要看最後的執行檔。

## 進階：再往深一層

**FatLTO。** `-ffat-lto-objects` 讓 `.o` 同時裝機器碼和 bitcode。發佈靜態函式庫時有用：使用者開不開 LTO 都能連結。代價是檔案變大、編譯兩次。

**逆向工程的影響。** LTO 會抹掉模組邊界。原本一個 `.c` 對應一段連續的位址，現在函式被跨檔案 inline、特化、刪除，符號名可能出現 `.llvm.<數字>`（ThinLTO 把 static 函式提升成全域時加的）、`.specialized.N` 等後綴。看到這些後綴，就知道執行檔是怎麼建出來的。[Ch 39](./39-reversing-optimized-binaries.md) 會用到。

**信任邊界。** `-fvisibility=hidden` 加 WPD，等於讓編譯器相信一份沒有寫在原始碼裡的合約。審查專案時，建置旗標和原始碼一樣值得看：同一份程式碼，換一組旗標就多出一個越界讀取。

## 動手練習

1. 把 `filter.c` 的 `apply` 加上 `__attribute__((noinline))`，用 full LTO 編。`pred` 會變成直接呼叫嗎？是哪個 pass 做的？（用 `-Wl,-save-temps` 找。）
2. 讓 ThinLTO 也能 inline `keep`。只能改 `main.c`，提示：怎麼讓 `keep` 出現在 `main` 摘要的 `calls` 裡？
3. 把 `plugin.cpp` 的 `Fixed` 加一個成員 `int pad = 7;`，先預測 WPD 版會印出什麼，再驗證。

<details>
<summary>第 2 題解答與推理</summary>

在 `main` 裡加一個直接呼叫，例如 `if (argc > 100) return keep(argc);`。摘要的 `calls` 有了 `keep`，thin link 就會匯入它的定義；`apply` inline 進來之後，`pred(...)` 變成 `keep(...)`，而定義已經在手上。我們驗證過：`main` 裡只剩 `printf` 一個 `callq`。

這不是建議你這樣寫程式，而是確認「漏掉的原因是摘要」這個解釋可以被實驗支持。

</details>

<details>
<summary>第 3 題解答與推理</summary>

`Fixed` 變成 16 個位元組，offset 8 就是 `pad`。WPD 版的 `twice` 仍然執行 `Square::area`，也就是 `a * a`，此時 `a` 讀到 7，所以結果是 2 × 49 = 98。

重點不在數字，而在於：錯誤的結果由**外掛物件的內容**決定。原本印 0 是因為越界讀到的剛好是 0。

</details>

## 本章重點整理

- LTO 的核心價值是能**證明**「沒有外人」，internalize 把它寫進 IR，之後都是既有的最佳化。
- Full LTO 合併 IR；ThinLTO 只合併摘要，再平行編譯。摘要會漏掉「inline 之後才出現」的機會。
- WPD 靠保證，ICP 靠數據加後路，函式特化靠常數證明。只有 WPD 會在前提錯誤時算錯。
- 建置旗標也是程式語意的一部分。

## 自我檢核

- [ ] 能解釋 internalize 為什麼是 LTO 的關鍵步驟，而不是跨檔案 inlining
- [ ] 不看筆記，說出為什麼 ThinLTO 在本章例子裡沒有匯入 `keep`
- [ ] 能列出 WPD 需要的三個旗標，以及各自擔保什麼
- [ ] 同事想替有外掛系統的程式開 WPD，你會要求先檢查什麼？
- [ ] 能說明同一個 `type.test` 如何同時用於最佳化和防禦

## 延伸閱讀

### 論文

- **[ThinLTO: Scalable and Incremental LTO](https://research.google/pubs/thinlto-scalable-and-incremental-lto/)** — Johnson、Amini、Li，CGO（2017）
  - **讀哪裡**：整體設計與匯入策略；評估看建置時間與記憶體的圖
  - **能學到什麼**：摘要裡該放什麼、不該放什麼的取捨
  - **前提知識**：本章的 full 與 thin 對照

### 官方文件

- **[Clang：ThinLTO](https://clang.llvm.org/docs/ThinLTO.html)**
  - **讀哪裡**：「Controlling Backend Parallelism」與「Incremental」
  - **能學到什麼**：平行度、快取與清理策略的實際設定
  - **前提知識**：會用 lld
- **[LLVM：Type Metadata](https://llvm.org/docs/TypeMetadata.html)**
  - **讀哪裡**：前半段關於型別識別子與 `llvm.type.test` 的說明
  - **能學到什麼**：WPD 與 CFI 如何共用同一份資訊
  - **前提知識**：C++ vtable 的記憶體佈局
- **[LLVM：FatLTO](https://llvm.org/docs/FatLTO.html)**
  - **讀哪裡**：整篇，很短
  - **能學到什麼**：fat object 的內部結構與使用方式
  - **前提知識**：ELF section

### 文章

- **[ThinLTO: Scalable and Incremental LTO](https://blog.llvm.org/2016/06/thinlto-scalable-and-incremental-lto.html)** — LLVM Project Blog（2016）
  - **讀哪裡**：整篇，比論文短
  - **能學到什麼**：設計者用圖解釋三個階段，以及早期的效能數字
  - **前提知識**：無

到這裡，每個最佳化都看過一輪了。但它們按什麼順序執行？換一個順序，結果會不會更好？

→ [Ch 23 Phase ordering](./23-phase-ordering.md)
