# Ch 7 — 別名分析：最佳化最常卡住的地方

> **目標**：看到「迴圈裡一直重讀同一個值」時，能查出是哪一個寫入擋住了最佳化，並選出安全的修法。

> **環境**：LLVM/clang 23.1.8，Linux x86-64。本章指令都先執行過 `source ~/advopt/env.sh`。計時在 WSL2、Ryzen 7 5700G 上進行。

## 為什麼需要這個？

[Ch 6](./06-scalar-optimizations.md) 的 GVN 遇到這種程式就停手：

```c
int first = *p;
*q = 5;
int again = *p;     // 還是 first 嗎？
```

如果 `p` 和 `q` 指向同一塊記憶體，`again` 是 5。編譯器必須證明不會發生，才能省掉第二次讀取。

兩個指標可能指到重疊的記憶體，叫做**別名（alias）**。判斷會不會重疊的分析叫**別名分析（alias analysis, AA）**。SSA 把暫存器裡的值整理得清清楚楚，每個名字只有一個定義。記憶體沒有這種待遇：任何一次 store 都可能改到任何一次 load 的內容。

所以很多最佳化做不成，原因並不是演算法太弱，而是「無法排除別名」。這也是寫 C 的人最能幫上忙的地方。別名資訊常常在你腦中，卻沒有寫進程式。

## 先建立直覺：共用的白板

想像辦公室有一面白板。你抄下「會議室 = 301」，之後同事走過去寫了些東西。你要再用會議室號碼時，看筆記就好，還是得回去看白板？

- 同事寫在**另一面**白板：看筆記就好。
- 同事寫在**同一格**：你還知道他寫了什麼，直接用新的值。
- 你沒看到他寫在哪裡：只能走回去重看。

```
int first = *p;    抄下 301
*q = 5;            有人寫了白板……是哪一格？
int again = *p;    ─┬─ NoAlias    → 沿用 first
                    ├─ MustAlias  → 一定是 5
                    └─ MayAlias   → 重讀一次
```

LLVM 的回答就是這幾種。`MayAlias` 的意思是「不知道」，**不是**「很可能會重疊」。比喻的限制是：同事只寫一格，真實的 store 有大小，可能只蓋到一部分，所以另有一種 `PartialAlias`，表示確定重疊但起點不同。

別名分析的答案必須是保守的。把 `NoAlias` 誤答成 `MayAlias`，少一次最佳化。把 `MayAlias` 誤答成 `NoAlias`，程式就算錯。

## 最小的例子：兩行加法

```c
void add2(int *a, int *b, int *x) {
    *a += *x;
    *b += *x;
}

void add2_r(int *a, int *b, int *restrict x) {
    *a += *x;
    *b += *x;
}
```

`clang -O2 -S -masm=intel add2.c` 的函式本體：

```asm
add2:
	mov	eax, dword ptr [rdx]
	add	dword ptr [rdi], eax
	mov	eax, dword ptr [rdx]
	add	dword ptr [rsi], eax
	ret
add2_r:
	mov	eax, dword ptr [rdx]
	add	dword ptr [rdi], eax
	add	dword ptr [rsi], eax
	ret
```

`add2` 從 `[rdx]` 讀了兩次，因為第一行可能改到 `*x`。`add2_r` 只讀一次。

**`restrict`** 是寫程式的人給的保證：在這個指標的有效範圍內，如果透過它存取的物件被修改了，那麼對該物件的所有存取都經由它。這裡 `x` 是 `restrict`，所以 `*a` 的寫入不可能改到 `*x`。clang 把它翻譯成 IR 參數上的 `noalias` 屬性。

## 底層機制：誰來回答，憑什麼回答

LLVM 沒有「一個」別名分析，而是一串各有專長的分析依序回答，前面的說不知道就問下一個。

```
  GVN / LICM / DSE / 向量化器
           │  「這個 load 和這個 store 會重疊嗎？」
           v
  ┌──────────────── AAManager ────────────────┐
  │ BasicAA          看指標從哪裡來、位移多少    │
  │ ScopedNoAliasAA  看 inline 後留下的 noalias │
  │ TypeBasedAA      看 C/C++ 的型別規則         │
  │ GlobalsAA        看沒有外流的全域變數         │
  └────────────────────────────────────────────┘
           │  任何一個能確定，就採用它的答案
           v
     NoAlias / MayAlias / PartialAlias / MustAlias
```

### BasicAA：從來源與位移推理

BasicAA 只看 IR 本身。用 `aa-eval` 這個診斷用的 pass 直接問它。它會把函式裡的指標兩兩配對，印出答案：

```llvm
@g1 = global i32 0
@g2 = global i32 0
declare void @keep(ptr)

define void @f(ptr %p, ptr %q, ptr noalias %r, i64 %i) {
  %a = alloca [4 x i32]
  %a0 = getelementptr inbounds [4 x i32], ptr %a, i64 0, i64 0
  %a1 = getelementptr inbounds [4 x i32], ptr %a, i64 0, i64 1
  %ai = getelementptr inbounds [4 x i32], ptr %a, i64 0, i64 %i
  store i32 1, ptr %a0
  store i32 2, ptr %a1
  store i32 3, ptr %ai
  store i32 4, ptr %p
  store i32 5, ptr %q
  store i32 6, ptr %r
  store i32 7, ptr @g1
  store i32 8, ptr @g2
  call void @keep(ptr %a)
  ret void
}
```

```
$ opt -passes=aa-eval -print-all-alias-modref-info -disable-output pairs.ll
...
  NoAlias:	i32* %a0, i32* %a1
  MayAlias:	i32* %a0, i32* %ai
  NoAlias:	i32* %a0, i32* %p
  MayAlias:	i32* %p, i32* %q
  NoAlias:	i32* %p, i32* %r
  MayAlias:	i32* %p, i32* @g1
  NoAlias:	i32* @g1, i32* @g2
  Both ModRef:  Ptr: i32* %a0	<->  call void @keep(ptr %a)
  NoModRef:  Ptr: i32* %r	<->  call void @keep(ptr %a)
...
```

逐條看它憑什麼：

- `%a0` 與 `%a1`：同一個陣列，常數位移 0 和 4，各 4 位元組，不重疊。
- `%a0` 與 `%ai`：`%i` 是變數，可能是 0，所以不知道。
- `%a0` 與 `%p`：`%a` 是本函式的 `alloca`（堆疊上的區域變數）。呼叫者傳進 `%p` 時它還不存在，`%p` 不可能指到它。
- `%p` 與 `%q`：兩個一般參數，呼叫者可以傳同一個位址。
- `%p` 與 `@g1`：呼叫者可以傳 `&g1`。
- `%p` 與 `%r`：`%r` 有 `noalias`。
- `@g1` 與 `@g2`：不同的全域變數，位置必定不同。

最後兩行問的是函式呼叫：`@keep` 會不會讀（Ref）或寫（Mod）這個位址？`%a0` 是，因為 `%a` 的位址被傳出去了；`%r` 不會，因為它是 `noalias`，又沒有傳給別人。位址流到分析看不見的地方，叫做**逃逸（escape）**。這也是「把區域變數的位址傳給 log 函式之後，最佳化變差」的常見原因。[Ch 32](./32-escape-analysis.md) 會再討論。

### TBAA：用型別推理

```c
float g(int *n, float *x) {
    *n = 1;
    *x = 2.0f;
    return *n;
}
```

`n` 和 `x` 都是一般參數，BasicAA 分不開。但 C 標準規定，物件只能用相容的型別存取（C23 的 6.5.1 第 7 段，C17 是 6.5 第 7 段），俗稱**嚴格別名規則（strict aliasing rule）**。`int` 物件不能透過 `float *` 改寫，所以兩者可以假設不重疊。

LLVM IR 的指標沒有指向的型別，全部都是 `ptr`。clang 因此把型別資訊貼在每個 load 和 store 上，稱為 **TBAA（Type-Based Alias Analysis）** metadata：

```llvm
define dso_local float @g(ptr noundef %0, ptr noundef %1) #0 {
  store i32 1, ptr %0, align 4, !tbaa !9
  store float 2.000000e+00, ptr %1, align 4, !tbaa !10
  %3 = load i32, ptr %0, align 4, !tbaa !9
  %4 = sitofp i32 %3 to float
  ret float %4
}
...
!6 = !{!"int", !7, i64 0}
!7 = !{!"omnipotent char", !8, i64 0}
!8 = !{!"Simple C/C++ TBAA"}
!9 = !{!6, !6, i64 0}
!10 = !{!11, !11, i64 0}
!11 = !{!"float", !7, i64 0}
```

這些節點組成一棵樹：

```
        "Simple C/C++ TBAA"
                 │
         "omnipotent char"      ← char 類型：祖先，和所有人都可能重疊
           /           \
        "int"        "float"    ← 兄弟：不會重疊
```

兩個存取若有祖孫關係，答不知道；若分屬不同支，答 `NoAlias`。分別只用 BasicAA、再加上 TBAA 來問：

```
$ opt -aa-pipeline=basic-aa -passes=aa-eval -evaluate-aa-metadata \
      -print-all-alias-modref-info -disable-output tbaa.ll
...
  MayAlias:   %3 = load i32, ptr %0, align 4, !tbaa !9 <->   store float 2.000000e+00, ptr %1, align 4, !tbaa !10
$ opt -aa-pipeline=basic-aa,tbaa （其餘相同）
...
  NoAlias:   %3 = load i32, ptr %0, align 4, !tbaa !9 <->   store float 2.000000e+00, ptr %1, align 4, !tbaa !10
```

`-evaluate-aa-metadata` 不能漏。metadata 貼在存取上而不是指標上，沒有這個旗標時 `aa-eval` 只比較指標，看不到 TBAA 的效果。

答案一變，GVN 就能把 `*n` 換成 1，函式直接回傳 `1.0`。

## 真實案例：慢了四十倍的一行

調整影像亮度的函式，尺寸和參數都放在 struct 裡：

```c
struct img {
    uint8_t *px;
    int n;
    uint8_t delta;
};

void brighten(struct img *m) {
    for (int i = 0; i < m->n; i++)
        m->px[i] += m->delta;
}
```

`-O2` 之後，內層迴圈是：

```asm
.LBB0_2:
	movzx	ecx, byte ptr [rdi + 12]
	mov	rdx, qword ptr [rdi]
	add	byte ptr [rdx + rax], cl
	inc	rax
	movsxd	rcx, dword ptr [rdi + 8]
	cmp	rax, rcx
	jl	.LBB0_2
```

每處理一個位元組，都重讀 `m->delta`、`m->px`、`m->n`。沒有向量化。

### 第一步：問 remarks

```
$ clang -O2 -Rpass-missed='licm|loop-vectorize' \
        -Rpass-analysis=loop-vectorize -c bright.c
bright.c:10:28: remark: failed to move load with loop-invariant address because the loop may invalidate its value [-Rpass-missed=licm]
   10 |     for (int i = 0; i < m->n; i++)
      |                            ^
bright.c:11:12: remark: failed to move load with loop-invariant address because the loop may invalidate its value [-Rpass-missed=licm]
   11 |         m->px[i] += m->delta;
      |            ^
bright.c:11:24: remark: failed to move load with loop-invariant address because the loop may invalidate its value [-Rpass-missed=licm]
   11 |         m->px[i] += m->delta;
      |                        ^
bright.c:10:5: remark: loop not vectorized: Cannot vectorize uncountable loop [-Rpass-analysis=loop-vectorize]
   10 |     for (int i = 0; i < m->n; i++)
      |     ^
bright.c:11:9: remark: loop not vectorized: cannot identify array bounds [-Rpass-analysis=loop-vectorize]
   11 |         m->px[i] += m->delta;
      |         ^
bright.c:10:5: remark: loop not vectorized [-Rpass-missed=loop-vectorize]
   10 |     for (int i = 0; i < m->n; i++)
      |     ^
```

（LICM 是把迴圈不變的計算搬出迴圈的 pass。它在管線中執行多次，相同的訊息會重複，上面只留一份。）

由上往下讀：

1. 三個 load 的位址都不變，但「迴圈可能改掉它的值」，搬不出去。
2. `m->n` 每圈都可能變，迴圈次數算不出來（uncountable），向量化放棄。

> 還不熟 remarks 的話，先看 [Ch 2 — 讀懂編譯器輸出](./02-reading-compiler-output.md)。

### 第二步：找出是哪個寫入

迴圈裡只有一個 store，就是 `m->px[i]`。它的型別是 `uint8_t`，在 glibc 上是 `unsigned char` 的別名。字元型別可以合法存取任何物件，也就是 TBAA 樹上的「祖先」。所以編譯器必須考慮 `px` 指向 `*m` 自己的情況：寫一個像素，可能就改掉了 `n`。

對照組可以證實這個推論。把 `px` 與 `delta` 換成 `float`，`int n` 就和像素分屬不同型別，clang 能把 `n` 搬出迴圈並完成向量化。再加上 `-fno-strict-aliasing` 關掉 TBAA，`Cannot vectorize uncountable loop` 又回來了。

### 第三步：補上缺少的事實

```c
void brighten_local(struct img *m) {
    uint8_t *px = m->px;
    int n = m->n;
    uint8_t delta = m->delta;
    for (int i = 0; i < n; i++)
        px[i] += delta;
}

void brighten_restrict(struct img *restrict m) {
    uint8_t *restrict px = m->px;
    for (int i = 0; i < m->n; i++)
        px[i] += m->delta;
}
```

第一種把值先讀進區域變數。區域變數沒有被取址，不可能被 `px` 改到。它不依賴任何承諾：即使 `px` 真的指向 `*m`，行為仍然明確，只是意思變成「以進入函式時的值為準」。

第二種用 `restrict` 承諾不重疊。承諾若不成立，就是未定義行為。

兩者都回報 `vectorized loop (vectorization width: 16, interleaved count: 2)`。量測 16 KiB 的緩衝區（放得進 32 KiB 的 L1 資料快取），每個版本執行 20000 次取最小值，整個程式重複三次結果相近：

```
original     11050 ns
local          270 ns
restrict       270 ns
```

編譯旗標是 `-O2 -falign-loops=64`，只用到 SSE2。這個條件下約差 40 倍。緩衝區大到超出快取時，記憶體頻寬成為瓶頸，差距會縮小。

**一個量測陷阱**：第一次量測時我們沒加 `-falign-loops=64`，結果是 `local 511 ns`、`restrict 270 ns`。看起來 `restrict` 快一倍，但兩個函式的機器碼完全相同，差別只有迴圈落在 64 位元組邊界的哪個位置。對齊之後，差距就消失了。看到兩倍的差異，先確認組語真的不同。

## MemorySSA 初見：替記憶體編號

別名分析回答「這兩個會不會重疊」。最佳化真正想問的是「這個 load 讀到的值，是哪個 store 寫的？」。如果每次都從 load 往回逐一詢問，路徑一長就很慢。

**MemorySSA** 把整個記憶體當成一個大變數，替它做 SSA：

```
MemorySSA for function: f
define i32 @f(ptr %p, ptr noalias %q, i1 %c) {
entry:
; 1 = MemoryDef(liveOnEntry)
  store i32 1, ptr %p, align 4
; 2 = MemoryDef(1)
  store i32 2, ptr %q, align 4
; MemoryUse(1)
  %a = load i32, ptr %p, align 4
  br i1 %c, label %then, label %join

then:                                             ; preds = %entry
; 3 = MemoryDef(2)
  store i32 3, ptr %p, align 4
  br label %join

join:                                             ; preds = %then, %entry
; 4 = MemoryPhi({entry,2},{then,3})
; MemoryUse(4)
  %b = load i32, ptr %p, align 4
; MemoryUse(2)
  %d = load i32, ptr %q, align 4
  %s = add i32 %a, %b
  %t = add i32 %s, %d
  ret i32 %t
}
```

三種節點：

- **MemoryDef**：可能改記憶體的指令，產生新版本。括號裡是前一個版本。
- **MemoryUse**：只讀記憶體的指令，指向可能影響它的最近一次改寫。
- **MemoryPhi**：匯合處合併版本，和一般的 phi 相同。

看 `%a = load ptr %p`。它前面最近的寫入是版本 2（寫 `%q`），卻標成 `MemoryUse(1)`。`%q` 是 `noalias`，建構時就問過別名分析並跳過去了。同理，`%d` 讀 `%q`，直接越過 `then` 裡的版本 3 和 MemoryPhi，指向版本 2。

所以 pass 看到 `MemoryUse(1)`，就知道 `%a` 是 1，不必再往回掃。LICM 與 DSE（死儲存消除）都使用它。

為什麼不替每個變數各做一份記憶體 SSA？因為可能重疊的指標很多，精確分割的成本很高。LLVM 文件把這件事列為刻意的取捨：只用一個版本鏈，精確度靠查詢時的走訪（walker）補回來。

## 對比與取捨：怎麼把事實交給編譯器

| 做法 | 編譯器得到什麼 | 說錯的後果 | 建議 |
|---|---|---|---|
| 先複製到區域變數 | 值不會被改 | 沒有承諾，不會是 UB | **優先使用** |
| `restrict` | 這個指標獨占存取 | 未定義行為 | 函式邊界、有明確文件時 |
| 傳值而非傳指標 | 根本沒有別名 | 無 | 小型參數 |
| 函式屬性 `pure`／`const` | 呼叫不改記憶體 | 未定義行為 | 外部的查詢函式 |
| `-fno-strict-aliasing` | 拿掉 TBAA | 變保守，不會算錯 | 舊程式碼大量轉型時 |

## 嚴格別名踩雷：同一份程式，兩種答案

TBAA 相信你遵守規則。不遵守時會這樣：

```c
#include <stdio.h>
#include <string.h>

int store_both(int *i, float *f) {
    *i = 1;
    *f = 2.0f;
    return *i;
}

unsigned bits_bad(float x)  { return *(unsigned *)&x; }
unsigned bits_good(float x) { unsigned u; memcpy(&u, &x, sizeof u); return u; }

int main(void) {
    union { int i; float f; } mem;
    printf("store_both = %d\n", store_both(&mem.i, &mem.f));
    printf("bits_good  = %#x\n", bits_good(2.0f));
}
```

```
$ clang -O0 pun.c -o pun && ./pun
store_both = 1073741824
bits_good  = 0x40000000
$ clang -O2 pun.c -o pun && ./pun
store_both = 1
bits_good  = 0x40000000
$ clang -O2 -fno-strict-aliasing pun.c -o pun && ./pun
store_both = 1073741824
bits_good  = 0x40000000
```

1073741824 是 `0x40000000`，也就是 `2.0f` 的位元表示。`-O0` 忠實地寫入再讀回。`-O2` 認為 `*f` 不可能改到 `*i`，直接回傳 1。兩者都符合標準，因為這個程式的行為未定義。

`bits_bad` 是另一種常見寫法。clang 23 的 `-O2` 把它編成和 `bits_good` 一樣的一條 `movd`，所以「目前剛好能動」。gcc 11 會警告：

```
pun.c:10:39: warning: dereferencing type-punned pointer will break strict-aliasing rules [-Wstrict-aliasing]
   10 | unsigned bits_bad(float x)  { return *(unsigned *)&x; }
      |                                       ^~~~~~~~~~~~~~
```

正確做法是 `memcpy`。別擔心它的成本，`bits_good` 的完整組語是：

```asm
bits_good:
	movd	eax, xmm0
	ret
```

`memcpy` 在這裡是告訴編譯器「我要搬位元」的寫法，不會真的產生呼叫。

### 用工具抓：TypeSanitizer

```
$ clang -g -O0 -fsanitize=type pun.c -o pun_ty && ./pun_ty
==960518==ERROR: TypeSanitizer: type-aliasing-violation on address 0x7ffcb21ed95c (pc 0x5a35c2457a36 bp 0x7ffcb21ed8f0 sp 0x7ffcb21ed878 tid 960518)
WRITE of size 4 at 0x7ffcb21ed95c with type float accesses an existing object of type int
    #0 0x5a35c2457a35 in store_both pun.c:6:8
```

要用 `-O0`。我們在 `-O1` 和 `-O2` 測試時，同一個錯誤沒有被報出來，因為最佳化先把記憶體存取化簡掉了。沒有報告**不代表**沒有問題。

## 踩雷集錦

1. **「兩個指標型別不同，編譯器就會當成不重疊」**：`char`、`signed char`、`unsigned char` 是例外，`uint8_t` 通常也算在內。處理位元組緩衝區的程式最容易中招。
2. **「加上 `const` 就不會被改」**：`const int *p` 只表示你不透過 `p` 改它。別人仍可透過別的指標改，所以編譯器不能據此省掉重讀。
3. **「`restrict` 是提示，寫錯頂多沒效果」**：它是承諾。動手練習第 1 題裡，同一份程式在 `-O0` 與 `-O2` 算出不同的數字。
4. **「`MayAlias` 表示它們會重疊」**：它表示證明不了。這可能是資訊不足，不是真的有問題。
5. **「向量化成功就沒有別名問題」**：編譯器可能在執行期檢查指標範圍，重疊時退回純量版本。這要付出檢查與程式碼體積的代價，而且指標太多時會放棄。
6. **「轉型成 `union *` 或加一層 `void *` 就合法」**：規則看的是實際存取時的型別與物件，中間怎麼轉不影響。拿不準就用 `memcpy`。

## 進階：為什麼核心關掉它

Linux 核心用 `-fno-strict-aliasing` 編譯。大量底層程式碼把同一塊記憶體解讀成不同結構，逐一改成合規寫法的成本很高，核心選擇放棄這類最佳化來換取可預測性。

從資安角度看，這是一個值得記住的模式：**最佳化器相信的前提，與程式實際保證的事情之間有落差**。落差平常看不出來，換一個編譯器版本、或某個函式剛好被 inline，行為才改變。測試在 `-O0` 通過，無法證明 `-O2` 的版本也正確。

同樣的落差出現在 JIT 編譯器裡時，錯的是編譯器自己。如果 JIT 誤判某個呼叫不會改變物件的內部結構，就會沿用過期的檢查結果，形成類型混淆（type confusion）。[Ch 37](./37-jit-vulnerabilities.md) 會回到這個主題。

## 動手練習

1. 以下函式違反 `restrict` 的承諾。先預測 `-O0` 與 `-O2` 的輸出，再執行：

   ```c
   #include <stdio.h>

   __attribute__((noinline))
   void twice(int *restrict dst, const int *restrict src) {
       *dst += *src;
       *dst += *src;
   }

   int main(void) {
       int c = 1;
       twice(&c, &c);
       printf("%d\n", c);
   }
   ```

2. 在 `brighten` 的迴圈裡加一個 `count++`，`count` 是全域 `int`。用 remarks 確認它能不能搬出迴圈，並解釋原因。
3. 對 `add2.c` 產生 IR，用 `opt -passes='print<memoryssa>'` 找出第二次讀 `*x` 指向哪個版本，再和 `add2_r` 比較。

<details>
<summary>練習 1 解答</summary>

`-O0` 印出 4，`-O2` 印出 3。

`-O0` 逐行執行：1 + 1 = 2，再 2 + 2 = 4。`-O2` 相信 `*src` 不會被 `*dst` 改到，只讀一次，編成「讀 src、乘 2、加到 dst」：

```asm
twice:
	mov	eax, dword ptr [rsi]
	add	eax, eax
	add	dword ptr [rdi], eax
	ret
```

結果是 1 + 2 = 3。加上 `-Wall` 時，clang 23 對這個呼叫沒有任何警告。

</details>

## 本章重點整理

- 別名分析回答「會不會重疊」，答不出來時必須說 `MayAlias`。
- BasicAA 看來源與位移，TBAA 看型別，`noalias` 看你的承諾。
- 診斷順序：remarks 找到搬不動的 load，再找迴圈裡的 store，最後補上缺少的事實。
- 先複製到區域變數最安全；`restrict` 說錯就是未定義行為。
- MemorySSA 把「誰寫了這個值」變成可以直接查的圖。

## 自我檢核

- [ ] 不看筆記，說出 `uint8_t *` 的寫入為什麼會讓 `m->n` 每圈重讀。
- [ ] 同事提議「全部加上 `restrict`」，你會要求他先證明什麼？
- [ ] 給你一個沒有向量化的迴圈，你的前三個指令是什麼？
- [ ] 為什麼 `const` 參數不能取代別名資訊？
- [ ] 什麼情況下你會選擇 `-fno-strict-aliasing`，而不是逐一修正程式？

## 延伸閱讀

### 官方文件

- **[LLVM Alias Analysis Infrastructure](https://llvm.org/docs/AliasAnalysis.html)**
  - **讀哪裡**：「Must, May, and No Alias Responses」與「The getModRefInfo methods」。
  - **注意**：後半的實作清單有些項目年代久遠，以 `opt` 實際接受的名稱為準。
- **[MemorySSA](https://llvm.org/docs/MemorySSA.html)**
  - **讀哪裡**：「MemorySSA Structure」與「Design tradeoffs」。前提是看懂本章的三種節點。

### 技術文章

- **[What is the Strict Aliasing Rule and Why do we care?](https://gist.github.com/shafik/848ae25ee209f698763cffee272a58f8)** — Shafik Yaghmour
  - **學到什麼**：逐條對照標準條文，整理合法的型別雙關（type punning）寫法，包含 C++20 的 `bit_cast`。
  - **讀哪裡**：整篇；C 讀者可跳過 C++ 條文。
- **[The Strict Aliasing Situation is Pretty Bad](https://blog.regehr.org/archives/1307)** — John Regehr
  - **學到什麼**：真實專案違反規則的情況有多普遍，以及為何工具難以抓到。
  - **讀哪裡**：整篇。寫於 TypeSanitizer 出現之前，工具的部分已有改善。

### 標準

- **[N3220（C23 之後的公開工作草案）](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf)**
  - **讀哪裡**：6.5.1 第 7 段（可用哪些型別存取物件）與 6.7.4.2（`restrict` 的正式定義）。後者很難讀，先看它附的範例。

這一章反覆出現「說錯就是未定義行為」。編譯器究竟怎麼利用未定義行為，又怎麼在 IR 裡表示它，是下一章的主題。

→ [Ch 8 UB、poison 與 freeze](./08-ub-poison-freeze.md)
